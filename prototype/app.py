"""Thin Streamlit shell for the current StudyNet prototype."""

from __future__ import annotations

from dataclasses import asdict, is_dataclass
from pathlib import Path
import sys
from typing import Any

# Ensure the repo root is importable when Streamlit executes this file as a script.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

try:
    import streamlit as st
except ImportError:  # pragma: no cover - runtime guard for local setup
    st = None

from prototype.path_discovery.exercises import get_all_exercises
from prototype.path_discovery.models import ExerciseCase
from prototype.app_analysis import (
    INPUT_MODE_CUSTOM_STATEMENT,
    INPUT_MODE_PRESET_EXERCISE,
    AppAnalysisResult,
    run_app_analysis,
)
from prototype.recognizer.analysis_models import AttemptAnalysisResult

MAX_PATH_OPTIONS = (50, 100, 200, 500, 1000)
MAX_LENGTH_OPTIONS = (7, 30, 100)


def exercise_display_label(exercise: ExerciseCase) -> str:
    """Build a stable exercise label for the UI selector."""

    return f"{exercise.id} - {exercise.title}"


def load_exercise_options() -> dict[str, ExerciseCase]:
    """Return selector labels mapped to concrete exercise fixtures."""

    exercises = get_all_exercises()
    return {exercise_display_label(exercise): exercise for exercise in exercises}


def dataclass_to_jsonable(value: Any) -> Any:
    """Convert dataclasses into JSON-friendly payloads for st.json."""

    if is_dataclass(value):
        return asdict(value)
    return value


def best_teacher_path(
    teacher_variant_paths: tuple[tuple[str, ...], ...],
    best_teacher_path_index: int | None,
) -> tuple[str, ...] | None:
    """Return the alignment-selected teacher path, if one is available."""

    if best_teacher_path_index is None:
        return None
    if best_teacher_path_index < 0 or best_teacher_path_index >= len(teacher_variant_paths):
        return None
    return teacher_variant_paths[best_teacher_path_index]


def _build_teacher_metrics(analysis: AttemptAnalysisResult) -> dict[str, Any]:
    tree = analysis.teacher_path_tree
    return {
        "exercise_id": analysis.exercise_id,
        "exercise_title": analysis.exercise_title,
        "givens": tree.givens,
        "goal": tree.goal,
        "expected_value": analysis.expected_value,
        "path_count": tree.path_count,
        "optimal_path_count": len(tree.optimal_paths),
        "suboptimal_path_count": len(tree.suboptimal_paths),
        "is_complete": tree.is_complete,
        "truncated_by_depth": tree.truncated_by_depth,
        "truncated_by_paths": tree.truncated_by_paths,
        "max_depth": analysis.discovery_config_used.max_depth,
        "max_paths": analysis.discovery_config_used.max_paths,
    }


def _build_teacher_stats_rows(analysis: AttemptAnalysisResult) -> list[dict[str, Any]]:
    stats = analysis.teacher_path_tree.stats
    return [
        {"metric": "nodes_expanded", "value": stats.nodes_expanded},
        {"metric": "variants_applied", "value": stats.variants_applied},
        {"metric": "compute_exceptions", "value": stats.compute_exceptions},
        {"metric": "non_finite_results", "value": stats.non_finite_results},
        {"metric": "depth_pruned", "value": stats.depth_pruned},
        {"metric": "paths_limit_hit", "value": stats.paths_limit_hit},
    ]


def _build_path_diagnostic_rows(analysis: AttemptAnalysisResult) -> list[dict[str, Any]]:
    stats = analysis.teacher_path_tree.stats
    return [
        {"metric": "successful_paths_found", "value": stats.successful_paths_found},
        {"metric": "dead_end_paths", "value": stats.dead_end_paths},
        {"metric": "depth_pruned_paths", "value": stats.depth_pruned_paths},
        {
            "metric": "pending_paths_when_stopped",
            "value": stats.pending_paths_when_stopped,
        },
    ]


def _build_teacher_path_rows(analysis: AttemptAnalysisResult) -> list[dict[str, Any]]:
    goal = analysis.teacher_path_tree.goal
    return [
        {
            "path_index": index - 1,
            "display_index": index,
            "length": path.length,
            "optimal": path.optimal_candidate,
            "suboptimal": path.valid_suboptimal,
            "label": path.label,
            "result": _format_path_result(goal, path.goal_value),
            "variant_ids": tuple(path.variant_chain),
        }
        for index, path in enumerate(analysis.teacher_path_tree.paths, start=1)
    ]


def _format_path_result(goal: str, goal_value: float | None) -> str | None:
    if goal_value is None:
        return None
    if float(goal_value).is_integer():
        return f"{goal} = {int(goal_value)}"
    return f"{goal} = {goal_value:.6g}"

