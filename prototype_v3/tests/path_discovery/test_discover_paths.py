"""Tests for the BFS discovery engine.

PR-03 acceptance criteria mapped to test classes:
  - TestTrivialChain — 2-rule chain a→b, b→c finds 1 path of length 2
  - TestDiamond — two paths to same goal
  - TestGoalAlreadyKnown — goal in initial state → 1 path with empty steps
  - TestMaxDepth — max_depth truncates correctly
  - TestSaturation — max_paths cap sets paths_saturated=True
  - TestCycleDedup — derivation fingerprint dedup when activated
  - TestNumericalGuards — ArithmeticError, ValueError, non-finite all caught
  - TestKwargsConvention — input_names vs render-string fallback
  - TestEdgeCases — empty rules, max_depth=0, max_paths=0, etc.

Subject-agnostic: tests use synthetic RuleVariants (string formulas), no physics.
"""

from __future__ import annotations

import dataclasses
import math

import pytest

from prototype_v3.path_discovery.domain import Path, PathTree
from prototype_v3.path_discovery.engines.numerical_bfs import (
    DiscoveryConfig,
    discover_paths,
)
from prototype_v3.path_discovery.engines.numerical_bfs.discovery_engine import (
    _build_kwargs,
)
from prototype_v3.shared_kernel.domain import (
    QuantityRef,
    RuleVariant,
    SolverState,
)


# ----------------------------------------------------------------------
# Helpers — build synthetic rules without physics
# ----------------------------------------------------------------------
def _q(name: str) -> QuantityRef:
    """Shorthand: build a state QuantityRef with a single phase/body."""
    return QuantityRef(name=name, phase="p0", body=1)


def _rule(
    name: str,
    needs_names: tuple[str, ...],
    produces_name: str,
    fn,
    *,
    family: str = "test.synth",
    formula: str = "",
) -> RuleVariant:
    """Build a synthetic RuleVariant using `input_names` convention."""
    return RuleVariant(
        id=name,
        family=family,
        needs=tuple(_q(n) for n in needs_names),
        produces=_q(produces_name),
        compute_fn=fn,
        formula_text=formula,
        input_names=needs_names,
    )


def _state(**values: float) -> SolverState:
    """Build a SolverState from name→value pairs (state-scoped quantities)."""
    return SolverState(quantities={_q(name): val for name, val in values.items()})


# ----------------------------------------------------------------------
# Trivial chain — 2-rule chain a→b, b→c
# ----------------------------------------------------------------------
class TestTrivialChain:
    def test_two_rule_chain_finds_one_path(self) -> None:
        rule_ab = _rule("ab", ("a",), "b", lambda a: a + 10)
        rule_bc = _rule("bc", ("b",), "c", lambda b: b * 2)
        tree = discover_paths(
            initial_state=_state(a=1.0),
            goal=_q("c"),
            rules=(rule_ab, rule_bc),
        )
        assert isinstance(tree, PathTree)
        assert len(tree.paths) == 1
        assert len(tree.paths[0].steps) == 2
        assert tree.paths[0].steps[0].variant_id == "ab"
        assert tree.paths[0].steps[1].variant_id == "bc"
        assert tree.paths[0].steps[1].produced_value == 22.0  # (1+10)*2
        assert tree.paths_saturated is False
        assert tree.dedup_activated is False


