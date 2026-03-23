"""Smoke tests for the prototype_v2 projectile scaffold."""

from __future__ import annotations

import pytest

from prototype_v2.exercise.domain.exercise import ExerciseDefinition
from prototype_v2.exercise.fixtures.physics_projectile import (
    free_flight_horizontal_force_balance_find_ax,
    free_flight_force_balance_find_ay,
    gravity_energy_find_vm_p1,
    gravity_energy_find_y_p1,
    newton_x_find_force,
    newton_y_find_acceleration,
    projectile_find_dx_via_horizontal_forces,
    same_level_projectile_find_impact_vmag,
    same_level_projectile_find_impact_vy,
    same_level_projectile_find_impact_vy_via_forces,
    same_level_projectile_find_time,
    segment_dy_composition_find_total,
    segment_time_composition_find_total,
    state_segment_link_x_find_end,
    state_segment_link_y_find_delta,
    weight_y_find_force,
)
from prototype_v2.path_discovery.engine.discovery_engine import discover_paths
from prototype_v2.shared_kernel.domain.exceptions import InvariantViolation
from prototype_v2.subject_modules.physics.domain.quantities import body_constant, segment, state
from prototype_v2.subject_modules.physics.domain.structural_laws import (
    structural_segment_composition_rules,
)
from prototype_v2.subject_modules.physics.domain.skill_rules import (
    projectile_same_level_rules,
)


def test_state_and_segment_ids_render_stably():
    assert state("vy", "p2", 1).render() == "vy_p2_b1"
    assert segment("dt", "p0", "p2", 1).render() == "dt_p0_p2_b1"
    assert body_constant("m", 1).render() == "m_b1"


def test_same_level_projectile_find_time_discovers_direct_path():
    tree = discover_paths(same_level_projectile_find_time, projectile_same_level_rules())

    assert (
        "proj_constraint_ay_free_flight_p0_p2"
        " -> proj_constraint_same_level_dy_p0_p2"
        " -> proj_disp_update_y_solve_dt_p0_p2"
    ) in {path.signature for path in tree.paths}


def test_same_level_projectile_find_impact_vy_discovers_composed_path():
    tree = discover_paths(
        same_level_projectile_find_impact_vy,
        projectile_same_level_rules(),
    )

    assert (
        "proj_decomp_y_p0 -> proj_constraint_ay_free_flight_p0_p2"
        " -> proj_constraint_same_level_dy_p0_p2 -> proj_disp_update_y_solve_dt_p0_p2"
        " -> proj_vel_update_y_p0_p2"
    ) in {path.signature for path in tree.paths}
    assert all("proj_same_level_time_p0_p2" not in path.signature for path in tree.paths)


def test_same_level_projectile_find_impact_vmag_discovers_composed_path():
    tree = discover_paths(
        same_level_projectile_find_impact_vmag,
        projectile_same_level_rules(),
    )

    assert (
        "proj_decomp_x_p0 -> proj_decomp_y_p0 -> proj_constraint_ax_free_flight_p0_p2"
        " -> proj_constraint_ay_free_flight_p0_p2 -> proj_constraint_same_level_dy_p0_p2"
        " -> proj_disp_update_y_solve_dt_p0_p2"
        " -> proj_vel_update_x_p0_p2 -> proj_vel_update_y_p0_p2 -> proj_vmag_comp_p2"
    ) in {path.signature for path in tree.paths}
    assert all("proj_same_level_time_p0_p2" not in path.signature for path in tree.paths)


def test_structural_segment_time_composition_discovers_total_dt():
    tree = discover_paths(segment_time_composition_find_total, projectile_same_level_rules())

    assert [path.signature for path in tree.paths] == ["dt_comp_p0_p1_p2"]


def test_structural_segment_dy_composition_discovers_total_dy():
    tree = discover_paths(segment_dy_composition_find_total, projectile_same_level_rules())

    assert [path.signature for path in tree.paths] == ["dy_comp_p0_p1_p2"]


def test_structural_segment_composition_generalizes_to_non_adjacent_phase_triples():
    rules = structural_segment_composition_rules(("p0", "p1", "p2", "p3"))
    rule_ids = {rule.id for rule in rules}

    assert "dt_comp_p0_p1_p3" in rule_ids
    assert "dx_comp_p0_p2_p3" in rule_ids
    assert "dy_comp_p1_p2_p3" in rule_ids


