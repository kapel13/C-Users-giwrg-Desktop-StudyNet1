"""
path_discovery/application/use_cases/generate_path_trees.py

Use case: orchestrate the per-goal BFS runs for a ParsedExercise and return
one PathTree per sub-question goal.

STATUS: REWRITTEN from prototype_v2 single-goal generate_path_tree.
SOURCE: prototype_v2/path_discovery/application/use_cases/generate_path_tree.py
        (the v2 implementation generated a single PathTree for one
        ExerciseDefinition.goal; v3's multi-goal model needs a dict return
        and a per-goal loop).

v3 signature:

    def generate_path_trees(
        exercise: ParsedExercise,
        config: DiscoveryConfig | None = None,
    ) -> dict[str, PathTree]

Renamed from `generate_path_tree` (singular) to reflect the dict return.
The singular form does not exist in v3.0 (see ARCHITECTURE.md RQ-7
"Backward compatibility note"). Callers always select the relevant goal
from the returned dict via `path_trees[goal_id]`.

Control flow (full pseudocode in ARCHITECTURE.md RQ-7):

    rules = all_rules_for_exercise(exercise)         # ← computed ONCE
    base_state = _build_initial_state(exercise.known) # ← computed ONCE
    trees = {}
    for goal in exercise.goals:
        goal_state = base_state.merge(goal.extra_known)
        goal_ref   = QuantityRef.from_render(goal.quantity)
        trees[goal.id] = discover_paths(goal_state, goal_ref, rules, config)
    return trees

Why one BFS per goal, independent (not linear-chained):
  Linear dependency between goals would be physics-wrong — a sub-question β
  may be solvable via a path that does NOT go through α's answer (e.g.
  energy conservation directly from the launch state, no need to derive
  intermediate vy first). Forcing α-then-β would silently lose Path 2.
  See ARCHITECTURE.md §"Multi-goal exercises — Why NOT linear dependency
  between goals" for the full rationale.

Why shared computation at the rule library and base_state level:
  all_rules_for_exercise(exercise) is the expensive step; it depends only
  on body_timelines, regimes, and force-index unions across goals. The
  rule set is identical for every per-goal BFS run. Same for the base
  SolverState. Per-goal BFS is pure-Python milliseconds.

Imports (v2 → v3):
  ExerciseDefinition         → REMOVED (replaced by ParsedExercise)
  exercise.goal              → REMOVED (single goal field gone in multi-goal model)
  ParsedExercise             ← physics.domain.parsed_exercise
  GoalSpec                   ← physics.domain.parsed_exercise (new)
  PathTree                   ← path_discovery.domain.path_tree
  discover_paths             ← path_discovery.engines.numerical_bfs.discovery_engine
  DiscoveryConfig            ← same module
  all_rules_for_exercise     ← physics.domain.skill_rules
  _build_initial_state       ← local helper (RQ-3)
  QuantityRef                ← shared_kernel.domain.quantity_ref

Subject-agnostic boundary (design goal #1, CI-enforced):
  This use case lives in path_discovery/, but it imports physics types
  (ParsedExercise, GoalSpec, all_rules_for_exercise). The physics layer
  is on the input side — the BFS engine itself (discover_paths) takes
  only primitives (SolverState, QuantityRef, tuple[RuleVariant], config)
  and never imports physics. The directional dependency «path_discovery
  engines never import physics» (test_import_graph.py Guard 1) applies
  to engines/, not to application/use_cases/. This file's imports of
  physics types are intentional and the CI guards explicitly account for
  the application layer.

See ARCHITECTURE.md §"Multi-goal exercises", §RQ-7, and §RQ-3 for the
full design rationale.
"""