def _teacher_path_quality_label(path: Any) -> str:
    if path.optimal_candidate:
        return "optimal"
    if path.valid_suboptimal:
        return "suboptimal"
    return "unclassified"


def _build_teacher_path_expander_label(goal: str, path_index: int, path: Any) -> str:
    quality = _teacher_path_quality_label(path)
    result = _format_path_result(goal, path.goal_value) or "no result"
    return f"Path {path_index + 1} | {quality} | length {path.length} | {result}"


def _format_used_inputs(used_inputs: dict[str, Any]) -> str:
    if not used_inputs:
        return ""
    parts: list[str] = []
    for key, value in used_inputs.items():
        if isinstance(value, float) and float(value).is_integer():
            parts.append(f"{key}={int(value)}")
        else:
            parts.append(f"{key}={value:.6g}" if isinstance(value, float) else f"{key}={value}")
    return ", ".join(parts)


def _build_teacher_path_step_rows(path: Any) -> list[dict[str, Any]]:
    return [
        {
            "step_index": index,
            "variant_id": step.variant_id,
            "skill_code": step.skill_code,
            "variant_name": step.variant_name or None,
            "formula_text": step.formula_text or None,
            "used_inputs": _format_used_inputs(step.used_inputs),
            "produced": step.produced,
            "produced_value": step.produced_value,
        }
        for index, step in enumerate(path.steps, start=1)
    ]


def _build_teacher_path_detail_payload(goal: str, path_index: int, path: Any) -> dict[str, Any]:
    return {
        "path_index": path_index,
        "display_index": path_index + 1,
        "quality": _teacher_path_quality_label(path),
        "optimal": path.optimal_candidate,
        "suboptimal": path.valid_suboptimal,
        "length": path.length,
        "signature": path.signature,
        "variant_chain": tuple(path.variant_chain),
        "result": _format_path_result(goal, path.goal_value),
        "label": path.label or None,
    }


def _build_recognized_line_rows(analysis: AttemptAnalysisResult) -> list[dict[str, Any]]:
    return [
        {
            "line_no": step.line_no,
            "kind": step.kind,
            "status": step.status,
            "variant_id": step.variant_id,
            "skill_code": step.skill_code,
            "produced": step.produced,
            "notes": step.notes,
        }
        for step in analysis.recognition_result.steps
    ]


def _build_formula_block_rows(analysis: AttemptAnalysisResult) -> list[dict[str, Any]]:
    return [
        {
            "line_nos": block.line_nos,
            "skill_code": block.skill_code,
            "base_variant_id": block.base_variant_id,
            "effective_variant_id": block.effective_variant_id,
            "effective_produced": block.effective_produced,
            "notes": block.notes,
        }
        for block in analysis.formula_blocks
    ]


def _build_trace_rows(analysis: AttemptAnalysisResult) -> list[dict[str, Any]]:
    return [
        {
            "step_index": step.step_index,
            "variant_id": step.variant_id,
            "skill_code": step.skill_code,
            "produced": step.produced,
            "source_line_nos": step.source_line_nos,
            "notes": step.notes,
        }
        for step in analysis.student_trace.steps
    ]


def _build_effective_context_payload(app_result: AppAnalysisResult) -> dict[str, Any] | None:
    if app_result.effective_llm_context is None:
        return None
    return {
        "scenario_id": app_result.effective_llm_context.scenario_id,
        "givens": app_result.effective_llm_context.givens,
        "goal": app_result.effective_llm_context.goal,
        "allowed_skill_codes": app_result.effective_llm_context.allowed_skill_codes,
    }


def render_teacher_panel(analysis: AttemptAnalysisResult) -> None:
    st.subheader("Teacher")
    metrics = _build_teacher_metrics(analysis)
    path_diagnostics = _build_path_diagnostic_rows(analysis)
    st.write(metrics)

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Teacher paths", metrics["path_count"])
    col2.metric("Optimal paths", metrics["optimal_path_count"])
    col3.metric("Suboptimal paths", metrics["suboptimal_path_count"])
    col4.metric("Expected value", "-" if metrics["expected_value"] is None else metrics["expected_value"])

    diag1, diag2, diag3, diag4 = st.columns(4)
    diag1.metric("Successful paths", analysis.teacher_path_tree.stats.successful_paths_found)
    diag2.metric("Dead-end paths", analysis.teacher_path_tree.stats.dead_end_paths)
    diag3.metric("Depth-pruned paths", analysis.teacher_path_tree.stats.depth_pruned_paths)
    diag4.metric(
        "Pending paths when stopped",
        analysis.teacher_path_tree.stats.pending_paths_when_stopped,
    )

    st.write("Path-space diagnostics")
    st.table(path_diagnostics)

    st.write("Discovery stats")
    st.table(_build_teacher_stats_rows(analysis))

    st.write("Teacher variant paths")
    st.table(_build_teacher_path_rows(analysis))

    st.write("Detailed teacher paths")
    st.caption(
        f"Showing {analysis.teacher_path_tree.path_count} teacher paths in discovered order"
    )

    if not analysis.teacher_path_tree.paths:
        st.info("No teacher paths available.")
    else:
        goal = analysis.teacher_path_tree.goal
        for path_index, path in enumerate(analysis.teacher_path_tree.paths):
            with st.expander(
                _build_teacher_path_expander_label(goal, path_index, path),
                expanded=False,
            ):
                st.write(_build_teacher_path_detail_payload(goal, path_index, path))
                st.write("Path steps")
                st.table(_build_teacher_path_step_rows(path))


