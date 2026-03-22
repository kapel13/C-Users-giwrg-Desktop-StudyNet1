from __future__ import annotations

from prototype.path_discovery.exercises import (
    ex_find_acceleration,
    ex_multi_goal_s,
    ex_simple_velocity,
    ex_stopping_time,
    ex_vertical_throw_with_g,
)
from prototype.path_discovery.skill_rules import get_all_skill_variants
from prototype.recognizer.analysis_bundle import analyze_attempt


VARIANTS = get_all_skill_variants()


def test_analyze_attempt_exact_match_exercise_bundle():
    analysis = analyze_attempt(
        ex_simple_velocity,
        "\n".join((
            "v = v0 + a*t",
            "v = 20",
        )),
        variants=VARIANTS,
    )

    assert analysis.exercise_id == ex_simple_velocity.id
    assert analysis.exercise_title == ex_simple_velocity.title
    assert analysis.teacher_path_tree.goal == "vx"
    assert analysis.teacher_variant_paths == tuple(
        tuple(path.variant_chain) for path in analysis.teacher_path_tree.paths
    )
    assert analysis.recognition_result.variant_chain == ["kin_vel_solve_vx"]
    assert len(analysis.formula_blocks) == 1
    assert analysis.student_trace.variant_ids == ("kin_vel_solve_vx",)
    assert analysis.alignment_result.status == "exact_match"
    assert analysis.evaluation_summary.status == "exact_match"
    assert analysis.evaluation_summary.alignment_status == analysis.alignment_result.status
    assert analysis.evaluation_summary.student_variant_ids == analysis.student_trace.variant_ids
    assert analysis.evaluation_summary.student_goal_value == 20.0
    assert analysis.evaluation_summary.teacher_goal_value == 20.0
    assert analysis.evaluation_summary.numeric_result_matches_expected is True


def test_analyze_attempt_valid_alternative_exercise_bundle():
    analysis = analyze_attempt(
        ex_vertical_throw_with_g,
        "\n".join((
            "h = v0^2 / (2*g)",
            "h = 20",
        )),
        variants=VARIANTS,
    )

    assert analysis.teacher_variant_paths == tuple(
        tuple(path.variant_chain) for path in analysis.teacher_path_tree.paths
    )
    assert analysis.recognition_result.variant_chain == ["energy_kp_solve_h"]
    assert len(analysis.formula_blocks) == 1
    assert analysis.student_trace.variant_ids == ("energy_kp_solve_h",)
    assert analysis.alignment_result.status == "exact_match"
    assert analysis.evaluation_summary.status == "exact_match"
    assert analysis.evaluation_summary.alignment_status == "exact_match"
    assert analysis.evaluation_summary.is_fully_correct is True
    assert analysis.evaluation_summary.student_variant_ids == analysis.student_trace.variant_ids


def test_analyze_attempt_missing_step_exercise_bundle():
    analysis = analyze_attempt(
        ex_multi_goal_s,
        "\n".join((
            "t = (vy0 - vy) / g",
            "t = 3",
        )),
        variants=VARIANTS,
    )

    assert analysis.teacher_variant_paths == tuple(
        tuple(path.variant_chain) for path in analysis.teacher_path_tree.paths
    )
    assert analysis.recognition_result.variant_chain == ["kin_vel_y_solve_t"]
    assert len(analysis.formula_blocks) == 1
    assert analysis.student_trace.variant_ids == ("kin_vel_y_solve_t",)
    assert analysis.alignment_result.status == "missing_step"
    assert analysis.evaluation_summary.status == "missing_step"
    assert analysis.evaluation_summary.alignment_status == "missing_step"
    assert analysis.evaluation_summary.student_variant_ids == analysis.student_trace.variant_ids
    assert analysis.evaluation_summary.missing_variant_ids


def test_analyze_attempt_exact_match_parser_assisted_swapped_formula_bundle():
    analysis = analyze_attempt(
        ex_simple_velocity,
        "\n".join((
            "v0 + a*t = v",
            "v = 20",
        )),
        variants=VARIANTS,
    )

    assert analysis.recognition_result.variant_chain == ["kin_vel_solve_vx"]
    assert len(analysis.formula_blocks) == 1
    assert analysis.student_trace.variant_ids == ("kin_vel_solve_vx",)
    assert analysis.alignment_result.status == "exact_match"
    assert analysis.evaluation_summary.status == "exact_match"
    assert analysis.evaluation_summary.alignment_status == "exact_match"
    assert analysis.evaluation_summary.is_fully_correct is True


