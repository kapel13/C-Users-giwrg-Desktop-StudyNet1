"""
path_discovery/engines — Subject-agnostic solver engines.

NEW in v3: replaces the flat path_discovery/engine/ of v2.

Available engines:
  numerical_bfs/   BFS solver using float arithmetic.
                   Suitable for: physics (kinematics, dynamics),
                   any subject where rules produce numeric values.

  symbolic/        sympy-based symbolic solver (placeholder).
                   Suitable for: algebra, calculus, proofs,
                   any subject requiring symbolic manipulation.

Both engines depend ONLY on shared_kernel contracts:
  - RuleVariant
  - QuantityRef
  - SolverState

Subject modules provide the rules. Engines consume them.
Neither engine imports from any subject module.
"""
