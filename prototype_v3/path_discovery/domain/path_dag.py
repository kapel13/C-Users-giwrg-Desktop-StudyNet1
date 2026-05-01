"""Partial-order metadata for a Path (PR-13c, extended in PR-13e).

Per ARCHITECTURE.md §"PathDAG — partial-order representation of a path".

The DAG captures the rule-level dependency structure of ONE Path. It is
the canonical input for the future student-side matcher (Layer 4-5):
matcher accepts any topologically-valid ordering of the path's rules,
distinguishes goal-contributing steps from valid-but-ancillary («orphan»)
steps, and grades student submissions on a four-tier feedback granularity.

PR-13e: `initial_inputs` is split into `explicit_inputs` (from
`exercise.known`) and `implied_inputs` (preloaded by `givens_preloader`
from regime tags + phase events). The matcher uses the split to give
differentiated feedback — omitting an explicit given is a student error,
omitting an implied given is not. `initial_inputs` survives as a derived
property for backward compatibility.

Construction (`build_dag`) runs three passes over the path's steps. Total
cost `O(N · max_needs)` where `N` is path length and `max_needs ≤ 4`
across the rule library.

The function is pure — given (steps, initial_state, goal) it returns a
deterministic PathDAG. Repeated calls produce equal-but-distinct DAG
instances (frozen dataclass, value-based equality).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from prototype_v3.path_discovery.domain.path_step import PathStep
from prototype_v3.shared_kernel.domain import QuantityRef, SolverState


@dataclass(frozen=True)
class PathDAG:
    """Partial-order rule graph for ONE Path.

    Fields:
      rules:               every variant_id present in `Path.steps`. Equals
                           `derivation_fingerprint(steps)`.
      contributing_rules:  subset of `rules` lying on a chain that produces
                           the goal quantity. Computed by backward traversal
                           from the goal step.
      dependencies:        variant_id → frozenset of OTHER variant_ids in
                           this path whose `produces` appears in this
                           variant's `needs`. A rule with empty deps relies
                           only on quantities already in `explicit_inputs`
                           or `implied_inputs`.
      explicit_inputs:     render strings of QuantityRefs supplied by
                           `exercise.known`. Facts the student reads from
                           the exercise statement.
      implied_inputs:      render strings of QuantityRefs preloaded by
                           `givens_preloader` from regime tags / phase
                           events. Facts the student treats as auxiliary
                           givens, never as derivation steps.

    `initial_inputs` is a derived property = `explicit_inputs | implied_inputs`,
    preserved for backward compatibility with pre-PR-13e callers.
    """

    rules: frozenset[str] = field(default_factory=frozenset)
    contributing_rules: frozenset[str] = field(default_factory=frozenset)
    dependencies: Mapping[str, frozenset[str]] = field(default_factory=dict)
    explicit_inputs: frozenset[str] = field(default_factory=frozenset)
    implied_inputs: frozenset[str] = field(default_factory=frozenset)

    @property
    def depth(self) -> int:
        """Total rule count in the path."""
        return len(self.rules)

    @property
    def contributing_count(self) -> int:
        """Number of rules on the goal-producing chain."""
        return len(self.contributing_rules)

    @property
    def orphan_count(self) -> int:
        """Number of rules that fired but didn't contribute to the goal."""
        return len(self.rules) - len(self.contributing_rules)

    @property
    def orphan_rules(self) -> frozenset[str]:
        """Rules in `rules` that are NOT in `contributing_rules`."""
        return self.rules - self.contributing_rules

    @property
    def initial_inputs(self) -> frozenset[str]:
        """Backward-compat: union of explicit and implied inputs.

        Pre-PR-13e callers that read `initial_inputs` continue to work.
        New callers (matcher) should read `explicit_inputs` and
        `implied_inputs` separately for differentiated feedback.
        """
        return self.explicit_inputs | self.implied_inputs


def build_dag(
    steps: tuple[PathStep, ...],
    initial_state: SolverState,
    goal: QuantityRef,
) -> PathDAG:
    """Build a `PathDAG` from a path's steps + initial state + goal.

    Three passes:
      Pass 1: produced-by index (render string → variant_id).
      Pass 2: dependency edges per step (a need that matches a previous
              step's `produced` becomes an edge; needs that match
              `explicit_inputs ∪ implied_inputs` contribute no edge).
      Pass 3: contributing-rules backward BFS from the goal-quantity
              render string through the produced-by index.

    `explicit_inputs` and `implied_inputs` are computed from the
    SolverState's `quantities` and `implied_keys` (set difference).
    """
    all_initial_keys = {ref.render() for ref in initial_state.quantities}
    implied_keys = {ref.render() for ref in initial_state.implied_keys}
    explicit_inputs = frozenset(all_initial_keys - implied_keys)
    implied_inputs = frozenset(implied_keys)
    rules = frozenset(s.variant_id for s in steps)

    if not steps:
        return PathDAG(
            rules=rules,
            contributing_rules=frozenset(),
            dependencies={},
            explicit_inputs=explicit_inputs,
            implied_inputs=implied_inputs,
        )

    # Pass 1: index producers
    produced_by: dict[str, str] = {s.produced.render(): s.variant_id for s in steps}
    step_by_id: dict[str, PathStep] = {s.variant_id: s for s in steps}

    # Pass 2: dependency edges
    dependencies: dict[str, frozenset[str]] = {}
    for step in steps:
        edges: set[str] = set()
        for need_ref in step.rule_needs:
            need_key = need_ref.render()
            if need_key in produced_by:
                edges.add(produced_by[need_key])
            # else: need_key is in explicit_inputs or implied_inputs (or
            # unsupplied; latter caught by BFS's state.has_all(needs) check
            # before this step ever fired)
        dependencies[step.variant_id] = frozenset(edges)

    # Pass 3: contributing-rules backward traversal
    contributing: set[str] = set()
    work_queue: list[str] = [goal.render()]
    while work_queue:
        target = work_queue.pop()
        producer = produced_by.get(target)
        if producer is None or producer in contributing:
            continue
        contributing.add(producer)
        for need_ref in step_by_id[producer].rule_needs:
            work_queue.append(need_ref.render())

    return PathDAG(
        rules=rules,
        contributing_rules=frozenset(contributing),
        dependencies=dependencies,
        explicit_inputs=explicit_inputs,
        implied_inputs=implied_inputs,
    )


__all__ = ["PathDAG", "build_dag"]