def render_llm_panel(app_result: AppAnalysisResult) -> None:
    st.subheader("LLM")

    if app_result.mode == INPUT_MODE_PRESET_EXERCISE or app_result.extracted_llm_context is None:
        st.info("No LLM extraction used in Preset Exercise mode.")
        return

    st.write("Raw extracted LLM context")
    st.json(dataclass_to_jsonable(app_result.extracted_llm_context))

    st.write("Extraction metadata")
    st.write(
        {
            "extraction_status": app_result.extraction_status,
            "goal_in_givens_guarded": app_result.goal_in_givens_guarded,
            "used_llm_scenario_id": app_result.used_llm_scenario_id,
            "used_llm_allowed_skill_codes": app_result.used_llm_allowed_skill_codes,
        }
    )

    st.write("Effective context used for path discovery")
    effective_payload = _build_effective_context_payload(app_result)
    if effective_payload is None:
        st.info("No effective LLM context was available for path discovery.")
    else:
        st.write(effective_payload)

    if app_result.warning_message:
        st.warning(app_result.warning_message)


def render_student_panel(analysis: AttemptAnalysisResult) -> None:
    summary = analysis.evaluation_summary

    st.subheader("Student")
    st.text_area("Student attempt", value=analysis.student_text, height=180, disabled=True)

    st.write("Evaluation summary")
    st.write(
        {
            "status": summary.status,
            "is_fully_correct": summary.is_fully_correct,
            "is_valid_method": summary.is_valid_method,
        }
    )

    st.write("Raw line recognition")
    st.table(_build_recognized_line_rows(analysis))

    st.write("Formula block inference")
    st.table(_build_formula_block_rows(analysis))

    st.write("Final student trace")
    st.table(_build_trace_rows(analysis))


def render_analytics_panel(analysis: AttemptAnalysisResult) -> None:
    alignment = analysis.alignment_result
    best_teacher = best_teacher_path(
        analysis.teacher_variant_paths,
        alignment.best_teacher_path_index,
    )

    st.subheader("Analytics / Debugging")
    st.write(
        {
            "alignment_status": alignment.status,
            "evaluation_status": analysis.evaluation_summary.status,
            "best_teacher_path_index": alignment.best_teacher_path_index,
            "best_teacher_variant_ids": alignment.best_teacher_variant_ids,
            "student_variant_ids": alignment.student_variant_ids,
            "matched_prefix_len": alignment.matched_prefix_len,
            "first_mismatch_index": alignment.first_mismatch_index,
            "expected_variant_id": alignment.expected_variant_id,
            "actual_variant_id": alignment.actual_variant_id,
            "missing_variant_ids": alignment.missing_variant_ids,
            "extra_variant_ids": alignment.extra_variant_ids,
        }
    )

    st.write("Selected teacher path vs student trace")
    teacher_col, student_col = st.columns(2)
    with teacher_col:
        st.write(
            {
                "best_teacher_path_index": alignment.best_teacher_path_index,
                "variant_ids": best_teacher,
            }
        )
    with student_col:
        st.write({"student_variant_ids": analysis.student_trace.variant_ids})

    st.write("Recognition result")
    st.json(dataclass_to_jsonable(analysis.recognition_result))

    st.write("Student trace")
    st.json(dataclass_to_jsonable(analysis.student_trace))

    st.write("Alignment result")
    st.json(dataclass_to_jsonable(analysis.alignment_result))

    st.write("Evaluation summary")
    st.json(dataclass_to_jsonable(analysis.evaluation_summary))


