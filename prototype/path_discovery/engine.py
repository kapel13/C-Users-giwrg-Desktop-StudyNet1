"""
BFS path discovery engine — finds ALL valid paths from givens to a target quantity.

Algorithm summary:
- FIFO queue for BFS (shortest paths found first)
- Each expansion: find applicable variants, compute one new quantity, produce new state
- Goal reached → store full path, do NOT expand further
- Branch-local cycle prevention: a variant is skipped if its produced quantity
  already exists in the CURRENT branch state (not a global visited set)
- Two different skill sequences may arrive at the same final state;
  both are preserved if both are valid
- Hard safety bounds: MAX_DEPTH=7, MAX_PATHS=50
- Numeric safety: NaN/inf/division-by-zero results silently skip the variant
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field
from typing import Optional

from prototype.path_discovery.models import (
    DiscoveryStats,
    Path,
    PathStep,
    PathTree,
    SkillVariant,
    State,
)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

MAX_DEPTH: int = 7
MAX_PATHS: int = 50


@dataclass
class DiscoveryConfig:
    """Optional overrides for engine limits."""

    max_depth: int = MAX_DEPTH
    max_paths: int = MAX_PATHS


# ---------------------------------------------------------------------------
# Core helpers
# ---------------------------------------------------------------------------


def applicable_variants(
    state: State,
    variants: list[SkillVariant],
) -> list[SkillVariant]:
    """Return variants whose prerequisites are met AND whose produced
    quantity does NOT already exist in state (branch-local cycle rule)."""
    result: list[SkillVariant] = []
    for v in variants:
        if state.has_all(v.needs) and not state.has(v.produces):
            result.append(v)
    return result


def apply_variant(
    state: State,
    variant: SkillVariant,
    stats: Optional[DiscoveryStats] = None,
) -> Optional[tuple[State, PathStep]]:
    """Apply a variant to a state. Returns (new_state, step) or None on failure.

    Failures (division by zero, sqrt negative, NaN, inf) are silently skipped.
    """
    # Gather inputs
    kwargs = {name: state.get(name) for name in variant.needs}

    # Compute
    try:
        value = variant.compute_fn(**kwargs)
    except Exception:
        if stats is not None:
            stats.compute_exceptions += 1
        return None

    # Numeric safety: reject NaN, inf, non-finite
    if not math.isfinite(value):
        if stats is not None:
            stats.non_finite_results += 1
        return None

    # Build new state and step
    new_state = state.with_quantity(variant.produces, value)
    step = PathStep(
        variant_id=variant.id,
        skill_code=variant.skill_code,
        produced=variant.produces,
        produced_value=value,
        used_inputs=kwargs,
        formula_text=variant.formula_text,
        variant_name=variant.name,
    )
    return new_state, step


# ---------------------------------------------------------------------------
# BFS discovery
# ---------------------------------------------------------------------------

# Queue item: (current_state, steps_so_far)
_QueueItem = tuple[State, list[PathStep]]


def discover_paths(
    givens: dict[str, float],
    goal: str,
    variants: list[SkillVariant],
    config: Optional[DiscoveryConfig] = None,
) -> PathTree:
    """BFS discovery of ALL valid paths from givens to goal.

    Returns a PathTree containing every discovered path within safety bounds.
    Paths are classified after discovery (shortest = optimal_candidate).
    """
    cfg = config or DiscoveryConfig()
    initial_state = State(quantities=dict(givens))
    tree = PathTree(goal=goal, givens=dict(givens))

    # Edge case: goal already in givens
    if initial_state.has(goal):
        tree.paths.append(Path(steps=[], label="goal_in_givens"))
        return tree

    queue: deque[_QueueItem] = deque()
    queue.append((initial_state, []))

    stats = tree.stats

    _hit_path_limit = False

    while queue and len(tree.paths) < cfg.max_paths:
        state, steps = queue.popleft()
        stats.nodes_expanded += 1

        # Depth guard
        if len(steps) >= cfg.max_depth:
            tree.truncated_by_depth = True
            stats.depth_pruned += 1
            continue

        for variant in applicable_variants(state, variants):
            result = apply_variant(state, variant, stats=stats)
            if result is None:
                continue

            stats.variants_applied += 1
            new_state, step = result
            new_steps = steps + [step]

            if new_state.has(goal):
                # Goal reached — store path, do NOT expand further
                tree.paths.append(Path(steps=new_steps))
                if len(tree.paths) >= cfg.max_paths:
                    _hit_path_limit = True
                    break
            else:
                # Continue expanding this branch
                queue.append((new_state, new_steps))

    # Truncated only if we hit the limit AND there was still work remaining
    if _hit_path_limit and queue:
        tree.truncated_by_paths = True
        stats.paths_limit_hit = True

    # Classify paths
    classify_paths(tree)
    return tree


# ---------------------------------------------------------------------------
# Path classification
# ---------------------------------------------------------------------------


def classify_paths(tree: PathTree) -> None:
    """Simple classification: shortest paths = optimal_candidate,
    longer valid paths = valid_suboptimal."""
    if not tree.paths:
        return

    min_len = min(p.length for p in tree.paths)
    for p in tree.paths:
        if p.length == min_len:
            p.optimal_candidate = True
            p.valid_suboptimal = False
        else:
            p.optimal_candidate = False
            p.valid_suboptimal = True
