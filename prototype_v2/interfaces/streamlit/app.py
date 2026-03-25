"""Thin Streamlit shell for prototype_v2."""

from __future__ import annotations

from dataclasses import fields, is_dataclass
from enum import Enum
from pathlib import Path
import sys
from typing import Any
from collections import Counter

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
_MAX_PATH_OPTIONS = (20, 80, 240, 560, 1250, 3000, 40000)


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


def _teacher_path_rows(
    result: TeacherPathGenerationResult,
    *,
    include_signature: bool = True,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for preview in result.path_previews:
        row = {
            "index": preview.index,
            "step_count": preview.step_count,
            "summary": preview.summary,
        }
        if include_signature:
            signature = ""
            if result.path_tree is not None and preview.index - 1 < len(result.path_tree.paths):
                signature = result.path_tree.paths[preview.index - 1].signature
            row["signature"] = signature
        rows.append(row)
    return rows


def _format_goal_value(value: float | None) -> str:
    if value is None:
        return "unknown"
    if float(value).is_integer():
        return str(int(value))
    return f"{value:.6g}"


def _path_goal_value(path: Any, goal: Any, givens: dict[Any, float] | None = None) -> float | None:
    for step in reversed(path.steps):
        if step.produced == goal:
            return step.produced_value
    if givens is not None and goal in givens:
        return givens[goal]
    return None


def _teacher_goal_result_rows(
    result: TeacherPathGenerationResult,
    goal: Any,
    *,
    givens: dict[Any, float] | None = None,
) -> list[dict[str, Any]]:
    if result.path_tree is None:
        return []

    counter: Counter[str] = Counter()
    for path in result.path_tree.paths:
        counter[_format_goal_value(_path_goal_value(path, goal, givens))] += 1

    ordered = sorted(counter.items(), key=lambda item: (-item[1], item[0]))
    return [
        {
            "goal_value": goal_value,
            "path_count": count,
        }
        for goal_value, count in ordered
    ]


def _symbol_hint_rows(symbols: tuple[Any, ...]) -> list[dict[str, Any]]:
    return [
        {
            "raw_symbol": symbol.raw_symbol,
            "normalized_symbol": symbol.normalized_symbol,
            "role": symbol.role,
            "recognized": symbol.recognized,
            "numeric_value": symbol.numeric_value,
            "unit": symbol.unit,
        }
        for symbol in symbols
    ]


def _single_symbol_row(symbol: Any | None) -> list[dict[str, Any]]:
    if symbol is None:
        return []
    return _symbol_hint_rows((symbol,))


def _scenario_hint_payload(scenario: Any) -> dict[str, Any]:
    return {
        "raw_scenario_id": scenario.raw_scenario_id,
        "resolved_scenario_id": scenario.resolved_scenario_id,
        "body_count": scenario.body_count,
        "phase_count": scenario.phase_count,
        "used_registered_shape": scenario.used_registered_shape,
        "regime_segments_used": scenario.regime_segments_used,
    }


def _phase_event_rows(phase_events: tuple[Any, ...]) -> list[dict[str, Any]]:
    return [
        {
            "phase_id": event.phase_id,
            "event": event.event,
        }
        for event in phase_events
    ]


def _regime_segment_rows(regime_segments: tuple[Any, ...]) -> list[dict[str, Any]]:
    return [
        {
            "from_phase": segment.from_phase,
            "to_phase": segment.to_phase,
            "tags": ", ".join(segment.tags),
        }
        for segment in regime_segments
    ]


def _rule_family_rows(families: tuple[str, ...]) -> list[dict[str, Any]]:
    return [{"rule_family": family} for family in families]


def _prepared_context_payload(path_preparation: Any) -> dict[str, Any] | None:
    if path_preparation.prepared_context is None:
        return None
    return {
        "scenario_id": path_preparation.prepared_context.scenario_id,
        "body_count": path_preparation.prepared_context.body_count,
        "phase_count": path_preparation.prepared_context.phase_count,
    }


def _prepared_exercise_payload(path_preparation: Any) -> dict[str, Any] | None:
    exercise = path_preparation.prepared_exercise
    if exercise is None:
        return None
    return {
        "exercise_id": exercise.id,
        "title": exercise.title,
        "scenario_id": exercise.scenario_id,
        "goal": exercise.goal.render(),
        "givens": {ref.render(): value for ref, value in exercise.givens.items()},
    }


def _prepared_given_rows(path_preparation: Any) -> list[dict[str, Any]]:
    exercise = path_preparation.prepared_exercise
    if exercise is None:
        return []
    return [
        {
            "quantity": ref.render(),
            "value": value,
        }
        for ref, value in exercise.givens.items()
    ]


def _prepared_rule_family_rows(path_preparation: Any) -> list[dict[str, Any]]:
    exercise = path_preparation.prepared_exercise
    if exercise is None:
        return []
    return _rule_family_rows(exercise.active_rule_families)


def _field_name_rows(values: tuple[str, ...]) -> list[dict[str, Any]]:
    return [{"field": value} for value in values]


def _teacher_path_step_rows(
    result: TeacherPathGenerationResult,
    preview_index: int,
) -> list[dict[str, Any]]:
    if result.path_tree is None or preview_index - 1 >= len(result.path_tree.paths):
        return []
    path = result.path_tree.paths[preview_index - 1]
    return [
        {
            "step_index": step_index,
            "variant_id": step.variant_id,
            "formula_text": step.formula_text or "",
            "produced": step.produced.render(),
            "produced_value": step.produced_value,
        }
        for step_index, step in enumerate(path.steps, start=1)
    ]


def _teacher_metric_rows(result: TeacherPathGenerationResult) -> list[dict[str, Any]]:
    return [
        {"metric": "path_count", "value": result.path_count},
        {"metric": "has_paths", "value": result.has_paths},
        {"metric": "was_capped", "value": result.was_capped},
        {"metric": "max_paths", "value": result.max_paths},
        {"metric": "outcome_code", "value": result.outcome_code.value},
        {"metric": "preparation_status", "value": result.path_preparation_status.value},
        {"metric": "is_usable", "value": result.is_usable},
        {"metric": "requires_review", "value": result.requires_review},
    ]


def _teacher_issue_rows(result: TeacherPathGenerationResult) -> list[dict[str, Any]]:
    return [_jsonable(issue) for issue in result.issues]


def _teacher_fixture_overview(
    exercise: ExerciseDefinition,
    teacher_paths: TeacherPathGenerationResult,
) -> dict[str, Any]:
    return {
        "mode": _MODE_FIXTURE,
        "exercise_id": exercise.id,
        "title": exercise.title,
        "scenario_id": exercise.scenario_id,
        "goal": exercise.goal.render(),
        "givens": {ref.render(): value for ref, value in exercise.givens.items()},
        "path_outcome_code": teacher_paths.outcome_code.value,
        "summary": teacher_paths.summary,
    }


def _teacher_custom_overview(result: TeacherStatementPathFlowResult) -> dict[str, Any]:
    prepared_exercise = result.ingestion.path_preparation.prepared_exercise
    payload: dict[str, Any] = {
        "mode": _MODE_CUSTOM,
        "flow_outcome_code": result.outcome_code,
        "path_generation_executed": result.path_generation_executed,
        "path_outcome_code": result.teacher_paths.outcome_code.value,
        "summary": result.summary,
    }
    if prepared_exercise is not None:
        payload["scenario_id"] = prepared_exercise.scenario_id
        payload["goal"] = prepared_exercise.goal.render()
        payload["givens"] = {
            ref.render(): value
            for ref, value in prepared_exercise.givens.items()
        }
    return payload


def _render_teacher_path_details(result: TeacherPathGenerationResult) -> None:
    if not result.path_previews:
        st.info("No teacher paths are available yet.")
        return

    st.write("Detailed teacher paths")
    for preview in result.path_previews:
        label = (
            f"Path {preview.index} | length {preview.step_count} | "
            f"{preview.summary or 'teacher_path'}"
        )
        with st.expander(label, expanded=False):
            rows = _teacher_path_step_rows(result, preview.index)
            if rows:
                st.table(rows)
            else:
                st.info("No detailed path steps are available for this preview.")


def _line_feedback_rows(feedback: SubmissionEvaluationFeedback) -> list[dict[str, Any]]:
    return [
        {
            "index": line.index,
            "status": line.status,
            "outcome_code": line.outcome_code,
            "recognition_mode": line.recognition_mode,
            "recognition_issue_code": line.recognition_issue_code,
            "interpreted_text": line.interpreted_text,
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
    st.write(_teacher_fixture_overview(exercise, teacher_paths))
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Teacher paths", teacher_paths.path_count)
    col2.metric("Outcome", teacher_paths.outcome_code.value)
    col3.metric("Capped", "yes" if teacher_paths.was_capped else "no")
    col4.metric(
        "Max paths",
        "-" if teacher_paths.max_paths is None else teacher_paths.max_paths,
    )

    st.write("Path-space summary")
    st.table(_teacher_metric_rows(teacher_paths))
    goal_result_rows = _teacher_goal_result_rows(
        teacher_paths,
        exercise.goal,
        givens=exercise.givens,
    )
    if goal_result_rows:
        st.write("Goal result distribution")
        st.table(goal_result_rows)
    if teacher_paths.issues:
        st.write("Teacher path issues")
        st.table(_teacher_issue_rows(teacher_paths))
    _render_teacher_path_details(teacher_paths)


def _render_teacher_custom_result(result: TeacherStatementPathFlowResult) -> None:
    st.write(_teacher_custom_overview(result))
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Teacher paths", result.teacher_paths.path_count)
    col2.metric("Flow", result.outcome_code)
    col3.metric("Path outcome", result.teacher_paths.outcome_code.value)
    col4.metric(
        "Path generation",
        "yes" if result.path_generation_executed else "no",
    )

    st.write("Path-space summary")
    st.table(_teacher_metric_rows(result.teacher_paths))
    prepared_exercise = result.ingestion.path_preparation.prepared_exercise
    if prepared_exercise is not None:
        goal_result_rows = _teacher_goal_result_rows(
            result.teacher_paths,
            prepared_exercise.goal,
            givens=prepared_exercise.givens,
        )
        if goal_result_rows:
            st.write("Goal result distribution")
            st.table(goal_result_rows)
    if result.teacher_paths.issues:
        st.write("Teacher path issues")
        st.table(_teacher_issue_rows(result.teacher_paths))
    _render_teacher_path_details(result.teacher_paths)


def _render_llm_result(
    mode: str,
    teacher_flow: TeacherStatementPathFlowResult | None,
) -> None:
    if mode == _MODE_FIXTURE or teacher_flow is None:
        st.info("No live LLM extraction is used in Standard exercise mode.")
        return

    scenario = teacher_flow.ingestion.extraction_snapshot.scenario
    snapshot = teacher_flow.ingestion.extraction_snapshot
    path_preparation = teacher_flow.ingestion.path_preparation

    st.write(
        {
            "flow_outcome_code": teacher_flow.outcome_code,
            "ingestion_outcome_code": teacher_flow.ingestion.outcome_code,
            "path_preparation_outcome_code": path_preparation.outcome_code,
            "path_generation_executed": teacher_flow.path_generation_executed,
            "summary": teacher_flow.summary,
        }
    )

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Ingestion", teacher_flow.ingestion.outcome_code)
    col2.metric("Path prep", path_preparation.outcome_code)
    col3.metric(
        "Scenario",
        scenario.resolved_scenario_id or scenario.raw_scenario_id or "-",
    )
    col4.metric("Checkpoints", len(snapshot.phase_events) or scenario.phase_count)

    st.write("Scenario resolution")
    st.table([_scenario_hint_payload(scenario)])

    col_left, col_right = st.columns(2)
    with col_left:
        st.write("Checkpoint events")
        phase_rows = _phase_event_rows(snapshot.phase_events)
        if phase_rows:
            st.table(phase_rows)
        else:
            st.info("No checkpoint events were extracted.")
    with col_right:
        st.write("Regime segments")
        regime_rows = _regime_segment_rows(snapshot.regime_segments)
        if regime_rows:
            st.table(regime_rows)
        else:
            st.info("No regime segments were extracted.")

    st.write("Rule families derived from regimes")
    derived_family_rows = _rule_family_rows(snapshot.regime_derived_families)
    if derived_family_rows:
        st.table(derived_family_rows)
    else:
        st.info("No regime-derived rule families are available.")

    st.write("Extracted and normalized givens")
    given_rows = _symbol_hint_rows(snapshot.givens)
    if given_rows:
        st.table(given_rows)
    else:
        st.info("No givens were extracted.")

    st.write("Extracted goal")
    goal_rows = _single_symbol_row(snapshot.goal)
    if goal_rows:
        st.table(goal_rows)
    else:
        st.info("No explicit goal was extracted.")

    with st.expander("Exercise candidate", expanded=False):
        st.write(
            {
                "resolved_scenario_id": teacher_flow.ingestion.exercise_candidate.scenario.resolved_scenario_id,
                "body_count": teacher_flow.ingestion.exercise_candidate.scenario.body_count,
                "phase_count": teacher_flow.ingestion.exercise_candidate.scenario.phase_count,
            }
        )
        candidate_given_rows = _symbol_hint_rows(teacher_flow.ingestion.exercise_candidate.givens)
        if candidate_given_rows:
            st.table(candidate_given_rows)
        else:
            st.info("No candidate givens are available.")

        candidate_goal_rows = _single_symbol_row(teacher_flow.ingestion.exercise_candidate.goal)
        if candidate_goal_rows:
            st.write("Candidate goal")
            st.table(candidate_goal_rows)
        if teacher_flow.ingestion.exercise_candidate.missing_fields:
            st.write("Missing candidate fields")
            st.table(_field_name_rows(teacher_flow.ingestion.exercise_candidate.missing_fields))
        if teacher_flow.ingestion.exercise_candidate.unresolved_fields:
            st.write("Unresolved candidate fields")
            st.table(_field_name_rows(teacher_flow.ingestion.exercise_candidate.unresolved_fields))

    st.write("Prepared downstream input")
    st.write({"summary": path_preparation.summary})
    prepared_context = _prepared_context_payload(path_preparation)
    if prepared_context is not None:
        st.write("Prepared context")
        st.table([prepared_context])
    prepared_exercise = _prepared_exercise_payload(path_preparation)
    if prepared_exercise is not None:
        st.write("Prepared exercise")
        st.table(
            [
                {
                    "exercise_id": prepared_exercise["exercise_id"],
                    "title": prepared_exercise["title"],
                    "scenario_id": prepared_exercise["scenario_id"],
                    "goal": prepared_exercise["goal"],
                }
            ]
        )
        prepared_given_rows = _prepared_given_rows(path_preparation)
        if prepared_given_rows:
            st.write("Prepared givens")
            st.table(prepared_given_rows)
        prepared_family_rows = _prepared_rule_family_rows(path_preparation)
        if prepared_family_rows:
            st.write("Prepared rule families")
            st.table(prepared_family_rows)
    if path_preparation.blocking_fields:
        st.write("Blocking fields")
        st.table(_field_name_rows(path_preparation.blocking_fields))
    if path_preparation.warning_codes:
        st.write("Preparation warnings")
        st.table([{"warning_code": code} for code in path_preparation.warning_codes])

    if teacher_flow.ingestion.issues:
        st.write("Ingestion issues")
        st.table([_jsonable(issue) for issue in teacher_flow.ingestion.issues])
    with st.expander("Raw ingestion payload", expanded=False):
        st.json(_jsonable(teacher_flow.ingestion))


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
        teacher_max_paths = st.selectbox(
            "Teacher max paths",
            _MAX_PATH_OPTIONS,
            index=_MAX_PATH_OPTIONS.index(80),
        )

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
        enable_student_llm_fallback = st.checkbox(
            "Enable student LLM fallback for unrecognized lines",
            value=False,
        )
        analyze = st.form_submit_button("Analyze")

    if not analyze:
        st.info("Choose a teacher input mode, add a student submission, and click Analyze.")
        return

    teacher_flow: TeacherStatementPathFlowResult | None = None
    fixture_exercise: ExerciseDefinition | None = None

    if mode == _MODE_FIXTURE:
        fixture_exercise = fixture_options[selected_label]
        teacher_paths = generate_teacher_paths(
            fixture_exercise,
            max_paths=teacher_max_paths,
        )
        evaluation_exercise = fixture_exercise
    else:
        teacher_flow = generate_teacher_paths_from_live_statement(
            teacher_statement,
            restrict_to_registered_scenarios=not disable_scenario_limitation,
            max_paths=teacher_max_paths,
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
            enable_llm_fallback=enable_student_llm_fallback,
        )

    teacher_tab, llm_tab, student_tab, matching_tab = st.tabs(
        ("Teacher", "LLM", "Student", "Matching Debug")
    )

    with teacher_tab:
        if teacher_flow is not None:
            _render_teacher_custom_result(teacher_flow)
        else:
            _render_teacher_fixture_result(fixture_exercise, teacher_paths)

    with llm_tab:
        _render_llm_result(mode, teacher_flow)

    with student_tab:
        _render_student_result(student_text, feedback)

    with matching_tab:
        _render_matching_debug(teacher_paths, feedback)


if __name__ == "__main__":
    main()
