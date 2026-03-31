"""
subject_modules/math — Placeholder for future math subject.

STATUS: Not yet implemented.

When implemented, this module will follow the same structure as physics:
  domain/     math rules (algebra, calculus, geometry, ...)
  engine/     math-specific utilities
  ingestion/  math-specific LLM parsing pipeline

Math exercises will use:
  - numerical_bfs solver for numeric problems
  - symbolic solver (path_discovery/engines/symbolic/) for algebraic problems

Both solvers accept the same RuleVariant / QuantityRef / SolverState
contracts from shared_kernel — no changes needed in the solvers.
"""
