"""Birth-slot matching and visualization helpers for entity transitions."""

from __future__ import annotations

from typing import Any

import torch
import torch.nn.functional as F

from game.rlearning.states.state_space.specific_entity import (
    BOARD_ZONE_NAMES,
    CARD_ZONE_NAMES,
    LOCATION_NAMES,
)
from game.rlearning.synthesis.entity_transition import (
    _attribute_summary,
    _gather_slots,
    _mana_cost,
    _normalized_stat,
    _special_types,
    entity_reconstruction_metrics,
    entity_transition_rows,
    align_entity_transitions,
    state_from_entity_prediction,
)
from game.rlearning.synthesis.state_space import CARD_TYPE_NAMES


def unmatched_target_entities(source, target):
    """Return flattened next-state entities that have no source instance.

    This intentionally mirrors source alignment in ``align_next_entities`` so
    movements represented by a shared instance ID are not treated as births.
    """
    _, _, target_entities, unmatched = align_entity_transitions(source, target)
    return target_entities, unmatched


def _value_classes(values, num_classes, value_scale):
    return (
        values.float() * value_scale
    ).round().long().clamp(0, num_classes - 1)


@torch.no_grad()
def _batch_birth_cost(prediction: dict, targets: dict) -> torch.Tensor:
    """Compute the original query costs for all padded targets in parallel.

    Args:
        prediction: Birth logits grouped by batch and query.
        targets: Gathered candidate fields in original entity order.
    Returns:
        FP32 assignment costs shaped [batch, target, query].
    """
    def classification(logits, labels):
        """Compare every query to each target class.

        Args:
            logits: Class logits per query.
            labels: Class index per target.
        Returns:
            Pairwise negative log probabilities in query-major order.
        """
        indices = labels.long().unsqueeze(1).expand(-1, logits.size(1), -1)
        return -F.log_softmax(logits.float(), dim=-1).gather(2, indices)

    def binary(field):
        """Compare binary or multi-label fields across all query-target pairs.

        Args:
            field: Shared prediction and target key.
        Returns:
            Elementwise pair costs, retaining any attribute axis.
        """
        logits, labels = torch.broadcast_tensors(prediction[field].float().unsqueeze(2), targets[field].float().unsqueeze(1))
        return F.binary_cross_entropy_with_logits(logits, labels, reduction="none")

    # Preserve the weighting and accumulation order of the single-sample matcher.
    cost = 2.0 * classification(prediction["destination_zone"], targets["zone_indices"])
    cost += F.softplus(-prediction["presence"].float()).unsqueeze(2)
    cost += classification(prediction["card_types"], targets["card_types"])
    classes = prediction["card_atks"].size(-1)
    mana = _value_classes(targets["card_costs"], classes, 1.0)
    mana_cost = torch.zeros_like(cost)
    for i in range(mana.size(-1)):
        mana_cost += classification(prediction["card_costs"][:, :, i], mana[:, :, i])
    cost += 0.25 * mana_cost / mana.size(-1)
    for field in ("card_atks", "card_hps"):
        labels = _value_classes(targets[field], classes, classes - 1)
        cost += 0.5 * classification(prediction[field], labels)
    cost += binary("card_special_types").mean(dim=-1)
    cost += binary("card_has_state")
    cost += binary("card_tapped") * targets["card_tapped_valid"].unsqueeze(1)
    return cost.transpose(1, 2)


def birth_matching_cost(prediction, target_entities, batch_index, target_indices):
    """Return pairwise costs for one sample using the batched cost definition.

    Args:
        prediction: Birth query tensors.
        target_entities: Flattened target fields.
        batch_index: Sample to inspect.
        target_indices: Candidate entity indices in matching order.
    Returns:
        Detached matrix with one row per query and one column per target.
    """
    queries = {key: value[batch_index:batch_index + 1] for key, value in prediction.items()}
    candidates = {key: value[batch_index, target_indices.long()].unsqueeze(0) for key, value in target_entities.items()}
    return _batch_birth_cost(queries, candidates)[0].T


