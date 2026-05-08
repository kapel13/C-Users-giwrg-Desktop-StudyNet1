"""Streamlit sidebar widget — LLM usage observability (PR-22, PR-C1).

Per PR-21 architecture decision: caching telemetry exposed as adapter
instance attributes (`last_call_usage`, `cumulative_usage`) so Streamlit
shows it without polluting the application DTO contract.

Per ARCH:3226 "no provider internals in DTOs" — this widget reads from
`container["llm_adapter"]` directly, NOT from `TeacherStatementPathFlowResult`.

PR-C1 (2026-05-08): added `session_delta` parameter for session-scoped
usage display (closes finding 2.6 — pre-PR-C1 the widget showed
server-lifetime cumulative, which under `@st.cache_resource` aggregates
ALL sessions' activity since server start). The delta is computed in
`app.py::_session_usage_delta()` from a baseline snapshot taken at session
init. Backward compat: `session_delta=None` falls back to displaying
adapter's full cumulative.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

# Anthropic Opus 4.7 pricing — USD per 1M tokens.
# Verified empirically 2026-05-08 against Anthropic Console pricing page:
# base input $5/M, output $25/M. Pre-2026-05 ARCH:4309 documented $15/$75
# (3× higher) which was outdated; corrected here per LT-2 finding.
_INPUT_USD_PER_M = 5.0
_OUTPUT_USD_PER_M = 25.0
_CACHE_WRITE_USD_PER_M = 6.25  # 25% premium over input (1.25× of $5)
_CACHE_READ_USD_PER_M = 0.50  # 10% of input cost (0.10× of $5)


def _estimate_cost_usd(stats: Any) -> float:
    return (
        stats.input_tokens * _INPUT_USD_PER_M / 1_000_000
        + stats.output_tokens * _OUTPUT_USD_PER_M / 1_000_000
        + stats.cache_create_tokens * _CACHE_WRITE_USD_PER_M / 1_000_000
        + stats.cache_read_tokens * _CACHE_READ_USD_PER_M / 1_000_000
    )


def render_usage_sidebar(
    container: dict | None,
    *,
    session_delta: Any = None,
) -> None:
    """Render LLM-usage sidebar widget.

    Args:
      container: bootstrap container holding `llm_adapter`. None → no-op.
      session_delta: per-session usage delta (UsageStats-shaped). When
        provided, the «This session» panel uses it instead of adapter's
        full cumulative. PR-C1 (closes finding 2.6).
    """
    if container is None:
        return
    adapter = container.get("llm_adapter")
    if adapter is None:
        return

    with st.sidebar:
        st.markdown("### LLM Usage")
        last = getattr(adapter, "last_call_usage", None)
        cum = getattr(adapter, "cumulative_usage", None)

        if last is not None:
            st.markdown("**Last call**")
            c1, c2 = st.columns(2)
            c1.metric("Input", f"{last.input_tokens:,}")
            c2.metric("Output", f"{last.output_tokens:,}")
            c1.metric("Cache read", f"{last.cache_read_tokens:,}")
            c2.metric("Cache write", f"{last.cache_create_tokens:,}")

        # Per-session view (PR-C1). When `session_delta` is supplied,
        # display it as «This session»; otherwise fall back to adapter's
        # full cumulative labeled as «Server total».
        display_stats = session_delta if session_delta is not None else cum
        display_label = "This session" if session_delta is not None else "Server total (since restart)"

        if display_stats is not None and (
            display_stats.input_tokens > 0
            or display_stats.output_tokens > 0
            or display_stats.cache_read_tokens > 0
            or display_stats.cache_create_tokens > 0
        ):
            st.markdown(f"**{display_label}**")
            cost = _estimate_cost_usd(display_stats)
            c1, c2 = st.columns(2)
            c1.metric("Tokens", f"{display_stats.input_tokens + display_stats.output_tokens:,}")
            c2.metric("Cost", f"${cost:.4f}")
            cache_total = display_stats.cache_read_tokens + display_stats.cache_create_tokens
            cache_hit = (
                display_stats.cache_read_tokens / cache_total if cache_total > 0 else 0.0
            )
            st.metric("Cache hit rate", f"{cache_hit:.1%}")
            if st.button("Reset adapter usage") and hasattr(adapter, "reset_usage"):
                adapter.reset_usage()
                # Also clear session baseline so next snapshot starts at 0.
                if "usage_baseline" in st.session_state:
                    del st.session_state["usage_baseline"]
                st.rerun()
        else:
            st.caption("No LLM calls yet this session.")
