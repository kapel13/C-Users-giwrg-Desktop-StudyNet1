"""
symbolic — Symbolic solver engine (placeholder).

STATUS: Not yet implemented. Placeholder for future sympy-based solver.

Purpose:
  Solve exercises that require symbolic manipulation rather than
  numeric evaluation. Examples:
    - Algebra: solve x^2 + 3x + 2 = 0 for x
    - Calculus: find derivative of f(x) = x^3
    - Geometry proofs

When to use (vs numerical_bfs):
  numerical_bfs  → rules produce float values, goal is a numeric quantity
  symbolic       → rules produce symbolic expressions, goal may be an
                   expression, not a single number

Interface contract (to be defined):
  Should consume the same RuleVariant / QuantityRef / SolverState
  primitives from shared_kernel, so subject modules work with both engines
  without modification.

Planned dependency:
  sympy >= 1.14  (already in requirements.txt from v2)
"""
