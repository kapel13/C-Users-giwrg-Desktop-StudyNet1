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
    ExerciseCase,
    Path,
    PathStep,
    PathTree,
    SkillVariant,
    State,
)
from prototype.path_discovery.scenarios import SCENARIO_CATALOG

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
        tree.stats.successful_paths_found = tree.path_count
        return tree

    queue: deque[_QueueItem] = deque()
    queue.append((initial_state, []))

    stats = tree.stats

    _hit_path_limit = False
    _pending_unprocessed_current_options = 0

    while queue and len(tree.paths) < cfg.max_paths:
        state, steps = queue.popleft()
        stats.nodes_expanded += 1

        # Depth guard
        if len(steps) >= cfg.max_depth:
            tree.truncated_by_depth = True
            stats.depth_pruned += 1
            stats.depth_pruned_paths += 1
            continue

        applicable = applicable_variants(state, variants)
        yielded_child_continuation = False

        for index, variant in enumerate(applicable):
            result = apply_variant(state, variant, stats=stats)
            if result is None:
                continue

            stats.variants_applied += 1
            new_state, step = result
            new_steps = steps + [step]

            if new_state.has(goal):
                # Goal reached — store path, do NOT expand further
                tree.paths.append(Path(steps=new_steps))
                yielded_child_continuation = True
                if len(tree.paths) >= cfg.max_paths:
                    _hit_path_limit = True
                    _pending_unprocessed_current_options = len(applicable) - (index + 1)
                    break
            else:
                # Continue expanding this branch
                queue.append((new_state, new_steps))
                yielded_child_continuation = True

        if not _hit_path_limit and not yielded_child_continuation:
            stats.dead_end_paths += 1

    # Hitting the path limit means the search was incomplete, even if the
    # queue is empty because we broke out mid-iteration on the current state.
    if _hit_path_limit:
        tree.truncated_by_paths = True
        stats.paths_limit_hit = True
        stats.pending_paths_when_stopped = len(queue) + _pending_unprocessed_current_options

    stats.successful_paths_found = tree.path_count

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


# ---------------------------------------------------------------------------
# Scenario-aware variant scoping
# ---------------------------------------------------------------------------


def filter_variants_for_scope(
    variants: list[SkillVariant],
    exercise: ExerciseCase,
) -> list[SkillVariant]:
    """Filter variants to only those admissible for an exercise's scope.

    Resolution:
    1. If the exercise has no scope (no scenario_id, no allowed_skill_codes,
       no allowed_variant_ids) → return all variants unchanged.
    2. Build the allowed skill_code set from the scenario baseline.
    3. Add any exercise-level allowed_skill_codes.
    4. Add any exercise-level allowed_variant_ids.
    5. A variant passes if its skill_code is in the allowed set
       OR its id is in the allowed variant ids.
    """
    if not exercise.has_scope:
        return variants

    # Start with scenario baseline (if any)
    allowed_codes: set[str] = set()
    if exercise.scenario_id:
        if exercise.scenario_id not in SCENARIO_CATALOG:
            raise ValueError(
                f"Unknown scenario_id={exercise.scenario_id!r} on exercise "
                f"{exercise.id!r}. Known scenarios: {sorted(SCENARIO_CATALOG)}"
            )
        scenario = SCENARIO_CATALOG[exercise.scenario_id]
        allowed_codes.update(scenario.allowed_skill_codes)

    # Exercise-level additions
    allowed_codes.update(exercise.allowed_skill_codes)
    allowed_ids: set[str] = set(exercise.allowed_variant_ids)

    return [
        v for v in variants
        if v.skill_code in allowed_codes or v.id in allowed_ids
    ]


def discover_exercise_paths(
    exercise: ExerciseCase,
    variants: list[SkillVariant],
    config: Optional[DiscoveryConfig] = None,
) -> PathTree:
    """Run discovery for an ExerciseCase with scenario-aware scoping.

    Applies filter_variants_for_scope first, then delegates to discover_paths.
    """
    scoped = filter_variants_for_scope(variants, exercise)
    return discover_paths(exercise.givens, exercise.goal, scoped, config=config)