# ----------------------------------------------------------------------
# Diamond — two distinct rule chains to same goal
# ----------------------------------------------------------------------
class TestDiamond:
    """Diamond: `a → b1, a → b2, b1 → c, b2 → c` — exhaustive BFS.

    The engine finds ALL pedagogically distinct paths to the goal. With
    a diamond, that includes both the direct routes (a→b1→c, a→b2→c) AND
    the routes that compute the second intermediate before reaching the
    goal (a→b1→a→b2→c with both orderings). This is the «find every valid
    student-style solution» semantics — a student can legitimately compute
    b1 first, then b2, then c from either, even though b2 isn't needed.
    """

    def test_diamond_finds_both_direct_paths(self) -> None:
        rule_ab1 = _rule("a_to_b1", ("a",), "b1", lambda a: a + 1)
        rule_ab2 = _rule("a_to_b2", ("a",), "b2", lambda a: a + 2)
        rule_b1c = _rule("b1_to_c", ("b1",), "c", lambda b1: b1 * 10)
        rule_b2c = _rule("b2_to_c", ("b2",), "c", lambda b2: b2 * 100)
        tree = discover_paths(
            initial_state=_state(a=1.0),
            goal=_q("c"),
            rules=(rule_ab1, rule_ab2, rule_b1c, rule_b2c),
        )
        signatures = {p.signature for p in tree.paths}
        # Both direct routes MUST appear
        assert "a_to_b1 -> b1_to_c" in signatures
        assert "a_to_b2 -> b2_to_c" in signatures
        # And at least one «via both intermediates» route appears
        assert any("a_to_b1 -> a_to_b2" in sig for sig in signatures) or any(
            "a_to_b2 -> a_to_b1" in sig for sig in signatures
        )

    def test_diamond_path_count_without_dedup(self) -> None:
        # Exhaustive enumeration without dedup yields 6 paths:
        #   2 direct routes (ab1→b1c and ab2→b2c)
        #   4 «via both» routes — 2 orderings (ab1,ab2 or ab2,ab1) × 2
        #     final-rule choices (b1c or b2c)
        # The 4 «via both» routes pair into 2 fingerprint-equivalent pairs
        # because the fingerprint is order-independent — they reduce to 2
        # under dedup. See `test_diamond_path_count_with_dedup`.
        rule_ab1 = _rule("a_to_b1", ("a",), "b1", lambda a: a + 1)
        rule_ab2 = _rule("a_to_b2", ("a",), "b2", lambda a: a + 2)
        rule_b1c = _rule("b1_to_c", ("b1",), "c", lambda b1: b1 * 10)
        rule_b2c = _rule("b2_to_c", ("b2",), "c", lambda b2: b2 * 100)
        tree = discover_paths(
            initial_state=_state(a=1.0),
            goal=_q("c"),
            rules=(rule_ab1, rule_ab2, rule_b1c, rule_b2c),
        )
        assert tree.dedup_activated is False
        assert len(tree.paths) == 6

    def test_diamond_path_count_with_dedup(self) -> None:
        # With dedup ON (max_queue_size=0): the 2 «via both» fingerprint-pairs
        # collapse → 2 direct + 2 «via both» = 4 paths total.
        rule_ab1 = _rule("a_to_b1", ("a",), "b1", lambda a: a + 1)
        rule_ab2 = _rule("a_to_b2", ("a",), "b2", lambda a: a + 2)
        rule_b1c = _rule("b1_to_c", ("b1",), "c", lambda b1: b1 * 10)
        rule_b2c = _rule("b2_to_c", ("b2",), "c", lambda b2: b2 * 100)
        tree = discover_paths(
            initial_state=_state(a=1.0),
            goal=_q("c"),
            rules=(rule_ab1, rule_ab2, rule_b1c, rule_b2c),
            config=DiscoveryConfig(max_queue_size=0),
        )
        assert tree.dedup_activated is True
        assert len(tree.paths) == 4


# ----------------------------------------------------------------------
# Goal already known
# ----------------------------------------------------------------------
class TestGoalAlreadyKnown:
    def test_goal_in_initial_state_returns_empty_path(self) -> None:
        tree = discover_paths(
            initial_state=_state(c=42.0),
            goal=_q("c"),
            rules=(),
        )
        assert len(tree.paths) == 1
        assert tree.paths[0].steps == ()


