"""
Legacy v2 entry point — superseded by generate_path_trees (multi-goal).

STATUS: SUPERSEDED. The v3.0 orchestrator is `generate_path_trees`
        (path_discovery/application/use_cases/generate_path_trees.py),
        which returns dict[goal_id, PathTree] from ParsedExercise.goals.
        This file is kept temporarily as a stub so existing v2 imports
        do not break during the migration; it will be removed once
        implementation lands and no v2 callers remain.

v2 source: prototype_v2/path_discovery/application/use_cases/generate_teacher_paths.py

Why superseded (commit cdbc7e9 — multi-goal architecture migration):
  v2's single-goal model (`exercise.goal: QuantityRef`) does not exist
  in v3 — `ParsedExercise.goals: list[GoalSpec]` is multi-goal from the
  schema down. The v2 logic of "load rules → call discover_paths once
  → wrap in single result" is replaced by the v3 loop "load rules ONCE,
  call discover_paths per goal, return dict[goal_id, PathTree]" in
  generate_path_trees. See ARCHITECTURE.md §RQ-7 for the v3 pseudocode.

  v2 references that are GONE in v3:
    rules_for_scenario(scenario_id)  — no scenario registry (RQ-14)
    all_physics_rules()              — replaced by all_rules_for_exercise()
    exercise.goal                    — replaced by exercise.goals (list)
    single PathTree return           — replaced by dict[goal_id, PathTree]

Do NOT add new code to this file. New orchestration belongs in
generate_path_trees.py. If a caller needs a v2-compatible single-goal
adapter, build it on top of generate_path_trees by selecting one goal
from the returned dict — do not branch the orchestration logic here.

See ARCHITECTURE.md §"Multi-goal exercises", §RQ-7, and §"v2 Reference
Notes — Why no scenario_id" for the migration rationale.
"""
