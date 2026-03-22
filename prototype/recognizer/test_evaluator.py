from __future__ import annotations

from prototype.path_discovery.exercises import (
    ex_find_acceleration,
    ex_simple_velocity,
    ex_vertical_throw_with_g,
)
from prototype.path_discovery.skill_rules import get_all_skill_variants
from prototype.recognizer.aligner import align_student_trace_to_teacher_paths
from prototype.recognizer.alignment_integration import align_student_text_to_exercise
from prototype.recognizer.evaluator import (
    summarize_alignment,
    summarize_alignment_bundle,
)


def test_exact_match_is_fully_correct_and_valid():
    alignment = align_student_trace_to_teacher_paths(
        ("kin_vel_solve_t", "kin_avg_solve_x"),
        (
            ("kin_vel_solve_t", "kin_avg_solve_x"),
            ("kin_vsq_solve_x",),
        ),
    )

    summary = summarize_alignment(alignment)

    assert summary.status == "valid_alternative"
    assert summary.is_fully_correct is True
    assert summary.is_valid_method is True


def test_exact_shortest_non_primary_path_is_still_fully_correct_and_valid():
    alignment = align_student_trace_to_teacher_paths(
        ("kin_vsq_solve_x",),
        (
            ("kin_vel_solve_t", "kin_avg_solve_x"),
            ("kin_vsq_solve_x",),
        ),
    )

    summary = summarize_alignment(alignment)

    assert summary.status == "exact_match"
    assert summary.is_fully_correct is True
    assert summary.is_valid_method is True


def test_exact_longer_path_is_valid_alternative_and_valid():
    alignment = align_student_trace_to_teacher_paths(
        ("kin_vel_solve_t", "kin_avg_solve_x"),
        (
            ("kin_vsq_solve_x",),
            ("kin_vel_solve_t", "kin_avg_solve_x"),
        ),
    )

    summary = summarize_alignment(alignment)

    assert summary.status == "valid_alternative"
    assert summary.is_fully_correct is True
    assert summary.is_valid_method is True


def test_missing_step_is_not_fully_correct_but_valid():
    alignment = align_student_trace_to_teacher_paths(
        ("kin_vel_solve_t",),
        (
            ("kin_vel_solve_t", "kin_avg_solve_x"),
        ),
    )

    summary = summarize_alignment(alignment)

    assert summary.status == "missing_step"
    assert summary.is_fully_correct is False
    assert summary.is_valid_method is True
    assert summary.missing_variant_ids == ("kin_avg_solve_x",)


def test_extra_step_is_not_fully_correct_but_valid():
    alignment = align_student_trace_to_teacher_paths(
        ("kin_vel_solve_t", "kin_avg_solve_x", "energy_kp_solve_h"),
        (
            ("kin_vel_solve_t", "kin_avg_solve_x"),
        ),
    )

    summary = summarize_alignment(alignment)

    assert summary.status == "extra_step"
    assert summary.is_fully_correct is False
    assert summary.is_valid_method is True
    assert summary.extra_variant_ids == ("energy_kp_solve_h",)


def test_wrong_step_is_not_fully_correct_and_invalid():
    alignment = align_student_trace_to_teacher_paths(
        ("kin_vel_solve_t", "kin_disp_solve_x"),
        (
            ("kin_vel_solve_t", "kin_avg_solve_x"),
        ),
    )

    summary = summarize_alignment(alignment)

    assert summary.status == "wrong_step"
    assert summary.is_fully_correct is False
    assert summary.is_valid_method is False
    assert summary.expected_variant_id == "kin_avg_solve_x"
    assert summary.actual_variant_id == "kin_disp_solve_x"


def test_no_valid_alignment_is_not_fully_correct_and_invalid():
    alignment = align_student_trace_to_teacher_paths(
        ("kin_vel_solve_t",),
        (),
    )

    summary = summarize_alignment(alignment)

    assert summary.status == "no_valid_alignment"
    assert summary.is_fully_correct is False
    assert summary.is_valid_method is False
    assert summary.notes == ("no teacher paths available",)


