"""Streamlit teacher-side UI for the v3 ingestion + path-discovery pipeline (PR-22).

Per pr-details PR-22 §3 + plan-deviations PR-22 (DAG extension + usage observability widget).

Two main tabs:
  - Teacher: multi-goal PathTrees + per-path DAG render (graphviz/table fallback)
  - LLM Inspector: full ingestion data (CoT, givens, goals, body timelines, raw)

Sidebar:
  - LLM Usage (last call + session aggregate, PR-21 observability)

Modes (top dropdown):
  - Cached: paste / upload extraction_payload JSON, zero LLM calls
  - Live:   real LLM call via container["llm_adapter"] (Anthropic + caching)

NB: the Greek-family-display field MUST NOT appear in this file or any
helper — pinned by `tests/architecture/test_no_name_el_dependency.py`
per pr-details line 1676. v3.0 displays family names by `id` (English/dotted)
or `name_en` from YAML frontmatter.
"""

from __future__ import annotations

import contextlib

import streamlit as st

from prototype_v3.bootstrap.container import build_container
from prototype_v3.bootstrap.settings import BootstrapSettings
from prototype_v3.interfaces.streamlit._render_llm import render_llm_tab
from prototype_v3.interfaces.streamlit._render_teacher import render_teacher_tab
from prototype_v3.interfaces.streamlit._render_usage_sidebar import render_usage_sidebar
from prototype_v3.subject_modules.physics.ingestion.application.use_cases.generate_paths_from_live_statement import (
    generate_paths_from_live_statement,
)
from prototype_v3.subject_modules.physics.ingestion.application.use_cases.generate_paths_from_statement import (
    generate_paths_from_statement,
)


@st.cache_resource
def _get_container():
    settings = BootstrapSettings.from_env()
    return build_container(settings)


def _run_pipeline(mode: str, statement_text: str, extraction_payload: str | None):
    container = _get_container()
    if mode == "Cached" and extraction_payload:
        return generate_paths_from_statement(
            statement_text=statement_text,
            extraction_payload=extraction_payload,
            container=container,
        )
    return generate_paths_from_live_statement(
        statement_text=statement_text,
        container=container,
    )


def main() -> None:
    st.set_page_config(page_title="prototype_v3 inspector", layout="wide")
    st.title("prototype_v3 — Teacher-side Inspector")

    with st.sidebar:
        st.markdown("### Mode")
        mode = st.radio("mode", ("Cached", "Live"), label_visibility="collapsed", horizontal=True)

    with st.form("ingest_form"):
        statement_text = st.text_area(
            "Statement (Greek)",
            value="",
            height=120,
            placeholder="Σώμα μάζας 2 kg πέφτει από ύψος 5 m...",
        )
        extraction_payload = None
        if mode == "Cached":
            extraction_payload = st.text_area(
                "Extraction payload (parsed_exercise.json)",
                value="",
                height=180,
                placeholder='{"body_timelines": [...], "known": {...}, "goals": [...]}',
            )
        submitted = st.form_submit_button("Run pipeline", type="primary")

    result = st.session_state.get("result")
    if submitted:
        if not statement_text.strip():
            st.error("Statement is required.")
        elif mode == "Cached" and not (extraction_payload or "").strip():
            st.error("Cached mode requires an extraction payload.")
        else:
            try:
                result = _run_pipeline(mode, statement_text, extraction_payload)
                st.session_state["result"] = result
            except Exception as exc:
                st.exception(exc)
                result = None

    teacher_tab, llm_tab = st.tabs(("Teacher", "LLM Inspector"))
    with teacher_tab:
        render_teacher_tab(result)
    with llm_tab:
        render_llm_tab(result)

    with contextlib.suppress(Exception):
        render_usage_sidebar(_get_container())


main()
