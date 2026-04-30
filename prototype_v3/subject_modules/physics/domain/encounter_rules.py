"""Cross-body equality rules — encounter, shared acceleration, shared speed,
shared incline angle. Per ARCHITECTURE.md §"encounter_rules.py".

7 RelationSpec.kind values dispatched into 5 families:
  cross_body.encounter_linking    — same_x, same_y, same_dt
  cross_body.shared_acceleration  — same_ax, same_as
  cross_body.shared_speed         — same_vm
  cross_body.shared_incline       — same_phi

Each kind emits 2 RuleVariants per relation (forward + reverse), both with
`compute_fn = lambda *, v: v` (value-copy). N3 sign flip lives in
`interaction_rules.py`.

`same_phi` segment lookup: `phi` is segment-scoped, but RelationSpec's
phase fields are ignored for this kind. The generator scans each body's
`BodyTimeline.segment_regimes` for the unique segment tagged `inclined_plane`
and uses its `(from_phase, to_phase)` to construct the QuantityRef. Stage 2
already enforces the unique-incline invariant; if it fails defensively here
we raise ConfigurationError.
"""

from __future__ import annotations

from prototype_v3.shared_kernel.domain import (
    ConfigurationError,
    QuantityRef,
    RuleVariant,
)
from prototype_v3.subject_modules.physics.domain.parsed_exercise import (
    BodyTimeline,
    ParsedExercise,
    RelationSpec,
)
from prototype_v3.subject_modules.physics.domain.quantities import (
    incline_angle,
    segment,
    state,
)

# Per-kind family lookup
_KIND_TO_FAMILY: dict[str, str] = {
    "same_x": "cross_body.encounter_linking",
    "same_y": "cross_body.encounter_linking",
    "same_dt": "cross_body.encounter_linking",
    "same_ax": "cross_body.shared_acceleration",
    "same_as": "cross_body.shared_acceleration",
    "same_vm": "cross_body.shared_speed",
    "same_phi": "cross_body.shared_incline",
}


def _identity(*, v: float) -> float:
    """Value-copy compute_fn. NOT negation — N3 sign flip lives elsewhere."""
    return v


def _find_inclined_segment(timeline: BodyTimeline) -> tuple[str, str]:
    """Return (from_phase, to_phase) of the unique inclined segment.

    Stage 2's `same_phi_requires_unique_incline` already enforces uniqueness
    when same_phi is in scope. Defensive raise here for robustness.
    """
    inclined = [s for s in timeline.segment_regimes if "inclined_plane" in s.tags]
    if len(inclined) != 1:
        raise ConfigurationError(
            f"body {timeline.body} has {len(inclined)} inclined segments; "
            "same_phi requires exactly 1 (Stage 2 should have caught this)"
        )
    seg = inclined[0]
    return seg.from_phase, seg.to_phase


def _refs_for_relation(rel: RelationSpec, exercise: ParsedExercise) -> tuple[QuantityRef, QuantityRef]:
    """Return (ref_a, ref_b) — the two quantity refs that this relation links."""
    kind = rel.kind
    if kind == "same_x":
        return state("x", rel.phase_a, rel.body_a), state("x", rel.phase_b, rel.body_b)
    if kind == "same_y":
        return state("y", rel.phase_a, rel.body_a), state("y", rel.phase_b, rel.body_b)
    if kind == "same_dt":
        return (
            segment("dt", rel.phase_a, rel.end_phase_a, rel.body_a),
            segment("dt", rel.phase_b, rel.end_phase_b, rel.body_b),
        )
    if kind == "same_ax":
        return (
            segment("ax", rel.phase_a, rel.end_phase_a, rel.body_a),
            segment("ax", rel.phase_b, rel.end_phase_b, rel.body_b),
        )
    if kind == "same_as":
        return (
            segment("as", rel.phase_a, rel.end_phase_a, rel.body_a),
            segment("as", rel.phase_b, rel.end_phase_b, rel.body_b),
        )
    if kind == "same_vm":
        return state("vm", rel.phase_a, rel.body_a), state("vm", rel.phase_b, rel.body_b)
    if kind == "same_phi":
        # Look up each body's unique inclined segment from BodyTimeline
        timeline_a = next(t for t in exercise.body_timelines if t.body == rel.body_a)
        timeline_b = next(t for t in exercise.body_timelines if t.body == rel.body_b)
        start_a, end_a = _find_inclined_segment(timeline_a)
        start_b, end_b = _find_inclined_segment(timeline_b)
        return (
            incline_angle(start_a, end_a, rel.body_a),
            incline_angle(start_b, end_b, rel.body_b),
        )
    raise ValueError(f"Unknown RelationSpec.kind: {kind!r}")  # pragma: no cover


def encounter_linking_rules(
    relations: tuple[RelationSpec, ...],
    exercise: ParsedExercise,
) -> tuple[RuleVariant, ...]:
    """Convert each RelationSpec into 2 bidirectional value-copy RuleVariants.

    Family per kind:
      same_x / same_y / same_dt → cross_body.encounter_linking
      same_ax / same_as          → cross_body.shared_acceleration
      same_vm                    → cross_body.shared_speed
      same_phi                   → cross_body.shared_incline
    """
    rules: list[RuleVariant] = []
    for rel in relations:
        family = _KIND_TO_FAMILY[rel.kind]
        ref_a, ref_b = _refs_for_relation(rel, exercise)

        # Forward: ref_a → ref_b  (ref_b = ref_a)
        rules.append(
            RuleVariant(
                id=f"{family}::{rel.kind}::{ref_a.render()}_to_{ref_b.render()}",
                family=family,
                needs=(ref_a,),
                input_names=("v",),
                produces=ref_b,
                formula_text=f"{ref_b.render()} = {ref_a.render()}",
                compute_fn=_identity,
            )
        )
        # Reverse: ref_b → ref_a
        rules.append(
            RuleVariant(
                id=f"{family}::{rel.kind}::{ref_b.render()}_to_{ref_a.render()}",
                family=family,
                needs=(ref_b,),
                input_names=("v",),
                produces=ref_a,
                formula_text=f"{ref_a.render()} = {ref_b.render()}",
                compute_fn=_identity,
            )
        )

    return tuple(rules)


__all__ = ["encounter_linking_rules"]
