"""Subject-agnostic numerical helpers for the v3 solver.

Two concerns, intentionally co-located here so any solver / matcher /
fixture comparator imports a single module:

1. Finiteness: `is_finite_number(x)` rejects NaN and ±Inf. Used by the
   BFS engine to skip rules whose `compute_fn` produced a degenerate
   result (e.g. division by zero that didn't raise, or `log(0) = -inf`).
   Carried over from v2's `physics/engine/validators.py` — the function
   has zero physics-specific logic, so v3 hosts it in shared_kernel and
   the BFS no longer needs a physics import.

2. Tolerance: `quantities_equal(a, b)` per ARCHITECTURE.md §IBD-4. Hybrid
   tolerance via `math.isclose` with `rel_tol=1e-6`, `abs_tol=1e-9`.
   Single source of truth for "are these two scalar quantities equal?"
   used by fixture assertions and the future matcher (v3.x).

Constants `QUANTITY_REL_TOL` and `QUANTITY_ABS_TOL` are exported so
callers can document the contract or override (rare — most callers
should use `quantities_equal` directly).

NOT used here:
  - Cycle detection (uses derivation fingerprint = frozenset of variant_ids,
    no float comparison).
  - SolverState.has(goal) (dictionary `in` check; QuantityRef either is or
    isn't a key).
"""

from __future__ import annotations

import math

from prototype_v3.shared_kernel.domain.exceptions import RuleSkipped

# Per §IBD-4: hybrid tolerance defaults. Keeping these as module-level
# constants (not magic numbers) lets the matcher reuse them and lets a
# documented override be a one-line change.
QUANTITY_REL_TOL: float = 1e-6
QUANTITY_ABS_TOL: float = 1e-9

# Zero guard for `safe_div` and degenerate-divisor checks across rule modules.
# Tighter than QUANTITY_ABS_TOL because this is a pre-division guard, not an
# equality test — only catches values numerically indistinguishable from 0.
DIVISION_ZERO_GUARD: float = 1e-12


def is_finite_number(value: float) -> bool:
    """Return True iff `value` is a finite real (not NaN, not ±Inf)."""
    return math.isfinite(value)


def quantities_equal(a: float, b: float) -> bool:
    """Hybrid tolerance comparison per §IBD-4.

    Equivalent to `math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-9)`.

    - Relative regime (large values): `1.0` ≈ `1.0 + 1e-7` (1 part in 10^7).
    - Absolute regime (zero crossing): `0.0` ≈ `1e-12` (numerical-noise zero).
    - Real divergence rejected: `5.0` ≢ `2.6458` (regression-failure pattern).
    """
    return math.isclose(a, b, rel_tol=QUANTITY_REL_TOL, abs_tol=QUANTITY_ABS_TOL)


def safe_div(numerator: float, denominator: float) -> float:
    """Division with a zero-guard suitable for rule-engine compute_fn callbacks.

    Raises `RuleSkipped("division by zero")` when `|denominator| < 1e-12`.
    The BFS engine catches `RuleSkipped` specifically and skips the offending
    rule fire, so this is the canonical way to express «produces a result only
    when the divisor is non-zero» without polluting compute_fn callers with
    try/except.

    Centralized here (PR-09b) to remove duplication across `core_laws`,
    `dynamics_laws`, and `inclined_plane_laws`.

    `RuleSkipped` inherits from `ValueError`, so pre-PR-A4 callers that did
    `pytest.raises(ValueError, ...)` against safe_div continue to pass.
    """
    if abs(denominator) < DIVISION_ZERO_GUARD:
        raise RuleSkipped("division by zero")
    return numerator / denominator
