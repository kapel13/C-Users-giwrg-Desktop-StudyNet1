"""
numerical_bfs — Breadth-first search solver using float arithmetic.

MOVED FROM: prototype_v2/path_discovery/engine/
REASON: Renamed to reflect that this is one of multiple solver engines,
        and to signal it operates numerically (not symbolically).

Key change from v2:
  All imports of physics types replaced with shared_kernel imports.
  The engine is now fully subject-agnostic.

Import changes (v2 → v3):
  # v2
  from prototype_v2.subject_modules.physics.domain.skill_rules import RuleVariant
  from prototype_v2.subject_modules.physics.engine.validators import is_finite_number
  from prototype_v2.subject_modules.physics.domain.quantity_ref import QuantityRef
  from prototype_v2.subject_modules.physics.domain.state import State
  # v3
  from prototype_v3.shared_kernel.domain.rule_variant import RuleVariant
  from prototype_v3.shared_kernel.domain.quantity_ref import QuantityRef
  from prototype_v3.shared_kernel.domain.solver_state import SolverState
  from math import isfinite  # is_finite_number was just math.isfinite

Files:
  discovery_engine.py   BFS algorithm + DiscoveryConfig
  goal_reaching.py      goal_reached() helper
  cycle_detection.py    cycle detection utilities
  path_tree_builder.py  PathTree construction helpers
"""
