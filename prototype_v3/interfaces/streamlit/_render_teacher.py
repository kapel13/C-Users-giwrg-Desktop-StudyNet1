"""Streamlit Teacher tab — multi-goal PathTrees + per-path DAG (PR-22, PR-C1).

Per pr-details PR-22 §3 + plan-deviations PR-22 (DAG extension) +
Sprint 4 PR-C1 §5 Step 6 (Diagnostics panel — surfaces PR-B1's
`blocking_fields` + `warning_codes` + `issues` to the teacher).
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

_SEVERITY_ICON = {"error": "🔴", "warning": "🟡", "info": "ℹ️"}


def _render_outcome_banner(result: TeacherStatementPathFlowResult) -> None:
    icon, _color = _OUTCOME_BADGES.get(result.outcome_code, ("ℹ️", "gray"))
    st.markdown(f"### {icon} `{result.outcome_code}` — {result.summary}")


def _render_diagnostics_panel(result: TeacherStatementPathFlowResult) -> None:
    """Surface PR-B1 reachability diagnostics + ingestion warnings for the
    teacher. Hidden when `outcome_code == "ready"` (no diagnostic noise on
    healthy exercises).

    Three sections (each shown only when populated):
      1. Per-goal `blocking_fields` from `PreconditionReport` — root prereqs
         that block goal derivation. Format: «Goal α: missing `vx|drop_0|b1`,
         `vy|drop_0|b1`. Add these to the exercise statement so the goal
         becomes reachable.»
      2. `warning_codes` (e.g. `collision_out_of_scope_v3`) — exercise-level
         caveats from Stage 2 that don't block but signal partial coverage.
      3. `issues` (Stage 1/2 ingestion problems) — IngestionIssue dataclass
         with `code`, `severity` (error/warning/info), `field`, `message`.
    """
    if result.outcome_code == "ready":
        return  # No diagnostic noise on healthy exercises.

    pp = result.ingestion.path_preparation
    issues = result.ingestion.issues
    blocking_fields = pp.blocking_fields
    warning_codes = pp.warning_codes

    # Skip the panel entirely if all three diagnostic sources are empty.
    has_blockers = any(blocking_fields.values())
    if not has_blockers and not warning_codes and not issues:
        return

    # Per-goal label lookup (so the panel can show «Goal α — vy at impact»).
    parsed = pp.parsed_exercise
    goal_labels: dict[str, str] = {}
    if parsed is not None:
        goal_labels = {g.id: g.label for g in parsed.goals}

    with st.expander("📋 Diagnostics — what's blocking this exercise?", expanded=True):
        # Section 1 — per-goal blockers (PR-B1 reachability output).
        if has_blockers:
            st.markdown("**🚧 Goal blockers** (root prereqs missing or non-derivable)")
            for goal_id in sorted(blocking_fields.keys()):
                blockers = blocking_fields[goal_id]
                if not blockers:
                    continue
                label = goal_labels.get(goal_id, goal_id)
                st.markdown(f"- **Goal `{goal_id}`** — _{label}_")
                blocker_items = "\n".join(f"  - `{b}`" for b in blockers)
                st.markdown(blocker_items)
            st.caption(
                "💡 Add the listed quantities to the exercise statement (or "
                "to `parsed_exercise.known` in Cached mode) so the goal "
                "becomes reachable."
            )

        # Section 2 — exercise-level warning codes.
        if warning_codes:
            if has_blockers:
                st.divider()
            st.markdown("**⚠️ Warnings** (exercise-level caveats)")
            for code in warning_codes:
                st.markdown(f"- `{code}`")

        # Section 3 — Stage 1/2 ingestion issues.
        if issues:
            if has_blockers or warning_codes:
                st.divider()
            st.markdown("**🩺 Ingestion issues**")
            for issue in issues:
                icon = _SEVERITY_ICON.get(issue.severity, "•")
                st.markdown(
                    f"{icon} **`{issue.code}`** ({issue.field}): {issue.message}"
                )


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
    _render_diagnostics_panel(result)  # PR-C1: hidden when outcome=ready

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
