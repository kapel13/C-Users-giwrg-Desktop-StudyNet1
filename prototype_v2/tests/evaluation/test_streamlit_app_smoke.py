"""Smoke checks for the prototype_v2 Streamlit shell."""

from __future__ import annotations

from prototype_v2.llm_ingestion.application.use_cases.generate_teacher_paths_from_statement import (
    generate_teacher_paths_from_statement,
)
from prototype_v2.interfaces.streamlit import app


def test_streamlit_app_imports_and_exposes_main():
    assert callable(app.main)
    assert (app.PROJECT_ROOT / "prototype_v2").exists()
    assert app._MAX_PATH_OPTIONS == (20, 80, 240, 560, 1250, 3000, 40000)


def test_streamlit_jsonable_handles_teacher_flow_with_prepared_exercise():
    flow = generate_teacher_paths_from_statement(
        "A horizontal launch starts from height 20 m with g = 10 m/s^2.",
        (
            '{"scenario_id":"horizontal_launch","body_count":1,"phase_count":2,'
            '"givens":[{"symbol":"y0","value":20,"unit":"m"},{"symbol":"g","value":10,"unit":"m/s^2"}],'
            '"goal":"t"}'
        ),
    )

    payload = app._jsonable(flow.ingestion)

    assert payload["path_preparation"]["prepared_exercise"]["goal"] == "dt_p0_p1_b1"
    assert payload["path_preparation"]["prepared_exercise"]["givens"] == {
        "y_p0_b1": 20.0,
        "g": 10.0,
    }


def test_streamlit_teacher_helpers_expose_path_metrics_and_rows():
    flow = generate_teacher_paths_from_statement(
        "A horizontal launch starts from height 20 m with g = 10 m/s^2.",
        (
            '{"scenario_id":"horizontal_launch","body_count":1,"phase_count":2,'
            '"givens":[{"symbol":"y0","value":20,"unit":"m"},{"symbol":"g","value":10,"unit":"m/s^2"}],'
            '"goal":"t"}'
        ),
    )

    metric_rows = app._teacher_metric_rows(flow.teacher_paths)
    preview_rows = app._teacher_path_rows(flow.teacher_paths, include_signature=False)
    debug_preview_rows = app._teacher_path_rows(flow.teacher_paths)
    step_rows = app._teacher_path_step_rows(flow.teacher_paths, 1)
    goal_result_rows = app._teacher_goal_result_rows(
        flow.teacher_paths,
        flow.ingestion.path_preparation.prepared_exercise.goal,
        givens=flow.ingestion.path_preparation.prepared_exercise.givens,
    )

    assert any(row["metric"] == "path_count" and row["value"] > 0 for row in metric_rows)
    assert preview_rows
    assert "signature" not in preview_rows[0]
    assert debug_preview_rows[0]["signature"]
    assert step_rows
    assert step_rows[0]["variant_id"]
    assert goal_result_rows
    assert all("goal_value" in row and "path_count" in row for row in goal_result_rows)


def test_streamlit_llm_helpers_expose_structured_scenario_and_symbol_rows():
    flow = generate_teacher_paths_from_statement(
        "A horizontal launch starts from height 20 m with g = 10 m/s^2.",
        (
            '{"scenario_id":"horizontal_launch","body_count":1,'
            '"phase_events":['
            '{"phase_id":"p0","event":"launch"},'
            '{"phase_id":"p1","event":"impact"}],'
            '"regime_segments":['
            '{"from_phase":"p0","to_phase":"p1","tags":["free_flight","constant_acceleration"]}],'
            '"givens":['
            '{"symbol":"y0","scope_kind":"state","phase":"p0","from_phase":"","to_phase":"","body":1,"value":20,"unit":"m"},'
            '{"symbol":"g","scope_kind":"global","phase":"","from_phase":"","to_phase":"","body":null,"value":10,"unit":"m/s^2"}],'
            '"goal":{"symbol":"dt","scope_kind":"segment","phase":"","from_phase":"p0","to_phase":"p1","body":1,"value":null,"unit":""}}'
        ),
    )

    scenario_payload = app._scenario_hint_payload(flow.ingestion.extraction_snapshot.scenario)
    phase_rows = app._phase_event_rows(flow.ingestion.extraction_snapshot.phase_events)
    regime_rows = app._regime_segment_rows(flow.ingestion.extraction_snapshot.regime_segments)
    derived_family_rows = app._rule_family_rows(flow.ingestion.extraction_snapshot.regime_derived_families)
    given_rows = app._symbol_hint_rows(flow.ingestion.extraction_snapshot.givens)
    goal_rows = app._single_symbol_row(flow.ingestion.extraction_snapshot.goal)
    prepared_context = app._prepared_context_payload(flow.ingestion.path_preparation)
    prepared_exercise = app._prepared_exercise_payload(flow.ingestion.path_preparation)
    prepared_given_rows = app._prepared_given_rows(flow.ingestion.path_preparation)
    prepared_family_rows = app._prepared_rule_family_rows(flow.ingestion.path_preparation)

    assert scenario_payload["resolved_scenario_id"] == "horizontal_launch"
    assert scenario_payload["phase_count"] == 2
    assert scenario_payload["regime_segments_used"] is True
    assert phase_rows == [
        {"phase_id": "p0", "event": "launch"},
        {"phase_id": "p1", "event": "impact"},
    ]
    assert regime_rows == [
        {
            "from_phase": "p0",
            "to_phase": "p1",
            "tags": "free_flight, constant_acceleration",
        }
    ]
    assert any(row["rule_family"] == "projectile.constraint_horizontal_launch" for row in derived_family_rows)
    assert given_rows[0]["raw_symbol"] == "y0"
    assert given_rows[0]["numeric_value"] == 20.0
    assert given_rows[1]["unit"] == "m/s^2"
    assert goal_rows[0]["raw_symbol"] == "dt"
    assert prepared_context == {
        "scenario_id": "horizontal_launch",
        "body_count": 1,
        "phase_count": 2,
    }
    assert prepared_exercise["goal"] == "dt_p0_p1_b1"
    assert {"quantity": "y_p0_b1", "value": 20.0} in prepared_given_rows
    assert any(row["rule_family"] == "projectile.constraint_ground_impact_height" for row in prepared_family_rows)


def test_streamlit_line_feedback_rows_keep_recognition_metadata():
    from prototype_v2.submission_evaluation.application.dto import HumanFeedbackLine

    rows = app._line_feedback_rows(
        type(
            "_Feedback",
            (),
            {
                "line_feedback": (
                    HumanFeedbackLine(
                        index=1,
                        status="matched",
                        outcome_code="correct_complete",
                        message="ok",
                        raw_text="x = v0*t + 0.5*a*t^2",
                        recognition_mode="llm_fallback",
                        recognition_issue_code="",
                        interpreted_text="dx=vx0*t+0.5*ax*t^2",
                    ),
                )
            },
        )()
    )

    assert rows == [
        {
            "index": 1,
            "status": "matched",
            "outcome_code": "correct_complete",
            "recognition_mode": "llm_fallback",
            "recognition_issue_code": "",
            "interpreted_text": "dx=vx0*t+0.5*ax*t^2",
            "message": "ok",
            "raw_text": "x = v0*t + 0.5*a*t^2",
        }
    ]
