"""Streamlit DAG renderer for one Path's PathDAG (PR-22, enriched in PR-DAG-1).

Per plan-deviations PR-22: extends spec with DAG-per-path rendering using
graphviz when available, table fallback when not.

PR-DAG-1 enrichment:
  - Edges labeled with the quantity render string (from
    `PathDAG.consumes_from`) — teachers see exactly which quantity flows
    along each edge.
  - Node color/style derived from `RuleNode.role` ("contributing" → solid
    green; "orphan" → dashed gray).
  - Per-orphan «activates via» badge in the table fallback enumerates
    each `ActivationContext` route disjunctively (any one suffices).
  - `contributing_layer_min` hint shown as a small badge on contributing
    nodes (informational only — useful for ranking display).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import streamlit as st

if TYPE_CHECKING:
    from prototype_v3.path_discovery.domain.path_dag import (
        ActivationContext,
        PathDAG,
        RuleNode,
    )


def _build_dot(dag: PathDAG) -> str:
    """Generate graphviz DOT source from a PathDAG.

    Contributing rules render as solid green nodes with a layer badge;
    orphan rules as dashed gray. Edges are labeled with the quantity
    render string (from `consumes_from`), so teachers see exactly which
    quantity flows along each rule→rule arrow. Initial-input quantities
    render as ellipse nodes feeding into the rules that consume them.
    """
    lines = [
        "digraph PathDAG {",
        "  rankdir=LR;",
        '  node [shape=box, fontname="monospace"];',
    ]
    for rule_id, node in dag.nodes.items():
        is_contrib = node.role == "contributing"
        color = "#a8e6a3" if is_contrib else "#d3d3d3"
        style = "filled,bold" if is_contrib else "filled,dashed"
        safe_id = _safe_id(rule_id)
        layer_badge = (
            f"\\nlayer>={node.activation.contributing_layer_min}" if is_contrib else ""
        )
        label = rule_id.replace('"', '\\"') + layer_badge
        lines.append(
            f'  {safe_id} [label="{label}", fillcolor="{color}", style="{style}"];'
        )
    # Quantity-level edges: iterate consumes_from for per-edge labels.
    for rule_id, edges in dag.consumes_from.items():
        for need_render, producer_id in edges.items():
            edge_label = need_render.replace('"', '\\"')
            lines.append(
                f'  {_safe_id(producer_id)} -> {_safe_id(rule_id)} '
                f'[label="{edge_label}", fontsize=9];'
            )
    # Inputs as ellipses (explicit yellow / implied light-blue).
    for q in sorted(dag.explicit_inputs):
        lines.append(
            f'  in_{_safe_id(q)} [label="{q}", shape=ellipse, '
            f'fillcolor="#fff7c0", style=filled];'
        )
    for q in sorted(dag.implied_inputs):
        lines.append(
            f'  in_{_safe_id(q)} [label="{q} (implied)", shape=ellipse, '
            f'fillcolor="#cce5ff", style=filled];'
        )
    lines.append("}")
    return "\n".join(lines)


def _safe_id(s: str) -> str:
    """Convert arbitrary string to a graphviz-safe node identifier."""
    return "n_" + "".join(c if c.isalnum() else "_" for c in s)


def _format_route(route: ActivationContext) -> str:
    """Render an ActivationContext as a teacher-readable conjunction string.

    Format: «c-prereqs: r1,r2 | o-prereqs: r3 | explicit: g | implied: ax»
    Empty fields are omitted.
    """
    parts: list[str] = []
    if route.contributing_prereqs:
        parts.append("c-prereqs: " + ", ".join(sorted(route.contributing_prereqs)))
    if route.orphan_prereqs:
        parts.append("o-prereqs: " + ", ".join(sorted(route.orphan_prereqs)))
    if route.explicit_inputs_needed:
        parts.append("explicit: " + ", ".join(sorted(route.explicit_inputs_needed)))
    if route.implied_inputs_needed:
        parts.append("implied: " + ", ".join(sorted(route.implied_inputs_needed)))
    return "  |  ".join(parts) if parts else "(no prereqs — fires from initial state)"


def _format_rule_node_routes(node: RuleNode) -> str:
    """Render all activation routes disjunctively for the table view.

    Single route: shown verbatim. Multiple routes: numbered «route 1 OR
    route 2 OR …» — pinned by §14.D matcher contract (any-route activates).
    """
    routes = node.all_routes
    if len(routes) == 1:
        return _format_route(routes[0])
    return " OR ".join(
        f"[route {i + 1}] {_format_route(r)}" for i, r in enumerate(routes)
    )


def render_dag_table(dag: PathDAG) -> None:
    """Tabular fallback when graphviz binary is unavailable."""
    st.markdown("**Inputs**")
    if dag.explicit_inputs:
        st.markdown("- Explicit: " + ", ".join(f"`{q}`" for q in sorted(dag.explicit_inputs)))
    if dag.implied_inputs:
        st.markdown("- Implied: " + ", ".join(f"`{q}`" for q in sorted(dag.implied_inputs)))
    st.markdown("**Rules**")
    rows = []
    for rule_id in sorted(dag.nodes.keys()):
        node = dag.nodes[rule_id]
        deps = sorted(dag.consumes_from.get(rule_id, {}).values())
        rows.append(
            {
                "rule_id": rule_id,
                "role": node.role,
                "depends_on": ", ".join(deps) if deps else "(initial)",
                "activates_via": _format_rule_node_routes(node),
                "layer_min": node.activation.contributing_layer_min,
            }
        )
    st.dataframe(rows, hide_index=True)


def render_path_dag(dag: PathDAG) -> None:
    """Render a PathDAG: graphviz primary, table fallback.

    PR-C1 (closes finding 2.7): exception narrowed from bare `except` to
    the specific failure modes — graphviz binary not on PATH, or the
    `graphviz` Python package not installed. Other exceptions (e.g., a
    bug in `_build_dot` itself) propagate for visible debugging instead
    of being silenced as «graphviz unavailable».
    """
    try:
        dot = _build_dot(dag)
        st.graphviz_chart(dot)
    except (ImportError, FileNotFoundError):
        # ImportError: `graphviz` Python package missing.
        # FileNotFoundError: defensive — current Streamlit renders DOT
        # client-side via vis.js (no subprocess), but kept for future-
        # proofing against pygraphviz fallbacks or version changes that
        # may shell out.
        st.info("Graphviz unavailable — showing table view.")
        render_dag_table(dag)
