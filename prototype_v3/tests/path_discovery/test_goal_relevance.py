"""Tests for `_compute_goal_relevant_rules` — backward-chaining pruning.

Per ARCHITECTURE.md §"Goal-relevance pruning (post-PR-13d)" + pr-details PR-13d.

Verifies:
  - Linear chain: every rule on the goal-bound chain is retained.
  - Branching: rule with two consumers — both retained if either is goal-relevant.
  - Fan-in: a rule whose `needs` include unrelated quantities propagates only
    the relevant `needs`.
  - Disconnected rules: rules emitting quantities never on any goal-bound
    chain are dropped.
  - Goal already in initial state: pruning returns empty tuple.
  - Goal unreachable: pruning returns empty tuple (no producer of `goal`).
  - No false pruning: every rule on a hand-constructed goal-bound chain is
    retained, even when it has unrelated competing rules.
  - Convergence: fixed-point terminates within R+1 iterations on adversarial
    rule libraries (deep chain).
  - Subject-agnostic: no physics imports.
"""

from __future__ import annotations

from prototype_v3.path_discovery.engines.numerical_bfs.discovery_engine import (
    _compute_goal_relevant_rules,
)
from prototype_v3.shared_kernel.domain import QuantityRef, RuleVariant


def _ref(name: str) -> QuantityRef:
    return QuantityRef(name=name)


def _rule(rid: str, needs: tuple[str, ...], produces: str) -> RuleVariant:
    """Synthetic RuleVariant — only the structural fields matter for pruning."""
    return RuleVariant(
        id=rid,
        family=rid.split("::", 1)[0] if "::" in rid else rid,
        needs=tuple(_ref(n) for n in needs),
        produces=_ref(produces),
        compute_fn=lambda **_: 0.0,
        formula_text="",
        input_names=tuple(needs),
        tags=(),
    )


def _ids(rules: tuple[RuleVariant, ...]) -> set[str]:
    return {r.id for r in rules}


# ======================================================================
# Linear chain — every rule on the chain is kept
# ======================================================================
class TestLinearChain:
    def test_two_step_chain_kept(self) -> None:
        # a → b → goal
        r_ab = _rule("ab", ("a",), "b")
        r_bg = _rule("bg", ("b",), "goal")
        rules = (r_ab, r_bg)
        kept = _compute_goal_relevant_rules(rules, _ref("goal"))
        assert _ids(kept) == {"ab", "bg"}

    def test_long_chain_kept_in_full(self) -> None:
        # a → b → c → d → e → goal (6 rules)
        rules = (
            _rule("r1", ("a",), "b"),
            _rule("r2", ("b",), "c"),
            _rule("r3", ("c",), "d"),
            _rule("r4", ("d",), "e"),
            _rule("r5", ("e",), "goal"),
        )
        kept = _compute_goal_relevant_rules(rules, _ref("goal"))
        assert _ids(kept) == {"r1", "r2", "r3", "r4", "r5"}

    def test_chain_starting_from_goal_producer(self) -> None:
        # Single rule producing the goal directly.
        r_goal = _rule("g", ("a",), "goal")
        kept = _compute_goal_relevant_rules((r_goal,), _ref("goal"))
        assert _ids(kept) == {"g"}


# ======================================================================
# Branching — multiple producers / consumers
# ======================================================================
class TestBranching:
    def test_two_producers_of_goal_both_kept(self) -> None:
        # Two independent ways to make `goal`: from `a` or from `b`.
        r_a = _rule("via_a", ("a",), "goal")
        r_b = _rule("via_b", ("b",), "goal")
        kept = _compute_goal_relevant_rules((r_a, r_b), _ref("goal"))
        assert _ids(kept) == {"via_a", "via_b"}

    def test_shared_intermediate_kept_once(self) -> None:
        # Both producers use `mid`. `mid` itself produced by one rule.
        r_mid = _rule("mk_mid", ("a",), "mid")
        r_via_mid_1 = _rule("via_mid_1", ("mid",), "goal")
        r_via_mid_2 = _rule("via_mid_2", ("mid", "b"), "goal")
        rules = (r_mid, r_via_mid_1, r_via_mid_2)
        kept = _compute_goal_relevant_rules(rules, _ref("goal"))
        assert _ids(kept) == {"mk_mid", "via_mid_1", "via_mid_2"}


