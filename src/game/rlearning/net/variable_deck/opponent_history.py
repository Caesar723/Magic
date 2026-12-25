import torch
from torch import nn
from torch.nn import functional as F
from torch.nn.utils.rnn import pack_padded_sequence, pad_packed_sequence


class OpponentTransitionHistory(nn.Module):
    """Carry an LSTM state across decisions and update it only for new events."""

    def __init__(self, transition_dim: int, hidden_dim: int):
        """Create the event projection and recurrent history network.

        Args:
            transition_dim: Frozen Stage 1 features and event type width.
            hidden_dim: Size of the persistent hidden and cell states.
        """
        super().__init__()
        self.projection = nn.Sequential(nn.Linear(transition_dim, hidden_dim), nn.GELU())
        self.recurrent = nn.LSTM(hidden_dim, hidden_dim, batch_first=True)

    def forward(self, events: torch.Tensor, event_ends: torch.Tensor, state: dict, valid: torch.Tensor):
        """Replay each new event once and gather history at decision boundaries.

        Args:
            events: Padded event streams shaped [batch, events, features].
            event_ends: Exclusive event offsets for each own decision.
            state: Initial h and c tensors shaped [batch, hidden].
            valid: Mask of decisions whose histories should be evaluated.
        Returns:
            History at every decision and final h/c, preserving gradients within a sequence.
        """
        initial_h, initial_c = state["h"], state["c"]
        lengths = event_ends.masked_fill(~valid, 0).amax(dim=1)
        rows = lengths > 0
        summary = initial_h[:, None].expand(-1, event_ends.shape[1], -1)
        final_h, final_c = initial_h, initial_c

        # Empty streams reuse their state without invoking the LSTM.
        if rows.any():
            embedded = self.projection(events[rows])
            packed = pack_padded_sequence(embedded, lengths[rows].cpu(),
                                          batch_first=True, enforce_sorted=False)
            previous = (initial_h[rows].unsqueeze(0), initial_c[rows].unsqueeze(0))
            packed_output, (next_h, next_c) = self.recurrent(packed, previous)
            output, _ = pad_packed_sequence(packed_output, batch_first=True)

            # Repeated offsets reuse the same graph node when no new event occurred.
            ends = event_ends[rows]
            indices = (ends - 1).clamp_min(0).unsqueeze(-1).expand(-1, -1, output.shape[-1])
            observed = output.gather(1, indices)
            observed = torch.where((ends > 0).unsqueeze(-1), observed, initial_h[rows, None])
            summary = summary.clone()
            summary[rows] = observed
            final_h, final_c = initial_h.clone(), initial_c.clone()
            final_h[rows], final_c[rows] = next_h[0], next_c[0]

        return summary.masked_fill(~valid.unsqueeze(-1), 0), {"h": final_h, "c": final_c}


    def forward_step(self, events: torch.Tensor, counts: torch.Tensor, state: dict):
        """Advance a live history chunk with CUDA-graph-compatible LSTM equations.

        Args:
            events: New events, padded to the current inference bucket.
            counts: Number of real events per player in this chunk.
            state: Current h/c tensors shaped [batch, hidden].
        Returns:
            Updated h/c using the same weights as the packed training LSTM.
        """
        layer = self.recurrent
        hidden, cell = state["h"], state["c"]
        gates_in = F.linear(self.projection(events), layer.weight_ih_l0, layer.bias_ih_l0)

        # Tensor masks preserve zero-event rows without host-side length checks.
        for index in range(events.shape[1]):
            gates = gates_in[:, index] + F.linear(hidden, layer.weight_hh_l0, layer.bias_hh_l0)
            input_gate, forget_gate, candidate, output_gate = gates.chunk(4, dim=-1)
            next_cell = forget_gate.sigmoid() * cell + input_gate.sigmoid() * candidate.tanh()
            next_hidden = output_gate.sigmoid() * next_cell.tanh()
            active = (counts > index).unsqueeze(-1)
            hidden = torch.where(active, next_hidden, hidden)
            cell = torch.where(active, next_cell, cell)
        return {"h": hidden, "c": cell}