def test_exercise_definition_rejects_rule_families_outside_scenario_scope():
    with pytest.raises(InvariantViolation):
        ExerciseDefinition(
            id="invalid_rule_scope",
            title="Invalid scope",
            scenario_id="projectile_same_level",
            givens={state("vy", "p0", 1): 10.0},
            goal=segment("dt", "p0", "p2", 1),
            allowed_rule_families=("totally.fake.family",),
        )


def test_gravity_energy_family_solves_vm_from_full_energy_relation():
    tree = discover_paths(gravity_energy_find_vm_p1, projectile_same_level_rules())

    assert [path.signature for path in tree.paths] == ["energy_gravity_solve_vm_p0_p1"]


def test_gravity_energy_family_solves_y_from_full_energy_relation():
    tree = discover_paths(gravity_energy_find_y_p1, projectile_same_level_rules())

    assert [path.signature for path in tree.paths] == ["energy_gravity_solve_y_p0_p1"]


def test_state_segment_link_x_family_solves_end_coordinate():
    tree = discover_paths(state_segment_link_x_find_end, projectile_same_level_rules())

    assert [path.signature for path in tree.paths] == ["x_link_solve_end_p0_p2"]


def test_state_segment_link_y_family_solves_total_delta():
    tree = discover_paths(state_segment_link_y_find_delta, projectile_same_level_rules())

    assert [path.signature for path in tree.paths] == ["y_link_solve_d_p0_p2"]


def test_newton_x_family_solves_force():
    tree = discover_paths(newton_x_find_force, projectile_same_level_rules())

    assert [path.signature for path in tree.paths] == ["newton_x_solve_fn_p0_p2"]


def test_horizontal_force_balance_can_derive_ax_without_direct_zero_acceleration_constraint():
    tree = discover_paths(
        free_flight_horizontal_force_balance_find_ax,
        projectile_same_level_rules(),
    )

    assert [path.signature for path in tree.paths] == [
        "proj_constraint_fnx_zero_p0_p2 -> newton_x_solve_a_p0_p2"
    ]


def test_projectile_dx_can_flow_through_horizontal_force_balance():
    tree = discover_paths(
        projectile_find_dx_via_horizontal_forces,
        projectile_same_level_rules(),
    )

    assert (
        "proj_decomp_x_p0 -> proj_constraint_fnx_zero_p0_p2"
        " -> newton_x_solve_a_p0_p2 -> proj_disp_update_x_p0_p2"
    ) in {path.signature for path in tree.paths}


def test_newton_y_family_solves_acceleration():
    tree = discover_paths(newton_y_find_acceleration, projectile_same_level_rules())

    assert [path.signature for path in tree.paths] == ["newton_y_solve_a_p0_p2"]


def test_weight_y_family_solves_weight_component():
    tree = discover_paths(weight_y_find_force, projectile_same_level_rules())

    assert tree.paths[0].signature == "weight_y_solve_w_p0_p2"


def test_vertical_force_balance_can_derive_ay_without_direct_gravity_constraint():
    tree = discover_paths(free_flight_force_balance_find_ay, projectile_same_level_rules())

    assert tree.paths[0].signature == (
        "weight_y_solve_w_p0_p2 -> proj_constraint_fny_is_weight_p0_p2"
        " -> newton_y_solve_a_p0_p2"
    )


def test_same_level_projectile_find_impact_vy_can_flow_through_forces():
    tree = discover_paths(
        same_level_projectile_find_impact_vy_via_forces,
        projectile_same_level_rules(),
    )

    assert (
        "weight_y_solve_w_p0_p2 -> proj_decomp_y_p0 -> proj_constraint_fny_is_weight_p0_p2"
        " -> newton_y_solve_a_p0_p2 -> proj_constraint_same_level_dy_p0_p2"
        " -> proj_disp_update_y_solve_dt_p0_p2 -> proj_vel_update_y_p0_p2"
    ) in {path.signature for path in tree.paths}
    assert all(
        "proj_constraint_ay_free_flight_p0_p2" not in path.signature for path in tree.paths
    )
