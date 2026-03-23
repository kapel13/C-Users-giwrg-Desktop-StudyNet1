"""Focused tests for the first prototype_v2 submission matcher slice."""

from __future__ import annotations

from prototype_v2.exercise.fixtures.physics_horizontal_launch import (
    horizontal_launch_find_dt,
)
from prototype_v2.exercise.fixtures.physics_kinematics_1d import (
    find_acceleration_from_velocity_change,
    find_dx_via_average_velocity,
    find_dx_via_direct_displacement,
    simple_velocity_find_vx,
    stopping_time_find_dt,
)
from prototype_v2.exercise.fixtures.physics_oblique_at_time import (
    oblique_at_time_find_dy,
)
from prototype_v2.exercise.fixtures.physics_oblique_lower_landing import (
    oblique_lower_landing_find_dt,
)
from prototype_v2.exercise.fixtures.physics_vertical_throw import (
    vertical_throw_to_top_find_dy,
    vertical_throw_to_top_find_dt,
)
from prototype_v2.path_discovery.engine.discovery_engine import discover_paths
from prototype_v2.shared_kernel.contracts.exercise_context import ExerciseContext
from prototype_v2.submission_evaluation.engine.matching_engine import (
    match_submission_to_path_tree,
)
from prototype_v2.subject_modules.physics.domain.skill_rules import (
    horizontal_launch_rules,
    kinematics_1d_const_accel_rules,
    oblique_at_time_rules,
    oblique_lower_landing_rules,
    vertical_throw_to_top_rules,
)


def test_submission_matcher_accepts_hidden_subpath_expansion_as_exact_match():
    path_tree = discover_paths(
        oblique_at_time_find_dy,
        oblique_at_time_rules(),
    )
    context = ExerciseContext(scenario_id="oblique_at_time", body_count=1, phase_count=2)

    result = match_submission_to_path_tree(
        "vy = v*sin(theta)\ndy = vy0*t - 0.5*g*t^2",
        context,
        path_tree,
    )

    assert result.matched is True
    assert result.match_kind == "exact"
    assert result.expanded_variant_ids == (
        "proj_decomp_y_p0",
        "oblique_time_constraint_ay_free_flight_p0_p1",
        "proj_disp_update_y_p0_p1",
    )
    assert result.reference_path_signature == result.matched_path_signature
    assert result.matched_canonical_prefix_length == 3
    assert result.first_problematic_step_index is None
    assert result.matched_path_signature == (
        "proj_decomp_y_p0 -> oblique_time_constraint_ay_free_flight_p0_p1"
        " -> proj_disp_update_y_p0_p1"
    )
    assert tuple(step.status for step in result.step_feedback) == ("matched", "matched")
    assert result.step_feedback[0].teacher_span_start == 0
    assert result.step_feedback[0].teacher_span_end == 0
    assert result.step_feedback[1].teacher_span_start == 1
    assert result.step_feedback[1].teacher_span_end == 2


def test_submission_matcher_can_report_prefix_match_for_partial_student_solution():
    path_tree = discover_paths(
        oblique_at_time_find_dy,
        oblique_at_time_rules(),
    )
    context = ExerciseContext(scenario_id="oblique_at_time", body_count=1, phase_count=2)

    result = match_submission_to_path_tree(
        "vy = v*sin(theta)",
        context,
        path_tree,
    )

    assert result.matched is True
    assert result.match_kind == "prefix"
    assert result.expanded_variant_ids == ("proj_decomp_y_p0",)
    assert result.matched_path_signature.startswith("proj_decomp_y_p0")
    assert result.reference_path_signature == result.matched_path_signature
    assert result.matched_canonical_prefix_length == 1
    assert result.first_problematic_step_index is None
    assert len(result.step_feedback) == 1
    assert result.step_feedback[0].status == "matched"
    assert result.step_feedback[0].teacher_span_start == 0
    assert result.step_feedback[0].teacher_span_end == 0


def test_submission_matcher_reports_unrecognized_lines_cleanly():
    path_tree = discover_paths(
        oblique_at_time_find_dy,
        oblique_at_time_rules(),
    )
    context = ExerciseContext(scenario_id="oblique_at_time", body_count=1, phase_count=2)

    result = match_submission_to_path_tree(
        "vy = v*sin(theta)\nfoo = bar",
        context,
        path_tree,
    )

    assert result.matched is False
    assert result.match_kind == "unrecognized"
    assert result.expanded_variant_ids == ("proj_decomp_y_p0",)
    assert result.reference_path_signature.startswith("proj_decomp_y_p0")
    assert result.matched_canonical_prefix_length == 1
    assert result.first_problematic_step_index == 2
    assert result.unrecognized_step_indexes == (2,)
    assert tuple(step.status for step in result.step_feedback) == ("matched", "unrecognized")


