"""Application contract tests for teacher path generation."""

from __future__ import annotations

from prototype_v2.exercise.domain.exercise import ExerciseDefinition
from prototype_v2.exercise.fixtures import get_fixture_exercise
from prototype_v2.path_discovery.application.dto import (
    TeacherPathGenerationOutcomeCode,
    TeacherPathGenerationResult,
    TeacherPathPreparationStatus,
)
from prototype_v2.path_discovery.application.use_cases.generate_teacher_paths import (
    generate_teacher_paths,
)
from prototype_v2.subject_modules.physics.domain.quantities import gravity, segment, state


def test_generate_teacher_paths_returns_ready_result_with_paths():
    exercise = get_fixture_exercise("simple_velocity_find_vx")

    result = generate_teacher_paths(exercise)

    assert isinstance(result, TeacherPathGenerationResult)
    assert result.contract_version == "teacher_path_generation.v1"
    assert result.outcome_code is TeacherPathGenerationOutcomeCode.READY
    assert result.path_preparation_status is TeacherPathPreparationStatus.READY
    assert result.path_count > 0
    assert result.has_paths is True
    assert result.is_usable is True
    assert result.requires_review is False
    assert len(result.path_previews) == result.path_count
    assert result.path_previews[0].index == 1
    assert result.path_previews[0].step_count > 0
    assert result.path_tree is not None


def test_generate_teacher_paths_exposes_stable_dto_shape():
    exercise = get_fixture_exercise("simple_velocity_find_vx")

    result = generate_teacher_paths(exercise)

    assert result.max_paths == 80
    assert isinstance(result.issues, tuple)
    assert isinstance(result.path_previews, tuple)
    assert result.path_tree is not None


def test_generate_teacher_paths_returns_guarded_result_when_no_paths_are_found():
    no_path_exercise = ExerciseDefinition(
        id="no_path_velocity_goal",
        title="No reachable teacher path",
        scenario_id="kinematics_1d_const_accel",
        givens={
            state("vx", "p0", 1): 10.0,
            segment("dt", "p0", "p1", 1): 5.0,
        },
        goal=segment("dx", "p0", "p1", 1),
        allowed_rule_families=("kinematics.velocity_x",),
    )

    result = generate_teacher_paths(no_path_exercise)

    assert result.outcome_code is TeacherPathGenerationOutcomeCode.GUARDED
    assert result.has_paths is False
    assert result.path_count == 0
    assert result.is_usable is False
    assert result.requires_review is True
    assert any(issue.code == "no_paths_generated" for issue in result.issues)


def test_generate_teacher_paths_surfaces_capped_generation_as_weak():
    exercise = get_fixture_exercise("same_level_projectile_find_time")

    result = generate_teacher_paths(exercise, max_paths=1)

    assert result.outcome_code is TeacherPathGenerationOutcomeCode.WEAK
    assert result.has_paths is True
    assert result.was_capped is True
    assert result.max_paths == 1
    assert result.path_count == 1
    assert result.requires_review is True
    assert any(issue.code == "path_limit_hit" for issue in result.issues)


def test_generate_teacher_paths_returns_guarded_when_input_is_not_safe():
    result = generate_teacher_paths(
        None,
        path_preparation_status=TeacherPathPreparationStatus.GUARDED,
    )

    assert result.outcome_code is TeacherPathGenerationOutcomeCode.GUARDED
    assert result.path_preparation_status is TeacherPathPreparationStatus.GUARDED
    assert result.has_paths is False
    assert result.path_tree is None
    assert any(issue.code == "missing_exercise" for issue in result.issues)


def test_generate_teacher_paths_marks_weak_preparation_as_review_needed():
    exercise = get_fixture_exercise("simple_velocity_find_vx")

    result = generate_teacher_paths(
        exercise,
        path_preparation_status=TeacherPathPreparationStatus.WEAK,
    )

    assert result.outcome_code is TeacherPathGenerationOutcomeCode.WEAK
    assert result.is_usable is True
    assert result.requires_review is True
    assert any(issue.code == "weak_preparation" for issue in result.issues)


def test_generate_teacher_paths_supports_horizontal_launch_speed_magnitude_goal():
    exercise = ExerciseDefinition(
        id="horizontal_launch_find_vm_review",
        title="Horizontal launch: find impact speed magnitude when time is given",
        scenario_id="horizontal_launch",
        givens={
            state("vx", "p0", 1): 12.0,
            state("vy", "p0", 1): 0.0,
            segment("dt", "p0", "p1", 1): 7.0,
            gravity(): 10.0,
        },
        goal=state("vm", "p1", 1),
    )

    result = generate_teacher_paths(exercise)

    assert result.has_paths is True
    assert result.path_count > 0
    assert result.is_usable is True
    assert all(issue.code != "no_paths_generated" for issue in result.issues)
