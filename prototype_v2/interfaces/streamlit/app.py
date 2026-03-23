"""Thin Streamlit shell for prototype_v2."""

from __future__ import annotations

from dataclasses import fields, is_dataclass
from enum import Enum
from pathlib import Path
import sys
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

try:
    import streamlit as st
except ImportError:  # pragma: no cover - runtime guard
    st = None

from prototype_v2.exercise.domain.exercise import ExerciseDefinition
from prototype_v2.exercise.fixtures import list_fixture_exercises
from prototype_v2.llm_ingestion.application.dto import TeacherStatementPathFlowResult
from prototype_v2.llm_ingestion.application.use_cases.generate_teacher_paths_from_live_statement import (
    generate_teacher_paths_from_live_statement,
)
from prototype_v2.path_discovery.application.dto import TeacherPathGenerationResult
from prototype_v2.path_discovery.application.use_cases.generate_teacher_paths import (
    generate_teacher_paths,
)
from prototype_v2.shared_kernel.contracts.exercise_context import ExerciseContext
from prototype_v2.submission_evaluation.application.dto import SubmissionEvaluationFeedback
from prototype_v2.submission_evaluation.application.use_cases.evaluate_submission import (
    evaluate_submission,
)

_MODE_FIXTURE = "Standard exercise"
_MODE_CUSTOM = "Custom teacher statement"


def _jsonable(value: Any) -> Any:
    if hasattr(value, "render") and callable(value.render):
        return value.render()
    if is_dataclass(value):
        return {
            field.name: _jsonable(getattr(value, field.name))
            for field in fields(value)
        }
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        result: dict[str, Any] = {}
        for key, item in value.items():
            json_key = _jsonable(key)
            if not isinstance(json_key, str):
                json_key = str(json_key)
            result[json_key] = _jsonable(item)
        return result
    if isinstance(value, (list, tuple, set)):
        return [_jsonable(item) for item in value]
    return value


def _exercise_label(exercise: ExerciseDefinition) -> str:
    return f"{exercise.id} - {exercise.title}"


def _fixture_options() -> dict[str, ExerciseDefinition]:
    exercises = list_fixture_exercises()
    return {_exercise_label(exercise): exercise for exercise in exercises}


def _exercise_context(exercise: ExerciseDefinition) -> ExerciseContext:
    return ExerciseContext(
        scenario_id=exercise.scenario_id,
        body_count=exercise.scenario.body_count,
        phase_count=exercise.scenario.phase_count,
    )


def _teacher_path_rows(result: TeacherPathGenerationResult) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for preview in result.path_previews:
        signature = ""
        if result.path_tree is not None and preview.index - 1 < len(result.path_tree.paths):
            signature = result.path_tree.paths[preview.index - 1].signature
        rows.append(
            {
                "index": preview.index,
                "step_count": preview.step_count,
                "summary": preview.summary,
                "signature": signature,
            }
        )
    return rows


def _line_feedback_rows(feedback: SubmissionEvaluationFeedback) -> list[dict[str, Any]]:
    return [
        {
            "index": line.index,
            "status": line.status,
            "outcome_code": line.outcome_code,
            "message": line.message,
            "raw_text": line.raw_text,
        }
        for line in feedback.line_feedback
    ]


def _trace_block_rows(feedback: SubmissionEvaluationFeedback) -> list[dict[str, Any]]:
    return [
        {
            "anchor_index": block.anchor_index,
            "kind": block.kind,
            "status": block.status,
            "outcome_code": block.outcome_code,
            "family": block.family,
            "base_variant_id": block.base_variant_id,
            "effective_variant_id": block.effective_variant_id,
            "effective_produces": block.effective_produces,
            "solve_trail_lines": tuple(line.index for line in block.solve_trail_lines),
            "result_line": None if block.result_line is None else block.result_line.index,
            "supporting_lines": tuple(line.index for line in block.supporting_lines),
            "summary": block.summary,
        }
        for block in feedback.trace_blocks
    ]


def _render_teacher_fixture_result(
    exercise: ExerciseDefinition,
    teacher_paths: TeacherPathGenerationResult,
) -> None:
    st.write(
        {
            "mode": _MODE_FIXTURE,
            "exercise_id": exercise.id,
            "title": exercise.title,
            "scenario_id": exercise.scenario_id,
            "goal": exercise.goal.render(),
            "givens": {ref.render(): value for ref, value in exercise.givens.items()},
        }
    )
    st.write(
        {
            "path_outcome_code": teacher_paths.outcome_code.value,
            "path_count": teacher_paths.path_count,
            "has_paths": teacher_paths.has_paths,
            "was_capped": teacher_paths.was_capped,
            "summary": teacher_paths.summary,
        }
    )
    if teacher_paths.issues:
        st.write("Teacher path issues")
        st.table([_jsonable(issue) for issue in teacher_paths.issues])
    if teacher_paths.path_previews:
        st.write("Teacher path previews")
        st.table(_teacher_path_rows(teacher_paths))