def test_submission_matcher_reports_diverged_line_against_reference_path():
    path_tree = discover_paths(
        oblique_at_time_find_dy,
        oblique_at_time_rules(),
    )
    context = ExerciseContext(scenario_id="oblique_at_time", body_count=1, phase_count=2)

    result = match_submission_to_path_tree(
        "vy = v*sin(theta)\nv = sqrt(vx^2 + vy^2)",
        context,
        path_tree,
    )

    assert result.matched is False
    assert result.match_kind == "no_match"
    assert result.reference_path_signature.startswith("proj_decomp_y_p0")
    assert result.matched_canonical_prefix_length == 1
    assert result.first_problematic_step_index == 2
    assert tuple(step.status for step in result.step_feedback) == ("matched", "diverged")
    assert result.step_feedback[1].canonical_variant_ids == ("proj_vmag_comp_p1",)


def test_submission_matcher_stops_marking_later_lines_as_matched_after_divergence():
    path_tree = discover_paths(
        oblique_at_time_find_dy,
        oblique_at_time_rules(),
    )
    context = ExerciseContext(scenario_id="oblique_at_time", body_count=1, phase_count=2)

    result = match_submission_to_path_tree(
        "v = sqrt(vx^2 + vy^2)\nvy = v*sin(theta)",
        context,
        path_tree,
    )

    assert result.matched is False
    assert result.match_kind == "no_match"
    assert result.matched_canonical_prefix_length == 0
    assert result.first_problematic_step_index == 1
    assert tuple(step.status for step in result.step_feedback) == (
        "diverged",
        "after_divergence",
    )


def test_submission_matcher_accepts_horizontal_launch_prefix_that_starts_with_vy0_zero():
    path_tree = discover_paths(
        horizontal_launch_find_dt,
        horizontal_launch_rules(),
    )
    context = ExerciseContext(scenario_id="horizontal_launch", body_count=1, phase_count=2)

    result = match_submission_to_path_tree(
        "vy0 = 0",
        context,
        path_tree,
    )

    assert result.matched is True
    assert result.match_kind == "prefix"
    assert result.expanded_variant_ids == ("hlaunch_constraint_vy0_zero_p0",)
    assert result.matched_canonical_prefix_length == 1
    assert result.first_problematic_step_index is None
    assert result.step_feedback[0].status == "matched"


def test_submission_matcher_keeps_horizontal_launch_velocity_relation_as_prefix_until_ground_y_link_steps_are_present():
    path_tree = discover_paths(
        horizontal_launch_find_dt,
        horizontal_launch_rules(),
    )
    context = ExerciseContext(scenario_id="horizontal_launch", body_count=1, phase_count=2)

    result = match_submission_to_path_tree(
        "vy0 = 0\ngt = v0 - v",
        context,
        path_tree,
    )

    # This is intentionally only a prefix: the student proves vy0=0 and the
    # free-flight ay=-g relation, but the fixture's dt goal is reached only
    # after the ground-y checkpoint and y-link displacement steps.
    assert result.matched is True
    assert result.match_kind == "prefix"
    assert result.expanded_variant_ids == (
        "hlaunch_constraint_vy0_zero_p0",
        "hlaunch_constraint_ay_free_flight_p0_p1",
    )
    assert result.matched_canonical_prefix_length == 2
    assert result.first_problematic_step_index is None
    assert result.reference_path_signature == (
        "hlaunch_constraint_vy0_zero_p0 -> "
        "hlaunch_constraint_ay_free_flight_p0_p1 -> "
        "hlaunch_constraint_y_ground_p1 -> "
        "y_link_solve_d_p0_p1 -> "
        "proj_disp_update_y_solve_dt_p0_p1"
    )
    assert tuple(step.teacher_variant_ids for step in result.step_feedback) == (
        ("hlaunch_constraint_vy0_zero_p0",),
        ("hlaunch_constraint_ay_free_flight_p0_p1",),
    )


