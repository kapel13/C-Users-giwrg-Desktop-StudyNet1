"""physics/ingestion/engine/mappers.py — InteractionSpec → RelationSpec mapping.

Per ARCHITECTURE.md §"mappers.py" + pr-details PR-16.

Public API
----------
to_parsed_exercise(extraction: ParsedExercise) -> ParsedExercise
    Receives the LLM-produced `ParsedExercise` (with `interactions`
    populated by the LLM, and `relations` possibly carrying LLM-emitted
    same_ax / same_as / same_vm / same_phi entries) and returns a
    ParsedExercise with `relations` augmented by encounter-derived
    same_x / same_y / same_dt entries.

Responsibilities (v3.0):
  1. For every `InteractionSpec` of type `"encounter"` or `"overtake"`:
       - axes containing "x" → emit a `same_x` RelationSpec
       - axes containing "y" → emit a `same_y` RelationSpec
       - `shared_time_from` non-empty → emit a `same_dt` RelationSpec
         where phase_a/phase_b are the shared-start phases and
         end_phase_a/end_phase_b are the meeting phases (from
         `body_phases`).
  2. For `type="collision"` → silently drop. The InteractionSpec stays
     in `exercise.interactions` so Stage 3 can emit
     `collision_out_of_scope_v3` warning. Spec: OQ-2 / CD-5.
  3. Pass through `newton_third_law_pairs` unchanged. Stage 2 validates
     them; the mapper does not transform.
  4. Pass through LLM-emitted same_ax / same_as / same_vm / same_phi
     RelationSpecs unchanged. The mapper appends encounter-derived
     entries to whatever the LLM already provided.

What the mapper does NOT do (delegated):
  - Stage 1 validation (Pydantic does this on `model_validate_json`,
    including `QuantityRef.from_render` parse-checks per validate_structure
    rule #6).
  - Stage 2 cross-reference validation (`validate_parsed_exercise` is
    called by `ingest_statement` after the mapper).
  - Symbol canonicalization (PR-14's scoped_quantity_builder is not yet
    wired into the mapper; the LLM emits canonical symbols directly per
    the prompt).

Imports per pr-details:
  ParsedExercise, RelationSpec, InteractionSpec, NewtonThirdLawPair
                ← physics.domain.parsed_exercise
"""

from __future__ import annotations

from prototype_v3.subject_modules.physics.domain.parsed_exercise import (
    InteractionSpec,
    ParsedExercise,
    RelationSpec,
)

# Interaction types that produce positional/temporal relations.
# "collision" is OUT OF SCOPE for v3.0 — see OQ-2 / CD-5.
_RELATIONAL_INTERACTION_TYPES: frozenset[str] = frozenset({"encounter", "overtake"})


def to_parsed_exercise(extraction: ParsedExercise) -> ParsedExercise:
    """Convert InteractionSpecs to RelationSpecs and return a new
    ParsedExercise with the augmented `relations` list.

    The input is left untouched (Pydantic models are immutable by default).
    The output is a new ParsedExercise where:
      - `relations` = original LLM-emitted relations + encounter-derived ones
      - `interactions`, `newton_third_law_pairs`, and all other fields are
        unchanged (interactions persist so Stage 3 can flag collisions).

    Raises:
      No exceptions raised explicitly. Pydantic ValidationError can fire
      via `model_copy(update=...)` if the constructed RelationSpec violates
      the kind-canonical or body-positive validators (impossible by
      construction here, defensive-only).
    """
    derived = _derive_relations_from_interactions(extraction.interactions)
    if not derived:
        return extraction
    new_relations = list(extraction.relations) + derived
    return extraction.model_copy(update={"relations": new_relations})


# ----------------------------------------------------------------------
# Internal — InteractionSpec → RelationSpec conversion
# ----------------------------------------------------------------------
def _derive_relations_from_interactions(
    interactions: list[InteractionSpec],
) -> list[RelationSpec]:
    """For each non-collision InteractionSpec, emit the per-axis and
    per-shared-time RelationSpecs that v3 declares as the canonical
    output of the mapper (per ARCHITECTURE.md §"mappers.py" table).

    Skips `type="collision"` silently. The InteractionSpec is preserved
    in exercise.interactions for Stage 3 to flag.
    """
    derived: list[RelationSpec] = []
    for interaction in interactions:
        if interaction.type not in _RELATIONAL_INTERACTION_TYPES:
            # Currently only "collision" lands here; v3.0 silently drops it.
            continue
        derived.extend(_relations_for_interaction(interaction))
    return derived


def _relations_for_interaction(interaction: InteractionSpec) -> list[RelationSpec]:
    """Produce the per-axis and per-shared-time RelationSpecs from a
    single encounter/overtake InteractionSpec.

    The InteractionSpec carries `body_phases: dict[int, str]` mapping
    body index → phase id at the interaction point. The mapper consumes
    this as a 2-body view: it sorts the body indices and uses the LOWEST
    TWO as `body_a` / `body_b`. Higher-index bodies are silently ignored
    — the v3.0 mapping table is pairwise (`same_x`, `same_y`, `same_dt`
    relate exactly two bodies) and the Greek high-school curriculum has
    no 3-body simultaneous-encounter exercises.

    If a future curriculum needs N-body encounters, the fix is to emit
    pairwise relations for every C(N, 2) combination — `encounter_rules.py`
    already accepts this shape. The truncation here is intentional, not
    accidental, so a future implementer does not assume otherwise.

    Trust contract: the mapper does NOT validate that body_phases keys
    reference real body_timelines (Stage 2 `unknown_body_in_interaction`
    handles that), nor that axes are in {"x", "y"} (anything else is
    silently ignored — no relation emitted). If a future axis enters
    scope, the `if "x" in axes` / `if "y" in axes` match list extends.
    """
    bodies = sorted(interaction.body_phases.keys())
    if len(bodies) < 2:
        # Stage 2 will surface this; mapper does not validate.
        return []
    body_a, body_b = bodies[0], bodies[1]
    phase_a = interaction.body_phases[body_a]
    phase_b = interaction.body_phases[body_b]

    relations: list[RelationSpec] = []

    # Per-axis positional relations.
    if "x" in interaction.axes:
        relations.append(
            RelationSpec(
                kind="same_x",
                body_a=body_a,
                body_b=body_b,
                phase_a=phase_a,
                phase_b=phase_b,
            )
        )
    if "y" in interaction.axes:
        relations.append(
            RelationSpec(
                kind="same_y",
                body_a=body_a,
                body_b=body_b,
                phase_a=phase_a,
                phase_b=phase_b,
            )
        )

    # Shared-time relation: only when the LLM signals simultaneous start.
    # phase_a/phase_b are the shared START phases; end_phase_* are the
    # meeting phases from body_phases.
    if (
        interaction.shared_time_from
        and body_a in interaction.shared_time_from
        and body_b in interaction.shared_time_from
    ):
        relations.append(
            RelationSpec(
                kind="same_dt",
                body_a=body_a,
                body_b=body_b,
                phase_a=interaction.shared_time_from[body_a],
                phase_b=interaction.shared_time_from[body_b],
                end_phase_a=phase_a,
                end_phase_b=phase_b,
            )
        )
        # If shared_time_from has only one body, that's an extraction
        # error — Stage 2 will surface it. Mapper does not validate.

    return relations


__all__ = ["to_parsed_exercise"]
