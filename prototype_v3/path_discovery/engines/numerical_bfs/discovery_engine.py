"""
BFS-based path discovery engine — subject-agnostic numerical solver.

MOVED FROM: prototype_v2/path_discovery/engine/discovery_engine.py
CHANGES: Import fixes only. Algorithm is identical.

Algorithm (unchanged):
  Breadth-first search over the state space of known quantities.
  - Start: exercise.initial_state() → SolverState with given values
  - Expand: try each RuleVariant whose needs are all in current state
  - Goal: state contains exercise.goal QuantityRef
  - Dedup: fingerprint-based dedup activates if queue > max_queue_size
  - Limits: DiscoveryConfig(max_depth=10, max_paths=80, max_queue_size=500_000)

Subject-agnosticism:
  This engine knows NOTHING about physics, math, or any other subject.
  It receives rules as tuple[RuleVariant, ...] from the use case layer,
  which gets them from the appropriate subject module.

  Physics → rules_for_scenario("free_fall") → tuple[RuleVariant, ...]
                                                          ↓
                                            discover_paths(exercise, rules)
                                                          ↓
                                                   PathTree

  Math (future) → math_rules_for_topic("quadratics") → tuple[RuleVariant, ...]
                                                                  ↓
                                                  discover_paths(exercise, rules)

Key imports (v3):
  from prototype_v3.shared_kernel.domain.rule_variant import RuleVariant
  from prototype_v3.shared_kernel.domain.solver_state import SolverState
  from prototype_v3.shared_kernel.domain.quantity_ref import QuantityRef
  from math import isfinite
"""