def test_submission_matcher_accepts_relation_level_1d_velocity_form_for_final_velocity_goal():
    path_tree = discover_paths(
        simple_velocity_find_vx,
        kinematics_1d_const_accel_rules(),
    )
    context = ExerciseContext(scenario_id="kinematics_1d_const_accel", body_count=1, phase_count=2)

    result = match_submission_to_path_tree(
        "at = v - v0",
        context,
        path_tree,
    )

    assert result.matched is True
    assert result.match_kind == "exact"
    assert result.expanded_variant_ids == ("kin_vel_x_relation",)
    assert result.reference_path_signature == "kin_vel_x_solve_vx_p1"
    assert result.step_feedback[0].status == "matched"
    assert result.step_feedback[0].teacher_variant_ids == ("kin_vel_x_solve_vx_p1",)


def test_submission_matcher_accepts_relation_level_1d_velocity_form_for_time_goal():
    path_tree = discover_paths(
        stopping_time_find_dt,
        kinematics_1d_const_accel_rules(),
    )
    context = ExerciseContext(scenario_id="kinematics_1d_const_accel", body_count=1, phase_count=2)

    result = match_submission_to_path_tree(
        "v - v0 = at",
        context,
        path_tree,
    )

    assert result.matched is True
    assert result.match_kind == "exact"
    assert result.expanded_variant_ids == ("kin_vel_x_relation",)
    assert result.reference_path_signature == "kin_vel_x_solve_dt_p0_p1"
    assert result.step_feedback[0].status == "matched"
    assert result.step_feedback[0].teacher_variant_ids == ("kin_vel_x_solve_dt_p0_p1",)


def test_submission_matcher_keeps_base_and_effective_variant_when_support_lines_show_a_real_solve_trail():
    path_tree = discover_paths(
        find_acceleration_from_velocity_change,
        kinematics_1d_const_accel_rules(),
    )
    context = ExerciseContext(scenario_id="kinematics_1d_const_accel", body_count=1, phase_count=2)

    result = match_submission_to_path_tree(
        "vx = vx0 + ax*t\n30 = 10 + a*5\na = 4",
        context,
        path_tree,
    )

    assert result.matched is True
    assert result.match_kind == "exact"
    assert result.expanded_variant_ids == ("kin_vel_x_solve_ax_p0_p1",)
    assert result.reference_path_signature == "kin_vel_x_solve_ax_p0_p1"
    assert tuple(step.status for step in result.step_feedback) == ("matched", "supporting", "supporting")
    assert result.step_feedback[0].variant_id == "kin_vel_x_solve_vx_p1"
    assert result.step_feedback[0].effective_variant_id == "kin_vel_x_solve_ax_p0_p1"
    assert result.step_feedback[0].effective_produces == "ax_p0_p1_b1"
    assert result.step_feedback[0].teacher_variant_ids == ("kin_vel_x_solve_ax_p0_p1",)
    assert result.step_feedback[1].linked_to_step_index == 1
    assert result.step_feedback[2].linked_to_step_index == 1


def test_submission_matcher_accepts_recognized_same_family_solve_line_as_supporting_trail():
    path_tree = discover_paths(
        find_acceleration_from_velocity_change,
        kinematics_1d_const_accel_rules(),
    )
    context = ExerciseContext(scenario_id="kinematics_1d_const_accel", body_count=1, phase_count=2)

    result = match_submission_to_path_tree(
        "vx = vx0 + ax*t\na = (v-v0)/t",
        context,
        path_tree,
    )

    assert result.matched is True
    assert result.match_kind == "exact"
    assert result.expanded_variant_ids == ("kin_vel_x_solve_ax_p0_p1",)
    assert tuple(step.status for step in result.step_feedback) == ("matched", "supporting")
    assert result.step_feedback[0].variant_id == "kin_vel_x_solve_vx_p1"
    assert result.step_feedback[0].effective_variant_id == "kin_vel_x_solve_ax_p0_p1"
    assert result.step_feedback[0].teacher_variant_ids == ("kin_vel_x_solve_ax_p0_p1",)
    assert result.step_feedback[1].recognized is True
    assert result.step_feedback[1].linked_to_step_index == 1


def test_submission_matcher_does_not_let_later_relation_form_hijack_an_already_solved_target():
    path_tree = discover_paths(
        find_acceleration_from_velocity_change,
        kinematics_1d_const_accel_rules(),
    )
    context = ExerciseContext(scenario_id="kinematics_1d_const_accel", body_count=1, phase_count=2)

    result = match_submission_to_path_tree(
        "a = (v-v0)/t\nvx = vx0 + ax*t",
        context,
        path_tree,
    )

    assert result.matched is True
    assert result.match_kind == "exact"
    assert result.expanded_variant_ids == ("kin_vel_x_solve_ax_p0_p1",)
    assert tuple(step.status for step in result.step_feedback) == ("matched", "supporting")
    assert result.step_feedback[0].variant_id == "kin_vel_x_solve_ax_p0_p1"
    assert result.step_feedback[0].effective_variant_id == "kin_vel_x_solve_ax_p0_p1"
    assert result.step_feedback[0].teacher_variant_ids == ("kin_vel_x_solve_ax_p0_p1",)
    assert result.step_feedback[1].linked_to_step_index == 1


