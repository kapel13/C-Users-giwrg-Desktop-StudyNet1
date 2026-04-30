"""numerical_bfs — Breadth-first search solver over scoped quantities.

Subject-agnostic. Imports only `shared_kernel.domain` and
`path_discovery.domain` (no physics) — enforced by
`tests/architecture/test_import_graph.py` Guard 1 (PR-04b).

Public API:
  discover_paths(initial_state, goal, rules, config) → PathTree
  DiscoveryConfig                                     — BFS limits

Internal helpers:
  derivation_fingerprint  — order-independent path identity for cycle dedup
  build_path_tree         — wrapper that constructs the immutable PathTree

NOTE on `goal_reaching.py`: the v2 file `goal_reached(state, goal) → bool`
collapsed to a single primitive call `state.has(goal)` per RQ-2. We deleted
the file rather than keeping a one-line shim — see
`implementation/reviews/plan-deviations.md` for the recorded deviation
(implementer's call sanctioned by the spec).

Files in this package:
  discovery_engine.py   — BFS algorithm + DiscoveryConfig (RQ-12)
  cycle_detection.py    — derivation_fingerprint
  path_tree_builder.py  — build_path_tree
"""

from prototype_v3.path_discovery.engines.numerical_bfs.cycle_detection import (
    derivation_fingerprint,
)
from prototype_v3.path_discovery.engines.numerical_bfs.discovery_engine import (
    DiscoveryConfig,
    discover_paths,
)
from prototype_v3.path_discovery.engines.numerical_bfs.path_tree_builder import (
    build_path_tree,
)

__all__ = [
    "DiscoveryConfig",
    "build_path_tree",
    "derivation_fingerprint",
    "discover_paths",
]
