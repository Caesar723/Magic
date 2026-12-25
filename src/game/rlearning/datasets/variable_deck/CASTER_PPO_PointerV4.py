import torch

from game.rlearning.datasets.variable_deck.CASTER_PPO_PointerV3 import PPOAgentDataset as CasterDataset
from game.rlearning.rollout.opponent_trajectory import (
    add_inference_time, collate_opponent_events, event_sequence, stack_opponent_inputs
)


def tensor_inputs(values: dict) -> dict:
    """Convert nested private observations and event arrays to CPU tensors.

    Args:
        values: Numeric feature columns.
    Returns:
        Tensor fields with the same nesting and dtypes.
    """
    return {key: tensor_inputs(value) if isinstance(value, dict) else torch.from_numpy(value)
            for key, value in values.items()}


class PPOAgentDataset(CasterDataset):
    """Reuse episode slicing while aligning asynchronous history LSTM inputs."""

    def _inference_state(self, states, action=False, include_entities=True):
        """Prepare private snapshots and new events for local inference.

        Args:
            states: Single-decision observations.
            action: Whether to prepare frozen action inputs.
            include_entities: Whether to retain uncompressed entity zones.
        Returns:
            Public features with private event inputs only in the policy observation.
        """
        result = super()._inference_state(states, action, include_entities)
        if not action:
            result.update(tensor_inputs(add_inference_time(stack_opponent_inputs(states))))
            width = self.config["model"]["OpponentHistory"]["hidden_dim"]
            sequences = [event_sequence([state], width) for state in states]
            result.update(tensor_inputs(collate_opponent_events(sequences)))
        return result

    def get_sample(self, state):
        """Prepare a local replay frame without discarding its event boundary.

        Args:
            state: Decision being preprocessed.
        Returns:
            The observation with a prepared sequence.
        Side effects:
            Adds private snapshots, new events and pre-update h/c to the sequence.
        """
        sample = super().get_sample(state)
        sequence = sample["sequence"]
        frame = sequence["frames"][0]["rl_state"]
        for key, values in stack_opponent_inputs([state]).items():
            frame[key] = {view: {name: array[0] for name, array in inputs.items()}
                          for view, inputs in values.items()} if isinstance(values, dict) else values[0]
        sequence.update(event_sequence([state], self.config["model"]["OpponentHistory"]["hidden_dim"]))
        return sample

    def collate_state(self, batch, extra_keys=None, prepared=False):
        """Retain event alignment in the original local training-mode path.

        Args:
            batch: Decisions to preprocess or already prepared samples.
            extra_keys: Optional nesting path to each observation.
            prepared: Whether get_sample has already run.
        Returns:
            Original policy tensors with asynchronous history inputs.
        """
        result = super().collate_state(batch, extra_keys, prepared)
        states = self.select_states(batch, extra_keys or [])
        sequences = [state["sequence"] for state in states]
        result["rl_state"].update(tensor_inputs(collate_opponent_events(sequences)))
        return result
