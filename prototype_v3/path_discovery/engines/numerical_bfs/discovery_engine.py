"""BFS-based path discovery engine — subject-agnostic numerical solver.

Per ARCHITECTURE.md §"path_discovery/engines/numerical_bfs/" + §RQ-2 +
§RQ-12 + §"Cycle detection — derivation fingerprint, not state signature"
+ §"Eager dedup (post-PR-13c)" + §"Goal-relevance pruning (post-PR-13d)"
+ §"A′ at-finalization dedup (post-PR-BFS-1)".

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
  - **Two-level dedup**:
      1. **Partial-path fingerprint dedup (PR-13c)** — eager, pre-enqueue:
         every successor's `derivation_fingerprint` is checked before
         enqueueing; duplicates are skipped. Bounds the queue size.
      2. **A′ at-finalization dedup (PR-BFS-1)** — when a path reaches the
         goal, its `frozenset(contributing_rules)` fingerprint is the
         "core" identity. Distinct partial-path fingerprints can share
         the same core (orphan permutations differ) — these collapse via
         `merge_dags()` into one enriched DAG with `alternative_activations`
         routes per shared rule. Closes findings 2.1 + 2.2 of post-impl
         review 2026-05-04.
  - Limits: `DiscoveryConfig(max_depth=10, max_paths=20_000, max_total_states=1_000_000)`.
    `max_paths` counts UNIQUE CORES (post-A′), not partial-path expansions.
    Raised 400 → 20_000 in PR-BFS-1 per §3 sealed plan (cap=20_000 single
    value cloud-first); Phase 0 spike validated 1818× headroom at this cap.
  - Numerical guards: `try/except (ArithmeticError, RuleSkipped)` and
    `is_finite_number(produced_value)` skip the step. Other exception
    types — including a stray `ValueError` from a buggy `compute_fn`
    (typo, KeyError-via-kwargs) — propagate as programmer bug, not as
    silent rule skip. Per finding 3.2 of post-implementation review
    2026-05-04.

PR-BFS-1 changes vs PR-13c:
  1. **At-finalization A′ dedup**: finalized paths grouped by
     `frozenset(contributing_rules)`. Same-core paths collapse into one
     PathTree entry via `merge_dags()` (PR-DAG-1). Closes the orphan-
     permutation explosion that previously saturated `max_paths` at 400.
  2. **PathTree telemetry**: `unique_cores_count`,
     `total_path_permutations_collapsed`, `states_saturated` surface the
     algorithm's behaviour to teacher inspector + matcher diagnostics.
  3. **`max_paths` default** raised 400 → 20_000 per §3 sealed plan.

PR-13c changes vs v2 (RQ-2 already in PR-03):
  1. **Eager dedup** replaces lazy-on-overflow. The partial-path
     fingerprint set is consulted on every fire, not on queue overflow.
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

`paths_saturated` semantics: True iff `len(finalized) == config.max_paths`
(unique-core count, not partial expansions) AND the BFS queue was non-empty
at exit. False when the queue emptied naturally or `max_paths == 0`.

`states_saturated` semantics: True iff `len(visited_partial) >=
config.max_total_states` triggered the adversarial-input safety break.
Independent of `paths_saturated` — can fire even when the goal is not
reached (path-explosion bypassed by partial-state cycle).

Subject-agnostic invariant (CI-enforced via `test_import_graph.py` Guard 1):
  Imports only `shared_kernel.domain` + `path_discovery.domain` (the
  `merge_dags`/`build_dag` helpers from `path_dag.py` are subject-agnostic
  by construction). No physics imports.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from prototype_v3.path_discovery.domain import Path, PathStep, PathTree
from prototype_v3.path_discovery.domain.path_dag import merge_dags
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
    """BFS limits (post-PR-BFS-1 shape).

    `max_paths` history:
      - PR-13b: 200 → 400 (multi-body coupling fixtures e.g. two_body_contact_flat)
      - PR-BFS-1: 400 → 20_000 per §3 sealed plan (cap=20_000 single value
        cloud-first). Phase 0 spike validated 1818× headroom: max observed
        unique_cores across all acceptance fixtures is 16; 20_000 = 1250×
        margin for future fixture growth.
      - Semantic: counts UNIQUE CONTRIBUTING-CORES (post-A′), not partial-
        path expansions. The partial-path fingerprint set bounds enumeration.

    `max_queue_size` dropped in PR-13c (was the lazy-dedup activation
    threshold; eager dedup makes it obsolete).

    `max_total_states` is a safety cap on the visited-set size for
    adversarial inputs — surfaces via `PathTree.states_saturated`.
    Should never trigger in production.
    """

    max_depth: int = 10
    max_paths: int = 20_000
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
    # Partial-path fingerprint dedup (PR-13c) — eager, pre-enqueue.
    visited_partial: set[frozenset[str]] = {frozenset()}
    # At-finalization dedup (PR-BFS-1) — paths grouped by contributing-core
    # fingerprint. Same-core finalizations collapse via `merge_dags()`.
    # Note: `frozenset()` is a legitimate finalized fingerprint when the
    # goal is already in `initial_state` (zero-step path; contributing_rules
    # is empty by construction). The seed of `visited_partial` shares the
    # same value but lives in a different namespace, so there is no
    # collision. Multiple zero-step paths (impossible in practice — only
    # one such path exists per (state, goal) pair) would correctly collapse.
    finalized: dict[frozenset[str], Path] = {}
    permutations_collapsed = 0
    states_saturated = False

    while queue and len(finalized) < cfg.max_paths:
        if len(visited_partial) >= cfg.max_total_states:
            # Adversarial-input safety cap. Production runs should never reach
            # this; if they do, it signals a rule library that produces
            # exponential combinatorial expansion under a non-converging goal.
            states_saturated = True
            break

        state, steps = queue.popleft()

        if state.has(goal):
            new_path = Path.from_steps(steps, initial_state, goal)
            assert new_path.dag is not None  # Path.from_steps always builds it
            fingerprint = frozenset(new_path.dag.contributing_rules)
            existing = finalized.get(fingerprint)
            if existing is None:
                finalized[fingerprint] = new_path
            else:
                # A′ collapse — same contributing-core, different orphan
                # permutation. Merge DAGs (preserves first-seen `steps`
                # as the canonical sequence; merges orphans + accumulates
                # alternative ActivationContext routes per shared rule).
                assert existing.dag is not None
                merged_dag = merge_dags(existing.dag, new_path.dag)
                finalized[fingerprint] = Path(steps=existing.steps, dag=merged_dag)
                permutations_collapsed += 1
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

            # Partial-path fingerprint dedup (PR-13c) — pre-enqueue.
            fingerprint = derivation_fingerprint(next_steps)
            if fingerprint in visited_partial:
                continue
            visited_partial.add(fingerprint)

            next_state = state.with_quantity(rule.produces, produced_value)
            queue.append((next_state, next_steps))

    paths_saturated = len(finalized) == cfg.max_paths and bool(queue)
    return build_path_tree(
        list(finalized.values()),
        paths_saturated=paths_saturated,
        unique_cores_count=len(finalized),
        total_path_permutations_collapsed=permutations_collapsed,
        states_saturated=states_saturated,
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
