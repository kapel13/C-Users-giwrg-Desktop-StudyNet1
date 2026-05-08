"""Streamlit sidebar widget — LLM usage observability (PR-22).

Per PR-21 architecture decision: caching telemetry exposed as adapter
instance attributes (`last_call_usage`, `cumulative_usage`) so Streamlit
shows it without polluting the application DTO contract.

Per ARCH:3226 "no provider internals in DTOs" — this widget reads from
`container["llm_adapter"]` directly, NOT from `TeacherStatementPathFlowResult`.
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


def render_usage_sidebar(container: dict | None) -> None:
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

        if cum is not None:
            st.markdown("**Session total**")
            cost = _estimate_cost_usd(cum)
            c1, c2 = st.columns(2)
            c1.metric("Tokens", f"{cum.input_tokens + cum.output_tokens:,}")
            c2.metric("Cost", f"${cost:.4f}")
            st.metric("Cache hit rate", f"{cum.cache_hit_rate:.1%}")
            if st.button("Reset session") and hasattr(adapter, "reset_usage"):
                adapter.reset_usage()
                st.rerun()
        else:
            st.caption("No LLM calls yet.")