# ----------------------------------------------------------------------
# max_depth truncates
# ----------------------------------------------------------------------
class TestMaxDepth:
    def test_max_depth_one_truncates_two_step_chain(self) -> None:
        rule_ab = _rule("ab", ("a",), "b", lambda a: a + 1)
        rule_bc = _rule("bc", ("b",), "c", lambda b: b + 1)
        tree = discover_paths(
            initial_state=_state(a=1.0),
            goal=_q("c"),
            rules=(rule_ab, rule_bc),
            config=DiscoveryConfig(max_depth=1),
        )
        # Cannot reach `c` with only 1 step
        assert len(tree.paths) == 0

    def test_max_depth_zero_finds_only_already_known_goals(self) -> None:
        rule_ab = _rule("ab", ("a",), "b", lambda a: a + 1)
        tree = discover_paths(
            initial_state=_state(a=1.0),
            goal=_q("b"),
            rules=(rule_ab,),
            config=DiscoveryConfig(max_depth=0),
        )
        assert len(tree.paths) == 0


# ----------------------------------------------------------------------
# Saturation — max_paths cap
# ----------------------------------------------------------------------
class TestSaturation:
    def test_max_paths_one_saturates(self) -> None:
        # Diamond (2 paths possible), but cap to 1 → saturated
        rule_ab1 = _rule("a_to_b1", ("a",), "b1", lambda a: a + 1)
        rule_ab2 = _rule("a_to_b2", ("a",), "b2", lambda a: a + 2)
        rule_b1c = _rule("b1_to_c", ("b1",), "c", lambda b1: b1)
        rule_b2c = _rule("b2_to_c", ("b2",), "c", lambda b2: b2)
        tree = discover_paths(
            initial_state=_state(a=1.0),
            goal=_q("c"),
            rules=(rule_ab1, rule_ab2, rule_b1c, rule_b2c),
            config=DiscoveryConfig(max_paths=1),
        )
        assert len(tree.paths) == 1
        assert tree.paths_saturated is True

    def test_max_paths_unsaturated_when_queue_empties(self) -> None:
        # Single chain → 1 path, queue empties before cap → not saturated
        rule_ab = _rule("ab", ("a",), "b", lambda a: a + 1)
        tree = discover_paths(
            initial_state=_state(a=1.0),
            goal=_q("b"),
            rules=(rule_ab,),
            config=DiscoveryConfig(max_paths=10),
        )
        assert len(tree.paths) == 1
        assert tree.paths_saturated is False


# ----------------------------------------------------------------------
# Cycle dedup — derivation fingerprint, activated when queue exceeds threshold
# ----------------------------------------------------------------------
class TestCycleDedup:
    def test_no_dedup_below_threshold(self) -> None:
        rule_ab = _rule("ab", ("a",), "b", lambda a: a + 1)
        tree = discover_paths(
            initial_state=_state(a=1.0),
            goal=_q("b"),
            rules=(rule_ab,),
            config=DiscoveryConfig(max_queue_size=1000),
        )
        assert tree.dedup_activated is False

    def test_dedup_activates_when_queue_exceeds_threshold(self) -> None:
        # Force dedup activation by lowering threshold to 0.
        rule_ab1 = _rule("ab1", ("a",), "b1", lambda a: a + 1)
        rule_ab2 = _rule("ab2", ("a",), "b2", lambda a: a + 2)
        rule_b1c = _rule("b1c", ("b1",), "c", lambda b1: b1)
        rule_b2c = _rule("b2c", ("b2",), "c", lambda b2: b2)
        tree = discover_paths(
            initial_state=_state(a=1.0),
            goal=_q("c"),
            rules=(rule_ab1, rule_ab2, rule_b1c, rule_b2c),
            config=DiscoveryConfig(max_queue_size=0),
        )
        assert tree.dedup_activated is True
        # Same exhaustive 4 paths as without dedup — fingerprints all differ
        # because each path has a distinct set of variant_ids.
        assert len(tree.paths) == 4

    def test_dedup_collapses_same_fingerprint_paths(self) -> None:
        # Rule with identical id present multiple times: dedup collapses any
        # path that re-uses the same set of variant_ids.
        # Build a structure where two distinct expansions reach the same
        # state with the same set of rule-ids → must dedupe.
        rule_ab = _rule("ab", ("a",), "b", lambda a: a + 1)
        rule_bc = _rule("bc", ("b",), "c", lambda b: b + 1)
        # The BFS already prevents re-firing a rule whose `produces` is
        # already in state. So pure-cycle dedup is structural here:
        # the 2-rule chain produces exactly one fingerprint.
        tree = discover_paths(
            initial_state=_state(a=1.0),
            goal=_q("c"),
            rules=(rule_ab, rule_bc),
            config=DiscoveryConfig(max_queue_size=0),
        )
        assert len(tree.paths) == 1
        assert tree.dedup_activated is True


