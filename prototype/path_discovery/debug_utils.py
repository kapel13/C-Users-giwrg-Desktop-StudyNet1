"""Debug and display utilities for PathTree inspection.

Used by conftest.py (--show-paths flag) and available for manual testing.
"""

from __future__ import annotations

from typing import Callable, Optional

from prototype.path_discovery.models import PathTree


def print_tree(tree: PathTree, writer: Optional[Callable[[str], None]] = None) -> None:
    """Print detailed path info for a PathTree.

    Args:
        tree: The PathTree to display.
        writer: Optional output function. Defaults to print().
    """
    def out(text: str = "") -> None:
        if writer:
            writer(text + "\n")
        else:
            print(text)

    out(f"  Goal: {tree.goal}")
    out(f"  Givens: {tree.givens}")
    out(f"  Paths found: {tree.path_count}")
    out(f"  Complete: {tree.is_complete}")

    s = tree.stats
    out(f"  Stats: nodes_expanded={s.nodes_expanded}, variants_applied={s.variants_applied}, "
        f"depth_pruned={s.depth_pruned}, compute_exceptions={s.compute_exceptions}, "
        f"non_finite={s.non_finite_results}, paths_limit_hit={s.paths_limit_hit}")

    for i, p in enumerate(tree.paths):
        tag = "OPTIMAL" if p.optimal_candidate else "suboptimal"
        out(f"")
        out(f"  Path {i} [{tag}] ({p.length} steps) -> {tree.goal} = {p.goal_value}")
        out(f"  Method: {p.method_chain}")
        out(f"  Formulas: {p.formula_chain}")
        for j, step in enumerate(p.steps):
            inputs = ", ".join(f"{k}={v}" for k, v in sorted(step.used_inputs.items()))
            out(f"    Step {j+1}: {step.formula_text}")
            out(f"            [{step.skill_code}] {step.variant_name}")
            out(f"            inputs: ({inputs})")
            out(f"            result: {step.produced} = {step.produced_value}")