def _hungarian_minimum_assignment(cost: torch.Tensor) -> list[int]:
    """Assign every cost row to a distinct column with the Hungarian method.

    ``cost`` must have at most as many rows as columns.  The matrices here are
    tiny (at most ten birth targets), so a compact CPU implementation avoids a
    SciPy runtime dependency.
    """
    rows, columns = cost.shape
    if rows > columns:
        raise ValueError("Hungarian assignment requires rows <= columns.")
    matrix = cost.detach().float().cpu().tolist()
    u = [0.0] * (rows + 1)
    v = [0.0] * (columns + 1)
    p = [0] * (columns + 1)
    way = [0] * (columns + 1)

    for row in range(1, rows + 1):
        p[0] = row
        column0 = 0
        min_values = [float("inf")] * (columns + 1)
        used = [False] * (columns + 1)
        while True:
            used[column0] = True
            row0 = p[column0]
            delta = float("inf")
            next_column = 0
            for column in range(1, columns + 1):
                if used[column]:
                    continue
                current = matrix[row0 - 1][column - 1] - u[row0] - v[column]
                if current < min_values[column]:
                    min_values[column] = current
                    way[column] = column0
                if min_values[column] < delta:
                    delta = min_values[column]
                    next_column = column
            for column in range(columns + 1):
                if used[column]:
                    u[p[column]] += delta
                    v[column] -= delta
                else:
                    min_values[column] -= delta
            column0 = next_column
            if p[column0] == 0:
                break
        while True:
            previous_column = way[column0]
            p[column0] = p[previous_column]
            column0 = previous_column
            if column0 == 0:
                break

    assignment = [-1] * rows
    for column in range(1, columns + 1):
        if p[column]:
            assignment[p[column] - 1] = column - 1
    return assignment


def align_birth_slots(prediction: dict, source: dict, target: dict, alignment=None) -> dict:
    """Match new entities to birth queries with a single batched cost transfer.

    Args:
        prediction: Birth query outputs.
        source: State before the action.
        target: State after the action.
        alignment: Optional existing source-to-target alignment.
    Returns:
        Slot targets, valid matches and counts including overflow.
    Raises:
        FloatingPointError: A real candidate has non-finite assignment costs.
    """
    if alignment is None:
        entities, unmatched = unmatched_target_entities(source, target)
    else:
        _, _, entities, unmatched = alignment
    batch_size, slots = prediction["presence"].shape
    counts = unmatched.sum(dim=1)
    device = counts.device

    # Stable ordering keeps the same first targets when births exceed capacity.
    indices = unmatched.int().argsort(dim=1, descending=True, stable=True)[:, :slots]
    selected = torch.full((batch_size, slots), -1, dtype=torch.long)
    if indices.size(1):
        # Padding may contain sentinel class IDs that are invalid for gather.
        valid = unmatched.gather(1, indices)
        candidates = {key: _gather_slots(values, indices) for key, values in entities.items()}
        for field in ("zone_indices", "card_types"):
            candidates[field].masked_fill_(~valid, 0)
        costs = _batch_birth_cost(prediction, candidates)
        # Pack counts beside the flattened matrices to synchronize only once.
        packed = torch.cat((counts[:, None].float(), costs.flatten(1)), dim=1).cpu()
        for row, count in enumerate(packed[:, 0].tolist()):
            size = min(int(count), slots)
            if not size:
                continue
            matrix = packed[row, 1:].view(-1, slots)[:size]
            if not torch.isfinite(matrix).all():
                raise FloatingPointError("Non-finite birth matching cost")
            assignment = _hungarian_minimum_assignment(matrix)
            selected[row, assignment] = torch.arange(size)

    # Return one tensor of assignments, keeping entity values on the device.
    selected = selected.to(device)
    matched = selected >= 0
    if indices.size(1):
        selected = indices.gather(1, selected.clamp_min(0)).masked_fill(~matched, 0)
        aligned = {key: _gather_slots(values, selected) for key, values in entities.items()}
    else:
        aligned = {key: values.new_zeros(batch_size, slots, *values.shape[2:]) for key, values in entities.items()}
    aligned["destination_zone"] = aligned.pop("zone_indices")
    aligned["matched"] = matched
    aligned["target_count"] = counts
    aligned["overflow_count"] = (counts - slots).clamp_min(0)
    return aligned


