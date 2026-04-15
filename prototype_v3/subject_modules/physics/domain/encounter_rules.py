"""
physics/domain/encounter_rules.py

Cross-body POSITIONAL / TEMPORAL equality rules only.
Converts RelationSpec objects (kinds: same_x, same_y, same_dt) into bidirectional
RuleVariants that the BFS can propagate.

For FORCE-LEVEL cross-body rules (Newton 3rd law action/reaction, composite system
Newton equation) see the sibling module:
  physics/domain/interaction_rules.py

STATUS: Unchanged from prototype_v2, import fixes only.
SOURCE: prototype_v2/subject_modules/physics/domain/encounter_rules.py

Import changes (v2 → v3):
  RuleVariant  ← shared_kernel.domain.rule_variant
  QuantityRef  ← shared_kernel.domain.quantity_ref
  (rule_models.py no longer exists in physics/domain/)

Public API:
  encounter_linking_rules(relations: tuple[RelationSpec, ...]) -> tuple[RuleVariant, ...]
    Handles kinds: same_x, same_y, same_dt.
    Does NOT handle same_ax / same_as — those are acceleration equalities handled by
    encounter_linking_rules as plain value-copy rules (same compute_fn=lambda x: x)
    but the composite_system_newton_rules generator in interaction_rules.py also reads
    same_ax / same_as RelationSpecs to decide when to emit composite Newton rules.

Family: cross_body.encounter_linking
"""
