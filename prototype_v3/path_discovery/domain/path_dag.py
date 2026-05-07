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
from dataclasses import dataclass, field, replace
from typing import Literal

from prototype_v3.path_discovery.domain.path_step import PathStep
from prototype_v3.shared_kernel.domain import (
    InvariantViolation,
    QuantityRef,
    SolverState,
)


@dataclass(frozen=True)
class ActivationContext:
    """Conditions required for a rule to fire at the moment it is consumed.

    All four prereq sets are *conjunctive within one route*: every render
    string in `contributing_prereqs ∪ orphan_prereqs ∪ explicit_inputs_needed
    ∪ implied_inputs_needed` must be satisfied for this route to activate
    the rule. Across `RuleNode.activation` and the entries of
    `RuleNode.alternative_activations` the routes are *disjunctive*: ANY
    route satisfying its conjunction activates the rule (matcher contract).

    Per §14.A of unified implementation plan:
      contributing_prereqs:    rule_ids of contributing producers this route
                               consumes from.
      orphan_prereqs:          rule_ids of orphan producers this route consumes
                               from (rules whose `produces` lies off the
                               goal-relevant chain).
      explicit_inputs_needed:  render strings of QuantityRefs supplied by
                               `exercise.known` that this route reads.
      implied_inputs_needed:   render strings of QuantityRefs preloaded by
                               `givens_preloader` that this route reads.
      contributing_layer_min:  informational hint — minimum layer at which
                               this rule MAY become available, computed as
                               `max(layer_of(p) for p in contributing_prereqs)`
                               per spec §14.A:1015. 0 when there are no
                               contributing prereqs. The `_min` suffix names
                               *the bound on rule availability*, NOT a min
                               over prereq layers — every prereq must already
                               be reached, so the rule can fire no earlier
                               than the deepest contributing prereq's layer.
                               Used for ranking / display, not matcher logic.
    """

    contributing_prereqs: frozenset[str]
    orphan_prereqs: frozenset[str]
    explicit_inputs_needed: frozenset[str]
    implied_inputs_needed: frozenset[str]
    contributing_layer_min: int


@dataclass(frozen=True)
class RuleNode:
    """A single rule firing within a `PathDAG`, with semantic context.

    Per §14.B of unified implementation plan binding spec:
      rule_id:                  variant_id of the rule (key in `PathDAG.nodes`).
      family:                   rule family (e.g., "kinematics.uniform_motion").
      formula_text:             human-readable formula for renderers.
      role:                     "contributing" iff `rule_id` lies on a chain
                                producing the goal; else "orphan".
      produces:                 render string of the QuantityRef this rule
                                produces.
      consumes:                 render strings of the QuantityRefs in
                                `rule_needs`, in declaration order.
      activation:               canonical (first) `ActivationContext`.
      alternative_activations:  additional pairwise-incomparable routes
                                accumulated by `merge_dags()` at
                                at-finalization dedup. Empty initially.
      feeds_into:               variant_ids of rules in this DAG that
                                consume this rule's `produces`.

    The `all_routes` property concatenates `activation` + `alternative_activations`
    for matcher iteration.
    """

    rule_id: str
    family: str
    formula_text: str
    role: Literal["contributing", "orphan"]
    produces: str
    consumes: tuple[str, ...]
    activation: ActivationContext
    alternative_activations: tuple[ActivationContext, ...]
    feeds_into: frozenset[str]

    @property
    def all_routes(self) -> tuple[ActivationContext, ...]:
        """All activation routes (canonical + alternatives), disjunctively."""
        return (self.activation, *self.alternative_activations)