def _render_teacher_custom_result(result: TeacherStatementPathFlowResult) -> None:
    st.write(
        {
            "flow_outcome_code": result.outcome_code,
            "path_generation_executed": result.path_generation_executed,
            "summary": result.summary,
        }
    )
    st.write("Ingestion")
    st.json(_jsonable(result.ingestion))
    st.write("Teacher path generation")
    st.json(_jsonable(result.teacher_paths))
    if result.teacher_paths.path_previews:
        st.write("Teacher path previews")
        st.table(_teacher_path_rows(result.teacher_paths))


def _render_student_result(
    student_text: str,
    feedback: SubmissionEvaluationFeedback | None,
) -> None:
    st.text_area("Student submission", value=student_text, height=180, disabled=True)
    if feedback is None:
        st.info("No submission evaluation is available yet for this teacher-side result.")
        return

    st.write(
        {
            "contract_version": feedback.contract_version,
            "matched": feedback.matched,
            "match_kind": feedback.match_kind,
            "outcome_code": feedback.outcome_code,
            "summary": feedback.summary,
        }
    )
    st.write("Line feedback")
    st.table(_line_feedback_rows(feedback))
    st.write("Trace blocks")
    st.table(_trace_block_rows(feedback))


def _render_matching_debug(
    teacher_paths: TeacherPathGenerationResult,
    feedback: SubmissionEvaluationFeedback | None,
) -> None:
    st.write(
        {
            "teacher_path_count": teacher_paths.path_count,
            "teacher_has_paths": teacher_paths.has_paths,
            "teacher_was_capped": teacher_paths.was_capped,
            "teacher_outcome_code": teacher_paths.outcome_code.value,
        }
    )
    if teacher_paths.path_previews:
        st.write("Teacher paths")
        st.table(_teacher_path_rows(teacher_paths))

    if feedback is None:
        st.info("No matching data is available because submission evaluation did not run.")
        return

    st.write(
        {
            "matched": feedback.matched,
            "match_kind": feedback.match_kind,
            "outcome_code": feedback.outcome_code,
            "matched_path_signature": feedback.matched_path_signature,
            "reference_path_signature": feedback.reference_path_signature,
            "first_problematic_step_index": feedback.first_problematic_step_index,
        }
    )
    st.write("Raw evaluation payload")
    st.json(_jsonable(feedback))


def main() -> None:
    if st is None:  # pragma: no cover - runtime guard
        raise RuntimeError(
            "Streamlit is not installed. Run 'streamlit run prototype_v2/interfaces/streamlit/app.py'."
        )

    st.set_page_config(page_title="prototype_v2 inspector", layout="wide")
    st.title("prototype_v2 Inspector")
    st.caption("Teacher statement, teacher paths, submission evaluation, and matching in one thin shell.")

    fixture_options = _fixture_options()
    labels = list(fixture_options)

    with st.form("prototype_v2_inspector_form"):
        mode = st.radio("Teacher input", (_MODE_FIXTURE, _MODE_CUSTOM), horizontal=True)
        selected_label: str | None = None
        teacher_statement = ""
        disable_scenario_limitation = False

        if mode == _MODE_FIXTURE:
            selected_label = st.selectbox("Standard exercise", labels)
        else:
            teacher_statement = st.text_area(
                "Teacher statement",
                height=160,
                value="A body is launched horizontally from a height of 20 m with g = 10 m/s^2. Find the impact time.",
            )
            disable_scenario_limitation = st.checkbox(
                "Disable scenario limitation for the live LLM prompt",
                value=False,
            )

        student_text = st.text_area(
            "Student submission",
            height=180,
            value="vy0 = 0\ndy = vy0*t - 0.5*g*t^2",
        )
        analyze = st.form_submit_button("Analyze")

    if not analyze:
        st.info("Choose a teacher input mode, add a student submission, and click Analyze.")
        return

    teacher_flow: TeacherStatementPathFlowResult | None = None
    fixture_exercise: ExerciseDefinition | None = None

    if mode == _MODE_FIXTURE:
        fixture_exercise = fixture_options[selected_label]
        teacher_paths = generate_teacher_paths(fixture_exercise)
        evaluation_exercise = fixture_exercise
    else:
        teacher_flow = generate_teacher_paths_from_live_statement(
            teacher_statement,
            restrict_to_registered_scenarios=not disable_scenario_limitation,
        )
        teacher_paths = teacher_flow.teacher_paths
        evaluation_exercise = teacher_flow.ingestion.path_preparation.prepared_exercise

    feedback: SubmissionEvaluationFeedback | None = None
    if (
        teacher_paths.path_tree is not None
        and teacher_paths.has_paths
        and evaluation_exercise is not None
    ):
        feedback = evaluate_submission(
            student_text,
            _exercise_context(evaluation_exercise),
            teacher_paths.path_tree,
        )

    teacher_tab, student_tab, matching_tab = st.tabs(
        ("Teacher", "Student", "Matching Debug")
    )

    with teacher_tab:
        if teacher_flow is not None:
            _render_teacher_custom_result(teacher_flow)
        else:
            _render_teacher_fixture_result(fixture_exercise, teacher_paths)

    with student_tab:
        _render_student_result(student_text, feedback)

    with matching_tab:
        _render_matching_debug(teacher_paths, feedback)


if __name__ == "__main__":
    main()
