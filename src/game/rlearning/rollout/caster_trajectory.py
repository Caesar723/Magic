import pickle
import zlib
import numpy as np



ACTION_CARD_ZONES=("hand","library","graveyard","stack_cards")
RL_CARD_ZONES=("hand","graveyard","stack_cards")
BOARD_ZONES=("self_board","oppo_board","self_land","oppo_land")

ENTITY_FIELDS={
    "card_ids":np.int64,
    "card_types":np.int64,
    "card_costs":np.float32,
    "card_color_identity":np.float32,
    "card_special_types":np.float32,
    "card_atks":np.float32,
    "card_hps":np.float32,
    "card_has_state":np.float32,
    "card_tapped":np.float32,
    "card_tapped_valid":np.float32,
    "card_is_attacker":np.float32,
    "card_mask":np.float32
}

def nested_get(data,path):
    for key in path:
        data=data[key]
    return data


def get_candidate_slot(state,action):
    action=int(action)
    for slot,candidate in enumerate(state["candidate_actions"]):
        if int(candidate["index"])==action:
            return slot
    raise ValueError(f"action {action} is not in candidate_actions")


def process_entity_zone(zone,descriptions=None,include_base_stats=False):
    result={
        field:np.asarray(zone[field],dtype=dtype)
        for field,dtype in ENTITY_FIELDS.items()
    }

    if descriptions is not None:
        result["descriptions"]=list(descriptions)

    if include_base_stats:
        result["card_base_atks"]=np.asarray(zone["card_base_atks"],dtype=np.float32)
        result["card_base_hps"]=np.asarray(zone["card_base_hps"],dtype=np.float32)

    return result


def process_global_state(state):
    return np.concatenate([
        np.asarray(state["self_life"],dtype=np.float32).reshape(-1),
        np.asarray(state["oppo_life"],dtype=np.float32).reshape(-1),
        np.asarray(state["self_mana"],dtype=np.float32).reshape(-1)
    ]).astype(np.float32)


def process_stack_extra(state):
    return {
        "player_one_hot":np.asarray(state["stack_extra"]["player_one_hot"],dtype=np.float32),
        "action_number":np.asarray(state["stack_extra"]["action_number"],dtype=np.int64)
    }


def process_action_embedding_state(state):
    return {
        "global_state":process_global_state(state),
        "card_zones":{
            zone_name:process_entity_zone(state["card_zones"][zone_name])
            for zone_name in ACTION_CARD_ZONES
        },
        "board_zones":{
            zone_name:process_entity_zone(state["board_zones"][zone_name])
            for zone_name in BOARD_ZONES
        },
        "stack_extra":process_stack_extra(state)
    }


def process_rl_state(state):
    action_state=state["action_embedding_state"]

    return {
        "global_scalars":process_global_state(state),
        "card_zones":{
            zone_name:process_entity_zone(
                state["card_zones"][zone_name],
                descriptions=action_state["card_zones"][zone_name]["card_descriptions"],
                include_base_stats=True
            )
            for zone_name in RL_CARD_ZONES
        },
        "board_zones":{
            zone_name:process_entity_zone(
                state["board_zones"][zone_name],
                descriptions=action_state["board_zones"][zone_name]["card_descriptions"],
                include_base_stats=True
            )
            for zone_name in BOARD_ZONES
        },
        "stack_extra":process_stack_extra(state)
    }


def process_candidates(candidates):
    count=len(candidates)
    result={
        "indices":np.full(count,-1,dtype=np.int64),
        "actions":np.full(count,-1,dtype=np.int64),
        "card_types":np.zeros(count,dtype=np.int64),
        "special_types":np.zeros((count,20),dtype=np.float32),
        "mana_costs":np.zeros((count,6),dtype=np.float32),
        "color_identity":np.zeros((count,5),dtype=np.float32),
        "attacks":np.zeros(count,dtype=np.float32),
        "defends":np.zeros(count,dtype=np.float32),
        "has_state":np.zeros(count,dtype=np.float32),
        "has_card":np.zeros(count,dtype=np.bool_),
        "mask":np.ones(count,dtype=np.bool_),
        "descriptions":[""]*count
    }

    for index,candidate in enumerate(candidates):
        result["indices"][index]=candidate["index"]
        if candidate["action"] is not None:
            result["actions"][index]=candidate["action"]

        card=candidate["card_info"]
        if card is None:
            continue

        result["has_card"][index]=True
        result["descriptions"][index]=card["description"]
        result["card_types"][index]=card["card_type"]
        result["special_types"][index]=card["special_type"]
        result["mana_costs"][index]=card["mana_cost"]
        result["color_identity"][index]=card["color_identity"]
        result["attacks"][index]=card["attack"]
        result["defends"][index]=card["defend"]
        result["has_state"][index]=card["has_state"]

    return result


