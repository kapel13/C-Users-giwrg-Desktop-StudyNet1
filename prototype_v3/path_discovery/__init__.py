"""
path_discovery — Teacher path orchestration and solver engines.

v2 → v3 changes:
  engine/  →  engines/numerical_bfs/   (renamed, subject-agnostic imports)
              engines/symbolic/         (new placeholder for sympy solver)

The application/ and domain/ layers are unchanged.
The engines/ layer is now subject-agnostic: it imports RuleVariant,
QuantityRef, SolverState only from shared_kernel.

Structure:
  domain/                    path, path_step, path_tree models
  engines/
    numerical_bfs/           BFS solver (subject-agnostic)
    symbolic/                sympy-based solver (placeholder)
  application/
    dto.py                   TeacherPathGenerationResult, outcome codes
    use_cases/
      generate_teacher_paths.py   orchestrates solver + subject rules
      generate_path_tree.py
"""
