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
