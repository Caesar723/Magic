import numpy as np

from game.rlearning.inference.packing.caster_policy_batch import PreparedPolicyBatch
from game.rlearning.inference.packing.caster_policy_inputs import CasterPolicyInputs
from game.rlearning.rollout.opponent_trajectory import (
    add_inference_time, collate_opponent_events, event_sequence, stack_opponent_inputs
)


class OpponentPolicyInputs(CasterPolicyInputs):
    """Pack only new opponent events alongside the public policy request."""

    def __init__(self, config: dict):
        """Retain the configured history LSTM size.

        Args:
            config: Agent dimensions and inference settings.
        """
        super().__init__(config)
        self.history_dim = config["model"]["OpponentHistory"]["hidden_dim"]

    def _state(self, states, action=False):
        """Include persistent h/c and variable event intervals for private inference.

        Args:
            states: Single-step observations for one policy.
            action: Whether to pack the frozen action encoder input.
        Returns:
            Numeric features for the selected inference path.
        """
        result = super()._state(states, action)
        if not action:
            result.update(add_inference_time(stack_opponent_inputs(states)))
            sequences = [event_sequence([state], self.history_dim) for state in states]
            result.update(collate_opponent_events(sequences))
        return result


class OpponentPreparedBatch(PreparedPolicyBatch):
    """Combine requests whose new-event counts may differ."""

    @staticmethod
    def combine(values):
        """Pad only the event axis before using the existing batch combiner.

        Args:
            values: Prepared requests, including ordinary policies without event inputs.
        Returns:
            Original packed policy batch with compatible event stream capacities.
        """
        if "opponent_events" not in values[0]["rl_state"]:
            return PreparedPolicyBatch.combine(values)
        capacity = max(value["rl_state"]["opponent_events"].shape[1] for value in values)
        prepared = []
        for value in values:
            policy = dict(value["rl_state"])
            events = policy["opponent_events"]
            padded = np.zeros((events.shape[0], capacity, events.shape[-1]), dtype=events.dtype)
            padded[:, :events.shape[1]] = events
            policy["opponent_events"] = padded
            prepared.append(dict(value, rl_state=policy))
        return PreparedPolicyBatch.combine(prepared)
