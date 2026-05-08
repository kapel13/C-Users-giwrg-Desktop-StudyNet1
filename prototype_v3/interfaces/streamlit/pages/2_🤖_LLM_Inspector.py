"""🤖 LLM Inspector page — full ingestion data layout.

PR-UI-1 (2026-05-08). Reads `st.session_state["result"]` populated by
`pages/1_📋_Exercise.py` and delegates rendering to the existing
`_render_llm.render_llm_tab` helper.
"""

from __future__ import annotations

import streamlit as st

from prototype_v3.interfaces.streamlit._render_llm import render_llm_tab
from prototype_v3.interfaces.streamlit.app import _init_session_state, render_shared_sidebar


def main() -> None:
    st.set_page_config(page_title="LLM Inspector — prototype_v3", layout="wide")
    _init_session_state()
    render_shared_sidebar()

    st.title("🤖 LLM Inspector")
    result = st.session_state.get("result")
    if result is None:
        st.info("Run the pipeline from 📋 Exercise first.")
        return
    render_llm_tab(result)


main()
