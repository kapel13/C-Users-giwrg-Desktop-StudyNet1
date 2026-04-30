"""physics/domain — Physics laws, scenarios, and quantity helpers.

v3 layout:
  parsed_exercise.py    — Pydantic models + Stage 1/2/3 validators (PR-05)
  _trig.py              — degree-aware trig wrappers (PR-06; IBD-3)
  quantities.py         — QuantityRef helper builders (core + energy + slope)
  scenario.py           — ScenarioDef organizational record (NOT in solve path)
  policies.py           — small constants (ADDITIVE_SEGMENT_NAMES)

Imports use shared_kernel for RuleVariant / QuantityRef / SolverState.
Direct `math.{sin,cos,tan,asin,acos,atan,atan2}` imports anywhere under
this package (except `_trig.py`) are forbidden — enforced by
`tests/architecture/test_trig_imports.py` (PR-06).
"""
