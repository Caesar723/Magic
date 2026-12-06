import numpy as np

from game.rlearning.datasets.variable_deck.CASTER_PPO_PointerV2 import PPOAgentDataset as PreviousDataset
from game.rlearning.utils.model import get_class_by_name


class PPOAgentDataset(PreviousDataset):
    def __init__(self, config):
        super().__init__(config)
        settings = config["rollout_packing"]
        self.codec = get_class_by_name(settings["class_name"])(config)
        self.packets = []

    def store_round_data(self, data):
        if not data:
            return

        packet = self.codec.decode(data) if isinstance(data, bytes) else self.codec.prepare(data)
        previous_count = self.trajectory_count

        super().store_round_data(self.codec.to_items(packet))

        if self.trajectory_count > previous_count:
            self.packets.append(packet)

    def __getitem__(self, index):
        start, end = self.segments[index]
        packet = self.packets[index]

        return {
            "sequence": packet["sequence"],
            "items": self.datas[start:end],
            "actor_state_in": packet["actor_state_in"],
            "critic_state_in": packet["critic_state_in"]
        }

    def get_candidate_slots(self):
        return np.concatenate([packet["candidate_slots"] for packet in self.packets])

    def collate_sequences(self, sequences):
        return self.codec.collate(sequences)

    def clear_data(self):
        super().clear_data()
        self.packets = []