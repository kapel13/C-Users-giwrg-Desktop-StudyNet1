"""
path_discovery/application — Use cases and DTOs for teacher path generation.

STATUS: REWRITTEN in prototype_v3 (`generate_path_tree` → `generate_path_trees`,
multi-goal dict return per RQ-7).

SOURCE: prototype_v2/path_discovery/application/

What CHANGED in v3:
  - `generate_path_tree` (singular) is REMOVED. v3.0 has only
    `generate_path_trees` (plural) which returns
    `dict[goal_id, PathTree]` — one PathTree per GoalSpec in
    exercise.goals. Multi-goal exercises are the norm in Greek
    high-school (α / β / γ sub-questions).
  - Each per-goal BFS runs from the same shared base state plus its
    own `extra_known`, with the same shared rule library
    (`all_rules_for_exercise(exercise)` computed ONCE per exercise).
    See ARCHITECTURE.md §"Multi-goal exercises" and §RQ-7.
  - Subject-agnostic application boundary: this layer imports
    physics types (ParsedExercise, GoalSpec, all_rules_for_exercise),
    but the BFS engine itself (`discover_paths`) takes only
    primitives. The CI guards (test_import_graph.py) protect the
    engine, not the application layer — application/use_cases is
    the explicit conversion seam.
"""