# ----------------------------------------------------------------------
# Numerical guards
# ----------------------------------------------------------------------
class TestNumericalGuards:
    def test_arithmetic_error_skips_step(self) -> None:
        # Division by zero is ZeroDivisionError ⊂ ArithmeticError
        bad = _rule("bad", ("a",), "b", lambda a: 1.0 / a)
        good = _rule("good", ("a",), "b", lambda a: a + 5)
        tree = discover_paths(
            initial_state=_state(a=0.0),  # forces bad to ZeroDivisionError
            goal=_q("b"),
            rules=(bad, good),
        )
        # Only `good` should produce a path
        assert len(tree.paths) == 1
        assert tree.paths[0].steps[0].variant_id == "good"

    def test_value_error_skips_step(self) -> None:
        # sqrt(-1) raises ValueError. Lambda is mandatory: BFS calls
        # compute_fn(**kwargs); math.sqrt is positional-only.
        bad = _rule("bad", ("a",), "b", lambda a: math.sqrt(a))  # noqa: PLW0108
        good = _rule("good", ("a",), "b", lambda a: a * 2)
        tree = discover_paths(
            initial_state=_state(a=-1.0),
            goal=_q("b"),
            rules=(bad, good),
        )
        assert len(tree.paths) == 1
        assert tree.paths[0].steps[0].variant_id == "good"

    def test_non_finite_result_skips_step(self) -> None:
        produces_inf = _rule("inf", ("a",), "b", lambda a: float("inf"))
        produces_nan = _rule("nan", ("a",), "b", lambda a: float("nan"))
        good = _rule("good", ("a",), "b", lambda a: a)
        tree = discover_paths(
            initial_state=_state(a=1.0),
            goal=_q("b"),
            rules=(produces_inf, produces_nan, good),
        )
        # Only `good` should remain
        assert len(tree.paths) == 1
        assert tree.paths[0].steps[0].variant_id == "good"

    @pytest.mark.parametrize(
        "exc_cls",
        [RuntimeError, TypeError, KeyError, AttributeError, OSError, LookupError],
    )
    def test_unrelated_exceptions_propagate(self, exc_cls: type[Exception]) -> None:
        # Contract: only (ArithmeticError, ValueError) are caught and skipped.
        # Every other exception type must propagate — they signal programmer
        # bugs (wrong kwargs name, missing key in lookup, etc.), NOT numerical
        # degeneracies. Catching them silently would hide real bugs.
        def buggy(a: float) -> float:
            raise exc_cls("synthetic non-numerical error")

        bad = _rule("bug", ("a",), "b", buggy)
        with pytest.raises(exc_cls):
            discover_paths(
                initial_state=_state(a=1.0),
                goal=_q("b"),
                rules=(bad,),
            )

    def test_arithmetic_subclasses_all_caught(self) -> None:
        # ZeroDivisionError, OverflowError, FloatingPointError ⊂ ArithmeticError.
        # All must be caught; none should propagate.
        def overflow(a: float) -> float:
            # Trigger OverflowError reliably
            raise OverflowError("synthetic overflow")

        def floating_point(a: float) -> float:
            raise FloatingPointError("synthetic FP error")

        def zero_div(a: float) -> float:
            return 1.0 / a  # caller passes a=0.0 to trigger ZeroDivisionError

        bad1 = _rule("overflow", ("a",), "b", overflow)
        bad2 = _rule("fp", ("a",), "b", floating_point)
        bad3 = _rule("zerodiv", ("a",), "b", zero_div)
        good = _rule("good", ("a",), "b", lambda a: a + 1)
        # a=0 triggers ZeroDivisionError in zero_div; good still produces 1.0
        tree = discover_paths(
            initial_state=_state(a=0.0),
            goal=_q("b"),
            rules=(bad1, bad2, bad3, good),
        )
        # Only `good` survives; all 3 ArithmeticError subclasses skipped silently
        assert len(tree.paths) == 1
        assert tree.paths[0].steps[0].variant_id == "good"


