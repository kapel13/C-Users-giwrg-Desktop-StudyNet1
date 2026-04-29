"""
physics/domain/encounter_rules.py

Cross-body POSITIONAL / TEMPORAL / KINEMATIC equality rules.
Converts RelationSpec objects into bidirectional RuleVariants that the
BFS can propagate.

For FORCE-LEVEL cross-body rules (Newton 3rd law action/reaction,
composite system Newton equation) see the sibling module:
  physics/domain/interaction_rules.py

STATUS: EXTENDED in prototype_v3 (v2 handled 3 RelationSpec kinds; v3
handles 7).

What is CARRIED OVER from v2:
  same_x, same_y, same_dt (positional / temporal equalities)

What is NEW in v3:
  same_ax  — shared horizontal acceleration (LLM-emitted directly)
  same_as  — shared slope-frame acceleration (LLM-emitted directly)
  same_vm  — shared speed at phase (LLM-emitted directly)
  same_phi — shared incline angle for two bodies on the same incline;
             v3.0 scope: each referenced body must have exactly one
             inclined segment (Stage 2 enforces via
             `same_phi_requires_unique_incline`)

Family naming (v3):
  cross_body.encounter_linking    — same_x, same_y, same_dt
  cross_body.shared_acceleration  — same_ax, same_as
  cross_body.shared_speed         — same_vm
  cross_body.shared_incline       — same_phi

Public API:
  encounter_linking_rules(
      relations: tuple[RelationSpec, ...],
      exercise: ParsedExercise,            # for same_phi segment lookup
  ) -> tuple[RuleVariant, ...]

Special handling for same_phi (v3): `phi` is a segment quantity
(`phi|start|end|b{body}`), not a body constant. The generator scans each
referenced body's `body_timeline.segment_regimes` for the unique segment
tagged `inclined_plane` and uses its (from_phase, to_phase) to construct
the QuantityRef. The `phase_a` / `phase_b` / `end_phase_*` fields on the
RelationSpec are IGNORED for same_phi — Stage 2 has already enforced
the unique-incline invariant. If that invariant is later relaxed
(compound inclined exercises), promote those fields to required and
rewrite the lookup.

Double-role of same_ax / same_as: the same RelationSpec objects that
emit shared-acceleration rules here are ALSO inspected by
`composite_system_newton_rules` (interaction_rules.py) as the second
edge condition for connected-component detection. That module is a
separate consumer — encounter_linking_rules emits the value-copy rule
unconditionally; composite_system_newton emits the composite Newton
equation only when both an N3 pair AND a same_ax/same_as relation
cover the same segment.

See ARCHITECTURE.md §`encounter_rules.py — cross-body equality rules`
for the full spec including the 7 RelationSpec.kind values and the
same_phi segment-lookup algorithm.

Import changes (v2 → v3):
  RuleVariant  ← shared_kernel.domain.rule_variant
  QuantityRef  ← shared_kernel.domain.quantity_ref
  ParsedExercise ← physics.domain.parsed_exercise (for same_phi lookup)
  (rule_models.py no longer exists in physics/domain/)
"""