def state_from_entity_birth_prediction(prediction, source, sample_index):
    """Render source-card predictions and append selected virtual births."""
    display_state = state_from_entity_prediction(prediction, source, sample_index)
    births = prediction["births"]
    presence = torch.sigmoid(births["presence"][sample_index]) >= 0.5
    destinations = births["destination_zone"][sample_index].argmax(dim=-1)

    for slot_index in torch.nonzero(presence, as_tuple=False).flatten().tolist():
        destination_index = int(destinations[slot_index].item())
        destination_name = LOCATION_NAMES[destination_index]
        if destination_name == "outside":
            continue
        collection = (
            "card_zones"
            if destination_name in CARD_ZONE_NAMES
            else "board_zones"
        )
        zone = display_state[collection][destination_name]
        if len(zone["cards"]) >= zone["slot_count"]:
            display_state["overflow_count"] += 1
            continue

        card: dict[str, Any] = {
            "slot": len(zone["cards"]) + 1,
            "card_id": f"birth-{slot_index + 1}",
            "type": CARD_TYPE_NAMES.get(
                int(births["card_types"][sample_index, slot_index].argmax().item()),
                "Unknown",
            ),
            "mana_cost": _mana_cost(
                births["card_costs"][sample_index, slot_index].argmax(dim=-1)
            ),
            "attack": int(
                births["card_atks"][sample_index, slot_index].argmax().item()
            ),
            "health": int(
                births["card_hps"][sample_index, slot_index].argmax().item()
            ),
            "has_state": bool(
                torch.sigmoid(
                    births["card_has_state"][sample_index, slot_index]
                ).item()
                >= 0.5
            ),
            "special_types": _special_types(
                births["card_special_types"][sample_index, slot_index],
                logits=True,
            ),
            "source_zone": "birth",
            "destination_zone": destination_name,
            "presence_confidence": round(
                float(torch.sigmoid(births["presence"][sample_index, slot_index]).item()),
                3,
            ),
        }
        if destination_name in BOARD_ZONE_NAMES:
            card["tapped"] = bool(
                torch.sigmoid(births["card_tapped"][sample_index, slot_index]).item()
                >= 0.5
            )
        zone["cards"].append(card)

    for collection in ("card_zones", "board_zones"):
        for zone in display_state[collection].values():
            zone["card_count"] = len(zone["cards"])
    return display_state