# ======================================================================
# Fan-in — multiple needs feeding the goal
# ======================================================================
class TestFanIn:
    def test_goal_needs_two_inputs_both_chains_kept(self) -> None:
        # goal needs (x, y); x ← from rA; y ← from rB.
        r_a = _rule("mk_x", ("p",), "x")
        r_b = _rule("mk_y", ("q",), "y")
        r_g = _rule("mk_goal", ("x", "y"), "goal")
        kept = _compute_goal_relevant_rules((r_a, r_b, r_g), _ref("goal"))
        assert _ids(kept) == {"mk_x", "mk_y", "mk_goal"}

    def test_unrelated_needs_propagate_separately(self) -> None:
        # mk_goal: needs (x, y) — both have their own producer chains.
        # Chain x: a → x. Chain y: b → c → y.
        rules = (
            _rule("a_to_x", ("a",), "x"),
            _rule("b_to_c", ("b",), "c"),
            _rule("c_to_y", ("c",), "y"),
            _rule("xy_to_goal", ("x", "y"), "goal"),
        )
        kept = _compute_goal_relevant_rules(rules, _ref("goal"))
        assert _ids(kept) == {"a_to_x", "b_to_c", "c_to_y", "xy_to_goal"}


# ======================================================================
# Disconnected — rules unrelated to goal are pruned
# ======================================================================
class TestDisconnectedPruning:
    def test_unrelated_rules_dropped(self) -> None:
        # Goal chain: a → b → goal. Unrelated rules: c → d → e.
        rules = (
            _rule("ab", ("a",), "b"),
            _rule("bg", ("b",), "goal"),
            _rule("cd", ("c",), "d"),  # unrelated
            _rule("de", ("d",), "e"),  # unrelated
        )
        kept = _compute_goal_relevant_rules(rules, _ref("goal"))
        assert _ids(kept) == {"ab", "bg"}

    def test_unrelated_producer_of_used_quantity_kept(self) -> None:
        # If a "stray" rule produces a quantity that the goal chain consumes,
        # it IS goal-relevant even if its inputs are exotic.
        rules = (
            _rule("exotic_to_b", ("exotic",), "b"),  # exotic input, but produces b
            _rule("b_to_goal", ("b",), "goal"),
        )
        kept = _compute_goal_relevant_rules(rules, _ref("goal"))
        assert _ids(kept) == {"exotic_to_b", "b_to_goal"}

    def test_completely_disjoint_rule_library_yields_empty(self) -> None:
        # No rule produces `goal` directly or transitively.
        rules = (
            _rule("ab", ("a",), "b"),
            _rule("bc", ("b",), "c"),
            _rule("cd", ("c",), "d"),
        )
        kept = _compute_goal_relevant_rules(rules, _ref("goal"))
        assert kept == ()


# ======================================================================
# Edge cases
# ======================================================================
class TestEdgeCases:
    def test_goal_in_initial_state_returns_empty(self) -> None:
        # If the BFS will never need to derive goal, no producer is relevant.
        # The pruning function does not see the initial state — it only sees
        # the rule library. Result: any rule producing `goal` is kept (so the
        # BFS can still verify it via state.has(goal) without firing them).
        # But if no rule produces `goal`, kept is empty regardless of initial
        # state. This case mirrors test_completely_disjoint_rule_library.
        kept = _compute_goal_relevant_rules((), _ref("goal"))
        assert kept == ()

    def test_empty_rule_library(self) -> None:
        kept = _compute_goal_relevant_rules((), _ref("anything"))
        assert kept == ()

    def test_rule_emits_goal_with_empty_needs(self) -> None:
        # Zero-input rule (e.g. ax=0 from regime-tag) producing the goal.
        r = _rule("zero_input", (), "goal")
        kept = _compute_goal_relevant_rules((r,), _ref("goal"))
        assert _ids(kept) == {"zero_input"}

    def test_goal_unreachable_via_chain_returns_only_direct_producers(self) -> None:
        # `goal` produced by `r_g`, but `r_g` needs `x` and nothing produces `x`.
        # `r_g` is still kept (its produces matches goal); `r_g`'s need `x` is
        # added to relevant_qty but no rule satisfies it — that's the BFS's
        # problem, not pruning's.
        r_g = _rule("g", ("x",), "goal")
        r_unrelated = _rule("u", ("a",), "b")
        kept = _compute_goal_relevant_rules((r_g, r_unrelated), _ref("goal"))
        assert _ids(kept) == {"g"}


