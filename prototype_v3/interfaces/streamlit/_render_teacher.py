"""Streamlit Teacher tab — multi-goal PathTrees + per-path DAG (PR-22).

Per pr-details PR-22 §3 + plan-deviations PR-22 (DAG extension).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import streamlit as st

from prototype_v3.interfaces.streamlit._render_dag import render_path_dag

if TYPE_CHECKING:
    from prototype_v3.subject_modules.physics.ingestion.application.dto import (
        TeacherStatementPathFlowResult,
    )


_OUTCOME_BADGES = {
    "ready": ("✅", "green"),
    "needs_review": ("⚠️", "orange"),
    "fallback": ("🟠", "orange"),
    "weak": ("🟡", "orange"),
    "guarded": ("🔴", "red"),
}


def _render_outcome_banner(result: TeacherStatementPathFlowResult) -> None:
    icon, _color = _OUTCOME_BADGES.get(result.outcome_code, ("ℹ️", "gray"))
    st.markdown(f"### {icon} `{result.outcome_code}` — {result.summary}")


def _render_path_steps(path) -> None:
    rows = []
    for i, step in enumerate(path.steps):
        needs = ", ".join(n.render() for n in step.rule_needs) if step.rule_needs else "(none)"
        rows.append(
            {
                "#": i + 1,
                "rule_id": step.variant_id,
                "produces": step.produced.render(),
                "value": f"{step.produced_value:.4g}",
                "formula": step.formula_text or "",
                "needs": needs,
            }
        )
    st.dataframe(rows, hide_index=True, use_container_width=True)


def render_teacher_tab(result: TeacherStatementPathFlowResult | None) -> None:
    if result is None:
        st.info("Submit a statement to see paths.")
        return

    _render_outcome_banner(result)

    if not result.path_trees:
        st.warning("No path trees produced (guarded outcome). See LLM Inspector tab for details.")
        return

    parsed = result.ingestion.path_preparation.parsed_exercise
    goal_labels: dict[str, str] = {}
    if parsed is not None:
        goal_labels = {g.id: f"{g.id} — {g.label}" for g in parsed.goals}

    selected = st.selectbox(
        "Goal",
        list(result.path_trees.keys()),
        format_func=lambda gid: goal_labels.get(gid, gid),
    )

    tree = result.path_trees[selected]
    if not tree.paths:
        st.error(f"Goal `{selected}` is unreachable (empty path tree).")
        return

    st.markdown(f"**{len(tree.paths)} path(s) found**")
    if tree.paths_saturated:
        st.caption("⚠️ Path discovery saturated `max_paths` cap — more paths may exist.")

    for i, path in enumerate(tree.paths):
        with st.expander(f"Path {i + 1} — {len(path.steps)} step(s)", expanded=(i == 0)):
            tab_steps, tab_dag = st.tabs(("Steps", "DAG"))
            with tab_steps:
                _render_path_steps(path)
            with tab_dag:
                if path.dag is not None:
                    render_path_dag(path.dag)
                else:
                    st.info("DAG not pre-built for this path (legacy construction).")
