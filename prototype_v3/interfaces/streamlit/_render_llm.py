"""Streamlit LLM Inspector tab — full ingestion data layout (PR-22).

Per PR-22 plan: shows everything from `TeacherStatementIngestionResult`:
  - extraction_snapshot (CoT reasoning, scenario, givens, goals)
  - parsed_exercise (per-body timelines: phases, events, segment regimes)
  - cross-body specs (interactions, relations, N3 pairs)
  - issues
  - raw extraction payload (collapsed)
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import streamlit as st

if TYPE_CHECKING:
    from prototype_v3.subject_modules.physics.ingestion.application.dto import (
        TeacherStatementPathFlowResult,
    )


_SEVERITY_COLOR = {"error": "🔴", "warning": "🟡", "info": "ℹ️"}


def _render_outcome_block(result: TeacherStatementPathFlowResult) -> None:
    st.markdown(f"**outcome_code:** `{result.outcome_code}`")
    st.markdown(f"**summary:** {result.summary}")
    st.caption(f"contract_version: `{result.contract_version}`")


def _render_cot_reasoning(snap) -> None:
    if snap.cot_reasoning:
        st.markdown("### Step 1 — CoT Reasoning")
        st.text_area("reasoning", snap.cot_reasoning, height=200, label_visibility="collapsed")
    else:
        st.caption("Step 1 reasoning empty (cached mode).")


def _render_givens(parsed) -> None:
    st.markdown("### Givens (parsed_exercise.known)")
    if not parsed.known:
        st.caption("(no givens)")
        return
    rows = [{"symbol": k, "value": v} for k, v in parsed.known.items()]
    st.dataframe(rows, hide_index=True, use_container_width=True)


def _render_goals(parsed) -> None:
    st.markdown("### Goals")
    rows = []
    for g in parsed.goals:
        rows.append(
            {
                "id": g.id,
                "label": g.label,
                "quantity": g.quantity,
                "extra_known": json.dumps(g.extra_known) if g.extra_known else "",
            }
        )
    st.dataframe(rows, hide_index=True, use_container_width=True)


def _render_body_timelines(parsed) -> None:
    st.markdown("### Per-body timelines")
    for bt in parsed.body_timelines:
        with st.expander(f"Body {bt.body}", expanded=True):
            st.markdown("**Phases (in order):** " + " → ".join(f"`{p}`" for p in bt.phases))
            if bt.phase_events:
                st.markdown("**Phase events:**")
                events_rows = [{"phase_id": k, "event": v} for k, v in bt.phase_events.items()]
                st.dataframe(events_rows, hide_index=True, use_container_width=True)
            if bt.segment_regimes:
                st.markdown("**Segment regimes:**")
                regime_rows = [
                    {
                        "from": s.from_phase,
                        "to": s.to_phase,
                        "tags": ", ".join(s.tags),
                    }
                    for s in bt.segment_regimes
                ]
                st.dataframe(regime_rows, hide_index=True, use_container_width=True)


def _render_cross_body(parsed) -> None:
    has_any = bool(parsed.interactions or parsed.relations or parsed.newton_third_law_pairs)
    if not has_any:
        return
    st.markdown("### Cross-body")
    if parsed.interactions:
        st.markdown("**Interactions (LLM-emitted):**")
        st.json([i.model_dump() for i in parsed.interactions])
    if parsed.relations:
        st.markdown("**Relations (mapper-derived):**")
        st.json([r.model_dump() for r in parsed.relations])
    if parsed.newton_third_law_pairs:
        st.markdown("**Newton 3rd-law pairs:**")
        st.json([n.model_dump() for n in parsed.newton_third_law_pairs])


def _render_issues(result: TeacherStatementPathFlowResult) -> None:
    issues = result.ingestion.issues
    if not issues:
        return
    st.markdown("### Issues")
    for issue in issues:
        icon = _SEVERITY_COLOR.get(issue.severity, "•")
        st.markdown(f"{icon} **`{issue.code}`** ({issue.field}): {issue.message}")


def _render_raw_payload(result: TeacherStatementPathFlowResult) -> None:
    """Pretty-print raw extraction payload as JSON; fall back to code block
    on parse failure with a visible warning.

    PR-C1 (closes finding 2.8): exception narrowed from bare `except` to
    `json.JSONDecodeError` so non-parse-related failures (e.g., Streamlit
    rendering bug) propagate visibly. The previous silent fallback masked
    debug signal — now a malformed payload triggers `st.warning` with the
    parse error, plus a code-block fallback so the teacher still sees the
    raw text.
    """
    payload = result.ingestion.raw_extraction_payload
    if not payload:
        return
    with st.expander("Raw extraction payload", expanded=False):
        try:
            st.json(json.loads(payload))
        except json.JSONDecodeError as exc:
            st.warning(f"Raw payload is not valid JSON ({exc.msg} at line {exc.lineno}, col {exc.colno})")
            st.code(payload, language="json")


def render_llm_tab(result: TeacherStatementPathFlowResult | None) -> None:
    if result is None:
        st.info("Submit a statement to see the LLM extraction.")
        return

    _render_outcome_block(result)
    snap = result.ingestion.extraction_snapshot
    _render_cot_reasoning(snap)

    parsed = result.ingestion.path_preparation.parsed_exercise
    if parsed is not None:
        _render_givens(parsed)
        _render_goals(parsed)
        _render_body_timelines(parsed)
        _render_cross_body(parsed)
    else:
        st.warning("No parsed_exercise (guarded ingestion).")

    _render_issues(result)
    _render_raw_payload(result)
