"""Streamlit teacher-side UI for the v3 ingestion + path-discovery pipeline (PR-22, PR-UI-1).

PR-UI-1 (2026-05-08): split single-page app into three pages under `pages/`:
  - 📋 Exercise (statement + parsed_exercise + DiscoveryConfig sliders + Run)
  - 🤖 LLM Inspector (CoT, givens, goals, body timelines, raw payload)
  - 🎓 Teacher View (PathTrees + per-path DAG)

This file is the entry point (`streamlit run prototype_v3/interfaces/streamlit/app.py`)
and the landing page. Responsibilities:
  - Global mode toggle (Cached / Live) — persisted in `st.session_state["mode"]`
  - Cached container construction (`@st.cache_resource`)
  - Shared sidebar (LLM usage observability widget)
  - State init for cross-page persistence

The form + pipeline-runner moved to `pages/1_📋_Exercise.py`. The two
inspector tabs moved to `pages/2_🤖_LLM_Inspector.py` and
`pages/3_🎓_Teacher_View.py`.

NB: the Greek-family-display field MUST NOT appear in this file or any
helper — pinned by `tests/architecture/test_no_name_el_dependency.py`.
v3.0 displays family names by `id` (English/dotted) or `name_en` from
YAML frontmatter.
"""

from __future__ import annotations

import contextlib
from typing import Any, cast

import streamlit as st

from prototype_v3.bootstrap.container import Container, build_container
from prototype_v3.bootstrap.settings import BootstrapSettings
from prototype_v3.interfaces.streamlit._render_usage_sidebar import render_usage_sidebar
from prototype_v3.path_discovery.engines.numerical_bfs.discovery_engine import (
    DiscoveryConfig,
)


@st.cache_resource
def get_container() -> Container:
    """Cached container — single instance shared across pages + sessions.

    Each page imports this function to access `llm_adapter`, `correction_store`,
    etc. without re-constructing them.
    """
    settings = BootstrapSettings.from_env()
    return build_container(settings)


def _init_session_state() -> None:
    """Pin session_state keys so cross-page reads never KeyError.

    Streamlit re-runs the script on every interaction; defaults must be
    idempotent. Call this at the top of every page (and from main()).
    """
    st.session_state.setdefault("mode", "Cached")
    st.session_state.setdefault("result", None)
    st.session_state.setdefault("statement_text", "")
    st.session_state.setdefault("extraction_payload", "")
    st.session_state.setdefault("discovery_config", DiscoveryConfig())


def render_shared_sidebar() -> None:
    """Render mode toggle + usage widget. Called from every page.

    Streamlit's auto-generated multi-page sidebar lists pages; this helper
    adds the v3-specific controls + telemetry on top of that.
    """
    with st.sidebar:
        st.markdown("### Mode")
        mode = st.radio(
            "mode",
            ("Cached", "Live"),
            index=0 if st.session_state.get("mode", "Cached") == "Cached" else 1,
            label_visibility="collapsed",
            horizontal=True,
            key="mode_radio",
        )
        st.session_state["mode"] = mode

        st.divider()

        result = st.session_state.get("result")
        if result is not None:
            st.markdown("### Status")
            st.success(f"Result loaded — outcome `{result.outcome_code}`")
            if st.button("Clear result"):
                st.session_state["result"] = None
                st.rerun()
        else:
            st.caption("No result yet — go to 📋 Exercise.")

    with contextlib.suppress(Exception):
        # cast: `render_usage_sidebar` takes `dict | None` (legacy contract);
        # `Container` is a TypedDict — runtime-compatible (dict-like) but
        # mypy needs the explicit cast. Sprint 4 PR-C2 may tighten this.
        render_usage_sidebar(cast("dict[str, Any] | None", get_container()))


def _is_streamlit_entrypoint() -> bool:
    """True iff this module is the file Streamlit was invoked on.

    Streamlit runs the entry-point file via `runpy`, setting `__name__` to
    `"__main__"`. When other pages do `from ...app import ...`, the import
    machinery sets `__name__` to the dotted module path instead. This guard
    prevents `main()` from running (and rendering the landing page UI) when
    pages 1-3 import helper functions from app.py.
    """
    return __name__ == "__main__"


def main() -> None:
    st.set_page_config(page_title="prototype_v3 inspector", layout="wide")
    _init_session_state()

    st.title("prototype_v3 — Teacher-side Inspector")
    st.markdown(
        """
        ### Welcome — pick a page from the sidebar

        - **📋 Exercise** — paste a statement + parsed_exercise (Cached) or just a
          statement (Live), tune `DiscoveryConfig`, and run the pipeline.
        - **🤖 LLM Inspector** — review what the LLM extracted: CoT reasoning,
          givens, goals, body timelines, cross-body specs, raw payload.
        - **🎓 Teacher View** — explore the discovered PathTrees per goal, plus
          per-path DAG (with PR-DAG-1 rich nodes + edge labels).

        Run `📋 Exercise` first — the other pages display whatever is in
        `st.session_state["result"]`.
        """
    )

    render_shared_sidebar()


if _is_streamlit_entrypoint():
    main()
