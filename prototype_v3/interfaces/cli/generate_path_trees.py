"""
CLI tool: generate_path_trees.

STATUS: REWRITTEN for v3 multi-goal model.
SOURCE: prototype_v2/interfaces/cli/generate_path_tree.py
        (v2 produced a single PathTree; v3 produces dict[goal_id, PathTree]).

Renamed from `generate_path_tree` (singular) to match the use-case name
and reflect the dict return. The v2 single-goal CLI has no v3.0 counterpart.

Reads a fixture (statement + parsed_exercise.json) or a live Greek
statement, runs the ingestion + per-goal BFS pipeline, and renders the
resulting path_trees: dict[str, PathTree] for inspection.

Output rendering:
  • Default mode: human-readable summary per goal_id
      α (label):  N paths found  (kinematic: K, energy: E, ...)
      β (label):  M paths found  (kinematic: K)
      ...
  • --diagnostic-report: also emits per-goal GapReport (Stage 4)

Imports:
  from prototype_v3.subject_modules.physics.ingestion.application.use_cases.generate_paths_from_statement import generate_paths_from_statement
  from prototype_v3.subject_modules.physics.ingestion.application.use_cases.generate_paths_from_live_statement import generate_paths_from_live_statement
  from prototype_v3.path_discovery.application.use_cases.generate_path_trees import generate_path_trees
  from prototype_v3.bootstrap.container import build_container

See ARCHITECTURE.md §"Multi-goal exercises" for the per-goal data flow,
§"Application layer — ingestion orchestrators" for the cached vs live
mode distinction, and §RQ-7 for the generate_path_trees pseudocode.
"""