def process_frame(state):
    return {
        "rl_state":process_rl_state(state),
        "action_embedding_state":process_action_embedding_state(
            state["action_embedding_state"]
        ),
        "candidates":process_candidates(state["candidate_actions"])
    }


def build_sequence(states,planner_dim,q_dim):
    length=len(states)
    frames=[process_frame(state) for state in states]
    planner=np.zeros((length,4,planner_dim),dtype=np.float32)
    mean_p=np.zeros((length,q_dim),dtype=np.float32)
    std_p=np.zeros((length,q_dim),dtype=np.float32)
    six_available=np.zeros(length,dtype=np.bool_)
    special_action_ids=np.full(length,-1,dtype=np.int64)

    for index,state in enumerate(states):
        history=state.get("history",[])
        record=history[-1] if history and isinstance(history[-1],dict) else None
        if record is None:
            continue

        planner[index]=record["planner"]
        mean_p[index]=record["mean_p"]
        std_p[index]=record["std_p"]
        six_available[index]=True
        if int(record["action"]) in (0,1):
            special_action_ids[index]=int(record["action"])

    return {
        "frames":frames,
        "planner":planner,
        "mean_p":mean_p,
        "std_p":std_p,
        "six_available":six_available,
        "special_action_ids":special_action_ids,
        "length":length
    }

def stack_frames(values):
    first = values[0]

    if isinstance(first, dict):
        return {key: stack_frames([value[key] for value in values]) for key in first}

    if isinstance(first, list):
        return [list(value) for value in values]

    return np.stack(values, axis=0)


def stack_candidates(frames):
    capacity = max(len(frame["indices"]) for frame in frames)
    result = {}

    for key, first in frames[0].items():
        if key == "descriptions":
            result[key] = [list(frame[key]) + [""] * (capacity - len(frame[key])) for frame in frames]
            continue

        fill = -1 if key in ("indices", "actions") else 0
        value = np.full((len(frames), capacity) + first.shape[1:], fill, dtype=first.dtype)

        for index, frame in enumerate(frames):
            value[index, :len(frame[key])] = frame[key]

        result[key] = value

    return result


def pad_columns(values, time_steps):
    first = values[0]

    if isinstance(first, dict):
        return {key: pad_columns([value[key] for value in values], time_steps) for key in first}

    if isinstance(first, list):
        slots = len(first[0])
        result = [[[""] * slots for _ in range(time_steps)] for _ in values]

        for row, value in enumerate(values):
            for step, texts in enumerate(value):
                result[row][step] = list(texts)

        return result

    result = np.zeros((len(values), time_steps) + first.shape[1:], dtype=first.dtype)

    for row, value in enumerate(values):
        result[row, :len(value)] = value

    return result