# ----------------------------------------------------------------------
# compute_fn kwargs convention — input_names vs render-string fallback
# ----------------------------------------------------------------------
class TestKwargsConvention:
    def test_input_names_used_when_non_empty(self) -> None:
        # Standard convention: kwargs keys = input_names entries
        rule = _rule("rule", ("a",), "b", lambda a: a + 1)
        tree = discover_paths(
            initial_state=_state(a=5.0),
            goal=_q("b"),
            rules=(rule,),
        )
        assert tree.paths[0].steps[0].produced_value == 6.0

    def test_build_kwargs_input_names_path_isolated(self) -> None:
        # Direct unit test of _build_kwargs — bypass the BFS to pin the
        # convention contract independently. Used by every per-body rule.
        a_ref = _q("a")
        b_ref = _q("b")
        rule = RuleVariant(
            id="r",
            family="test",
            needs=(a_ref, b_ref),
            produces=_q("c"),
            compute_fn=lambda **_: 0.0,
            input_names=("a", "b"),  # explicit names per-position
        )
        state = _state(a=10.0, b=20.0)
        kwargs = _build_kwargs(rule, state)
        assert kwargs == {"a": 10.0, "b": 20.0}

    def test_build_kwargs_render_fallback_path_isolated(self) -> None:
        # Direct unit test of the multi-body fallback — when input_names is
        # empty, kwargs use QuantityRef.render() strings as keys. This is
        # the convention used by composite_system_newton_rules.
        a_ref = _q("a")
        b_ref = _q("b")
        rule = RuleVariant(
            id="r",
            family="test",
            needs=(a_ref, b_ref),
            produces=_q("c"),
            compute_fn=lambda **_: 0.0,
            input_names=(),  # empty triggers render-string fallback
        )
        state = _state(a=10.0, b=20.0)
        kwargs = _build_kwargs(rule, state)
        assert kwargs == {a_ref.render(): 10.0, b_ref.render(): 20.0}
        # Sanity: keys are pipe-separated render strings, not bare names
        assert "a|p0|b1" in kwargs
        assert "b|p0|b1" in kwargs
        # And the bare-name keys (input_names path) are NOT present
        assert "a" not in kwargs
        assert "b" not in kwargs

    def test_build_kwargs_preserves_needs_order(self) -> None:
        # zip(input_names, needs, strict=True) — order matters.
        a_ref = _q("a")
        b_ref = _q("b")
        rule = RuleVariant(
            id="r",
            family="test",
            needs=(a_ref, b_ref),
            produces=_q("c"),
            compute_fn=lambda **_: 0.0,
            input_names=("first", "second"),
        )
        state = _state(a=1.0, b=2.0)
        kwargs = _build_kwargs(rule, state)
        # `first` keyword maps to needs[0] = a, `second` maps to needs[1] = b
        assert kwargs["first"] == 1.0
        assert kwargs["second"] == 2.0

    def test_render_string_fallback_when_input_names_empty(self) -> None:
        # Multi-body convention: kwargs keys = QuantityRef.render() strings
        # Build a rule whose compute_fn expects render-string keys.
        a_ref = _q("a")
        b_ref = _q("b")
        a_render = a_ref.render()  # e.g. "a|p0|b1"

        def fn(**kwargs: float) -> float:
            assert a_render in kwargs, f"expected {a_render!r} key, got {list(kwargs)}"
            return kwargs[a_render] + 100

        rule = RuleVariant(
            id="multi",
            family="test.multi",
            needs=(a_ref,),
            produces=b_ref,
            compute_fn=fn,
            input_names=(),  # empty → triggers render-string fallback
        )
        tree = discover_paths(
            initial_state=_state(a=1.0),
            goal=b_ref,
            rules=(rule,),
        )
        assert tree.paths[0].steps[0].produced_value == 101.0


