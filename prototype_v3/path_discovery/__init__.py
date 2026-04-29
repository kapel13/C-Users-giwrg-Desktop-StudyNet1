"""
path_discovery — Teacher path orchestration and solver engines.

v2 → v3 changes:
  engine/  →  engines/numerical_bfs/   (renamed, subject-agnostic imports)
              engines/symbolic/         (new placeholder for sympy solver)

The engines/ layer is subject-agnostic: it imports RuleVariant,
QuantityRef, SolverState only from shared_kernel — never physics types.
The application/ layer is allowed to import physics (it lives upstream
of the engine and orchestrates the per-goal BFS runs).

Structure:
  domain/                    path, path_step, path_tree models
  engines/
    numerical_bfs/           BFS solver (subject-agnostic)
    symbolic/                sympy-based solver (placeholder; v3.0 out of scope)
  application/
    dto.py                   PathTree-bearing result DTOs, outcome codes
    use_cases/
      generate_path_trees.py   per-goal orchestrator — returns
                               dict[goal_id, PathTree] from ParsedExercise.goals
                               (renamed from v2 single-goal generate_path_tree
                               in commit cdbc7e9; multi-goal model)
      generate_teacher_paths.py  legacy v2 entry point — STATUS: superseded
                               by generate_path_trees (kept temporarily for
                               import-graph stability, will be removed once
                               implementation lands)

See ARCHITECTURE.md §"Multi-goal exercises" and §RQ-7 for the multi-goal
orchestration design.
"""