def test_submission_matcher_does_not_promote_to_new_target_from_bare_numeric_result_only():
    path_tree = discover_paths(
        find_acceleration_from_velocity_change,
        kinematics_1d_const_accel_rules(),
    )
    context = ExerciseContext(scenario_id="kinematics_1d_const_accel", body_count=1, phase_count=2)

    result = match_submission_to_path_tree(
        "vx = vx0 + ax*t\na = 4",
        context,
        path_tree,
    )

    assert result.matched is False
    assert result.match_kind == "unrecognized"
    assert result.expanded_variant_ids == ("kin_vel_x_solve_vx_p1",)
    assert tuple(step.status for step in result.step_feedback) == ("diverged", "unrecognized")


def test_submission_matcher_keeps_incomplete_same_family_solve_trail_linked_to_diverged_anchor():
    path_tree = discover_paths(
        find_acceleration_from_velocity_change,
        kinematics_1d_const_accel_rules(),
    )
    context = ExerciseContext(scenario_id="kinematics_1d_const_accel", body_count=1, phase_count=2)

    result = match_submission_to_path_tree(
        "vx = vx0 + ax*t\n30 = 10 + a*5",
        context,
        path_tree,
    )

    assert result.matched is False
    assert result.match_kind == "no_match"
    assert tuple(step.status for step in result.step_feedback) == ("diverged", "after_divergence")
    assert result.step_feedback[1].linked_to_step_index == 1


def test_submission_matcher_accepts_vertical_relation_form_when_top_constraint_is_given_explicitly():
    path_tree = discover_paths(
        vertical_throw_to_top_find_dt,
        vertical_throw_to_top_rules(),
    )
    context = ExerciseContext(scenario_id="vertical_throw_to_top", body_count=1, phase_count=2)

    result = match_submission_to_path_tree(
        "vy = 0\ngt = vy0 - vy",
        context,
        path_tree,
    )

    assert result.matched is True
    assert result.match_kind == "exact"
    assert result.step_feedback[0].status == "matched"
    assert result.step_feedback[0].teacher_variant_ids == ("vert_constraint_top_vy_zero_p1",)
    assert result.step_feedback[1].status == "matched"
    assert result.step_feedback[1].teacher_variant_ids == (
        "vert_constraint_ay_free_flight_p0_p1",
        "proj_vel_update_y_solve_dt_p0_p1",
    )


def test_submission_matcher_accepts_vertical_displacement_relation_form_for_dy_goal():
    path_tree = discover_paths(
        vertical_throw_to_top_find_dy,
        vertical_throw_to_top_rules(),
    )
    context = ExerciseContext(scenario_id="vertical_throw_to_top", body_count=1, phase_count=2)

    result = match_submission_to_path_tree(
        "2dy = 2vy0*t - g*t^2",
        context,
        path_tree,
    )

    assert result.matched is True
    assert result.match_kind == "prefix"
    assert result.expanded_variant_ids == ("vert_constraint_ay_free_flight_p0_p1",)
    assert result.reference_path_signature.startswith("vert_constraint_ay_free_flight_p0_p1")
    assert result.step_feedback[0].status == "matched"
    assert result.step_feedback[0].teacher_variant_ids == ("vert_constraint_ay_free_flight_p0_p1",)


def test_submission_matcher_accepts_scalar_vertical_displacement_relation_after_hint_in_oblique_at_time():
    path_tree = discover_paths(
        oblique_at_time_find_dy,
        oblique_at_time_rules(),
    )
    context = ExerciseContext(scenario_id="oblique_at_time", body_count=1, phase_count=2)

    result = match_submission_to_path_tree(
        "vy = v*sin(theta)\n2dy = 2v0*t - g*t^2",
        context,
        path_tree,
    )

    assert result.matched is True
    assert result.match_kind == "exact"
    assert result.expanded_variant_ids == (
        "proj_decomp_y_p0",
        "oblique_time_constraint_ay_free_flight_p0_p1",
    )
    assert result.step_feedback[0].status == "matched"
    assert result.step_feedback[1].status == "matched"
    assert result.step_feedback[1].teacher_variant_ids == (
        "oblique_time_constraint_ay_free_flight_p0_p1",
        "proj_disp_update_y_p0_p1",
    )


