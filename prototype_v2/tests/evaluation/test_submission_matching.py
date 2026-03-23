"""Focused tests for the first prototype_v2 submission matcher slice."""

from __future__ import annotations

from prototype_v2.exercise.fixtures.physics_horizontal_launch import (
    horizontal_launch_find_dt,
)
from prototype_v2.exercise.fixtures.physics_projectile import (
    projectile_find_dy_from_launch_and_time,
)
from prototype_v2.path_discovery.engine.discovery_engine import discover_paths
from prototype_v2.shared_kernel.contracts.exercise_context import ExerciseContext
from prototype_v2.submission_evaluation.engine.matching_engine import (
    match_submission_to_path_tree,
)
from prototype_v2.subject_modules.physics.domain.skill_rules import (
    horizontal_launch_rules,
    projectile_same_level_rules,
)


def test_submission_matcher_accepts_hidden_subpath_expansion_as_exact_match():
    path_tree = discover_paths(
        projectile_find_dy_from_launch_and_time,
        projectile_same_level_rules(),
    )
    context = ExerciseContext(scenario_id="projectile_same_level", body_count=1, phase_count=3)

    result = match_submission_to_path_tree(
        "vy = v*sin(theta)\ndy = vy0*t - 0.5*g*t^2",
        context,
        path_tree,
    )

    assert result.matched is True
    assert result.match_kind == "exact"
    assert result.expanded_variant_ids == (
        "proj_decomp_y_p0",
        "proj_constraint_ay_free_flight_p0_p2",
        "proj_disp_update_y_p0_p2",
    )
    assert result.reference_path_signature == result.matched_path_signature
    assert result.matched_canonical_prefix_length == 3
    assert result.first_problematic_step_index is None
    assert result.matched_path_signature == (
        "proj_decomp_y_p0 -> proj_constraint_ay_free_flight_p0_p2"
        " -> proj_disp_update_y_p0_p2"
    )
    assert tuple(step.status for step in result.step_feedback) == ("matched", "matched")
    assert result.step_feedback[0].teacher_span_start == 0
    assert result.step_feedback[0].teacher_span_end == 0
    assert result.step_feedback[1].teacher_span_start == 1
    assert result.step_feedback[1].teacher_span_end == 2


def test_submission_matcher_can_report_prefix_match_for_partial_student_solution():
    path_tree = discover_paths(
        projectile_find_dy_from_launch_and_time,
        projectile_same_level_rules(),
    )
    context = ExerciseContext(scenario_id="projectile_same_level", body_count=1, phase_count=3)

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
        projectile_find_dy_from_launch_and_time,
        projectile_same_level_rules(),
    )
    context = ExerciseContext(scenario_id="projectile_same_level", body_count=1, phase_count=3)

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
        projectile_find_dy_from_launch_and_time,
        projectile_same_level_rules(),
    )
    context = ExerciseContext(scenario_id="projectile_same_level", body_count=1, phase_count=3)

    result = match_submission_to_path_tree(
        "vy = v*sin(theta)\nfny = m*ay",
        context,
        path_tree,
    )

    assert result.matched is False
    assert result.match_kind == "no_match"
    assert result.reference_path_signature.startswith("proj_decomp_y_p0")
    assert result.matched_canonical_prefix_length == 1
    assert result.first_problematic_step_index == 2
    assert tuple(step.status for step in result.step_feedback) == ("matched", "diverged")
    assert result.step_feedback[1].canonical_variant_ids == ("newton_y_solve_fn_p0_p2",)


def test_submission_matcher_stops_marking_later_lines_as_matched_after_divergence():
    path_tree = discover_paths(
        projectile_find_dy_from_launch_and_time,
        projectile_same_level_rules(),
    )
    context = ExerciseContext(scenario_id="projectile_same_level", body_count=1, phase_count=3)

    result = match_submission_to_path_tree(
        "fny = m*ay\nvy = v*sin(theta)",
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
