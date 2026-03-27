"""Smoke checks for the prototype_v2 Streamlit shell."""

from __future__ import annotations

from prototype_v2.llm_ingestion.application.use_cases.generate_teacher_paths_from_statement import (
    generate_teacher_paths_from_statement,
)
from prototype_v2.interfaces.streamlit import app


_ENCOUNTER_STATEMENT = "Two bodies start simultaneously and meet after 10 s."
_ENCOUNTER_PAYLOAD = (
    '{"scenario_id":"kinematics_1d_const_accel","body_count":2,'
    '"phase_events":['
    '{"phase_id":"p0","event":"launch"},'
    '{"phase_id":"p1","event":"encounter"}],'
    '"regime_segments":['
    '{"from_phase":"p0","to_phase":"p1","tags":["constant_acceleration"]}],'
    '"givens":['
    '{"symbol":"v0","scope_kind":"state","phase":"p0","body":1,"value":0,"unit":"m/s"},'
    '{"symbol":"a","scope_kind":"segment","from_phase":"p0","to_phase":"p1","body":1,"value":5,"unit":"m/s^2"},'
    '{"symbol":"dt","scope_kind":"segment","from_phase":"p0","to_phase":"p1","body":1,"value":10,"unit":"s"},'
    '{"symbol":"v0","scope_kind":"state","phase":"p0","body":2,"value":20,"unit":"m/s"},'
    '{"symbol":"a","scope_kind":"segment","from_phase":"p0","to_phase":"p1","body":2,"value":2,"unit":"m/s^2"}],'
    '"goal":{"symbol":"v","scope_kind":"state","phase":"p1","body":2},'
    '"interactions":['
    '{"type":"encounter","phase":"p1","bodies":[1,2],"axes":["x"]}]}'
)

_ONE_BODY_STATEMENT = "A body starts from rest with acceleration 5 m/s^2 for 10 s."
_ONE_BODY_PAYLOAD = (
    '{"scenario_id":"kinematics_1d_const_accel","body_count":1,'
    '"phase_events":['
    '{"phase_id":"p0","event":"launch"},'
    '{"phase_id":"p1","event":"after_given_time"}],'
    '"regime_segments":['
    '{"from_phase":"p0","to_phase":"p1","tags":["constant_acceleration"]}],'
    '"givens":['
    '{"symbol":"v0","scope_kind":"state","phase":"p0","body":1,"value":0,"unit":"m/s"},'
    '{"symbol":"a","scope_kind":"segment","from_phase":"p0","to_phase":"p1","body":1,"value":5,"unit":"m/s^2"},'
    '{"symbol":"dt","scope_kind":"segment","from_phase":"p0","to_phase":"p1","body":1,"value":10,"unit":"s"}],'
    '"goal":{"symbol":"v","scope_kind":"state","phase":"p1","body":1}}'
)


def _encounter_flow():
    return generate_teacher_paths_from_statement(_ENCOUNTER_STATEMENT, _ENCOUNTER_PAYLOAD)


def _one_body_flow():
    return generate_teacher_paths_from_statement(_ONE_BODY_STATEMENT, _ONE_BODY_PAYLOAD)


def test_streamlit_app_imports_and_exposes_main():
    assert callable(app.main)
    assert (app.PROJECT_ROOT / "prototype_v2").exists()
    assert app._MAX_PATH_OPTIONS == (1, 20, 80, 240, 560, 1250, 3000, 40000, 200000)


def test_prepared_exercise_payload_includes_body_phase_and_relations():
    flow = _encounter_flow()

    payload = app._prepared_exercise_payload(flow.ingestion.path_preparation)

    assert payload is not None
    assert payload["scenario_id"] == "kinematics_1d_const_accel"
    assert payload["body_count"] == 2
    assert payload["phase_count"] == 2
    assert payload["goal"] == "vx_p1_b2"
    assert payload["givens"]["dt_p0_p1_b1"] == 10.0
    assert {row["kind"] for row in payload["relations"]} == {"same_x", "same_dt"}


def test_extracted_interaction_rows_are_stable():
    flow = _encounter_flow()

    rows = app._extracted_interaction_rows(flow.ingestion.raw_extraction_payload)

    assert rows == [
        {
            "type": "encounter",
            "phase": "p1",
            "bodies": [1, 2],
            "axes": ["x"],
        }
    ]


def test_derived_relation_rows_are_stable():
    flow = _encounter_flow()

    rows = app._prepared_relation_rows(flow.ingestion.path_preparation)

    assert rows == [
        {
            "kind": "same_x",
            "body_a": 1,
            "body_b": 2,
            "phase": "p1",
            "end_phase": "",
        },
        {
            "kind": "same_dt",
            "body_a": 1,
            "body_b": 2,
            "phase": "p0",
            "end_phase": "p1",
        },
    ]


def test_teacher_path_step_rows_include_family():
    flow = _encounter_flow()

    rows = app._teacher_path_step_rows(flow.teacher_paths, 1)

    assert rows
    assert all("family" in row for row in rows)
    assert any(row["family"] == "encounter.same_dt" for row in rows)


def test_one_body_no_relation_helpers_stay_clean():
    flow = _one_body_flow()

    payload = app._prepared_exercise_payload(flow.ingestion.path_preparation)
    relation_rows = app._prepared_relation_rows(flow.ingestion.path_preparation)
    overview = app._teacher_custom_overview(flow)
    matching_summary = app._matching_debug_summary_payload(
        flow.teacher_paths,
        flow.ingestion.path_preparation.prepared_exercise,
    )

    assert payload is not None
    assert payload["body_count"] == 1
    assert payload["phase_count"] == 2
    assert payload["relations"] == []
    assert relation_rows == []
    assert "relation_count" not in overview
    assert "relation_kinds" not in overview
    assert "relation_count" not in matching_summary
    assert "relation_kinds" not in matching_summary


def test_relation_bearing_case_is_visible_in_helper_surface():
    flow = _encounter_flow()

    overview = app._teacher_custom_overview(flow)
    matching_summary = app._matching_debug_summary_payload(
        flow.teacher_paths,
        flow.ingestion.path_preparation.prepared_exercise,
    )

    assert overview["relation_count"] == 2
    assert overview["relation_kinds"] == ("same_dt", "same_x")
    assert matching_summary["relation_count"] == 2
    assert matching_summary["relation_kinds"] == ("same_dt", "same_x")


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