def test_analyze_attempt_same_family_rewrite_collapses_to_one_exact_step():
    analysis = analyze_attempt(
        ex_find_acceleration,
        "\n".join((
            "v0 + a*t = v",
            "a = (v - v0) / t",
            "a = (30 - 10) / 5",
            "a = 4",
        )),
        variants=VARIANTS,
    )

    assert analysis.recognition_result.variant_chain == [
        "kin_vel_solve_vx",
        "kin_vel_solve_a",
    ]
    assert len(analysis.formula_blocks) == 1
    assert analysis.formula_blocks[0].effective_variant_id == "kin_vel_solve_a"
    assert analysis.student_trace.variant_ids == ("kin_vel_solve_a",)
    assert analysis.alignment_result.status == "exact_match"
    assert analysis.evaluation_summary.status == "exact_match"
    assert analysis.evaluation_summary.alignment_status == "exact_match"


def test_analyze_attempt_valid_alternative_two_step_bundle():
    analysis = analyze_attempt(
        ex_stopping_time,
        "\n".join((
            "s = (v^2 - v0^2) / (2*a)",
            "s = 25",
            "t = 2*s / (v0 + v)",
            "t = 5",
        )),
        variants=VARIANTS,
    )

    assert analysis.student_trace.variant_ids == (
        "kin_vsq_solve_x",
        "kin_avg_solve_t",
    )
    assert analysis.alignment_result.status == "valid_alternative"
    assert analysis.evaluation_summary.status == "valid_alternative"
    assert analysis.evaluation_summary.alignment_status == "valid_alternative"
    assert analysis.evaluation_summary.is_fully_correct is True


def test_analyze_attempt_valid_alternative_mixed_regex_and_parser_bundle():
    analysis = analyze_attempt(
        ex_find_acceleration,
        "\n".join((
            "s = ((v0 + v) / 2) * t",
            "s = ((10 + 30) / 2) * 5",
            "s = 100",
            "a = 2*(s - v0*t) / t^2",
            "a = 2*(100 - 10*5) / 5^2",
            "a = 4",
        )),
        variants=VARIANTS,
    )

    assert analysis.student_trace.variant_ids == (
        "kin_avg_solve_x",
        "kin_disp_solve_a",
    )
    assert len(analysis.formula_blocks) == 2
    assert analysis.alignment_result.status == "valid_alternative"
    assert analysis.evaluation_summary.status == "valid_alternative"
    assert analysis.evaluation_summary.alignment_status == "valid_alternative"
    assert analysis.evaluation_summary.is_fully_correct is True


def test_analyze_attempt_extra_step_after_valid_path_bundle():
    analysis = analyze_attempt(
        ex_find_acceleration,
        "\n".join((
            "s = ((v0 + v) / 2) * t",
            "s = ((10 + 30) / 2) * 5",
            "s = 100",
            "a = 2*(s - v0*t) / t^2",
            "a = 2*(100 - 10*5) / 5^2",
            "a = 4",
            "v = sqrt(v0^2 + 2*a*s)",
            "v = 30",
        )),
        variants=VARIANTS,
    )

    assert analysis.student_trace.variant_ids == (
        "kin_avg_solve_x",
        "kin_disp_solve_a",
        "kin_vsq_solve_vx",
    )
    assert analysis.alignment_result.status == "extra_step"
    assert analysis.evaluation_summary.status == "extra_step"
    assert analysis.evaluation_summary.alignment_status == "extra_step"
    assert analysis.evaluation_summary.is_fully_correct is False
    assert analysis.evaluation_summary.is_valid_method is True
    assert analysis.evaluation_summary.extra_variant_ids == ("kin_vsq_solve_vx",)


def test_analyze_attempt_exact_method_wrong_numeric_result_is_not_fully_correct():
    analysis = analyze_attempt(
        ex_simple_velocity,
        "\n".join((
            "v = v0 + a*t",
            "v = 14",
        )),
        variants=VARIANTS,
    )

    assert analysis.alignment_result.status == "exact_match"
    assert analysis.evaluation_summary.status == "exact_match"
    assert analysis.evaluation_summary.alignment_status == "exact_match"
    assert analysis.evaluation_summary.is_valid_method is True
    assert analysis.evaluation_summary.is_fully_correct is False
    assert analysis.evaluation_summary.student_goal_value == 14.0
    assert analysis.evaluation_summary.teacher_goal_value == 20.0
    assert analysis.evaluation_summary.numeric_result_matches_expected is False


def test_analyze_attempt_substantive_unknown_lines_degrade_exact_match():
    analysis = analyze_attempt(
        ex_simple_velocity,
        "\n".join((
            "f = m*a",
            "f = 2*2",
            "f = 4",
            "v = v0 + a*t",
            "v = 20",
        )),
        variants=VARIANTS,
    )

    assert analysis.alignment_result.status == "exact_match"
    assert analysis.evaluation_summary.alignment_status == "exact_match"
    assert analysis.evaluation_summary.status == "extra_step"
    assert analysis.evaluation_summary.is_valid_method is True
    assert analysis.evaluation_summary.is_fully_correct is False
    assert analysis.evaluation_summary.substantive_unknown_line_nos == (1, 2, 3)

