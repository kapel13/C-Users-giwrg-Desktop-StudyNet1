"""
Goal reaching helper for the BFS engine.

MOVED FROM: prototype_v2/path_discovery/engine/goal_reaching.py
CHANGES: Import fixes only.

Import changes (v2 → v3):
  # v2
  from prototype_v2.subject_modules.physics.domain.quantity_ref import QuantityRef
  from prototype_v2.subject_modules.physics.domain.state import State
  # v3
  from prototype_v3.shared_kernel.domain.quantity_ref import QuantityRef
  from prototype_v3.shared_kernel.domain.solver_state import SolverState

Contains:
  goal_reached(state: SolverState, goal: QuantityRef) → bool
"""
