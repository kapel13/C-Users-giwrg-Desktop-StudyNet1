"""BFS-based path discovery engine — subject-agnostic numerical solver.

Per ARCHITECTURE.md §"path_discovery/engines/numerical_bfs/" + §RQ-2 +
§RQ-12 + §"Cycle detection — derivation fingerprint, not state signature"
+ §"Eager dedup (post-PR-13c)" + §"Goal-relevance pruning (post-PR-13d)".

Algorithm:
  - **Goal-relevance pruning (PR-13d)**: before BFS, a one-time backward
    sweep from the goal filters the rule tuple to only those rules whose
    `produces` is the goal or transitively contributes to producing it.
    For complex multi-segment fixtures this collapses ~190 rules to
    ~30–50 per goal and makes most depth-10+ chains tractable.
  - Breadth-first search over the state space of known quantities.
  - Start from the SolverState passed in by the caller.
  - Expand each RuleVariant whose `needs` are all in the current state and
    whose `produces` is NOT already known (avoids loop expansion).
  - Goal check: `state.has(goal)` (primitive QuantityRef membership).
  - **Eager** derivation-fingerprint dedup (PR-13c): every successor's
    fingerprint is checked before enqueueing; duplicates are skipped. The
    visited set is seeded with the empty path's fingerprint at startup.
  - Limits: `DiscoveryConfig(max_depth=10, max_paths=400, max_total_states=1_000_000)`.
  - Numerical guards: `try/except (ArithmeticError, RuleSkipped)` and
    `is_finite_number(produced_value)` skip the step. Other exception
    types — including a stray `ValueError` from a buggy `compute_fn`
    (typo, KeyError-via-kwargs) — propagate as programmer bug, not as
    silent rule skip. Per finding 3.2 of post-implementation review
    2026-05-04.

Out-of-tree fallback for residual M2 gap (`projectile_45deg.alpha`,
chain depth 16+) is **deferred** to a future smart-givens preloading PR.
That refactor will move regime constants (ax=0, ay=-g for free_flight)
and phase-event constants (vy=0 at apex, Δy=0 across same_level) from
BFS-emitted steps into the initial state, dramatically reducing chain
depth and making forward BFS sufficient. See plan-deviations.md
"PR-13e — deferred" for context.

PR-13c changes vs v2 (RQ-2 already in PR-03):
  1. **Eager dedup** replaces lazy-on-overflow. The fingerprint set is
     consulted on every fire, not on queue overflow. Bounds the queue to
     one entry per unique rule subset, removes path-explosion mode.
  2. **`PathStep.rule_needs`** propagation: copied verbatim from
     `rule.needs` so `Path.from_steps` can build the DAG without
     re-looking-up rules.
  3. **`Path.from_steps`** is the canonical Path constructor used here;
     it eagerly builds the `PathDAG` from steps + initial_state + goal.
  4. **DiscoveryConfig** dropped `max_queue_size`; added `max_total_states`
     as adversarial-input safety cap on the visited-set size.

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
    RuleSkipped,
    RuleVariant,
    SolverState,
    is_finite_number,
)


# ---------------------------------------------------------------------------
# DiscoveryConfig — co-located with the BFS per RQ-12.
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class DiscoveryConfig:
    """BFS limits (post-PR-13c shape).

    `max_paths` raised from 200 to 400 in PR-13b for multi-body coupling
    fixtures (two_body_contact_flat). `max_queue_size` dropped in PR-13c
    (was the lazy-dedup activation threshold; eager dedup makes it
    obsolete). `max_total_states` is a safety cap on the visited-set
    size for adversarial inputs — should never trigger in production.
    """

    max_depth: int = 10
    max_paths: int = 400
    max_total_states: int = 1_000_000


# ---------------------------------------------------------------------------
# Goal-relevance pruning — PR-13d
# ---------------------------------------------------------------------------
def _compute_goal_relevant_rules(
    rules: tuple[RuleVariant, ...],
    goal: QuantityRef,
) -> tuple[RuleVariant, ...]:
    """Backward-chaining sweep: keep only rules transitively producing `goal`.

    Fixed-point iteration: round 0 starts with `relevant_qty = {goal}`. Each
    round adds every rule whose `produces ∈ relevant_qty` to `relevant_ids`,
    and adds that rule's `needs` to `relevant_qty`. Converges in ≤ |rules|
    rounds (each round adds at least one rule until nothing new is found).

    Static — does not consult any initial state. A rule whose `needs` are
    not yet producible is still kept; the BFS will skip it via its own
    `state.has_all(needs)` precondition. This preserves orphan-augmented
    paths the matcher relies on (PR-13c §PathDAG).

    Returns rules in original input order — BFS iteration order is
    deterministic.
    """
    relevant_qty: set[QuantityRef] = {goal}
    relevant_ids: set[str] = set()
    while True:
        added = False
        for rule in rules:
            if rule.id in relevant_ids:
                continue
            if rule.produces in relevant_qty:
                relevant_ids.add(rule.id)
                for need in rule.needs:
                    if need not in relevant_qty:
                        relevant_qty.add(need)
                        added = True
        if not added:
            break
    return tuple(r for r in rules if r.id in relevant_ids)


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

    Returns a `PathTree` with `paths_saturated=True` iff `max_paths` cut
    off enumeration while the queue was still non-empty.

    Each `Path` in the returned tree carries a `PathDAG` (built eagerly
    by `Path.from_steps`) describing the partial-order dependency
    structure. See ARCHITECTURE.md §"PathDAG" for the matcher contract.
    """
    cfg = config or DiscoveryConfig()
    rules = _compute_goal_relevant_rules(rules, goal)  # PR-13d
    queue: deque[tuple[SolverState, tuple[PathStep, ...]]] = deque([(initial_state, ())])
    discovered: list[Path] = []
    visited: set[frozenset[str]] = {frozenset()}  # eager dedup, seeded with empty path

    while queue and len(discovered) < cfg.max_paths:
        if len(visited) >= cfg.max_total_states:
            # Adversarial-input safety cap. Production runs should never reach
            # this; if they do, it signals a rule library that produces
            # exponential combinatorial expansion under a non-converging goal.
            break

        state, steps = queue.popleft()

        if state.has(goal):
            discovered.append(Path.from_steps(steps, initial_state, goal))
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
            except (ArithmeticError, RuleSkipped):
                continue
            if not is_finite_number(produced_value):
                continue

            next_step = PathStep(
                variant_id=rule.id,
                family=rule.family,
                produced=rule.produces,
                produced_value=produced_value,
                formula_text=rule.formula_text,
                tags=rule.tags,
                rule_needs=rule.needs,  # PR-13c: needed for DAG construction
            )
            next_steps = (*steps, next_step)

            # Eager dedup — check before enqueueing.
            fingerprint = derivation_fingerprint(next_steps)
            if fingerprint in visited:
                continue
            visited.add(fingerprint)

            next_state = state.with_quantity(rule.produces, produced_value)
            queue.append((next_state, next_steps))

    paths_saturated = len(discovered) == cfg.max_paths and bool(queue)
    return build_path_tree(
        discovered,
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
