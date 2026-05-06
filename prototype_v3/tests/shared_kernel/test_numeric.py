"""Tests for shared_kernel.domain.numeric — finiteness + tolerance helpers.

Per ARCHITECTURE.md §IBD-4 (Numeric tolerance policy).

The module ships:
  is_finite_number(x: float) -> bool      # NaN/Inf rejection (carried from v2)
  quantities_equal(a: float, b: float)    # math.isclose hybrid tolerance
  safe_div(numerator, denominator)        # zero-guarded division (PR-09b)
  QUANTITY_REL_TOL = 1e-6
  QUANTITY_ABS_TOL = 1e-9
  DIVISION_ZERO_GUARD = 1e-12
"""

from __future__ import annotations

import math

import pytest

from prototype_v3.shared_kernel.domain.numeric import (
    DIVISION_ZERO_GUARD,
    QUANTITY_ABS_TOL,
    QUANTITY_REL_TOL,
    is_finite_number,
    quantities_equal,
    safe_div,
)


# ----------------------------------------------------------------------
# is_finite_number — NaN/Inf rejection (orthogonal to tolerance)
# ----------------------------------------------------------------------
class TestIsFiniteNumber:
    def test_accepts_zero(self) -> None:
        assert is_finite_number(0.0)

    def test_accepts_normal_floats(self) -> None:
        assert is_finite_number(1.0)
        assert is_finite_number(-9.81)
        assert is_finite_number(1e6)
        assert is_finite_number(1e-12)

    def test_rejects_nan(self) -> None:
        assert not is_finite_number(float("nan"))

    def test_rejects_positive_infinity(self) -> None:
        assert not is_finite_number(float("inf"))

    def test_rejects_negative_infinity(self) -> None:
        assert not is_finite_number(float("-inf"))


# ----------------------------------------------------------------------
# quantities_equal — hybrid tolerance per §IBD-4
# ----------------------------------------------------------------------
class TestQuantitiesEqualConstants:
    def test_rel_tol_matches_spec(self) -> None:
        assert QUANTITY_REL_TOL == 1e-6

    def test_abs_tol_matches_spec(self) -> None:
        assert QUANTITY_ABS_TOL == 1e-9


class TestQuantitiesEqualRelativeRegime:
    """Relative tolerance dominates for non-zero values: rel_tol=1e-6 means
    7-significant-digit agreement."""

    def test_identical_values_are_equal(self) -> None:
        assert quantities_equal(9.81, 9.81)

    def test_within_relative_tolerance_at_unit_scale(self) -> None:
        # 1.0 vs 1.0 + 1e-7 → diff = 1e-7, rel_tol*max = 1e-6, 1e-7 < 1e-6 → equal
        assert quantities_equal(1.0, 1.0 + 1e-7)

    def test_within_relative_tolerance_at_large_scale(self) -> None:
        # 1e6 vs 1e6 + 0.5 → diff = 0.5, rel_tol*max = 1.0, 0.5 < 1.0 → equal
        assert quantities_equal(1e6, 1e6 + 0.5)

    def test_outside_relative_tolerance_at_unit_scale(self) -> None:
        # 1.0 vs 1.000002 → diff = 2e-6, rel_tol*max ≈ 1e-6 → not equal
        assert not quantities_equal(1.0, 1.000002)


class TestQuantitiesEqualAbsoluteRegime:
    """Absolute tolerance dominates near zero: abs_tol=1e-9 lets numerical-
    noise zero (1e-12) match exact zero, but rejects non-trivial small
    values."""

    def test_zero_matches_numerical_noise_zero(self) -> None:
        # vy at apex: physically 0, numerically might be 1e-13 from chained ops
        assert quantities_equal(0.0, 1e-12)

    def test_zero_does_not_match_meaningful_small_value(self) -> None:
        # 1e-3 (e.g. small μ) is a real, meaningful difference from zero
        assert not quantities_equal(0.0, 1e-3)

    def test_two_near_zero_values_equal_within_abs_tol(self) -> None:
        assert quantities_equal(1e-10, 2e-10)

    def test_two_near_zero_values_outside_abs_tol_not_equal(self) -> None:
        # 1e-9 vs 1e-7: rel*max = 1e-13, abs=1e-9, |diff| = 9.9e-8 > both → not equal
        assert not quantities_equal(1e-9, 1e-7)