def entity_birth_transition_rows(prediction, source, target, sample_index):
    """Include ordinary source-card rows plus decoded birth-slot rows."""
    rows = entity_transition_rows(prediction, source, target, sample_index)
    births = prediction["births"]
    aligned = align_birth_slots(births, source, target)
    presence = torch.sigmoid(births["presence"][sample_index]) >= 0.5
    predicted_zones = births["destination_zone"][sample_index].argmax(dim=-1)
    location_probs = F.softmax(
        births["destination_zone"][sample_index],
        dim=-1,
    )
    outside_index = LOCATION_NAMES.index("outside")

    for slot_index in torch.nonzero(presence, as_tuple=False).flatten().tolist():
        matched = bool(aligned["matched"][sample_index, slot_index].item())
        predicted_zone_index = int(predicted_zones[slot_index].item())
        target_zone_index = (
            int(aligned["destination_zone"][sample_index, slot_index].item())
            if matched
            else outside_index
        )
        predicted_has_state = bool(
            torch.sigmoid(
                births["card_has_state"][sample_index, slot_index]
            ).item()
            >= 0.5
        )
        target_has_state = matched and bool(
            aligned["card_has_state"][sample_index, slot_index].item() >= 0.5
        )
        target_tapped_valid = matched and bool(
            aligned["card_tapped_valid"][sample_index, slot_index].item() >= 0.5
        )
        rows.append(
            {
                "card_id": f"birth-{slot_index + 1}",
                "card_type": CARD_TYPE_NAMES.get(
                    int(births["card_types"][sample_index, slot_index].argmax().item()),
                    "Unknown",
                ),
                "source_zone": "birth",
                "predicted_zone": LOCATION_NAMES[predicted_zone_index],
                "target_zone": LOCATION_NAMES[target_zone_index],
                "confidence": round(
                    float(location_probs[slot_index, predicted_zone_index].item()),
                    3,
                ),
                "correct": matched and predicted_zone_index == target_zone_index,
                "moved": True,
                "predicted_attributes": _attribute_summary(
                    int(births["card_atks"][sample_index, slot_index].argmax().item()),
                    int(births["card_hps"][sample_index, slot_index].argmax().item()),
                    predicted_has_state,
                    LOCATION_NAMES[predicted_zone_index] in BOARD_ZONE_NAMES
                    and bool(
                        torch.sigmoid(
                            births["card_tapped"][sample_index, slot_index]
                        ).item()
                        >= 0.5
                    ),
                    LOCATION_NAMES[predicted_zone_index] in BOARD_ZONE_NAMES,
                ),
                "target_attributes": _attribute_summary(
                    _normalized_stat(aligned["card_atks"][sample_index, slot_index])
                    if matched
                    else 0,
                    _normalized_stat(aligned["card_hps"][sample_index, slot_index])
                    if matched
                    else 0,
                    target_has_state,
                    matched
                    and bool(
                        aligned["card_tapped"][sample_index, slot_index].item() >= 0.5
                    ),
                    target_tapped_valid,
                ),
            }
        )
    return sorted(
        rows,
        key=lambda row: (
            row["source_zone"] != "birth",
            not row["moved"],
            row["correct"],
            row["source_zone"],
            str(row["card_id"]),
        ),
    )


def entity_birth_reconstruction_metrics(prediction, source, target, sample_index):
    """Add birth diagnostics while retaining the common state score."""
    predicted_state = state_from_entity_birth_prediction(
        prediction,
        source,
        sample_index,
    )
    metrics = entity_reconstruction_metrics(
        prediction,
        source,
        target,
        sample_index,
        predicted_state=predicted_state,
    )
    births = prediction["births"]
    aligned = align_birth_slots(births, source, target)
    matched = aligned["matched"][sample_index]
    presence_target = matched.float()
    presence_bce = F.binary_cross_entropy_with_logits(
        births["presence"][sample_index],
        presence_target,
    )
    predicted_count = int(
        (torch.sigmoid(births["presence"][sample_index]) >= 0.5).sum().item()
    )
    target_count = int(aligned["target_count"][sample_index].item())
    overflow_count = int(aligned["overflow_count"][sample_index].item())
    if matched.any():
        destination_accuracy = float(
            (
                births["destination_zone"][sample_index].argmax(dim=-1)[matched]
                == aligned["destination_zone"][sample_index][matched]
            ).float().mean().item()
        )
    else:
        destination_accuracy = 0.0

    metrics["birth_presence_bce"] = round(float(presence_bce.item()), 6)
    metrics["birth_predicted_count"] = predicted_count
    metrics["birth_target_count"] = target_count
    metrics["birth_overflow_count"] = overflow_count
    metrics["birth_destination_accuracy"] = round(destination_accuracy, 6)
    return metrics