def test_status_distinction_between_exact_and_valid_alternative_is_preserved():
    exact_alignment = align_student_trace_to_teacher_paths(
        ("kin_vsq_solve_x",),
        (
            ("kin_vel_solve_t", "kin_avg_solve_x"),
            ("kin_vsq_solve_x",),
        ),
    )
    alt_alignment = align_student_trace_to_teacher_paths(
        ("kin_vel_solve_t", "kin_avg_solve_x"),
        (
            ("kin_vsq_solve_x",),
            ("kin_vel_solve_t", "kin_avg_solve_x"),
        ),
    )

    exact_summary = summarize_alignment(exact_alignment)
    alt_summary = summarize_alignment(alt_alignment)

    assert exact_summary.status == "exact_match"
    assert alt_summary.status == "valid_alternative"
    assert exact_summary.is_fully_correct is True
    assert alt_summary.is_fully_correct is True


def test_summarize_alignment_bundle_preserves_policy_and_carries_trace_notes():
    bundle = align_student_text_to_exercise(
        "\n".join((
            "h = v0^2 / (2*g)",
            "h = 20",
        )),
        ex_vertical_throw_with_g,
        variants=get_all_skill_variants(),
    )

    summary = summarize_alignment_bundle(bundle)

    assert summary.status == "exact_match"
    assert summary.alignment_status == "exact_match"
    assert summary.is_fully_correct is True
    assert summary.is_valid_method is True
    assert summary.student_variant_ids == ("energy_kp_solve_h",)
    assert summary.teacher_variant_ids == ("energy_kp_solve_h",)
    assert summary.student_goal_value == 20.0
    assert summary.teacher_goal_value == 20.0
    assert summary.numeric_result_matches_expected is True


def test_summarize_alignment_bundle_valid_alternative_mixed_path_is_fully_correct():
    bundle = align_student_text_to_exercise(
        "\n".join((
            "s = ((v0 + v) / 2) * t",
            "s = ((10 + 30) / 2) * 5",
            "s = 100",
            "a = 2*(s - v0*t) / t^2",
            "a = 2*(100 - 10*5) / 5^2",
            "a = 4",
        )),
        ex_find_acceleration,
        variants=get_all_skill_variants(),
    )

    summary = summarize_alignment_bundle(bundle)

    assert summary.status == "valid_alternative"
    assert summary.alignment_status == "valid_alternative"
    assert summary.is_fully_correct is True
    assert summary.is_valid_method is True
    assert summary.student_variant_ids == (
            "kin_avg_solve_x",
        "kin_disp_solve_a",
    )


def test_summarize_alignment_bundle_extra_step_after_valid_path_is_not_fully_correct():
    bundle = align_student_text_to_exercise(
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
        ex_find_acceleration,
        variants=get_all_skill_variants(),
    )

    summary = summarize_alignment_bundle(bundle)

    assert summary.status == "extra_step"
    assert summary.alignment_status == "extra_step"
    assert summary.is_fully_correct is False
    assert summary.is_valid_method is True
    assert summary.extra_variant_ids == ("kin_vsq_solve_vx",)


def test_summarize_alignment_bundle_exact_method_wrong_numeric_result_is_not_fully_correct():
    bundle = align_student_text_to_exercise(
        "\n".join((
            "v = v0 + a*t",
            "v = 14",
        )),
        ex_simple_velocity,
        variants=get_all_skill_variants(),
    )

    summary = summarize_alignment_bundle(bundle)

    assert summary.status == "exact_match"
    assert summary.alignment_status == "exact_match"
    assert summary.is_valid_method is True
    assert summary.is_fully_correct is False
    assert summary.student_goal_value == 14.0
    assert summary.teacher_goal_value == 20.0
    assert summary.numeric_result_matches_expected is False


def test_summarize_alignment_bundle_substantive_unknown_lines_degrade_exact_match():
    bundle = align_student_text_to_exercise(
        "\n".join((
            "f = m*a",
            "f = 2*2",
            "f = 4",
            "v = v0 + a*t",
            "v = 20",
        )),
        ex_simple_velocity,
        variants=get_all_skill_variants(),
    )

    summary = summarize_alignment_bundle(bundle)

    assert summary.alignment_status == "exact_match"
    assert summary.status == "extra_step"
    assert summary.is_valid_method is True
    assert summary.is_fully_correct is False
    assert summary.substantive_unknown_line_nos == (1, 2, 3)

