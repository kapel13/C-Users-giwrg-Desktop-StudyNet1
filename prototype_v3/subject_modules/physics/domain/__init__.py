"""
physics/domain — Physics laws, scenarios, and quantity helpers.

STATUS: All files unchanged from prototype_v2, except import fixes.
SOURCE: prototype_v2/subject_modules/physics/domain/

Import change in all law files (v2 → v3):
  # v2 — laws imported RuleVariant from rule_models.py (local to physics)
  from prototype_v2.subject_modules.physics.domain.rule_models import RuleVariant
  # v3 — laws import RuleVariant from shared_kernel
  from prototype_v3.shared_kernel.domain.rule_variant import RuleVariant

  # v2 — laws imported QuantityRef locally
  from prototype_v2.subject_modules.physics.domain.quantity_ref import QuantityRef
  # v3 — laws import QuantityRef from shared_kernel
  from prototype_v3.shared_kernel.domain.quantity_ref import QuantityRef

NOTE: rule_models.py is REMOVED in v3 (its content moved to shared_kernel).
      quantities.py helper functions (gravity, state, segment, body_constant)
      remain here as they are physics-specific factory functions.

Files:
  scenario.py               ScenarioDef, PhaseIndex, SCENARIOS dict
  quantities.py             gravity(), state(), segment(), body_constant() helpers
  core_laws.py              kinematic laws (velocity, displacement, time)
  dynamics_laws.py          Newton's laws, weight, friction
  linking_laws.py           phase linking rules (state-segment, constant-segment)
  structural_laws.py        segment composition rules (total time, dx, dy)
  checkpoint_constraints.py scenario-specific physical constraints
  derived_shortcuts.py      shortcut rules (speed magnitude, angle)
  encounter_rules.py        multi-body encounter/overtake rules
  skill_rules.py            rules_for_scenario(), all_physics_rules() registry
  relation_spec.py          RelationSpec for multi-body interactions
  policies.py               scenario policies
"""