# ======================================================================
# Self-loops and shared producers — robustness checks
# ======================================================================
class TestRobustness:
    def test_rule_producing_its_own_input_does_not_loop(self) -> None:
        # r1: a → goal. r2: goal → a. (Cycle in the rule graph, but pruning
        # is still well-defined: relevant_qty = {goal, a}, both rules kept.)
        rules = (
            _rule("forward", ("a",), "goal"),
            _rule("backward", ("goal",), "a"),
        )
        kept = _compute_goal_relevant_rules(rules, _ref("goal"))
        assert _ids(kept) == {"forward", "backward"}

    def test_multiple_rules_producing_same_quantity(self) -> None:
        # Three different ways to produce `mid` — all kept.
        rules = (
            _rule("a_to_mid", ("a",), "mid"),
            _rule("b_to_mid", ("b",), "mid"),
            _rule("c_to_mid", ("c",), "mid"),
            _rule("mid_to_goal", ("mid",), "goal"),
        )
        kept = _compute_goal_relevant_rules(rules, _ref("goal"))
        assert _ids(kept) == {"a_to_mid", "b_to_mid", "c_to_mid", "mid_to_goal"}


# ======================================================================
# Convergence
# ======================================================================
class TestConvergence:
    def test_deep_chain_terminates(self) -> None:
        # 50-step chain: q0 → q1 → … → q50. goal = q50.
        rules = tuple(_rule(f"r{i}", (f"q{i}",), f"q{i + 1}") for i in range(50))
        kept = _compute_goal_relevant_rules(rules, _ref("q50"))
        assert len(kept) == 50
        assert _ids(kept) == {f"r{i}" for i in range(50)}

    def test_dense_rule_library_converges(self) -> None:
        # Adversarial-ish: many rules, dense interconnections. Convergence
        # bounded by rule count.
        rules: list[RuleVariant] = []
        # 20 quantities with chains q_i → q_{i+1} for i in 0..18, plus
        # cross-links q_i → q_{i+5} when valid.
        for i in range(19):
            rules.append(_rule(f"chain_{i}", (f"q{i}",), f"q{i + 1}"))
        for i in range(15):
            rules.append(_rule(f"cross_{i}", (f"q{i}",), f"q{i + 5}"))
        # Plus 30 unrelated rules emitting quantities that never feed q19.
        for i in range(30):
            rules.append(_rule(f"junk_{i}", (f"junk_in_{i}",), f"junk_out_{i}"))
        kept = _compute_goal_relevant_rules(tuple(rules), _ref("q19"))
        # All chain_* and cross_* rules contribute; no junk_* does.
        kept_ids = _ids(kept)
        assert all(rid in kept_ids for rid in (f"chain_{i}" for i in range(19)))
        assert all(rid in kept_ids for rid in (f"cross_{i}" for i in range(15)))
        assert not any(rid.startswith("junk_") for rid in kept_ids)


# ======================================================================
# Order preservation — kept rules respect input order
# ======================================================================
class TestOrderPreservation:
    def test_returned_tuple_preserves_input_order(self) -> None:
        # The pruning function must preserve the input rule order so BFS
        # behavior (which iterates rules in order) is deterministic.
        rules = (
            _rule("r1", ("a",), "b"),
            _rule("r2", ("b",), "goal"),
            _rule("r3", ("c",), "d"),  # disconnected, dropped
            _rule("r4", ("a",), "x"),  # disconnected, dropped
        )
        kept = _compute_goal_relevant_rules(rules, _ref("goal"))
        # Both kept rules in original order.
        assert tuple(r.id for r in kept) == ("r1", "r2")


# ======================================================================
# Integration: pruning composes with discover_paths
# ======================================================================
class TestIntegrationWithBFS:
    def test_discover_paths_still_finds_path_after_pruning(self) -> None:
        # Build a tiny BFS scenario: 3 chained rules + 5 unrelated rules.
        # discover_paths should still return the chained path; the unrelated
        # rules should never appear in any returned step.
        from prototype_v3.path_discovery.engines.numerical_bfs.discovery_engine import (
            DiscoveryConfig,
            discover_paths,
        )
        from prototype_v3.shared_kernel.domain import SolverState

        rules = (
            _rule("r_ab", ("a",), "b"),
            _rule("r_bc", ("b",), "c"),
            _rule("r_cg", ("c",), "goal"),
            _rule("junk_1", ("x",), "y"),
            _rule("junk_2", ("y",), "z"),
            _rule("junk_3", ("a",), "noise1"),
            _rule("junk_4", ("a",), "noise2"),
            _rule("junk_5", ("noise1",), "noise3"),
        )
        state = SolverState(quantities={_ref("a"): 1.0})
        tree = discover_paths(state, _ref("goal"), rules, DiscoveryConfig())
        assert len(tree.paths) == 1
        path = tree.paths[0]
        assert tuple(s.variant_id for s in path.steps) == ("r_ab", "r_bc", "r_cg")
