"""Focused coverage for the first rough-surface dynamics slice."""

from __future__ import annotations

from prototype_v2.exercise.fixtures.physics_rough_surface import (
    rough_surface_find_ax,
    rough_surface_find_fx,
    rough_surface_find_mu,
)
from prototype_v2.path_discovery.engine.discovery_engine import discover_paths
from prototype_v2.subject_modules.physics.domain.skill_rules import (
    horizontal_rough_surface_rules,
)


def test_rough_surface_find_ax_flows_through_weight_normal_friction_and_net_force():
    tree = discover_paths(rough_surface_find_ax, horizontal_rough_surface_rules())

    assert (
        "weight_mag_solve_w_p0_p1 -> rough_constraint_n_equals_w_p0_p1"
        " -> friction_solve_f_p0_p1 -> rough_constraint_fnx_from_fx_minus_f_p0_p1"
        " -> newton_x_solve_a_p0_p1"
    ) in {path.signature for path in tree.paths}


def test_rough_surface_find_fx_can_merge_newton_branch_with_friction_branch():
    tree = discover_paths(rough_surface_find_fx, horizontal_rough_surface_rules())

    assert (
        "newton_x_solve_fn_p0_p1 -> weight_mag_solve_w_p0_p1 -> rough_constraint_n_equals_w_p0_p1"
        " -> friction_solve_f_p0_p1 -> rough_constraint_fx_from_fnx_plus_f_p0_p1"
    ) in {path.signature for path in tree.paths}


def test_rough_surface_find_mu_can_reverse_friction_from_net_force_chain():
    tree = discover_paths(rough_surface_find_mu, horizontal_rough_surface_rules())

    assert (
        "newton_x_solve_fn_p0_p1 -> weight_mag_solve_w_p0_p1 -> rough_constraint_n_equals_w_p0_p1"
        " -> rough_constraint_f_from_fx_minus_fnx_p0_p1 -> friction_solve_mu_p0_p1"
    ) in {path.signature for path in tree.paths}