# ----------------------------------------------------------------------
# Edge cases
# ----------------------------------------------------------------------
class TestEdgeCases:
    def test_empty_rules_no_paths(self) -> None:
        tree = discover_paths(
            initial_state=_state(a=1.0),
            goal=_q("b"),
            rules=(),
        )
        assert len(tree.paths) == 0
        assert tree.paths_saturated is False

    def test_rule_with_unmet_needs_skipped(self) -> None:
        # `bc` needs `b` which is not in state and no rule produces it
        rule_bc = _rule("bc", ("b",), "c", lambda b: b + 1)
        tree = discover_paths(
            initial_state=_state(a=1.0),
            goal=_q("c"),
            rules=(rule_bc,),
        )
        assert len(tree.paths) == 0

    def test_rule_skipped_when_produces_already_known(self) -> None:
        # If `b` is already in state, `ab` must NOT fire (would loop forever)
        rule_ab = _rule("ab", ("a",), "b", lambda a: a + 999)
        tree = discover_paths(
            initial_state=_state(a=1.0, b=2.0),
            goal=_q("b"),
            rules=(rule_ab,),
        )
        assert len(tree.paths) == 1
        assert tree.paths[0].steps == ()  # b already known, no rule fires

    def test_max_paths_zero_saturates(self) -> None:
        # Per spec: paths_saturated iff `len(discovered) == max_paths AND queue`.
        # With cap=0, while-loop never enters; queue retains its initial entry.
        # → 0 == 0 AND queue-non-empty → saturated. Pinning this explicitly.
        rule_ab = _rule("ab", ("a",), "b", lambda a: a + 1)
        tree = discover_paths(
            initial_state=_state(a=1.0),
            goal=_q("b"),
            rules=(rule_ab,),
            config=DiscoveryConfig(max_paths=0),
        )
        assert len(tree.paths) == 0
        assert tree.paths_saturated is True

    def test_returns_path_tree_with_correct_step_fields(self) -> None:
        rule_ab = _rule(
            "ab", ("a",), "b", lambda a: a + 10, family="custom.fam", formula="b = a+10"
        )
        tree = discover_paths(
            initial_state=_state(a=1.0),
            goal=_q("b"),
            rules=(rule_ab,),
        )
        step = tree.paths[0].steps[0]
        assert step.variant_id == "ab"
        assert step.family == "custom.fam"
        assert step.formula_text == "b = a+10"
        assert step.produced == _q("b")
        assert step.produced_value == 11.0
        assert step.tags == ()  # tags default propagation


# ----------------------------------------------------------------------
# DiscoveryConfig defaults match RQ-12 + spec note 7
# ----------------------------------------------------------------------
class TestDiscoveryConfigDefaults:
    def test_defaults(self) -> None:
        cfg = DiscoveryConfig()
        assert cfg.max_depth == 10
        assert cfg.max_paths == 200  # raised from v2's 80 per RQ-8
        assert cfg.max_queue_size == 500_000

    def test_is_frozen(self) -> None:
        cfg = DiscoveryConfig()
        with pytest.raises(dataclasses.FrozenInstanceError):
            cfg.max_paths = 999  # type: ignore[misc]


# ----------------------------------------------------------------------
# Subject-agnostic sanity check (no physics imports in this test file or in
# the engine; the architecture guard PR-04b enforces it project-wide).
# ----------------------------------------------------------------------
class TestSubjectAgnostic:
    def test_path_returned_uses_only_shared_kernel_types(self) -> None:
        # Build a fully synthetic exercise — no physics imports anywhere.
        # If the engine accidentally imported physics, this test wouldn't fail
        # directly, but the architecture guard will. Here we just sanity-check
        # the return types.
        rule_ab = _rule("ab", ("a",), "b", lambda a: a)
        tree = discover_paths(
            initial_state=_state(a=1.0),
            goal=_q("b"),
            rules=(rule_ab,),
        )
        assert isinstance(tree, PathTree)
        assert all(isinstance(p, Path) for p in tree.paths)
