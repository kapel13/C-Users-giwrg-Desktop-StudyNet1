from __future__ import annotations

from prototype.path_discovery.engine import discover_exercise_paths
from prototype.path_discovery.exercises import (
    ex_find_acceleration,
    ex_multi_goal_s,
    ex_simple_velocity,
    ex_stopping_time,
    ex_vertical_throw_with_g,
)
from prototype.path_discovery.skill_rules import get_all_skill_variants
from prototype.recognizer.alignment_integration import (
    align_student_text_to_exercise,
    align_student_text_to_path_tree,
    extract_teacher_variant_paths,
)
from prototype.recognizer.recognizer import SkillRecognizer


VARIANTS = get_all_skill_variants()


def test_extract_teacher_variant_paths_preserves_tree_order():
    tree = discover_exercise_paths(ex_vertical_throw_with_g, VARIANTS)

    teacher_variant_paths = extract_teacher_variant_paths(tree)

    assert teacher_variant_paths
    assert teacher_variant_paths[0] == ("kin_vsq_solve_s",)
    assert ("energy_kp_solve_s",) in teacher_variant_paths


def test_align_student_text_to_exercise_exact_primary_path():
    text = "\n".join((
        "v = v0 + a*t",
        "v = 20",
    ))

    bundle = align_student_text_to_exercise(
        text,
        ex_simple_velocity,
        variants=VARIANTS,
    )

    assert bundle.student_trace.variant_ids == ("kin_vel_solve_v",)
    assert bundle.alignment.status == "exact_match"
    assert bundle.alignment.best_teacher_variant_ids == ("kin_vel_solve_v",)
    assert bundle.alignment.best_teacher_path_index == 0


def test_align_student_text_to_exercise_valid_alternative_path():
    text = "\n".join((
        "s = v0^2 / (2*g)",
        "s = 20",
    ))

    bundle = align_student_text_to_exercise(
        text,
        ex_vertical_throw_with_g,
        variants=VARIANTS,
    )

    assert bundle.student_trace.variant_ids == ("energy_kp_solve_s",)
    assert bundle.alignment.status == "valid_alternative"
    assert bundle.alignment.best_teacher_variant_ids == ("energy_kp_solve_s",)
    assert bundle.alignment.best_teacher_path_index == 1


def test_align_student_text_to_exercise_missing_step():
    text = "\n".join((
        "t = (v - v0) / a",
        "t = 3",
    ))

    bundle = align_student_text_to_exercise(
        text,
        ex_multi_goal_s,
        variants=VARIANTS,
    )

    assert bundle.student_trace.variant_ids == ("kin_vel_solve_t",)
    assert bundle.alignment.status == "missing_step"
    assert bundle.alignment.best_teacher_path_index == 1
    assert bundle.alignment.expected_variant_id == "kin_disp_solve_s"
    assert bundle.alignment.missing_variant_ids == ("kin_disp_solve_s",)


def test_align_student_text_to_exercise_wrong_step():
    text = "\n".join((
        "t = (v - v0) / a",
        "t = 3",
        "s = v0^2 / (2*g)",
        "s = 45",
    ))

    bundle = align_student_text_to_exercise(
        text,
        ex_multi_goal_s,
        variants=VARIANTS,
    )

    assert bundle.student_trace.variant_ids == (
        "kin_vel_solve_t",
        "energy_kp_solve_s",
    )
    assert bundle.alignment.status == "wrong_step"
    assert bundle.alignment.best_teacher_path_index == 1
    assert bundle.alignment.expected_variant_id == "kin_disp_solve_s"
    assert bundle.alignment.actual_variant_id == "energy_kp_solve_s"


def test_align_student_text_to_path_tree_uses_existing_teacher_tree():
    recognizer = SkillRecognizer()
    tree = discover_exercise_paths(ex_simple_velocity, VARIANTS)
    text = "\n".join((
        "s = v0*t + 0.5*a*t^2",
        "s = 100",
        "v = 2*s/t - v0",
        "v = 20",
    ))

    bundle = align_student_text_to_path_tree(
        text,
        tree,
        recognizer=recognizer,
    )

    assert bundle.student_trace.variant_ids == (
        "kin_disp_solve_s",
        "kin_avg_solve_v",
    )
    assert bundle.alignment.status == "valid_alternative"
    assert bundle.alignment.best_teacher_variant_ids == (
        "kin_disp_solve_s",
        "kin_avg_solve_v",
    )


def test_align_student_text_to_exercise_valid_alternative_two_step_stopping_time_path():
    text = "\n".join((
        "s = (v^2 - v0^2) / (2*a)",
        "s = 25",
        "t = 2*s / (v0 + v)",
        "t = 5",
    ))

    bundle = align_student_text_to_exercise(
        text,
        ex_stopping_time,
        variants=VARIANTS,
    )

    assert bundle.student_trace.variant_ids == (
        "kin_vsq_solve_s",
        "kin_avg_solve_t",
    )
    assert bundle.alignment.status == "valid_alternative"
    assert bundle.alignment.best_teacher_variant_ids == (
        "kin_vsq_solve_s",
        "kin_avg_solve_t",
    )


def test_align_student_text_to_exercise_valid_alternative_mixed_regex_and_parser_path():
    text = "\n".join((
        "s = ((v0 + v) / 2) * t",
        "s = ((10 + 30) / 2) * 5",
        "s = 100",
        "a = 2*(s - v0*t) / t^2",
        "a = 2*(100 - 10*5) / 5^2",
        "a = 4",
    ))

    bundle = align_student_text_to_exercise(
        text,
        ex_find_acceleration,
        variants=VARIANTS,
    )

    assert bundle.student_trace.variant_ids == (
        "kin_avg_solve_s",
        "kin_disp_solve_a",
    )
    assert bundle.alignment.status == "valid_alternative"
    assert bundle.alignment.best_teacher_variant_ids == (
        "kin_avg_solve_s",
        "kin_disp_solve_a",
    )


def test_align_student_text_to_exercise_extra_step_after_valid_alternative_path():
    text = "\n".join((
        "s = ((v0 + v) / 2) * t",
        "s = ((10 + 30) / 2) * 5",
        "s = 100",
        "a = 2*(s - v0*t) / t^2",
        "a = 2*(100 - 10*5) / 5^2",
        "a = 4",
        "v = sqrt(v0^2 + 2*a*s)",
        "v = 30",
    ))

    bundle = align_student_text_to_exercise(
        text,
        ex_find_acceleration,
        variants=VARIANTS,
    )

    assert bundle.student_trace.variant_ids == (
        "kin_avg_solve_s",
        "kin_disp_solve_a",
        "kin_vsq_solve_v",
    )
    assert bundle.alignment.status == "extra_step"
    assert bundle.alignment.best_teacher_variant_ids == (
        "kin_avg_solve_s",
        "kin_disp_solve_a",
    )
    assert bundle.alignment.extra_variant_ids == ("kin_vsq_solve_v",)
