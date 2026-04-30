"""Tests for `physics/domain/derived_shortcuts.py` — velocity magnitude 2D.

Per ARCHITECTURE.md §"derived_shortcuts.py — scalar↔vector identities at a phase".

Single-purpose module: forward-only rule `vm = sqrt(vx² + vy²)` for every
phase. NO inverse rules (sign-ambiguous). v2's `projectile_same_level_shortcuts`
(`dt = 2·vy/g`) is dropped per atomic-decomposition principle (RQ-5).
"""

from __future__ import annotations

import math

import pytest

from prototype_v3.subject_modules.physics.domain.derived_shortcuts import (
    velocity_magnitude_2d_rules,
)


# ----------------------------------------------------------------------
# Forward-only emission
# ----------------------------------------------------------------------
class TestVelocityMagnitude2DRules:
    def test_emits_exactly_one_rule(self) -> None:
        rules = velocity_magnitude_2d_rules(phase="p0", body=1)
        assert len(rules) == 1, (
            f"Expected exactly 1 forward rule; got {len(rules)}"
        )

    def test_family_name(self) -> None:
        rule = velocity_magnitude_2d_rules(phase="p0", body=1)[0]
        assert rule.family == "kinematics.velocity_magnitude_2d"

    def test_produces_vm(self) -> None:
        rule = velocity_magnitude_2d_rules(phase="p0", body=1)[0]
        assert rule.produces.name == "vm"
        assert rule.produces.phase == "p0"
        assert rule.produces.body == 1

    def test_needs_vx_and_vy(self) -> None:
        rule = velocity_magnitude_2d_rules(phase="p0", body=1)[0]
        names = {n.name for n in rule.needs}
        assert names == {"vx", "vy"}

    def test_compute_3_4_5_triangle(self) -> None:
        rule = velocity_magnitude_2d_rules(phase="p0", body=1)[0]
        # Classic 3-4-5: vx=3, vy=4 → vm=5
        result = rule.compute_fn(vx=3.0, vy=4.0)
        assert result == pytest.approx(5.0)

    def test_compute_pure_horizontal(self) -> None:
        rule = velocity_magnitude_2d_rules(phase="p0", body=1)[0]
        result = rule.compute_fn(vx=10.0, vy=0.0)
        assert result == pytest.approx(10.0)

    def test_compute_pure_vertical_negative_vy(self) -> None:
        # vm is unsigned magnitude — sign of vy doesn't change vm
        rule = velocity_magnitude_2d_rules(phase="p0", body=1)[0]
        result = rule.compute_fn(vx=0.0, vy=-5.0)
        assert result == pytest.approx(5.0)

    def test_compute_zero(self) -> None:
        rule = velocity_magnitude_2d_rules(phase="p0", body=1)[0]
        assert rule.compute_fn(vx=0.0, vy=0.0) == 0.0


# ----------------------------------------------------------------------
# No inverse rules — forward direction only
# ----------------------------------------------------------------------
class TestNoInverseEmitted:
    def test_no_rule_produces_vx_or_vy_from_vm(self) -> None:
        # Forward-only contract: nothing in derived_shortcuts produces vx
        # (`vm, vy → vx`) or vy (`vm, vx → vy`). The signed-inverse paths
        # live in core_laws.projectile_launch_decomposition_rules (launch
        # phase only) and events.GROUND_IMPACT fallback.
        rules = velocity_magnitude_2d_rules(phase="p0", body=1)
        produced_names = {r.produces.name for r in rules}
        assert "vx" not in produced_names
        assert "vy" not in produced_names


# ----------------------------------------------------------------------
# Symmetry — vm is independent of vx/vy ordering
# ----------------------------------------------------------------------
class TestSymmetry:
    def test_vm_symmetric_under_swap(self) -> None:
        rule = velocity_magnitude_2d_rules(phase="p0", body=1)[0]
        a = rule.compute_fn(vx=3.0, vy=4.0)
        b = rule.compute_fn(vx=4.0, vy=3.0)
        assert a == pytest.approx(b)

    def test_vm_independent_of_vy_sign(self) -> None:
        rule = velocity_magnitude_2d_rules(phase="p0", body=1)[0]
        pos = rule.compute_fn(vx=3.0, vy=4.0)
        neg = rule.compute_fn(vx=3.0, vy=-4.0)
        assert pos == pytest.approx(neg)

    def test_vm_matches_pythagoras(self) -> None:
        rule = velocity_magnitude_2d_rules(phase="p0", body=1)[0]
        for vx, vy in [(1.0, 2.0), (5.0, 12.0), (-7.0, 24.0), (0.5, 0.5)]:
            assert rule.compute_fn(vx=vx, vy=vy) == pytest.approx(math.sqrt(vx * vx + vy * vy))
