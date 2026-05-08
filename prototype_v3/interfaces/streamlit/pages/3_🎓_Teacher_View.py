"""🎓 Teacher View page — multi-goal PathTrees + per-path DAG.

PR-UI-1 (2026-05-08). Reads `st.session_state["result"]` populated by
`pages/1_📋_Exercise.py` and delegates rendering to the existing
`_render_teacher.render_teacher_tab` helper.

Header surfaces the current `DiscoveryConfig` settings used to produce the
result, so the teacher knows under which BFS limits the displayed paths
were discovered.
"""

from __future__ import annotations

import streamlit as st

from prototype_v3.interfaces.streamlit._render_teacher import render_teacher_tab
from prototype_v3.interfaces.streamlit.app import _init_session_state, render_shared_sidebar


def main() -> None:
    st.set_page_config(page_title="Teacher View — prototype_v3", layout="wide")
    _init_session_state()
    render_shared_sidebar()

    st.title("🎓 Teacher View")
    cfg = st.session_state["discovery_config"]
    st.caption(
        f"Running with `max_paths={cfg.max_paths}`, `max_depth={cfg.max_depth}`, "
        f"`max_total_states={cfg.max_total_states:,}`"
    )

    result = st.session_state.get("result")
    if result is None:
        st.info("Run the pipeline from 📋 Exercise first.")
        return
    render_teacher_tab(result)


main()