def render_missing_teacher_panel(app_result: AppAnalysisResult) -> None:
    st.subheader("Teacher")
    if app_result.warning_message:
        st.warning(app_result.warning_message)
    else:
        st.info("No teacher path analysis is available for this run.")

    if app_result.effective_exercise is not None:
        st.write(
            {
                "exercise_id": app_result.effective_exercise.id,
                "exercise_title": app_result.effective_exercise.title,
                "givens": app_result.effective_exercise.givens,
                "goal": app_result.effective_exercise.goal,
                "scenario_id": app_result.effective_exercise.scenario_id,
                "allowed_skill_codes": app_result.effective_exercise.allowed_skill_codes,
            }
        )


def render_missing_student_panel(app_result: AppAnalysisResult) -> None:
    st.subheader("Student")
    st.text_area("Student attempt", value=app_result.student_text, height=180, disabled=True)
    if app_result.warning_message:
        st.info(app_result.warning_message)
    else:
        st.info("Student-side analysis was not run for this attempt.")


def render_missing_analytics_panel(app_result: AppAnalysisResult) -> None:
    st.subheader("Analytics / Debugging")
    st.write(
        {
            "mode": app_result.mode,
            "extraction_status": app_result.extraction_status,
            "goal_in_givens_guarded": app_result.goal_in_givens_guarded,
        }
    )
    if app_result.warning_message:
        st.warning(app_result.warning_message)


def main() -> None:
    if st is None:  # pragma: no cover - defensive runtime guard
        raise RuntimeError(
            "Streamlit is not installed. Install dependencies and run "
            "'streamlit run prototype/app.py'."
        )

    st.set_page_config(page_title="StudyNet Prototype", layout="wide")
    st.title("StudyNet Prototype Inspector")
    st.caption("Thin UI shell over the existing analysis bundle.")

    options = load_exercise_options()
    labels = list(options.keys())
    default_index = next(
        (
            index
            for index, label in enumerate(labels)
            if options[label].id == "simple_velocity"
        ),
        0,
    )

    with st.form("attempt_analysis_form"):
        mode = st.radio(
            "Teacher input mode",
            [INPUT_MODE_PRESET_EXERCISE, INPUT_MODE_CUSTOM_STATEMENT],
            horizontal=True,
        )
        selected_label: str | None = None
        teacher_statement: str | None = None
        use_llm_scenario_id = True
        use_llm_allowed_skill_codes = True

        if mode == INPUT_MODE_PRESET_EXERCISE:
            selected_label = st.selectbox("Exercise", labels, index=default_index)
        else:
            teacher_statement = st.text_area(
                "Teacher statement",
                height=140,
                value="A car starts from rest with a=2 m/s^2 for t=10 s. Find v.",
            )
            toggle_col1, toggle_col2 = st.columns(2)
            use_llm_scenario_id = toggle_col1.checkbox(
                "Use LLM scenario_id",
                value=True,
            )
            use_llm_allowed_skill_codes = toggle_col2.checkbox(
                "Use LLM allowed_skill_codes",
                value=True,
            )

        limit_col1, limit_col2 = st.columns(2)
        max_paths = limit_col1.selectbox(
            "Max teacher paths",
            MAX_PATH_OPTIONS,
            index=0,
        )
        max_length = limit_col2.selectbox(
            "Max path length",
            MAX_LENGTH_OPTIONS,
            index=0,
        )

        student_text = st.text_area(
            "Student attempt",
            height=180,
            value="v = v0 + a*t\n20 = v0 + 2*3\n14 = v0",
        )
        submitted = st.form_submit_button("Analyze")

    if not submitted:
        st.info("Select an exercise, paste a student attempt, and click Analyze.")
        return

    try:
        app_result = run_app_analysis(
            mode=mode,
            student_text=student_text,
            exercise=options[selected_label] if selected_label is not None else None,
            statement_text=teacher_statement,
            use_llm_scenario_id=use_llm_scenario_id,
            use_llm_allowed_skill_codes=use_llm_allowed_skill_codes,
            max_depth=max_length,
            max_paths=max_paths,
        )
    except Exception as exc:  # pragma: no cover - UI safeguard
        st.error(f"Analysis failed: {exc}")
        return

    teacher_tab, llm_tab, student_tab, analytics_tab = st.tabs(
        ["Teacher", "LLM", "Student", "Analytics / Debugging"]
    )

    with teacher_tab:
        if app_result.attempt_analysis is None:
            render_missing_teacher_panel(app_result)
        else:
            render_teacher_panel(app_result.attempt_analysis)

    with llm_tab:
        render_llm_panel(app_result)

    with student_tab:
        if app_result.attempt_analysis is None:
            render_missing_student_panel(app_result)
        else:
            render_student_panel(app_result.attempt_analysis)

    with analytics_tab:
        if app_result.attempt_analysis is None:
            render_missing_analytics_panel(app_result)
        else:
            render_analytics_panel(app_result.attempt_analysis)


if __name__ == "__main__":
    main()
