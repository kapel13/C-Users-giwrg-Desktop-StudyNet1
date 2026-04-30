"""Tests for `physics/domain/_trig.py` — degree-aware trig wrappers.

Per ARCHITECTURE.md §IBD-3.

Contract: every function takes degrees IN and returns degrees OUT
(forward functions return values in [-1, 1] for sin/cos, full real for
tan; inverse functions return degrees). The module is the SINGLE place
in `physics/domain/` allowed to import `math.{sin,cos,tan,asin,acos,
atan,atan2}` — enforced by `tests/architecture/test_trig_imports.py`.
"""

from __future__ import annotations

import math

import pytest

from prototype_v3.subject_modules.physics.domain._trig import (
    acos_deg,
    asin_deg,
    atan2_deg,
    atan_deg,
    cos_deg,
    sin_deg,
    tan_deg,
)


# ----------------------------------------------------------------------
# Forward functions — known angle values
# ----------------------------------------------------------------------
class TestSinDeg:
    def test_sin_deg_zero(self) -> None:
        assert sin_deg(0) == 0

    def test_sin_deg_thirty(self) -> None:
        assert sin_deg(30) == pytest.approx(0.5)

    def test_sin_deg_forty_five(self) -> None:
        assert sin_deg(45) == pytest.approx(math.sqrt(2) / 2)

    def test_sin_deg_sixty(self) -> None:
        assert sin_deg(60) == pytest.approx(math.sqrt(3) / 2)

    def test_sin_deg_ninety(self) -> None:
        assert sin_deg(90) == pytest.approx(1.0)

    def test_sin_deg_one_eighty_near_zero(self) -> None:
        # Floating-point: math.sin(π) is NOT exactly 0
        assert sin_deg(180) == pytest.approx(0.0, abs=1e-15)

    def test_sin_deg_negative(self) -> None:
        assert sin_deg(-30) == pytest.approx(-0.5)


class TestCosDeg:
    def test_cos_deg_zero(self) -> None:
        assert cos_deg(0) == 1

    def test_cos_deg_sixty(self) -> None:
        assert cos_deg(60) == pytest.approx(0.5)

    def test_cos_deg_ninety_near_zero(self) -> None:
        assert cos_deg(90) == pytest.approx(0.0, abs=1e-15)

    def test_cos_deg_one_eighty(self) -> None:
        assert cos_deg(180) == pytest.approx(-1.0)


class TestTanDeg:
    def test_tan_deg_zero(self) -> None:
        assert tan_deg(0) == 0

    def test_tan_deg_forty_five(self) -> None:
        assert tan_deg(45) == pytest.approx(1.0)

    def test_tan_deg_thirty(self) -> None:
        assert tan_deg(30) == pytest.approx(1 / math.sqrt(3))


# ----------------------------------------------------------------------
# Inverse functions — return degrees
# ----------------------------------------------------------------------
class TestAsinDeg:
    def test_asin_deg_zero(self) -> None:
        assert asin_deg(0) == 0

    def test_asin_deg_half_returns_thirty(self) -> None:
        assert asin_deg(0.5) == pytest.approx(30.0)

    def test_asin_deg_one_returns_ninety(self) -> None:
        assert asin_deg(1.0) == pytest.approx(90.0)

    def test_asin_deg_neg_one_returns_neg_ninety(self) -> None:
        assert asin_deg(-1.0) == pytest.approx(-90.0)


class TestAcosDeg:
    def test_acos_deg_one_returns_zero(self) -> None:
        assert acos_deg(1.0) == pytest.approx(0.0)

    def test_acos_deg_zero_returns_ninety(self) -> None:
        assert acos_deg(0.0) == pytest.approx(90.0)

    def test_acos_deg_half_returns_sixty(self) -> None:
        assert acos_deg(0.5) == pytest.approx(60.0)


class TestAtanDeg:
    def test_atan_deg_zero(self) -> None:
        assert atan_deg(0) == 0

    def test_atan_deg_one_returns_forty_five(self) -> None:
        assert atan_deg(1.0) == pytest.approx(45.0)

    def test_atan_deg_neg_one_returns_neg_forty_five(self) -> None:
        assert atan_deg(-1.0) == pytest.approx(-45.0)


class TestAtan2Deg:
    """atan2_deg(y, x) — argument order matches `math.atan2(y, x)`.
    Common gotcha: do NOT swap argument order."""

    def test_atan2_deg_x_axis_positive(self) -> None:
        # (y=0, x=1) → 0°
        assert atan2_deg(0, 1) == pytest.approx(0.0)

    def test_atan2_deg_y_axis_positive(self) -> None:
        # (y=1, x=0) → 90°
        assert atan2_deg(1, 0) == pytest.approx(90.0)

    def test_atan2_deg_x_axis_negative(self) -> None:
        # (y=0, x=-1) → 180°
        assert atan2_deg(0, -1) == pytest.approx(180.0)

    def test_atan2_deg_y_axis_negative(self) -> None:
        # (y=-1, x=0) → -90°
        assert atan2_deg(-1, 0) == pytest.approx(-90.0)

    def test_atan2_deg_first_quadrant(self) -> None:
        # (y=1, x=1) → 45°
        assert atan2_deg(1, 1) == pytest.approx(45.0)


# ----------------------------------------------------------------------
# Round-trip identities — sin_deg / asin_deg, cos_deg / acos_deg
# ----------------------------------------------------------------------
class TestRoundTrips:
    @pytest.mark.parametrize("deg", [0, 15, 30, 45, 60, 75, 90, -30, -60])
    def test_sin_asin_round_trip(self, deg: float) -> None:
        assert asin_deg(sin_deg(deg)) == pytest.approx(deg, abs=1e-9)

    @pytest.mark.parametrize("deg", [0, 15, 30, 45, 60, 75, 90])
    def test_cos_acos_round_trip(self, deg: float) -> None:
        assert acos_deg(cos_deg(deg)) == pytest.approx(deg, abs=1e-9)

    @pytest.mark.parametrize("deg", [-89, -45, -15, 0, 15, 45, 89])
    def test_tan_atan_round_trip(self, deg: float) -> None:
        assert atan_deg(tan_deg(deg)) == pytest.approx(deg, abs=1e-9)


# ----------------------------------------------------------------------
# Degree contract — values in/out are in degrees, not radians
# ----------------------------------------------------------------------
class TestDegreeContract:
    def test_sin_deg_does_not_treat_input_as_radians(self) -> None:
        # If the function mistakenly treated input as radians,
        # sin_deg(30) would be sin(30 rad) ≈ -0.988. Pin against this.
        result = sin_deg(30)
        assert result == pytest.approx(0.5)
        # Verify NOT the radians-interpretation
        assert result != pytest.approx(math.sin(30))

    def test_asin_deg_returns_degrees_not_radians(self) -> None:
        # asin(0.5) in radians is π/6 ≈ 0.5236; in degrees it's 30.
        result = asin_deg(0.5)
        assert result == pytest.approx(30.0)
        assert result != pytest.approx(math.asin(0.5))
