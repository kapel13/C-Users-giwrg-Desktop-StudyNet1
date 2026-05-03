"""Streamlit DAG renderer for one Path's PathDAG (PR-22).

Per plan-deviations PR-22: extends spec with DAG-per-path rendering using
graphviz when available, table fallback when not.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import streamlit as st

if TYPE_CHECKING:
    from prototype_v3.path_discovery.domain.path_dag import PathDAG


def _build_dot(dag: PathDAG) -> str:
    """Generate graphviz DOT source from a PathDAG.

    Contributing rules render as solid green nodes; non-contributing as
    faded gray. Dependency arrows point from upstream → downstream rule.
    Initial-input quantities render as ellipse nodes feeding into the
    rules that consume them.
    """
    lines = ["digraph PathDAG {", "  rankdir=LR;", '  node [shape=box, fontname="monospace"];']
    for rule_id in dag.rules:
        is_contrib = rule_id in dag.contributing_rules
        color = "#a8e6a3" if is_contrib else "#d3d3d3"
        style = "filled,bold" if is_contrib else "filled,dashed"
        safe_id = _safe_id(rule_id)
        label = rule_id.replace('"', '\\"')
        lines.append(f'  {safe_id} [label="{label}", fillcolor="{color}", style="{style}"];')
    for rule_id, deps in dag.dependencies.items():
        for dep in deps:
            lines.append(f"  {_safe_id(dep)} -> {_safe_id(rule_id)};")
    # Inputs as ellipses
    for q in sorted(dag.explicit_inputs):
        lines.append(f'  in_{_safe_id(q)} [label="{q}", shape=ellipse, fillcolor="#fff7c0", style=filled];')
    for q in sorted(dag.implied_inputs):
        lines.append(
            f'  in_{_safe_id(q)} [label="{q} (implied)", shape=ellipse, fillcolor="#cce5ff", style=filled];'
        )
    lines.append("}")
    return "\n".join(lines)


def _safe_id(s: str) -> str:
    """Convert arbitrary string to a graphviz-safe node identifier."""
    return "n_" + "".join(c if c.isalnum() else "_" for c in s)


def render_dag_table(dag: PathDAG) -> None:
    """Tabular fallback when graphviz binary is unavailable."""
    st.markdown("**Inputs**")
    if dag.explicit_inputs:
        st.markdown("- Explicit: " + ", ".join(f"`{q}`" for q in sorted(dag.explicit_inputs)))
    if dag.implied_inputs:
        st.markdown("- Implied: " + ", ".join(f"`{q}`" for q in sorted(dag.implied_inputs)))
    st.markdown("**Rules**")
    rows = []
    for rule_id in sorted(dag.rules):
        deps = sorted(dag.dependencies.get(rule_id, frozenset()))
        rows.append(
            {
                "rule_id": rule_id,
                "depends_on": ", ".join(deps) if deps else "(initial)",
                "contributing": rule_id in dag.contributing_rules,
            }
        )
    st.dataframe(rows, hide_index=True)


def render_path_dag(dag: PathDAG) -> None:
    """Render a PathDAG: graphviz primary, table fallback."""
    try:
        dot = _build_dot(dag)
        st.graphviz_chart(dot)
    except Exception:
        st.info("Graphviz unavailable — showing table view.")
        render_dag_table(dag)
