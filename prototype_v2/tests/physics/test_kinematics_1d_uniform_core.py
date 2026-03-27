"""Path discovery tests for the 1D uniform motion scenario."""

from __future__ import annotations

import math

from prototype_v2.exercise.fixtures.physics_kinematics_1d_uniform import (
    uniform_find_dt,
    uniform_find_dx,
    uniform_find_x1_via_link,
)
from prototype_v2.path_discovery.engine.discovery_engine import discover_paths
from prototype_v2.subject_modules.physics.domain.skill_rules import (
    kinematics_1d_uniform_rules,
)


def test_uniform_find_dx_uses_direct_law():
    tree = discover_paths(uniform_find_dx, kinematics_1d_uniform_rules())

    assert tree.paths
    assert "kin_uniform_solve_dx_p0_p1" in {path.signature for path in tree.paths}
    assert any(
        math.isclose(path.steps[-1].produced_value, 40.0, rel_tol=1e-9)
        for path in tree.paths
    )


def test_uniform_find_dt_uses_inverse_law():
    tree = discover_paths(uniform_find_dt, kinematics_1d_uniform_rules())

    assert tree.paths
    assert "kin_uniform_solve_dt_p0_p1" in {path.signature for path in tree.paths}
    assert any(
        math.isclose(path.steps[-1].produced_value, 5.0, rel_tol=1e-9)
        for path in tree.paths
    )


def test_uniform_find_x1_requires_displacement_then_link():
    tree = discover_paths(uniform_find_x1_via_link, kinematics_1d_uniform_rules())

    assert tree.paths
    assert any(
        math.isclose(path.steps[-1].produced_value, 43.0, rel_tol=1e-9)
        for path in tree.paths
    )
    # Two-step chain: displacement + state-segment link
    assert any(
        "kin_uniform_solve_dx_p0_p1" in path.signature
        and "x_link_solve_end_p0_p1" in path.signature
        for path in tree.paths
    )
