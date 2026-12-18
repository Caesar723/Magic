import numpy as np

from game.rlearning.datasets.variable_deck.CASTER_PPO_PointerV2 import PPOAgentDataset as PreviousDataset
from game.rlearning.utils.model import get_class_by_name


class PPOAgentDataset(PreviousDataset):
    def __init__(self, config):
        """Prepare packet storage and the optional segment index.

        Args:
            config: PPO agent settings shared with rollout workers.
        """
        super().__init__(config)
        settings = config["rollout_packing"]
        self.codec = get_class_by_name(settings["class_name"])(config)
        self.packets = []
        self.segment_sources = []

    def store_round_data(self, data):
        if not data:
            return

        packet = self.codec.decode(data) if isinstance(data, bytes) else self.codec.prepare(data)
        previous_count = self.trajectory_count

        super().store_round_data(self.codec.to_items(packet))

        if self.trajectory_count > previous_count:
            self.packets.append(packet)

    def build_segments(self):
        """Index training windows after computing advantages over whole episodes.

        Side effects:
            Maps each window to its original packet and local starting decision.
        """
        super().build_segments()
        length = self.codec.segment_length
        if not length:
            return

        # Keep the global transition offsets separate from packet-local offsets.
        episodes = self.segments
        self.segments = []
        self.segment_sources = []
        for index, (first, end) in enumerate(episodes):
            for start in range(first, end, length):
                self.segments.append((start, min(start + length, end)))
                self.segment_sources.append((index, start - first))

    @staticmethod
    def _slice_columns(columns: dict, start: int, end: int) -> dict:
        """Slice temporal arrays and text lists while preserving nested zones.

        Args:
            columns: Packed episode or zone fields.
            start: First local decision.
            end: Exclusive local boundary.
        Returns:
            Fields for one training window.
        """
        result = {}
        for key, value in columns.items():
            if key == "length":
                result[key] = end - start
            elif isinstance(value, dict):
                result[key] = PPOAgentDataset._slice_columns(value, start, end)
            else:
                result[key] = value[start:end]
        return result

    def __getitem__(self, index: int) -> dict:
        """Read a training sample with its actual rollout LSTM inputs.

        Args:
            index: Training sample index.
        Returns:
            Aligned observations, PPO targets and recurrent inputs.
        """
        start, end = self.segments[index]
        packet_index, offset = self.segment_sources[index] if self.segment_sources else (index, 0)
        packet = self.packets[packet_index]
        sequence = packet["sequence"]
        actor, critic = packet["actor_state_in"], packet["critic_state_in"]

        # Internal boundaries retain previous action history and both LSTM states.
        if offset:
            actor, critic = packet["segment_states"][offset]
        if end - start < sequence["length"]:
            sequence = self._slice_columns(sequence, offset, offset + end - start)

        return {
            "sequence": sequence,
            "items": self.datas[start:end],
            "actor_state_in": actor,
            "critic_state_in": critic
        }

    def get_candidate_slots(self):
        return np.concatenate([packet["candidate_slots"] for packet in self.packets])

    def collate_sequences(self, sequences):
        return self.codec.collate(sequences)

    def clear_data(self):
        """Release the completed batch.

        Side effects:
            Clears stored packets, transitions and segment offsets.
        """
        super().clear_data()
        self.packets = []
        self.segment_sources = []
