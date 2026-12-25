import hashlib
from functools import partial
from typing import Callable, Optional

import numpy as np

from game.rlearning.actions.variable_deck.vector_base import add_history as add_action_history
from game.rlearning.rollout.opponent_trajectory import copy_opponent_state
from game.rlearning.rollout.caster_trajectory import process_action_embedding_state
from game.rlearning.states.variable_deck import full_state


def pack_stage1_state(state: dict) -> dict:
    """Pack one player view for the frozen Stage 1 state encoder.

    Args:
        state: Snapshot in the original action embedding format.
    Returns:
        Numeric Stage 1 inputs and a content key, with unknown library contents masked out.
    """
    processed = process_action_embedding_state(state)
    fields = ("card_types", "card_costs", "card_color_identity", "card_special_types",
              "card_atks", "card_hps", "card_has_state", "card_is_attacker", "card_mask")
    result = {"global_state": processed["global_state"],
              "stack_player_one_hot": processed["stack_extra"]["player_one_hot"]}

    # Preserve the pretrained slot layout while hiding unobserved library contents.
    for field in fields:
        zones = []
        for group in ("card_zones", "board_zones"):
            for name, zone in processed[group].items():
                value = zone[field]
                zones.append(np.zeros_like(value) if name == "library" else value)
        result["entity_" + field] = np.concatenate(zones).copy()

    # Key the frozen embedding by every encoded field, including dtype and shape.
    digest = hashlib.blake2b(digest_size=16)
    for name, value in result.items():
        digest.update(name.encode())
        digest.update(str((value.dtype.str, value.shape)).encode())
        digest.update(value.tobytes())
    result["cache_key"] = np.frombuffer(digest.digest(), dtype=np.int64).copy()
    return result


def prepare_opponent_transition(observer, player, message: str, state=None) -> Optional[Callable[[], None]]:
    """Snapshot the chosen Stage 1 action features before game execution.

    Args:
        observer: Player maintaining a private opponent history.
        player: Opponent whose decision was just scored.
        message: Action announced to the game.
        state: Optional original decision state containing its record.
    Returns:
        A callback committing the snapshot on success, or None outside training.
    Raises:
        ValueError: The acting policy uses incompatible Stage 1 features.
        RuntimeError: No scored decision exists for this action.
    """
    # Evaluation needs only the actor and never collects privileged history.
    if observer.name not in player.room.training_players or getattr(player.room, "task_info", None) is not None:
        return None

    source = player.config
    target = observer.config
    source_pretrained = source.get("extra", {}).get("pretrained", {})
    target_pretrained = target["extra"]["pretrained"]
    for key in ("config_path", "checkpoint"):
        if source_pretrained.get(key) != target_pretrained[key]:
            raise ValueError("Opponent history requires the same frozen Stage 1 checkpoint")
    ablation = source.get("ablation", {})
    if "TransitionFeatures" in source.get("model", {}) or any(
        not ablation.get(key, True) for key in ("use_pretrained", "use_planner", "use_prior")
    ):
        raise ValueError("Opponent history requires frozen planner and prior features")

    # Both legacy and current policies already return these pre-action features.
    record = state.get("decision_record") if state is not None else None
    if record is None:
        history = player.get_action_history()
        record = history[-1] if history and isinstance(history[-1], dict) else None
    if record is None:
        raise RuntimeError("Opponent action is missing its Stage 1 decision record")

    _, action_type, _ = message.split("|", 2)
    kinds = ("end_step", "end_bullet", "select_attacker", "select_defender", "activate_ability", "play_card")
    kind = np.zeros(len(kinds), dtype=np.float32)
    kind[kinds.index(action_type)] = 1

    # Finish/pass have no Stage 1 prediction; retain their explicit event type.
    prediction = np.concatenate([np.asarray(record[key], dtype=np.float32).reshape(-1)
                                 for key in ("planner", "mean_p", "std_p")])
    if action_type in ("end_step", "end_bullet"):
        prediction.fill(0)
    vector = np.concatenate((prediction, kind))
    expected = target["model"]["OpponentHistory"]["transition_dim"]
    if vector.shape != (expected,):
        raise ValueError("Opponent transition width does not match the history encoder")
    event = {"transition": vector}
    # Keep all unprocessed events; successful inference consumes them once.
    return partial(observer.opponent_history.append, event)


def capture_private_state(agent, state: dict):
    """Capture both current views and prior opponent actions for the critic.

    Args:
        agent: Player whose training decision is being collected.
        state: Newly created observation before taking the current action.
    Side effects:
        Replaces private placeholders with independent numeric snapshots.
    """
    state["private_state"]["self"] = pack_stage1_state(state["action_embedding_state"])
    opponent = full_state.get_state_from_player(agent.room, agent.opponent)
    state["private_state"]["opponent"] = pack_stage1_state(opponent)

    # Snapshot only events that arrived since this player's previous decision.
    pending = [event["transition"] for event in agent.get_opponent_history()]
    width = agent.config["model"]["OpponentHistory"]["transition_dim"]
    state["opponent_events"] = (np.stack(pending).copy() if pending else np.zeros((0, width), dtype=np.float32))
    state["has_private_state"][0] = 1


def get_state(room, agent) -> dict:
    """Build actor observations with empty critic-only placeholders.

    Args:
        room: Current game room.
        agent: Player choosing an action.
    Returns:
        Original actor inputs and placeholders that do not read the opponent's hand.
    """
    state = full_state.get_state(room, agent)
    template = pack_stage1_state(state["action_embedding_state"])
    state["private_state"] = {
        view: {key: np.zeros_like(value) for key, value in template.items()}
        for view in ("self", "opponent")
    }
    width = agent.config["model"]["OpponentHistory"]["transition_dim"]
    state["opponent_events"] = np.zeros((0, width), dtype=np.float32)
    state["has_private_state"] = np.zeros(1, dtype=np.float32)
    return state


def add_history(agent, batch, state=None):
    """Record the sampled decision and acknowledge consumed opponent events.

    Args:
        agent: Player whose policy request just completed.
        batch: Model result including the history LSTM's input and output.
        state: Original decision snapshot carrying the consumed event interval.
    Returns:
        The existing action record with the pre-update opponent h/c attached.
    Side effects:
        Updates action history and removes only acknowledged pending events.
    """
    record = add_action_history(agent, batch, state=state)
    hidden = agent.config["model"]["OpponentHistory"]["hidden_dim"]
    record["opponent_state_in"] = copy_opponent_state(batch["opponent_state_in"], hidden)
    if state is not None:
        # Retain any later events that were not part of this request.
        del agent.opponent_history[:len(state["opponent_events"])]
    return record