class CasterTrajectoryCodec:
    """Prepare complete PPO trajectories without importing PyTorch in workers."""

    def __init__(self, config):
        """Configure trajectory packing for the learner and rollout workers.

        Args:
            config: Agent dimensions and optional segment length in decisions.
        Raises:
            ValueError: The segment length is negative or not an integer.
        """
        self.segment_length = config.get("rollout_packing", {}).get("segment_length", 0)
        if type(self.segment_length) is not int or self.segment_length < 0:
            raise ValueError("segment_length must be a non-negative integer")
        self.planner_dim = config["planner_dim"]
        self.q_dim = config["q_dim"]
        self.compression_level = config.get("rollout_packing", {}).get("compression_level", 1)

    @staticmethod
    def scalar(value):
        return np.asarray(value).item()

    def prepare(self, trajectory):
        """Pack one episode without splitting rewards or policy versions.

        Args:
            trajectory: Ordered decisions from one player.
        Returns:
            A packet with temporal columns and initial recurrent states.
        Raises:
            ValueError: The decisions do not form one complete episode.
        """
        # Check episode boundaries before compacting the decision records.
        done = [bool(self.scalar(item["done"])) for item in trajectory]

        if not done or not done[-1] or any(done[:-1]):
            raise ValueError("Expected one complete trajectory")

        states = [item["state"] for item in trajectory]
        records = [state["decision_record"] for state in states]

        sequence = build_sequence(states, self.planner_dim, self.q_dim)
        frames = sequence.pop("frames")

        sequence["rl_state"] = stack_frames([frame["rl_state"] for frame in frames])
        sequence["action_embedding_state"] = stack_frames([frame["action_embedding_state"] for frame in frames])
        sequence["candidates"] = stack_candidates([frame["candidates"] for frame in frames])

        def values(name, dtype):
            """Collect a scalar transition field.

            Args:
                name: Transition key.
                dtype: Storage type.
            Returns:
                An array in decision order.
            """
            return np.asarray([self.scalar(item[name]) for item in trajectory], dtype=dtype)

        packet = {
            "sequence": sequence,
            "actor_state_in": records[0]["actor_state_in"],
            "critic_state_in": records[0]["critic_state_in"],
            "actions": values("action", np.int64),
            "rewards": values("reward", np.float64),
            "done": np.asarray(done, dtype=np.bool_),
            "global_rewards": values("global_reward", np.float64),
            "candidate_slots": np.asarray([get_candidate_slot(state, item["action"]) for state, item in zip(states, trajectory)], dtype=np.int64),
            "values": np.asarray([self.scalar(record["value"]) for record in records], dtype=np.float64),
            "old_log_probs": np.asarray([self.scalar(record["sampled_log_prob"]) for record in records], dtype=np.float64),
            "versions": np.asarray([int(record["policy_version"]) for record in records], dtype=np.int64),
            "next_values": np.asarray([0.0 if flag else self.scalar(item["next_state"]["decision_record"]["value"]) for flag, item in zip(done, trajectory)], dtype=np.float64),
            "terminal_results": np.asarray([self.scalar(item["next_state"]["terminal_result"]) if flag else 0.0 for flag, item in zip(done, trajectory)], dtype=np.float64)
        }

        # Keep only the additional recurrent inputs needed by truncated BPTT.
        if self.segment_length:
            packet["segment_states"] = {
                start: (records[start]["actor_state_in"], records[start]["critic_state_in"])
                for start in range(self.segment_length, len(records), self.segment_length)
            }
        return packet

    def encode(self, trajectory):
        payload = pickle.dumps(self.prepare(trajectory), protocol=4)
        return b"CTR1" + zlib.compress(payload, level=self.compression_level)

    def decode(self, message):
        if not message.startswith(b"CTR1"):
            raise ValueError("Unsupported rollout format")

        return pickle.loads(zlib.decompress(message[4:]))

    def to_items(self, packet):
        items = []

        for index in range(packet["sequence"]["length"]):
            items.append({
                "state": {
                    "decision_record": {
                        "policy_version": int(packet["versions"][index]),
                        "value": packet["values"][index],
                        "sampled_log_prob": packet["old_log_probs"][index]
                    }
                },
                "next_state": {
                    "decision_record": {"value": packet["next_values"][index]},
                    "terminal_result": packet["terminal_results"][index]
                },
                "action": int(packet["actions"][index]),
                "reward": packet["rewards"][index],
                "done": bool(packet["done"][index]),
                "global_reward": packet["global_rewards"][index]
            })

        return items

    def collate(self, sequences):
        import torch

        time_steps = max(sequence["length"] for sequence in sequences)

        result = {
            "rl_state": pad_columns([sequence["rl_state"] for sequence in sequences], time_steps),
            "action_embedding_state": pad_columns([sequence["action_embedding_state"] for sequence in sequences], time_steps),
            "lengths": np.asarray([sequence["length"] for sequence in sequences], dtype=np.int64)
        }

        for key in ("planner", "mean_p", "std_p", "six_available", "special_action_ids"):
            first = sequences[0][key]
            fill = -1 if key == "special_action_ids" else 0
            value = np.full((len(sequences), time_steps) + first.shape[1:], fill, dtype=first.dtype)

            for row, sequence in enumerate(sequences):
                value[row, :sequence["length"]] = sequence[key]

            result[key] = value

        capacity = max(sequence["candidates"]["indices"].shape[1] for sequence in sequences)
        result["candidates"] = {}

        for key, first in sequences[0]["candidates"].items():
            if key == "descriptions":
                value = [[[""] * capacity for _ in range(time_steps)] for _ in sequences]

                for row, sequence in enumerate(sequences):
                    for step, texts in enumerate(sequence["candidates"][key]):
                        value[row][step][:len(texts)] = texts
            else:
                fill = -1 if key in ("indices", "actions") else 0
                value = np.full((len(sequences), time_steps, capacity) + first.shape[2:], fill, dtype=first.dtype)

                for row, sequence in enumerate(sequences):
                    current = sequence["candidates"][key]
                    value[row, :len(current), :current.shape[1]] = current

            result["candidates"][key] = value

        def tensors(value):
            if isinstance(value, np.ndarray):
                return torch.from_numpy(value)

            if isinstance(value, dict):
                return {key: tensors(item) for key, item in value.items()}

            return value

        return tensors(result)