class TestQuantitiesEqualSignAndNegative:
    def test_negative_values_equal(self) -> None:
        # vy at impact: -24.4949 vs -24.4949 + 1e-7
        assert quantities_equal(-24.4949, -24.4949 + 1e-7)

    def test_opposite_signs_not_equal(self) -> None:
        assert not quantities_equal(1.0, -1.0)

    def test_distinguishes_real_physics_divergence(self) -> None:
        # Regression-failure pattern from NOTES.md multi_segment_friction:
        # 5.0 (broken) vs 2.6458 (correct) must NOT compare equal.
        assert not quantities_equal(5.0, 2.6457513110645907)


class TestQuantitiesEqualDelegatesToIsclose:
    """Sanity: our wrapper is exactly math.isclose with the documented kwargs.
    If anyone changes the semantics, this test pins the contract."""

    def test_matches_math_isclose_with_documented_kwargs(self) -> None:
        for a, b in [
            (1.0, 1.0 + 1e-7),
            (1.0, 1.000002),
            (0.0, 1e-12),
            (0.0, 1e-3),
            (1e6, 1e6 + 0.5),
            (-9.81, -9.81 + 1e-8),
        ]:
            expected = math.isclose(a, b, rel_tol=QUANTITY_REL_TOL, abs_tol=QUANTITY_ABS_TOL)
            assert quantities_equal(a, b) is expected


# ----------------------------------------------------------------------
# safe_div — zero-guarded division (PR-09b)
# ----------------------------------------------------------------------
class TestSafeDiv:
    def test_normal_division(self) -> None:
        assert safe_div(10.0, 2.0) == 5.0

    def test_negative_numerator(self) -> None:
        assert safe_div(-10.0, 2.0) == -5.0

    def test_negative_denominator(self) -> None:
        assert safe_div(10.0, -2.0) == -5.0

    def test_zero_numerator_nonzero_denominator(self) -> None:
        assert safe_div(0.0, 5.0) == 0.0

    def test_zero_denominator_raises(self) -> None:
        with pytest.raises(ValueError, match="division by zero"):
            safe_div(10.0, 0.0)

    def test_near_zero_denominator_raises(self) -> None:
        # |denom| < DIVISION_ZERO_GUARD ⇒ rejected
        with pytest.raises(ValueError, match="division by zero"):
            safe_div(10.0, 1e-13)

    def test_near_zero_negative_denominator_raises(self) -> None:
        with pytest.raises(ValueError, match="division by zero"):
            safe_div(10.0, -1e-13)

    def test_just_above_guard_succeeds(self) -> None:
        # Denominator at exactly the guard threshold passes
        result = safe_div(1.0, DIVISION_ZERO_GUARD * 10)
        assert math.isfinite(result)

    def test_division_zero_guard_constant_value(self) -> None:
        assert DIVISION_ZERO_GUARD == 1e-12


# ----------------------------------------------------------------------
# safe_div — RuleSkipped contract (PR-A4 / finding 3.2)
# ----------------------------------------------------------------------
class TestSafeDivRaisesRuleSkipped:
    """Per finding 3.2 of post-implementation review 2026-05-04: `safe_div`
    raises `RuleSkipped` (not bare `ValueError`) so the BFS engine can
    distinguish «rule legitimately skipped» from «buggy compute_fn raises
    plain ValueError». `RuleSkipped` inherits from `ValueError`, so legacy
    `pytest.raises(ValueError, ...)` callers continue to pass.
    """

    def test_safe_div_raises_rule_skipped_specifically(self) -> None:
        from prototype_v3.shared_kernel.domain import RuleSkipped

        with pytest.raises(RuleSkipped, match="division by zero"):
            safe_div(10.0, 0.0)

    def test_rule_skipped_is_value_error_subclass(self) -> None:
        # Backward-compat invariant: RuleSkipped must remain a ValueError
        # subclass so existing tests using `pytest.raises(ValueError, ...)`
        # against safe_div / domain rules don't break.
        from prototype_v3.shared_kernel.domain import RuleSkipped

        assert issubclass(RuleSkipped, ValueError)

    def test_legacy_value_error_pattern_still_works(self) -> None:
        # Sanity: pre-PR-A4 callers using ValueError continue to match.
        with pytest.raises(ValueError, match="division by zero"):
            safe_div(10.0, 0.0)
