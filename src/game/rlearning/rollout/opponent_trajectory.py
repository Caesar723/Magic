import numpy as np

from game.rlearning.rollout.caster_trajectory import CasterTrajectoryCodec, stack_frames


def copy_opponent_state(state, hidden_dim: int) -> tuple:
    """Copy a worker or tensor history state to independent CPU arrays.

    Args:
        state: Optional h/c tuple or batched h/c dictionary.
        hidden_dim: Number of elements in each recurrent state.
    Returns:
        One player's hidden and cell vectors, initialized to zero when absent.
    """
    if state is None:
        return tuple(np.zeros(hidden_dim, dtype=np.float32) for _ in range(2))
    values = (state["h"], state["c"]) if isinstance(state, dict) else state
    result = []
    for value in values:
        if hasattr(value, "detach"):
            value = value.detach().cpu().numpy()
        array = np.asarray(value, dtype=np.float32)
        result.append(array.reshape(-1, hidden_dim)[0].copy())
    return tuple(result)


def stack_opponent_inputs(states: list) -> dict:
    """Stack current private views independently of variable-length event streams.

    Args:
        states: Own decision snapshots.
    Returns:
        Numeric columns for both player views and their availability.
    """
    fields = ("private_state", "has_private_state")
    return {key: stack_frames([state[key] for state in states]) for key in fields}


def add_inference_time(values: dict) -> dict:
    """Add a single decision axis to batched private snapshots.

    Args:
        values: Nested arrays with a leading batch dimension.
    Returns:
        The same fields with batch and singleton time dimensions.
    """
    return {key: add_inference_time(value) if isinstance(value, dict) else value[:, None]
            for key, value in values.items()}


def event_sequence(states: list, hidden_dim: int) -> dict:
    """Record event intervals and their pre-update LSTM states.

    Args:
        states: Ordered own decisions or one live inference request.
        hidden_dim: Configured history LSTM width.
    Returns:
        Event chunks and recurrent inputs aligned with each decision.
    """
    recurrent = []
    for state in states:
        record = state.get("decision_record", {})
        value = record.get("opponent_state_in", state.get("opponent_state_in"))
        recurrent.append(copy_opponent_state(value, hidden_dim))
    return {"opponent_events": [state["opponent_events"] for state in states],
            "opponent_h": np.stack([value[0] for value in recurrent]),
            "opponent_c": np.stack([value[1] for value in recurrent])}


def collate_opponent_events(sequences: list) -> dict:
    """Join new events once per sequence and retain every decision's boundary.

    Args:
        sequences: Full episodes, sliced PPO windows or single-step requests.
    Returns:
        Padded event streams, exclusive offsets and detached initial h/c arrays.
    """
    time_steps = max(len(sequence["opponent_events"]) for sequence in sequences)
    streams = [np.concatenate(sequence["opponent_events"], axis=0) for sequence in sequences]
    capacity = max(1, max(len(stream) for stream in streams))
    width = streams[0].shape[-1]
    events = np.zeros((len(sequences), capacity, width), dtype=np.float32)
    ends = np.zeros((len(sequences), time_steps), dtype=np.int64)

    # Padding has no event identity and never advances recurrent state.
    for row, (sequence, stream) in enumerate(zip(sequences, streams)):
        events[row, :len(stream)] = stream
        offsets = np.cumsum([len(chunk) for chunk in sequence["opponent_events"]])
        ends[row, :len(offsets)] = offsets
        ends[row, len(offsets):] = offsets[-1]

    initial = {name: np.stack([sequence[key][0] for sequence in sequences])
               for name, key in (("h", "opponent_h"), ("c", "opponent_c"))}
    return {"opponent_events": events, "opponent_event_ends": ends, "opponent_state_in": initial}


class OpponentTrajectoryCodec(CasterTrajectoryCodec):
    """Keep asynchronous opponent events aligned with recurrent PPO decisions."""

    def __init__(self, config: dict):
        """Validate event width and configure recurrent replay.

        Args:
            config: Shared learner and worker model settings.
        Raises:
            ValueError: Event width differs from the Stage 1 output contract.
        """
        super().__init__(config)
        expected = 4 * config["planner_dim"] + 2 * config["q_dim"] + 6
        settings = config["model"]["OpponentHistory"]
        if settings["transition_dim"] != expected:
            raise ValueError("History must contain planner, prior statistics and six event types")
        self.history_dim = settings["hidden_dim"]

    def prepare(self, trajectory: list) -> dict:
        """Pack an episode without repeating events at consecutive decisions.

        Args:
            trajectory: Complete own-player transitions in decision order.
        Returns:
            PPO packet containing new-event intervals and sampled recurrent inputs.
        Raises:
            ValueError: Private state is missing or episode boundaries are invalid.
        """
        states = [item["state"] for item in trajectory]
        for state in states:
            if "private_state" not in state or not state["has_private_state"][0]:
                raise ValueError("Missing privileged state in a training trajectory")
        packet = super().prepare(trajectory)
        packet["sequence"]["rl_state"].update(stack_opponent_inputs(states))
        packet["sequence"].update(event_sequence(states, self.history_dim))
        return packet

    def collate(self, sequences: list) -> dict:
        """Replay event intervals with the original PPO padding and slicing rules.

        Args:
            sequences: Complete episodes or sliced training windows.
        Returns:
            Tensor batches including the correct initial opponent h/c for each window.
        """
        import torch

        result = super().collate(sequences)
        events = collate_opponent_events(sequences)
        for key, value in events.items():
            result["rl_state"][key] = ({name: torch.from_numpy(array) for name, array in value.items()}
                                      if isinstance(value, dict) else torch.from_numpy(value))
        return result
