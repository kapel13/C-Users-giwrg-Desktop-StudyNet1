"""Smoke checks for the prototype_v2 Streamlit shell."""

from __future__ import annotations

from prototype_v2.llm_ingestion.application.use_cases.generate_teacher_paths_from_statement import (
    generate_teacher_paths_from_statement,
)
from prototype_v2.interfaces.streamlit import app


def test_streamlit_app_imports_and_exposes_main():
    assert callable(app.main)
    assert (app.PROJECT_ROOT / "prototype_v2").exists()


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
    preview_rows = app._teacher_path_rows(flow.teacher_paths)
    step_rows = app._teacher_path_step_rows(flow.teacher_paths, 1)

    assert any(row["metric"] == "path_count" and row["value"] > 0 for row in metric_rows)
    assert preview_rows
    assert preview_rows[0]["signature"]
    assert step_rows
    assert step_rows[0]["variant_id"]


def test_streamlit_llm_helpers_expose_structured_scenario_and_symbol_rows():
    flow = generate_teacher_paths_from_statement(
        "A horizontal launch starts from height 20 m with g = 10 m/s^2.",
        (
            '{"scenario_id":"horizontal_launch","body_count":1,"phase_count":2,'
            '"givens":[{"symbol":"y0","value":20,"unit":"m"},{"symbol":"g","value":10,"unit":"m/s^2"}],'
            '"goal":"t"}'
        ),
    )

    scenario_payload = app._scenario_hint_payload(flow.ingestion.extraction_snapshot.scenario)
    given_rows = app._symbol_hint_rows(flow.ingestion.extraction_snapshot.givens)
    goal_rows = app._single_symbol_row(flow.ingestion.extraction_snapshot.goal)
    prepared_context = app._prepared_context_payload(flow.ingestion.path_preparation)
    prepared_exercise = app._prepared_exercise_payload(flow.ingestion.path_preparation)

    assert scenario_payload["resolved_scenario_id"] == "horizontal_launch"
    assert scenario_payload["phase_count"] == 2
    assert given_rows[0]["raw_symbol"] == "y0"
    assert given_rows[0]["numeric_value"] == 20.0
    assert given_rows[1]["unit"] == "m/s^2"
    assert goal_rows[0]["raw_symbol"] == "t"
    assert prepared_context == {
        "scenario_id": "horizontal_launch",
        "body_count": 1,
        "phase_count": 2,
    }
    assert prepared_exercise["goal"] == "dt_p0_p1_b1"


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
