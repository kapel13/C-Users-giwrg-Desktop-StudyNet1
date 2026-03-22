from __future__ import annotations

from prototype.recognizer.aligner import (
    align_student_trace_to_teacher_paths,
    build_alignment_candidate,
)


TEACHER_PATHS = (
    ("kin_vel_solve_t", "kin_avg_solve_x"),
    ("kin_vsq_solve_x",),
)


def test_build_alignment_candidate_exact_match():
    candidate = build_alignment_candidate(
        ("kin_vel_solve_t", "kin_avg_solve_x"),
        ("kin_vel_solve_t", "kin_avg_solve_x"),
        teacher_path_index=0,
    )

    assert candidate.is_exact is True
    assert candidate.matched_prefix_len == 2
    assert candidate.first_mismatch_index is None
    assert candidate.expected_variant_id is None
    assert candidate.actual_variant_id is None
    assert candidate.missing_variant_ids == ()
    assert candidate.extra_variant_ids == ()


def test_align_student_trace_exact_primary_path():
    result = align_student_trace_to_teacher_paths(
        ("kin_vel_solve_t", "kin_avg_solve_x"),
        TEACHER_PATHS,
    )

    assert result.status == "valid_alternative"
    assert result.best_teacher_path_index == 0
    assert result.matched_prefix_len == 2
    assert result.best_teacher_variant_ids == (
        "kin_vel_solve_t",
        "kin_avg_solve_x",
    )


def test_align_student_trace_exact_non_primary_shortest_path_is_exact_match():
    result = align_student_trace_to_teacher_paths(
        ("kin_vsq_solve_x",),
        TEACHER_PATHS,
    )

    assert result.status == "exact_match"
    assert result.best_teacher_path_index == 1
    assert result.best_teacher_variant_ids == ("kin_vsq_solve_x",)


def test_align_student_trace_exact_longer_path_is_valid_alternative():
    result = align_student_trace_to_teacher_paths(
        ("kin_vel_solve_t", "kin_avg_solve_x"),
        (
            ("kin_vsq_solve_x",),
            ("kin_vel_solve_t", "kin_avg_solve_x"),
        ),
    )

    assert result.status == "valid_alternative"
    assert result.best_teacher_path_index == 1
    assert result.best_teacher_variant_ids == (
        "kin_vel_solve_t",
        "kin_avg_solve_x",
    )


def test_align_student_trace_missing_final_step():
    result = align_student_trace_to_teacher_paths(
        ("kin_vel_solve_t",),
        TEACHER_PATHS,
    )

    assert result.status == "missing_step"
    assert result.best_teacher_path_index == 0
    assert result.matched_prefix_len == 1
    assert result.first_mismatch_index == 1
    assert result.expected_variant_id == "kin_avg_solve_x"
    assert result.actual_variant_id is None
    assert result.missing_variant_ids == ("kin_avg_solve_x",)
    assert result.extra_variant_ids == ()


def test_align_student_trace_extra_final_step():
    result = align_student_trace_to_teacher_paths(
        ("kin_vel_solve_t", "kin_avg_solve_x", "energy_kp_solve_h"),
        TEACHER_PATHS,
    )

    assert result.status == "extra_step"
    assert result.best_teacher_path_index == 0
    assert result.matched_prefix_len == 2
    assert result.first_mismatch_index == 2
    assert result.expected_variant_id is None
    assert result.actual_variant_id == "energy_kp_solve_h"
    assert result.extra_variant_ids == ("energy_kp_solve_h",)


def test_align_student_trace_wrong_middle_step():
    result = align_student_trace_to_teacher_paths(
        ("kin_vel_solve_t", "kin_disp_solve_x"),
        TEACHER_PATHS,
    )

    assert result.status == "wrong_step"
    assert result.best_teacher_path_index == 0
    assert result.matched_prefix_len == 1
    assert result.first_mismatch_index == 1
    assert result.expected_variant_id == "kin_avg_solve_x"
    assert result.actual_variant_id == "kin_disp_solve_x"
    assert result.missing_variant_ids == ("kin_avg_solve_x",)
    assert result.extra_variant_ids == ("kin_disp_solve_x",)


def test_align_student_trace_empty_teacher_paths_is_no_valid_alignment():
    result = align_student_trace_to_teacher_paths(
        ("kin_vel_solve_t",),
        (),
    )

    assert result.status == "no_valid_alignment"
    assert result.best_teacher_variant_ids == ()
    assert result.best_teacher_path_index is None
    assert result.notes == ("no teacher paths available",)


def test_align_student_trace_empty_student_is_missing_first_step():
    result = align_student_trace_to_teacher_paths(
        (),
        TEACHER_PATHS,
    )

    assert result.status == "missing_step"
    assert result.best_teacher_path_index == 1
    assert result.matched_prefix_len == 0
    assert result.first_mismatch_index == 0
    assert result.expected_variant_id == "kin_vsq_solve_x"
    assert result.actual_variant_id is None


def test_align_student_trace_tie_breaking_is_deterministic():
    teacher_paths = (
        ("kin_vel_solve_t", "kin_avg_solve_x"),
        ("kin_vel_solve_t", "kin_vsq_solve_x"),
    )

    result = align_student_trace_to_teacher_paths(
        ("kin_vel_solve_t", "energy_kp_solve_h"),
        teacher_paths,
    )

    assert result.status == "wrong_step"
    assert result.best_teacher_path_index == 0
    assert result.expected_variant_id == "kin_avg_solve_x"
    assert result.actual_variant_id == "energy_kp_solve_h"

