from dataclasses import dataclass

from prototype.app import (
    _build_path_diagnostic_rows,
    _build_teacher_path_detail_payload,
    _build_teacher_path_expander_label,
    _build_teacher_path_rows,
    _build_teacher_path_step_rows,
    _format_path_result,
    best_teacher_path,
    dataclass_to_jsonable,
    exercise_display_label,
    load_exercise_options,
)
from prototype.recognizer.analysis_bundle import analyze_attempt


@dataclass(frozen=True)
class _Dummy:
    name: str
    count: int


def test_exercise_display_label_includes_id_and_title() -> None:
    options = load_exercise_options()
    first_label = next(iter(options))
    first_exercise = options[first_label]

    assert exercise_display_label(first_exercise) == first_label
    assert first_exercise.id in first_label
    assert first_exercise.title in first_label


def test_dataclass_to_jsonable_uses_asdict_for_dataclasses() -> None:
    payload = dataclass_to_jsonable(_Dummy(name="demo", count=2))

    assert payload == {"name": "demo", "count": 2}


def test_best_teacher_path_returns_selected_path_when_index_valid() -> None:
    teacher_paths = (("rule_a", "rule_b"), ("rule_c",))

    assert best_teacher_path(teacher_paths, 1) == ("rule_c",)


def test_best_teacher_path_returns_none_for_missing_or_invalid_index() -> None:
    teacher_paths = (("rule_a",),)

    assert best_teacher_path(teacher_paths, None) is None
    assert best_teacher_path(teacher_paths, -1) is None
    assert best_teacher_path(teacher_paths, 5) is None


def test_path_diagnostic_rows_expose_expected_metrics() -> None:
    exercise = next(
        exercise
        for exercise in load_exercise_options().values()
        if exercise.id == "simple_velocity"
    )
    analysis = analyze_attempt(exercise, "v = v0 + a*t\n20 = 0 + 2*10\nv = 20")

    rows = _build_path_diagnostic_rows(analysis)

    assert rows == [
        {
            "metric": "successful_paths_found",
            "value": analysis.teacher_path_tree.stats.successful_paths_found,
        },
        {
            "metric": "dead_end_paths",
            "value": analysis.teacher_path_tree.stats.dead_end_paths,
        },
        {
            "metric": "depth_pruned_paths",
            "value": analysis.teacher_path_tree.stats.depth_pruned_paths,
        },
        {
            "metric": "pending_paths_when_stopped",
            "value": analysis.teacher_path_tree.stats.pending_paths_when_stopped,
        },
    ]


def test_format_path_result_shows_goal_and_value() -> None:
    assert _format_path_result("v", 4.0) == "v = 4"
    assert _format_path_result("a", 2.5) == "a = 2.5"


def test_teacher_path_rows_include_result_column() -> None:
    exercise = next(
        exercise
        for exercise in load_exercise_options().values()
        if exercise.id == "simple_velocity"
    )
    analysis = analyze_attempt(exercise, "v = v0 + a*t\n20 = 0 + 2*10\nv = 20")

    rows = _build_teacher_path_rows(analysis)

    assert rows
    assert "result" in rows[0]
    assert rows[0]["result"] == "vx = 20"


def test_teacher_path_expander_label_includes_quality_length_and_result() -> None:
    exercise = next(
        exercise
        for exercise in load_exercise_options().values()
        if exercise.id == "simple_velocity"
    )
    analysis = analyze_attempt(exercise, "v = v0 + a*t\n20 = 0 + 2*10\nv = 20")

    label = _build_teacher_path_expander_label(
        analysis.teacher_path_tree.goal,
        0,
        analysis.teacher_path_tree.paths[0],
    )

    assert label == "Path 1 | optimal | length 1 | vx = 20"


def test_teacher_path_step_rows_preserve_original_path_steps() -> None:
    exercise = next(
        exercise
        for exercise in load_exercise_options().values()
        if exercise.id == "simple_velocity"
    )
    analysis = analyze_attempt(exercise, "v = v0 + a*t\n20 = 0 + 2*10\nv = 20")

    path = analysis.teacher_path_tree.paths[0]
    rows = _build_teacher_path_step_rows(path)

    assert rows == [
        {
            "step_index": 1,
            "variant_id": path.steps[0].variant_id,
            "skill_code": path.steps[0].skill_code,
            "variant_name": path.steps[0].variant_name,
            "formula_text": path.steps[0].formula_text,
            "used_inputs": "a=2, t=10, vx0=0",
            "produced": path.steps[0].produced,
            "produced_value": path.steps[0].produced_value,
        }
    ]


def test_teacher_path_detail_payload_includes_signature_and_variant_chain() -> None:
    exercise = next(
        exercise
        for exercise in load_exercise_options().values()
        if exercise.id == "simple_velocity"
    )
    analysis = analyze_attempt(exercise, "v = v0 + a*t\n20 = 0 + 2*10\nv = 20")

    payload = _build_teacher_path_detail_payload(
        analysis.teacher_path_tree.goal,
        0,
        analysis.teacher_path_tree.paths[0],
    )

    assert payload["display_index"] == 1
    assert payload["quality"] == "optimal"
    assert payload["signature"] == "kin_vel_solve_vx"
    assert payload["variant_chain"] == ("kin_vel_solve_vx",)
    assert payload["result"] == "vx = 20"