def test_submission_matcher_accepts_relation_level_1d_displacement_form_for_direct_dx_goal():
    path_tree = discover_paths(
        find_dx_via_direct_displacement,
        kinematics_1d_const_accel_rules(),
    )
    context = ExerciseContext(scenario_id="kinematics_1d_const_accel", body_count=1, phase_count=2)

    result = match_submission_to_path_tree(
        "2dx = 2v0*t + a*t^2",
        context,
        path_tree,
    )

    assert result.matched is True
    assert result.match_kind == "exact"
    assert result.expanded_variant_ids == ("kin_disp_x_relation",)
    assert result.reference_path_signature == "kin_disp_x_solve_dx_p0_p1"
    assert result.step_feedback[0].status == "matched"
    assert result.step_feedback[0].teacher_variant_ids == ("kin_disp_x_solve_dx_p0_p1",)


def test_submission_matcher_does_not_treat_absolute_x_as_dx_supporting_result():
    path_tree = discover_paths(
        find_dx_via_direct_displacement,
        kinematics_1d_const_accel_rules(),
    )
    context = ExerciseContext(scenario_id="kinematics_1d_const_accel", body_count=1, phase_count=2)

    result = match_submission_to_path_tree(
        "2dx = 2v0*t + a*t^2\nx = 100",
        context,
        path_tree,
    )

    assert result.matched is False
    assert result.match_kind == "unrecognized"
    assert result.expanded_variant_ids == ("kin_disp_x_relation",)
    assert tuple(step.status for step in result.step_feedback) == ("matched", "unrecognized")


def test_submission_matcher_accepts_relation_level_1d_average_velocity_form_for_dx_goal():
    path_tree = discover_paths(
        find_dx_via_average_velocity,
        kinematics_1d_const_accel_rules(),
    )
    context = ExerciseContext(scenario_id="kinematics_1d_const_accel", body_count=1, phase_count=2)

    result = match_submission_to_path_tree(
        "2dx = (v + v0)*t",
        context,
        path_tree,
    )

    assert result.matched is True
    assert result.match_kind == "exact"
    assert result.expanded_variant_ids == ("kin_avg_x_relation",)
    assert result.reference_path_signature == "kin_avg_x_solve_dx_p0_p1"
    assert result.step_feedback[0].status == "matched"
    assert result.step_feedback[0].teacher_variant_ids == ("kin_avg_x_solve_dx_p0_p1",)


def test_submission_matcher_does_not_keep_trailing_numeric_lines_as_supporting_after_divergence():
    path_tree = discover_paths(
        horizontal_launch_find_dt,
        horizontal_launch_rules(),
    )
    context = ExerciseContext(scenario_id="horizontal_launch", body_count=1, phase_count=2)

    result = match_submission_to_path_tree(
        "vy = vy0 - g*t\nt = 2",
        context,
        path_tree,
    )

    assert result.matched is False
    assert result.match_kind == "unrecognized"
    assert tuple(step.status for step in result.step_feedback) == ("diverged", "unrecognized")


def test_submission_matcher_keeps_oblique_lower_landing_velocity_relation_as_prefix_until_ground_y_link_steps_are_present():
    path_tree = discover_paths(
        oblique_lower_landing_find_dt,
        oblique_lower_landing_rules(),
    )
    context = ExerciseContext(scenario_id="oblique_lower_landing", body_count=1, phase_count=2)

    result = match_submission_to_path_tree(
        "vy0 = v*sin(theta)\ngt = vy0 - vy",
        context,
        path_tree,
    )

    # This remains a prefix for the same semantic reason as horizontal launch:
    # the velocity relation alone does not prove the lower-landing y-ground
    # checkpoint and displacement link required to solve dt in this fixture.
    assert result.matched is True
    assert result.match_kind == "prefix"
    assert result.expanded_variant_ids == (
        "proj_decomp_y_p0",
        "lower_constraint_ay_free_flight_p0_p1",
    )
    assert result.matched_canonical_prefix_length == 2
    assert result.first_problematic_step_index is None
    assert result.reference_path_signature == (
        "proj_decomp_y_p0 -> "
        "lower_constraint_ay_free_flight_p0_p1 -> "
        "lower_constraint_y_ground_p1 -> "
        "y_link_solve_d_p0_p1 -> "
        "proj_disp_update_y_solve_dt_p0_p1"
    )
    assert tuple(step.teacher_variant_ids for step in result.step_feedback) == (
        ("proj_decomp_y_p0",),
        ("lower_constraint_ay_free_flight_p0_p1",),
    )
