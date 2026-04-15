"""
physics/domain/skill_rules.py

STATUS: REWRITE in prototype_v3 (v2 structure does not apply).
See ARCHITECTURE.md §skill_rules.py for full spec.

Two-level rule assembly:

  rules_for_body(exercise, body) -> tuple[RuleVariant, ...]
    Per-body rules only. No cross-body relations.
    Calls: all_physics_rules() + infer_event_constraints()

  all_rules_for_exercise(exercise) -> tuple[RuleVariant, ...]
    Top-level entry point. Called once per exercise before the BFS.
    Assembles per-body rules + three cross-body generators:

      encounter_linking_rules(exercise.relations)
        — positional/temporal equalities (same_x, same_y, same_dt, same_ax, same_as)

      newton_third_law_linking_rules(exercise.newton_third_law_pairs, exercise)
        — component-wise action/reaction sign-flip rules (F_a_x = -F_b_x, etc.)
        — from interaction_rules.py

      composite_system_newton_rules(exercise)
        — "treat the system as one body" Newton equation
        — activates automatically when connected components of bodies exist
          (requires BOTH a NewtonThirdLawPair AND a same_ax/same_as RelationSpec
          on the same segment)
        — from interaction_rules.py

Cross-body generator call order does not matter (BFS is order-independent for
rule sets); they are concatenated in the order above for clarity.

Import changes (v2 → v3):
  RuleVariant         ← shared_kernel.domain.rule_variant
  QuantityRef         ← shared_kernel.domain.quantity_ref
  ParsedExercise      ← physics.domain.parsed_exercise
  encounter_linking_rules       ← physics.domain.encounter_rules
  newton_third_law_linking_rules, composite_system_newton_rules
                                ← physics.domain.interaction_rules
  (rule_models.py, scenario.py, PhaseIndex — no longer in the solve path)
"""