@dataclass(frozen=True)
class PathDAG:
    """Partial-order rule graph for ONE Path.

    PR-DAG-1 augments the legacy flat `(rules, dependencies)` shape with a
    rich `nodes` map: each `RuleNode` carries semantic context per rule
    (role, produces/consumes, activation routes, feeds_into). Backward-compat
    `rules` and `dependencies` remain available as `@property` derivations,
    so legacy callers (matcher M5 surface, telemetry counters, JSON schema
    v1–v3 round-trip) keep working without source edits.

    Fields:
      nodes:               variant_id → `RuleNode` with full semantic context.
                           See `RuleNode` docstring for field-level binding.
      contributing_rules:  subset of `nodes.keys()` lying on a chain that
                           produces the goal quantity. Computed by backward
                           traversal from the goal step.
      consumes_from:       variant_id → {need_render → producer_id} edge map.
                           Per-edge labels carry the quantity render string,
                           supporting the matcher's per-edge displays and the
                           Streamlit teacher inspector. Initial-input needs
                           (explicit + implied) are NOT in this map; they
                           live in each `RuleNode.activation.*_inputs_needed`.
      explicit_inputs:     render strings of QuantityRefs supplied by
                           `exercise.known`. Facts the student reads from
                           the exercise statement.
      implied_inputs:      render strings of QuantityRefs preloaded by
                           `givens_preloader` from regime tags / phase
                           events. Facts the student treats as auxiliary
                           givens, never as derivation steps.

    Backward-compat properties (`rules`, `dependencies`, `depth`,
    `contributing_count`, `orphan_count`, `orphan_rules`, `initial_inputs`)
    derive cleanly from the new fields and preserve pre-PR-DAG-1 call sites.
    """

    nodes: Mapping[str, RuleNode] = field(default_factory=dict)
    contributing_rules: frozenset[str] = field(default_factory=frozenset)
    consumes_from: Mapping[str, Mapping[str, str]] = field(default_factory=dict)
    explicit_inputs: frozenset[str] = field(default_factory=frozenset)
    implied_inputs: frozenset[str] = field(default_factory=frozenset)

    @property
    def rules(self) -> frozenset[str]:
        """Backward-compat: every variant_id present in this DAG."""
        return frozenset(self.nodes.keys())

    @property
    def dependencies(self) -> Mapping[str, frozenset[str]]:
        """Backward-compat: flat rule→{producer_ids} map derived from
        `consumes_from`. Legacy callers that did `dag.dependencies[rid]`
        continue to work.
        """
        return {
            rid: frozenset(self.consumes_from.get(rid, {}).values())
            for rid in self.nodes
        }

    @property
    def depth(self) -> int:
        """Total rule count in the path."""
        return len(self.nodes)

    @property
    def contributing_count(self) -> int:
        """Number of rules on the goal-producing chain."""
        return len(self.contributing_rules)

    @property
    def orphan_count(self) -> int:
        """Number of rules that fired but didn't contribute to the goal."""
        return len(self.nodes) - len(self.contributing_rules)

    @property
    def orphan_rules(self) -> frozenset[str]:
        """Rules NOT in `contributing_rules` (i.e., off the goal chain)."""
        return frozenset(self.nodes.keys()) - self.contributing_rules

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

    Six passes (cost `O(N · max_needs)` where `N` = path length and
    `max_needs ≤ 4` across the rule library):
      Pass 1: produced_by index (render string → variant_id) + step_by_id.
      Pass 2: contributing-rules backward BFS from the goal-quantity render
              string through the produced_by index.
      Pass 3: per-rule `consumes_from` edges (a need that matches a previous
              step's `produced` becomes an edge labeled with the quantity
              render string; initial-input needs do NOT become edges — they
              appear in each `RuleNode.activation.*_inputs_needed`).
      Pass 4: contributing-rules layer assignment (memoized DFS): layer 0
              for contributing rules with no contributing prereqs, else
              `1 + max(layer of contributing prereqs)`. `contributing_layer_min`
              for each rule is then `max(layer_of(p) for p in contributing_prereqs)`
              per §14.A:1015 — the minimum layer at which this rule may
              activate, NOT a min over prereqs.
      Pass 5: `feeds_into` per rule (inverse of `consumes_from` edges).
      Pass 6: per-step `RuleNode` emission with single canonical
              `ActivationContext` and empty `alternative_activations`
              (alternatives only accumulate via `merge_dags()` at A′
              at-finalization dedup).

    `explicit_inputs` and `implied_inputs` are computed from the
    SolverState's `quantities` and `implied_keys` (set difference).
    """
    all_initial_keys = {ref.render() for ref in initial_state.quantities}
    implied_keys_set = {ref.render() for ref in initial_state.implied_keys}
    explicit_inputs = frozenset(all_initial_keys - implied_keys_set)
    implied_inputs = frozenset(implied_keys_set)

    if not steps:
        return PathDAG(
            nodes={},
            contributing_rules=frozenset(),
            consumes_from={},
            explicit_inputs=explicit_inputs,
            implied_inputs=implied_inputs,
        )

    # Pass 1: produced_by + step_by_id indexes.
    produced_by: dict[str, str] = {s.produced.render(): s.variant_id for s in steps}
    step_by_id: dict[str, PathStep] = {s.variant_id: s for s in steps}

    # Pass 2: contributing-rules backward traversal.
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
    contributing_rules = frozenset(contributing)

    # Pass 3: consumes_from edges per rule.
    consumes_from: dict[str, dict[str, str]] = {}
    for step in steps:
        per_rule: dict[str, str] = {}
        for need_ref in step.rule_needs:
            need_key = need_ref.render()
            if need_key in produced_by:
                per_rule[need_key] = produced_by[need_key]
            # else: satisfied by explicit_inputs or implied_inputs — no edge.
        consumes_from[step.variant_id] = per_rule

    # Pass 4: layer assignment for contributing rules (memoized DFS).
    layer_of: dict[str, int] = {}

    def _compute_layer(rid: str) -> int:
        if rid in layer_of:
            return layer_of[rid]
        cont_prereqs = [
            p for p in consumes_from[rid].values() if p in contributing_rules
        ]
        layer = 0 if not cont_prereqs else 1 + max(_compute_layer(p) for p in cont_prereqs)
        layer_of[rid] = layer
        return layer

    for rid in contributing_rules:
        _compute_layer(rid)

    # Pass 5: feeds_into (inverse edges).
    feeds_into_map: dict[str, set[str]] = {s.variant_id: set() for s in steps}
    for consumer_rid, edges in consumes_from.items():
        for producer_rid in edges.values():
            feeds_into_map[producer_rid].add(consumer_rid)

    # Pass 6: per-step RuleNode with canonical ActivationContext.
    nodes: dict[str, RuleNode] = {}
    for step in steps:
        rid = step.variant_id
        rule_edges = consumes_from[rid]
        cont_prereqs = frozenset(
            p for p in rule_edges.values() if p in contributing_rules
        )
        orph_prereqs = frozenset(
            p for p in rule_edges.values() if p not in contributing_rules
        )
        consumed_keys = [n.render() for n in step.rule_needs]
        explicit_needed = frozenset(
            k for k in consumed_keys if k not in rule_edges and k in explicit_inputs
        )
        implied_needed = frozenset(
            k for k in consumed_keys if k not in rule_edges and k in implied_inputs
        )
        # Per spec §14.A line 1015: `max` (not min) — the rule may only become
        # available once ALL contributing prereqs are reached, so the minimum-
        # layer-of-availability equals the deepest contributing prereq's layer.
        # The field's `_min` suffix refers to "minimum layer at which this rule
        # may activate", not "min over prereqs".
        layer_min = (
            max(layer_of[p] for p in cont_prereqs) if cont_prereqs else 0
        )
        activation = ActivationContext(
            contributing_prereqs=cont_prereqs,
            orphan_prereqs=orph_prereqs,
            explicit_inputs_needed=explicit_needed,
            implied_inputs_needed=implied_needed,
            contributing_layer_min=layer_min,
        )
        nodes[rid] = RuleNode(
            rule_id=rid,
            family=step.family,
            formula_text=step.formula_text,
            role="contributing" if rid in contributing_rules else "orphan",
            produces=step.produced.render(),
            consumes=tuple(consumed_keys),
            activation=activation,
            alternative_activations=(),
            feeds_into=frozenset(feeds_into_map[rid]),
        )

    return PathDAG(
        nodes=nodes,
        contributing_rules=contributing_rules,
        consumes_from={k: dict(v) for k, v in consumes_from.items()},
        explicit_inputs=explicit_inputs,
        implied_inputs=implied_inputs,
    )


def merge_dags(existing: PathDAG, incoming: PathDAG) -> PathDAG:
    """Merge two `PathDAG`s that share the same `frozenset(contributing_rules)`
    fingerprint into a single enriched DAG.

    Used by PR-BFS-1's at-finalization A′ dedup: when a newly-finalized path
    has the same contributing-core as an already-finalized path, the two
    DAGs collapse via this function. The result preserves the contributing
    core verbatim (per §14.E invariant), unions orphans (rules in either
    DAG but not in the other are added verbatim), and accumulates
    alternative `ActivationContext` routes per shared rule (deduped by
    `_dedupe_routes` to keep only pairwise-incomparable routes).

    Per §14.E binding spec:
      - `existing.contributing_rules == incoming.contributing_rules`
        is REQUIRED (callers must check fingerprints first).
      - For shared rules, route lists are concatenated then deduped.
      - For novel orphans (in incoming but not in existing), the RuleNode
        is copied verbatim.
      - `consumes_from` edges are unioned per rule (incoming wins on
        identical keys; this matches existing behavior because edges
        with the same `need_render` always resolve to the same producer
        within a single fingerprint class).
      - `explicit_inputs` and `implied_inputs` are unioned (cheap; both
        DAGs share the same initial state by construction, but this is
        defensive against future BFS variations).

    Raises:
      InvariantViolation: if `existing.contributing_rules !=
      incoming.contributing_rules`. Spec §14.E names fingerprint equality
      as a precondition the caller MUST verify; this defensive check
      prevents silent corruption from a future mis-wired caller.
    """
    if existing.contributing_rules != incoming.contributing_rules:
        raise InvariantViolation(
            "merge_dags precondition violated: contributing_rules fingerprints "
            f"differ. existing={sorted(existing.contributing_rules)!r} "
            f"incoming={sorted(incoming.contributing_rules)!r}. "
            "Callers (e.g., PR-BFS-1's at-finalization A′ dedup) MUST verify "
            "`frozenset(dag.contributing_rules)` equality before calling merge_dags."
        )
    merged_nodes: dict[str, RuleNode] = dict(existing.nodes)

    for rule_id, new_node in incoming.nodes.items():
        if rule_id not in merged_nodes:
            # Novel orphan — copy verbatim.
            merged_nodes[rule_id] = new_node
            continue

        old_node = merged_nodes[rule_id]
        combined_routes = old_node.all_routes + new_node.all_routes
        deduped = _dedupe_routes(combined_routes)
        merged_nodes[rule_id] = replace(
            old_node,
            activation=deduped[0],
            alternative_activations=deduped[1:],
            # Union feeds_into (a rule may feed different consumers across
            # the two paths being merged; the union covers all observed
            # downstream consumers).
            feeds_into=old_node.feeds_into | new_node.feeds_into,
        )

    merged_consumes_from: dict[str, dict[str, str]] = {
        rid: dict(edges) for rid, edges in existing.consumes_from.items()
    }
    for rid, edges in incoming.consumes_from.items():
        if rid in merged_consumes_from:
            merged_consumes_from[rid].update(edges)
        else:
            merged_consumes_from[rid] = dict(edges)

    return PathDAG(
        nodes=merged_nodes,
        contributing_rules=existing.contributing_rules,  # invariant: identical
        consumes_from=merged_consumes_from,
        explicit_inputs=existing.explicit_inputs | incoming.explicit_inputs,
        implied_inputs=existing.implied_inputs | incoming.implied_inputs,
    )


def _dedupe_routes(
    routes: tuple[ActivationContext, ...],
) -> tuple[ActivationContext, ...]:
    """Keep only pairwise-incomparable routes; drop dominated/duplicate.

    A route `r` is *dominated* by `k` iff every prereq set of `k` is a
    subset of the corresponding prereq set of `r` (k requires strictly
    less than r). The matcher only needs the *minimal* route per
    coverage class — keeping only pairwise-incomparable routes preserves
    coverage while shrinking the disjunction.

    Order: insertion-stable for the surviving routes (first occurrence
    wins on duplicates).
    """
    keep: list[ActivationContext] = []
    for r in routes:
        # If anything we've already kept dominates r, drop r.
        if any(_is_subset(k, r) for k in keep):
            continue
        # Drop anything we kept that r dominates.
        keep = [k for k in keep if not _is_subset(r, k)]
        keep.append(r)
    return tuple(keep)


def _is_subset(a: ActivationContext, b: ActivationContext) -> bool:
    """`a`'s prereqs ⊆ `b`'s prereqs across all 4 conjunctive fields.

    `contributing_layer_min` is informational and NOT considered for
    dominance — two routes can have different layer hints yet identical
    coverage; the matcher only cares about which prereqs activate.
    """
    return (
        a.contributing_prereqs <= b.contributing_prereqs
        and a.orphan_prereqs <= b.orphan_prereqs
        and a.explicit_inputs_needed <= b.explicit_inputs_needed
        and a.implied_inputs_needed <= b.implied_inputs_needed
    )


__all__ = [
    "ActivationContext",
    "PathDAG",
    "RuleNode",
    "build_dag",
    "merge_dags",
]
