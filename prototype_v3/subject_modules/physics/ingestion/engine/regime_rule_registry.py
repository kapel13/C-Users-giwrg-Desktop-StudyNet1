"""
physics/ingestion/engine/regime_rule_registry.py

MOVED FROM: prototype_v2/llm_ingestion/engine/regime_rule_registry.py
CHANGES:
  - Import fixes (llm_core, shared_kernel paths).
  - TAG_RULE_EFFECTS extended with: inclined_plane, sliding_down, sliding_up,
    moving_right, moving_left.
  - New energy family entries on existing tags (no_friction, free_flight,
    moving_right, moving_left, sliding_down, sliding_up).
  - inclined_plane tag includes velocity_magnitude_definition (vm bridge).
  - resolve_rule_families_from_segments() NOT written (buggy v2 global version).
  - build_dynamic_scenario_def() NOT written (not needed in v3).

IMPORTANT — structural cross-body families are NOT in TAG_RULE_EFFECTS:
  cross_body.newton_third_law       — emitted by interaction_rules.newton_third_law_linking_rules
  cross_body.composite_system_newton — emitted by interaction_rules.composite_system_newton_rules
  These activate from exercise structure (NewtonThirdLawPair + same_ax RelationSpec),
  not from segment regime tags. The registry does not gate them.

  cross_body.encounter_linking — also NOT in TAG_RULE_EFFECTS (from encounter_rules,
  activates from RelationSpec presence).

Public API:
  resolve_segment_rule_families(segment_regimes) -> dict[(start,end), set[str]]
  resolve_rule_families_from_tags(tags) -> set[str]
  TAG_RULE_EFFECTS: dict[str, TagRuleEffect]
  KNOWN_REGIME_TAGS: frozenset[str]

See ARCHITECTURE.md §regime_rule_registry.py for full TAG_RULE_EFFECTS spec.
"""
