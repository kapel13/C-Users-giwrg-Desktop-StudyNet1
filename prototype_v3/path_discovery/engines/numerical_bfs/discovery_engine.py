"""BFS-based path discovery engine — subject-agnostic numerical solver.

Per ARCHITECTURE.md §"path_discovery/engines/numerical_bfs/" + §RQ-2 +
§RQ-12 + §"Cycle detection — derivation fingerprint, not state signature".

Algorithm (carried over from v2 verbatim except the two RQ-2 changes):
  - Breadth-first search over the state space of known quantities.
  - Start from the SolverState passed in by the caller.
  - Expand each RuleVariant whose `needs` are all in the current state and
    whose `produces` is NOT already known (avoids loop expansion).
  - Goal check: `state.has(goal)` (primitive QuantityRef membership).
  - Cycle dedup: derivation-fingerprint based, activates lazily when the
    queue exceeds `max_queue_size`.
  - Limits: `DiscoveryConfig(max_depth=10, max_paths=200, max_queue_size=500_000)`.
  - Numerical guards: `try/except (ArithmeticError, ValueError)` and
    `is_finite_number(produced_value)` skip the step. Other exception
    types propagate (programmer bug, not numerical degeneracy).

v3 changes vs v2 (RQ-2):
  1. Subject-agnostic input contract: `discover_paths(initial_state,
     goal, rules, config)` — no `ExerciseDefinition` dependency.
  2. No in-loop family filter: per-segment gating happens upstream in
     `regime_rule_registry` + `skill_rules.all_rules_for_exercise()`.
     The BFS fires every rule whose `needs` are satisfied.

`compute_fn` kwargs convention (per §"compute_fn kwargs convention"):
  - If `rule.input_names` is non-empty, the kwargs keys are the entries
    of `input_names` (one per `needs` element, same order). Used by every
    per-body rule generator.
  - If `rule.input_names` is empty, the kwargs keys are
    `QuantityRef.render()` strings of the corresponding `needs` entries.
    Fallback used by multi-body rules (`composite_system_newton_rules`)
    where flat keyword names would collide.

`paths_saturated` semantics: True iff `len(paths) == config.max_paths`
AND the BFS queue was non-empty at exit. False when the queue emptied
naturally or `max_paths == 0`.

`PathStep.tags` propagation: copied verbatim from `rule.tags`. v3.0 always
emits `tags=()`; the propagation contract is unconditional so future
tagged rules flow through without engine changes.

Subject-agnostic invariant (CI-enforced via `test_import_graph.py` Guard 1):
  Imports only `shared_kernel.domain` + Python stdlib. No physics imports.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from prototype_v3.path_discovery.domain import Path, PathStep, PathTree
from prototype_v3.path_discovery.engines.numerical_bfs.cycle_detection import (
    derivation_fingerprint,
)
from prototype_v3.path_discovery.engines.numerical_bfs.path_tree_builder import (
    build_path_tree,
)
from prototype_v3.shared_kernel.domain import (
    QuantityRef,
    RuleVariant,
    SolverState,
    is_finite_number,
)


# ---------------------------------------------------------------------------
# DiscoveryConfig — co-located with the BFS per RQ-12.
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class DiscoveryConfig:
    """BFS limits.

    Defaults per RQ-8 calibration (raised from v2's max_paths=80 to 200;
    M3 milestone monitors saturation across acceptance fixtures).
    """

    max_depth: int = 10
    max_paths: int = 200
    max_queue_size: int = 500_000  # dedup activation threshold, NOT a hard cap


# ---------------------------------------------------------------------------
# discover_paths — main entry point
# ---------------------------------------------------------------------------
def discover_paths(
    initial_state: SolverState,
    goal: QuantityRef,
    rules: tuple[RuleVariant, ...],
    config: DiscoveryConfig | None = None,
) -> PathTree:
    """Discover all teacher paths from `initial_state` to `goal`.

    Returns a PathTree with `paths_saturated=True` if `max_paths` cut off
    enumeration with non-empty queue, `dedup_activated=True` if the lazy
    dedup safety-net was triggered during the run.
    """
    cfg = config or DiscoveryConfig()
    queue: deque[tuple[SolverState, tuple[PathStep, ...]]] = deque([(initial_state, ())])
    discovered: list[Path] = []

    dedup_active = False
    visited: set[frozenset[str]] | None = None

    while queue and len(discovered) < cfg.max_paths:
        # Lazy dedup: activate when the queue exceeds the safety threshold.
        # Once active, stays active for the rest of the run.
        if not dedup_active and len(queue) > cfg.max_queue_size:
            dedup_active = True
            visited = {derivation_fingerprint(steps) for _, steps in queue}

        state, steps = queue.popleft()

        if state.has(goal):
            discovered.append(Path(steps=steps))
            continue

        if len(steps) >= cfg.max_depth:
            continue

        for rule in rules:
            # Skip: already produced this quantity (would loop forever) OR
            # missing prerequisites.
            if state.has(rule.produces) or not state.has_all(rule.needs):
                continue

            # Build kwargs per the two-convention contract.
            kwargs = _build_kwargs(rule, state)

            try:
                produced_value = rule.compute_fn(**kwargs)
            except (ArithmeticError, ValueError):
                continue
            if not is_finite_number(produced_value):
                continue

            next_step = PathStep(
                variant_id=rule.id,
                family=rule.family,
                produced=rule.produces,
                produced_value=produced_value,
                formula_text=rule.formula_text,
                tags=rule.tags,  # propagation contract: verbatim, no transformation
            )
            next_steps = (*steps, next_step)

            if dedup_active:
                # visited is set whenever dedup_active is True — this is a
                # tight invariant inside the BFS loop. The cast keeps mypy
                # happy if we ever add type-checking.
                fingerprint = derivation_fingerprint(next_steps)
                assert visited is not None  # invariant: dedup_active ↔ visited set
                if fingerprint in visited:
                    continue
                visited.add(fingerprint)

            next_state = state.with_quantity(rule.produces, produced_value)
            queue.append((next_state, next_steps))

    paths_saturated = len(discovered) == cfg.max_paths and bool(queue)
    return build_path_tree(
        discovered,
        dedup_activated=dedup_active,
        paths_saturated=paths_saturated,
    )


def _build_kwargs(rule: RuleVariant, state: SolverState) -> dict[str, float]:
    """Build the kwargs dict for `rule.compute_fn` per the two-convention
    contract documented in §"compute_fn kwargs convention".

    - input_names non-empty → keys = input_names entries (per-body rules).
    - input_names empty     → keys = QuantityRef.render() strings (multi-body
                              fallback; used by composite_system_newton_rules).
    """
    if rule.input_names:
        return {name: state.get(ref) for name, ref in zip(rule.input_names, rule.needs, strict=True)}
    return {ref.render(): state.get(ref) for ref in rule.needs}
