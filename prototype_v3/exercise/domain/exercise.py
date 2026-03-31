"""
Exercise definition model — the central input to the solver pipeline.

STATUS: Logic unchanged. Import fixes.
SOURCE: prototype_v2/exercise/domain/exercise.py

Import changes (v2 → v3):
  # v2 — exercise imported QuantityRef from physics
  from prototype_v2.subject_modules.physics.domain.quantity_ref import QuantityRef
  from prototype_v2.subject_modules.physics.domain.state import State
  # v3 — exercise imports from shared_kernel
  from prototype_v3.shared_kernel.domain.quantity_ref import QuantityRef
  from prototype_v3.shared_kernel.domain.solver_state import SolverState

  # These remain in physics (ScenarioDef is a physics-specific organizer)
  from prototype_v3.subject_modules.physics.domain.scenario import ScenarioDef, resolve_scenario
  from prototype_v3.subject_modules.physics.domain.relation_spec import RelationSpec

Fields:
  id, title                              exercise identity
  scenario_id                            registered scenario string key
  givens: dict[QuantityRef, float]       known quantities + values
  goal: QuantityRef                      quantity to find
  expected_value: float | None           correct answer (optional)
  allowed_rule_families: tuple[str, ...] override scenario families
  segment_rule_families: dict[str, ...]  per-segment family activation
  scenario_override: ScenarioDef | None  dynamic scenario
  relations: tuple[RelationSpec, ...]    multi-body encounter specs

Key methods:
  initial_state() → SolverState    build initial state from givens
  active_rule_families → tuple     families the engine will use
  scenario → ScenarioDef           resolved scenario definition
"""
