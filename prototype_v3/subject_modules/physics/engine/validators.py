"""
physics/engine/validators.py

Trivial numeric-sanity utilities used by the BFS discovery engine to filter
out NaN/Inf results produced by law evaluators (e.g. division by a still-
unknown symbol that happened to bind to zero).

STATUS: DIRECT PORT from prototype_v2. Zero logic changes — no imports, no
domain dependencies, stable across the v2 → v3 refactor.

Public API:
    is_finite_number(value: float) -> bool
        Thin wrapper over math.isfinite. BFS must reject any `RuleVariant`
        evaluation that produces a non-finite numeric result before inserting
        it into the next `SolverState`; otherwise the queue accumulates
        garbage states and explores unreachable branches.

Callers (v3):
    path_discovery/engines/numerical_bfs/discovery_engine.py
      — filters rule.fn(state) outputs before commit.

Not used by the teacher-side ingestion pipeline; ingestion errors surface via
`IngestionIssue`, not numeric filtering.
"""
