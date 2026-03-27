"""Thin Streamlit shell for prototype_v2."""

from __future__ import annotations

import json as _json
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
from prototype_v2.llm_ingestion.application.use_cases.generate_teacher_paths_from_statement import (
    generate_teacher_paths_from_statement,
)
from prototype_v2.llm_ingestion.engine.response_parser import (
    parse_statement_extraction_json,
)
from prototype_v2.path_discovery.application.dto import TeacherPathGenerationResult
from prototype_v2.path_discovery.application.use_cases.generate_teacher_paths import (
    generate_teacher_paths,
)
from prototype_v2.llm_ingestion.engine.correction_store import (
    CorrectionExample,
    load_corrections,
    save_correction,
)
from prototype_v2.shared_kernel.contracts.exercise_context import ExerciseContext
from prototype_v2.submission_evaluation.application.dto import SubmissionEvaluationFeedback
from prototype_v2.submission_evaluation.application.use_cases.evaluate_submission import (
    evaluate_submission,
)

_MODE_FIXTURE = "Standard exercise"
_MODE_CUSTOM = "Custom teacher statement"
_MAX_PATH_OPTIONS = (1, 20, 80, 240, 560, 1250, 3000, 40000, 200000)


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


def _normalize_statement_text(value: str) -> str:
    return " ".join(value.split())


def _find_saved_correction_for_statement(statement_text: str) -> CorrectionExample | None:
    normalized_statement = _normalize_statement_text(statement_text)
    for correction in reversed(load_corrections()):
        if _normalize_statement_text(correction.statement) == normalized_statement:
            return correction
    return None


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


def _scoped_given_rows(scoped_givens: tuple[Any, ...]) -> list[dict[str, Any]]:
    """Build display rows from scoped quantity objects."""
    return [
        {
            "symbol": sq.symbol,
            "scope_kind": sq.scope_kind,
            "phase": sq.phase or "",
            "from_phase": sq.from_phase or "",
            "to_phase": sq.to_phase or "",
            "body": sq.body,
            "value": sq.value,
            "unit": sq.unit or "",
        }
        for sq in scoped_givens
    ]


def _scoped_goal_row(scoped_goal: Any | None) -> list[dict[str, Any]]:
    """Build display row from scoped goal object."""
    if scoped_goal is None:
        return []
    return [{
        "symbol": scoped_goal.symbol,
        "scope_kind": scoped_goal.scope_kind,
        "phase": scoped_goal.phase or "",
        "from_phase": scoped_goal.from_phase or "",
        "to_phase": scoped_goal.to_phase or "",
        "body": scoped_goal.body,
    }]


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


def _extracted_interaction_rows(raw_extraction_payload: str) -> list[dict[str, Any]]:
    if not raw_extraction_payload:
        return []
    try:
        extraction = parse_statement_extraction_json(raw_extraction_payload)
    except (_json.JSONDecodeError, TypeError, ValueError):
        return []
    return [
        {
            "type": interaction.interaction_type,
            "phase": interaction.interaction_phase,
            "bodies": list(interaction.interaction_bodies),
            "axes": list(interaction.interaction_axes),
        }
        for interaction in extraction.interactions
    ]


def _relation_rows(relations: tuple[Any, ...]) -> list[dict[str, Any]]:
    return [
        {
            "kind": relation.kind,
            "body_a": relation.body_a,
            "body_b": relation.body_b,
            "phase": relation.phase,
            "end_phase": relation.end_phase or "",
        }
        for relation in relations
    ]


