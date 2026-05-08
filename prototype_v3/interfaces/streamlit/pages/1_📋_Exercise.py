"""📋 Exercise page — statement + parsed_exercise + DiscoveryConfig sliders + Run.

PR-UI-1 (2026-05-08). The pipeline-runner lives here; the inspector pages
(LLM, Teacher) consume `st.session_state["result"]` populated by this page.

DiscoveryConfig sliders (max_paths, max_depth, max_total_states log₁₀)
make BFS limit behaviour debuggable from the UI without code edits — useful
for verifying A′ collapse semantics (e.g. set max_paths=10 and watch
`multi_goal_simple/gamma` saturate while A′ still groups by core).
"""

from __future__ import annotations

import math

import streamlit as st

from prototype_v3.interfaces.streamlit.app import (
    _init_session_state,
    get_container,
    render_shared_sidebar,
)
from prototype_v3.path_discovery.engines.numerical_bfs.discovery_engine import (
    DiscoveryConfig,
)
from prototype_v3.subject_modules.physics.ingestion.application.use_cases.generate_paths_from_live_statement import (
    generate_paths_from_live_statement,
)
from prototype_v3.subject_modules.physics.ingestion.application.use_cases.generate_paths_from_statement import (
    generate_paths_from_statement,
)


def _run_pipeline(
    mode: str,
    statement_text: str,
    extraction_payload: str | None,
    discovery_config: DiscoveryConfig,
):
    container = get_container()
    if mode == "Cached" and extraction_payload:
        return generate_paths_from_statement(
            statement_text=statement_text,
            extraction_payload=extraction_payload,
            container=container,
            discovery_config=discovery_config,
        )
    return generate_paths_from_live_statement(
        statement_text=statement_text,
        container=container,
        discovery_config=discovery_config,
    )


def main() -> None:
    st.set_page_config(page_title="Exercise — prototype_v3", layout="wide")
    _init_session_state()
    render_shared_sidebar()

    st.title("📋 Exercise")
    mode = st.session_state["mode"]
    st.caption(f"Mode: **{mode}** (toggle in sidebar)")

    # ------------------------------------------------------------------
    # Discovery config sliders — tune BFS limits live.
    # ------------------------------------------------------------------
    with st.expander("Discovery config (BFS limits)", expanded=False):
        col1, col2 = st.columns(2)
        with col1:
            max_paths = st.slider(
                "max_paths",
                min_value=10,
                max_value=20_000,
                value=st.session_state["discovery_config"].max_paths,
                step=10,
                help=(
                    "A′ cap. Counts UNIQUE contributing-cores post-PR-BFS-1. "
                    "Default 20_000 = 1250× headroom on max observed cores (16)."
                ),
            )
            max_depth = st.slider(
                "max_depth",
                min_value=3,
                max_value=30,
                value=st.session_state["discovery_config"].max_depth,
                step=1,
                help=(
                    "BFS depth cap. Higher = longer chains, more compute. "
                    "Default 10 covers all v3.0 acceptance fixtures."
                ),
            )
        with col2:
            current_log10 = round(
                math.log10(st.session_state["discovery_config"].max_total_states)
            )
            max_total_states_log10 = st.slider(
                "max_total_states (log₁₀)",
                min_value=4,
                max_value=7,
                value=current_log10,
                step=1,
                help=(
                    "Adversarial-input safety cap on visited-set size. "
                    "Surfaces via `PathTree.states_saturated`. Default 10⁶."
                ),
            )
        max_total_states = 10**max_total_states_log10

        new_config = DiscoveryConfig(
            max_paths=max_paths,
            max_depth=max_depth,
            max_total_states=max_total_states,
        )
        if new_config != st.session_state["discovery_config"]:
            st.session_state["discovery_config"] = new_config

        st.caption(
            f"Effective: max_paths={max_paths}, max_depth={max_depth}, "
            f"max_total_states={max_total_states:,}"
        )

    # ------------------------------------------------------------------
    # Statement + payload form.
    # ------------------------------------------------------------------
    with st.form("ingest_form"):
        statement_text = st.text_area(
            "Statement (Greek)",
            value=st.session_state["statement_text"],
            height=120,
            placeholder="Σώμα μάζας 2 kg πέφτει από ύψος 5 m...",
        )
        extraction_payload = ""
        if mode == "Cached":
            extraction_payload = st.text_area(
                "Extraction payload (parsed_exercise.json)",
                value=st.session_state["extraction_payload"],
                height=180,
                placeholder='{"body_timelines": [...], "known": {...}, "goals": [...]}',
            )
        submitted = st.form_submit_button("Run pipeline", type="primary")

    if submitted:
        st.session_state["statement_text"] = statement_text
        st.session_state["extraction_payload"] = extraction_payload
        if not statement_text.strip():
            st.error("Statement is required.")
        elif mode == "Cached" and not (extraction_payload or "").strip():
            st.error("Cached mode requires an extraction payload.")
        else:
            try:
                result = _run_pipeline(
                    mode,
                    statement_text,
                    extraction_payload,
                    st.session_state["discovery_config"],
                )
                st.session_state["result"] = result
                st.success(
                    f"Pipeline ran — outcome `{result.outcome_code}`. "
                    "Open 🤖 LLM Inspector or 🎓 Teacher View."
                )
            except Exception as exc:
                # Don't clobber prior `result` on transient failure — user
                # keeps last good state and can inspect new error inline.
                # (Post-impl review Medium #6.)
                st.exception(exc)


main()