def _relation_summary(exercise: ExerciseDefinition | None) -> dict[str, Any]:
    if exercise is None or not exercise.relations:
        return {}
    return {
        "relation_count": len(exercise.relations),
        "relation_kinds": tuple(sorted({relation.kind for relation in exercise.relations})),
    }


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
    scenario = exercise.scenario
    return {
        "exercise_id": exercise.id,
        "title": exercise.title,
        "scenario_id": exercise.scenario_id,
        "body_count": scenario.body_count,
        "phase_count": scenario.phase_count,
        "goal": exercise.goal.render(),
        "givens": {ref.render(): value for ref, value in exercise.givens.items()},
        "relations": _relation_rows(exercise.relations),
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


def _prepared_relation_rows(path_preparation: Any) -> list[dict[str, Any]]:
    exercise = path_preparation.prepared_exercise
    if exercise is None:
        return []
    return _relation_rows(exercise.relations)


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
            "family": step.family,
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
    payload = {
        "mode": _MODE_FIXTURE,
        "exercise_id": exercise.id,
        "title": exercise.title,
        "scenario_id": exercise.scenario_id,
        "goal": exercise.goal.render(),
        "givens": {ref.render(): value for ref, value in exercise.givens.items()},
        "path_outcome_code": teacher_paths.outcome_code.value,
        "summary": teacher_paths.summary,
    }
    payload.update(_relation_summary(exercise))
    return payload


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
        payload.update(_relation_summary(prepared_exercise))
    return payload


def _matching_debug_summary_payload(
    teacher_paths: TeacherPathGenerationResult,
    prepared_exercise: ExerciseDefinition | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "teacher_path_count": teacher_paths.path_count,
        "teacher_has_paths": teacher_paths.has_paths,
        "teacher_was_capped": teacher_paths.was_capped,
        "teacher_outcome_code": teacher_paths.outcome_code.value,
    }
    payload.update(_relation_summary(prepared_exercise))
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


def _evaluate_submission_for_teacher_flow(
    teacher_flow: TeacherStatementPathFlowResult,
    *,
    student_text: str,
    enable_student_llm_fallback: bool,
) -> SubmissionEvaluationFeedback | None:
    teacher_paths_result = teacher_flow.teacher_paths
    evaluation_exercise = teacher_flow.ingestion.path_preparation.prepared_exercise

    if (
        teacher_paths_result.path_tree is None
        or not teacher_paths_result.has_paths
        or evaluation_exercise is None
    ):
        return None

    return evaluate_submission(
        student_text,
        _exercise_context(evaluation_exercise),
        teacher_paths_result.path_tree,
        enable_llm_fallback=enable_student_llm_fallback,
    )


def _apply_corrected_analysis(
    teacher_flow: TeacherStatementPathFlowResult,
    corrected_payload: str,
) -> None:
    refreshed_teacher_flow = generate_teacher_paths_from_statement(
        teacher_flow.ingestion.statement_text,
        corrected_payload,
        max_paths=teacher_flow.teacher_paths.max_paths,
    )
    refreshed_feedback = _evaluate_submission_for_teacher_flow(
        refreshed_teacher_flow,
        student_text=st.session_state.get("last_student_text", ""),
        enable_student_llm_fallback=st.session_state.get(
            "last_enable_student_llm_fallback",
            False,
        ),
    )

    st.session_state["teacher_flow"] = refreshed_teacher_flow
    st.session_state["fixture_exercise"] = None
    st.session_state["teacher_paths"] = refreshed_teacher_flow.teacher_paths
    st.session_state["feedback"] = refreshed_feedback
    st.session_state["analysis_done"] = True
    st.session_state["applied_saved_correction"] = True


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

    if teacher_paths.path_tree is not None and teacher_paths.path_tree.dedup_activated:
        st.warning(
            "Dedup activated: the search space grew exponentially and "
            "derivation-fingerprint deduplication was applied. "
            "Paths with identical rule sets (different ordering) were pruned."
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

    if (
        result.teacher_paths.path_tree is not None
        and result.teacher_paths.path_tree.dedup_activated
    ):
        st.warning(
            "Dedup activated: the search space grew exponentially and "
            "derivation-fingerprint deduplication was applied. "
            "Paths with identical rule sets (different ordering) were pruned."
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


def _render_correction_form(
    teacher_flow: TeacherStatementPathFlowResult,
) -> None:
    """Render a correction form for saving LLM extraction mistakes."""

    st.markdown("---")
    st.subheader("Correct this extraction")
    st.caption(
        "If the LLM output above is wrong, edit the JSON below to the correct "
        "version, add a reason, and save it as a training example."
    )

    raw_payload = teacher_flow.ingestion.raw_extraction_payload
    if not raw_payload:
        st.warning("No raw extraction payload is available to correct.")
        return

    # Pretty-print the raw payload for editing
    try:
        parsed = _json.loads(raw_payload)
        pretty_wrong = _json.dumps(parsed, indent=2, ensure_ascii=False)
    except _json.JSONDecodeError:
        pretty_wrong = raw_payload

    # Show the wrong output (read-only)
    with st.expander("LLM output (wrong)", expanded=False):
        st.code(pretty_wrong, language="json")

    # Editable correct output — pre-filled with the wrong output so
    # the user only needs to fix the parts that are wrong
    correct_json_str = st.text_area(
        "Correct output (edit the JSON)",
        value=pretty_wrong,
        height=300,
        key="correction_correct_output",
    )

    correction_reason = st.text_input(
        "What was wrong and why?",
        placeholder="e.g. v0 should be state/vm not state/vx because this is a 2D projectile",
        key="correction_reason",
    )

    # Tags for retrieval relevance
    available_tags = [
        "ambiguous_symbol", "wrong_scope_kind", "wrong_phase",
        "missing_phase_event", "wrong_regime_tag", "missing_given",
        "extra_given", "wrong_goal", "wrong_scenario",
        "vertical", "horizontal", "oblique", "1d_kinematics",
        "free_fall", "rough_surface", "multi_segment",
    ]
    selected_tags = st.multiselect(
        "Tags (for finding relevant corrections later)",
        options=available_tags,
        key="correction_tags",
    )
    custom_tag = st.text_input(
        "Custom tag (optional)",
        placeholder="e.g. friction_problem",
        key="correction_custom_tag",
    )

    col_save, col_status = st.columns([1, 3])
    with col_save:
        save_clicked = st.button("Save correction", type="primary")

    if save_clicked:
        # Validate
        if not correction_reason.strip():
            col_status.error("Please add a reason before saving.")
            return

        try:
            correct_output = _json.loads(correct_json_str)
        except _json.JSONDecodeError as exc:
            col_status.error(f"The corrected JSON is not valid: {exc}")
            return

        try:
            wrong_output = _json.loads(raw_payload)
        except _json.JSONDecodeError:
            wrong_output = {"raw": raw_payload}

        if correct_output == wrong_output:
            col_status.warning(
                "The corrected output is identical to the wrong output. "
                "Did you forget to edit it?"
            )
            return

        all_tags = list(selected_tags)
        if custom_tag.strip():
            all_tags.append(custom_tag.strip())

        scenario_id = (
            teacher_flow.ingestion.extraction_snapshot.scenario.resolved_scenario_id
            or teacher_flow.ingestion.extraction_snapshot.scenario.raw_scenario_id
        )

        example = CorrectionExample(
            statement=teacher_flow.ingestion.statement_text,
            wrong_output=wrong_output,
            correct_output=correct_output,
            correction_reason=correction_reason.strip(),
            tags=tuple(all_tags),
            scenario_id=scenario_id,
        )

        try:
            path = save_correction(example)
            col_status.success(f"Correction saved to {path.name}")
        except Exception as exc:
            col_status.error(f"Failed to save: {exc}")


def _render_correction_form_v2(
    teacher_flow: TeacherStatementPathFlowResult,
) -> None:
    st.markdown("---")
    st.subheader("Correct this extraction")
    st.caption(
        "If the LLM output above is wrong, edit the JSON below to the correct "
        "version, add a reason, and save it as a training example."
    )

    raw_payload = teacher_flow.ingestion.raw_extraction_payload
    if not raw_payload:
        st.warning("No raw extraction payload is available to correct.")
        return

    try:
        parsed = _json.loads(raw_payload)
        pretty_wrong = _json.dumps(parsed, indent=2, ensure_ascii=False)
    except _json.JSONDecodeError:
        pretty_wrong = raw_payload

    if st.session_state.get("correction_form_source_payload") != raw_payload:
        st.session_state["correction_form_source_payload"] = raw_payload
        st.session_state["correction_correct_output"] = pretty_wrong
        st.session_state["correction_reason"] = ""
        st.session_state["correction_tags"] = []
        st.session_state["correction_custom_tag"] = ""

    with st.expander("LLM output (wrong)", expanded=False):
        st.code(pretty_wrong, language="json")

    with st.form("correction_form", clear_on_submit=False):
        correct_json_str = st.text_area(
            "Correct output (edit the JSON)",
            height=300,
            key="correction_correct_output",
        )

        correction_reason = st.text_input(
            "What was wrong and why?",
            placeholder="e.g. v0 should be state/vm not state/vx because this is a 2D projectile",
            key="correction_reason",
        )

        available_tags = [
            "ambiguous_symbol", "wrong_scope_kind", "wrong_phase",
            "missing_phase_event", "wrong_regime_tag", "missing_given",
            "extra_given", "wrong_goal", "wrong_scenario",
            "vertical", "horizontal", "oblique", "1d_kinematics",
            "free_fall", "rough_surface", "multi_segment",
        ]
        selected_tags = st.multiselect(
            "Tags (for finding relevant corrections later)",
            options=available_tags,
            key="correction_tags",
        )
        custom_tag = st.text_input(
            "Custom tag (optional)",
            placeholder="e.g. friction_problem",
            key="correction_custom_tag",
        )

        save_clicked = st.form_submit_button("Save correction", type="primary")

    if save_clicked:
        if not correction_reason.strip():
            st.error("Please add a reason before saving.")
            return

        try:
            correct_output = _json.loads(correct_json_str)
        except _json.JSONDecodeError as exc:
            st.error(f"The corrected JSON is not valid: {exc}")
            return

        try:
            wrong_output = _json.loads(raw_payload)
        except _json.JSONDecodeError:
            wrong_output = {"raw": raw_payload}

        if correct_output == wrong_output:
            st.warning(
                "The corrected output is identical to the wrong output. "
                "Did you forget to edit it?"
            )
            return

        all_tags = list(selected_tags)
        if custom_tag.strip():
            all_tags.append(custom_tag.strip())

        scenario_id = (
            teacher_flow.ingestion.extraction_snapshot.scenario.resolved_scenario_id
            or teacher_flow.ingestion.extraction_snapshot.scenario.raw_scenario_id
        )

        example = CorrectionExample(
            statement=teacher_flow.ingestion.statement_text,
            wrong_output=wrong_output,
            correct_output=correct_output,
            correction_reason=correction_reason.strip(),
            tags=tuple(all_tags),
            scenario_id=scenario_id,
        )

        try:
            path = save_correction(example)
            _apply_corrected_analysis(teacher_flow, correct_json_str)
            st.success(f"Correction saved to {path.name} and applied to the current analysis.")
            st.rerun()
        except Exception as exc:
            st.error(f"Failed to save: {exc}")


def _render_saved_corrections() -> None:
    """Show all saved corrections in a sidebar expander."""
    corrections = load_corrections()
    if not corrections:
        return
    with st.sidebar:
        with st.expander(f"Saved corrections ({len(corrections)})", expanded=False):
            for i, c in enumerate(corrections, 1):
                st.markdown(f"**#{i}** — {c.scenario_id or 'unknown'}")
                st.caption(c.statement[:80] + ("..." if len(c.statement) > 80 else ""))
                st.caption(f"Reason: {c.correction_reason}")
                st.caption(f"Tags: {', '.join(c.tags) if c.tags else 'none'}")
                st.markdown("---")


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
    extraction = teacher_flow.ingestion
    prepared_ex = path_preparation.prepared_exercise
    summary_body_count = prepared_ex.scenario.body_count if prepared_ex is not None else scenario.body_count
    summary_phase_count = prepared_ex.scenario.phase_count if prepared_ex is not None else (
        len(snapshot.phase_events) or scenario.phase_count
    )

    st.write(
        {
            "flow_outcome_code": teacher_flow.outcome_code,
            "ingestion_outcome_code": teacher_flow.ingestion.outcome_code,
            "path_preparation_outcome_code": path_preparation.outcome_code,
            "path_generation_executed": teacher_flow.path_generation_executed,
            "body_count": summary_body_count,
            "phase_count": summary_phase_count,
            "summary": teacher_flow.summary,
        }
    )

    col1, col2, col3, col4, col5, col6 = st.columns(6)
    col1.metric("Ingestion", teacher_flow.ingestion.outcome_code)
    col2.metric("Path prep", path_preparation.outcome_code)
    col3.metric("Scoped path", "yes" if path_preparation.scoped_path_used else "no")
    scenario_label = scenario.resolved_scenario_id or scenario.raw_scenario_id or "-"
    if prepared_ex is not None and getattr(prepared_ex, "scenario_override", None) is not None:
        scenario_label = f"Dynamic ({scenario.raw_scenario_id})" if scenario.raw_scenario_id else "Dynamic"
    col4.metric("Scenario", scenario_label)
    col5.metric("Body count", summary_body_count)
    col6.metric("Phase count", summary_phase_count)

    if not path_preparation.scoped_path_used and not path_preparation.has_prepared_exercise:
        st.warning(
            "The scoped path did not produce an exercise. "
            "Check the extraction output and ingestion issues below."
        )

    st.write("Scenario resolution")
    scenario_payload = _scenario_hint_payload(scenario)
    if path_preparation.scoped_path_used and path_preparation.has_prepared_exercise:
        exercise = path_preparation.prepared_exercise
        if getattr(exercise, "scenario_override", None) is not None:
            scenario_payload = {
                "raw_scenario_id": scenario.raw_scenario_id,
                "resolved": "Dynamic",
                "body_count": exercise.scenario_override.body_count,
                "phase_count": exercise.scenario_override.phase_count,
                "used_registered_shape": False,
                "regime_segments_used": True,
            }
    st.table([scenario_payload])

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

    st.write("Extracted interactions")
    interaction_rows = _extracted_interaction_rows(extraction.raw_extraction_payload)
    if interaction_rows:
        st.table(interaction_rows)
    else:
        st.info("No interactions were extracted.")

    st.write("Rule families derived from regimes")
    derived_family_rows = _rule_family_rows(snapshot.regime_derived_families)
    if derived_family_rows:
        st.table(derived_family_rows)
    else:
        st.info("No regime-derived rule families are available.")

    if snapshot.phase_events:
        st.write("Extracted givens (scoped)")
        try:
            parsed_payload = _json.loads(extraction.raw_extraction_payload)
            raw_givens = parsed_payload.get("givens", [])
            if raw_givens:
                st.table(raw_givens)
            else:
                st.info("No givens were extracted.")
        except Exception:
            given_rows = _symbol_hint_rows(snapshot.givens)
            if given_rows:
                st.table(given_rows)
            else:
                st.info("No givens were extracted.")

        st.write("Extracted goal (scoped)")
        try:
            raw_goal = parsed_payload.get("goal", {})
            if raw_goal:
                st.table([raw_goal])
            else:
                st.info("No explicit goal was extracted.")
        except Exception:
            goal_rows = _single_symbol_row(snapshot.goal)
            if goal_rows:
                st.table(goal_rows)
            else:
                st.info("No explicit goal was extracted.")
    else:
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
    if path_preparation.has_prepared_exercise:
        exercise = path_preparation.prepared_exercise
        actual_scenario = exercise.scenario
        st.write("Prepared context")
        st.table([{
            "scenario_id": exercise.scenario_id,
            "body_count": actual_scenario.body_count,
            "phase_count": actual_scenario.phase_count,
        }])
    else:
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
                    "body_count": prepared_exercise["body_count"],
                    "phase_count": prepared_exercise["phase_count"],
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
    st.write("Derived relations")
    prepared_relation_rows = _prepared_relation_rows(path_preparation)
    if prepared_relation_rows:
        st.table(prepared_relation_rows)
    elif path_preparation.has_prepared_exercise:
        st.info("No derived relations were produced for this exercise.")
    else:
        st.info("No derived relations are available because no prepared exercise was built.")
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

    _render_correction_form_v2(teacher_flow)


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
    prepared_exercise: ExerciseDefinition | None = None,
) -> None:
    st.write(_matching_debug_summary_payload(teacher_paths, prepared_exercise))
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
    _render_saved_corrections()

    with st.form("prototype_v2_inspector_form"):
        mode = _MODE_CUSTOM
        teacher_statement = ""
        disable_scenario_limitation = False
        teacher_max_paths = st.selectbox(
            "Teacher max paths",
            _MAX_PATH_OPTIONS,
            index=_MAX_PATH_OPTIONS.index(80),
        )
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

    if analyze:
        teacher_flow_result: TeacherStatementPathFlowResult | None = None
        fixture_exercise_result: ExerciseDefinition | None = None
        saved_correction = _find_saved_correction_for_statement(teacher_statement)
        if saved_correction is not None:
            teacher_flow_result = generate_teacher_paths_from_statement(
                teacher_statement,
                _json.dumps(saved_correction.correct_output, ensure_ascii=False),
                max_paths=teacher_max_paths,
            )
        else:
            teacher_flow_result = generate_teacher_paths_from_live_statement(
                teacher_statement,
                restrict_to_registered_scenarios=not disable_scenario_limitation,
                max_paths=teacher_max_paths,
            )
        teacher_paths_result = teacher_flow_result.teacher_paths
        evaluation_exercise = (
            teacher_flow_result.ingestion.path_preparation.prepared_exercise
        )

        feedback_result: SubmissionEvaluationFeedback | None = None
        if (
            teacher_paths_result.path_tree is not None
            and teacher_paths_result.has_paths
            and evaluation_exercise is not None
        ):
            feedback_result = evaluate_submission(
                student_text,
                _exercise_context(evaluation_exercise),
                teacher_paths_result.path_tree,
                enable_llm_fallback=enable_student_llm_fallback,
            )

        st.session_state["teacher_flow"] = teacher_flow_result
        st.session_state["fixture_exercise"] = fixture_exercise_result
        st.session_state["teacher_paths"] = teacher_paths_result
        st.session_state["feedback"] = feedback_result
        st.session_state["analysis_done"] = True
        st.session_state["last_student_text"] = student_text
        st.session_state["last_enable_student_llm_fallback"] = enable_student_llm_fallback
        st.session_state["applied_saved_correction"] = saved_correction is not None

    if not st.session_state.get("analysis_done", False):
        st.info("Add a teacher statement, add a student submission, and click Analyze.")
        return

    teacher_flow = st.session_state.get("teacher_flow")
    teacher_paths = st.session_state.get("teacher_paths")
    feedback = st.session_state.get("feedback")

    teacher_tab, llm_tab, student_tab, matching_tab = st.tabs(
        ("Teacher", "LLM", "Student", "Matching Debug")
    )

    with teacher_tab:
        if st.session_state.get("applied_saved_correction", False):
            st.info(
                "Applied saved correction for this statement instead of re-running live LLM extraction."
            )
        _render_teacher_custom_result(teacher_flow)

    with llm_tab:
        _render_llm_result(mode, teacher_flow)

    with student_tab:
        _render_student_result(student_text, feedback)

    with matching_tab:
        _render_matching_debug(
            teacher_paths,
            feedback,
            teacher_flow.ingestion.path_preparation.prepared_exercise if teacher_flow is not None else None,
        )


if __name__ == "__main__":
    main()
