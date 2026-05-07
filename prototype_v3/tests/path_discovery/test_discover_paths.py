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


# ----------------------------------------------------------------------
# Diamond — two distinct rule chains to same goal
# ----------------------------------------------------------------------
class TestDiamond:
    """Diamond: `a → b1, a → b2, b1 → c, b2 → c` — exhaustive BFS.

    The engine finds ALL pedagogically distinct contributing-cores.
    Post-PR-BFS-1 (A′ at-finalization dedup): a diamond with 4 raw
    finalizations collapses to 2 unique cores ({ab1, b1c} and {ab2, b2c});
    the «via both» routes share a core with their direct counterpart and
    merge in as orphan-augmented DAGs. The pedagogical semantics
    («student computed the unused intermediate») is preserved in the
    merged DAG's `nodes` (orphan rules + alternative ActivationContext
    routes), NOT in separate `tree.paths` entries.
    """

    def test_diamond_finds_both_direct_cores(self) -> None:
        rule_ab1 = _rule("a_to_b1", ("a",), "b1", lambda a: a + 1)
        rule_ab2 = _rule("a_to_b2", ("a",), "b2", lambda a: a + 2)
        rule_b1c = _rule("b1_to_c", ("b1",), "c", lambda b1: b1 * 10)
        rule_b2c = _rule("b2_to_c", ("b2",), "c", lambda b2: b2 * 100)
        tree = discover_paths(
            initial_state=_state(a=1.0),
            goal=_q("c"),
            rules=(rule_ab1, rule_ab2, rule_b1c, rule_b2c),
        )
        # Both direct cores MUST appear as separate PathTree entries.
        signatures = {p.signature for p in tree.paths}
        assert "a_to_b1 -> b1_to_c" in signatures
        assert "a_to_b2 -> b2_to_c" in signatures
        # «Via both» routes preserved as ORPHANS in the merged DAGs (not as
        # separate paths). At least one path's DAG should carry the unused
        # intermediate as an orphan node (pedagogical-semantics preservation).
        all_orphans: set[str] = set()
        for p in tree.paths:
            assert p.dag is not None
            all_orphans |= p.dag.orphan_rules
        assert "a_to_b1" in all_orphans or "a_to_b2" in all_orphans, (
            "Expected at least one «via both» route to merge in as an orphan; "
            f"got orphans={sorted(all_orphans)!r}"
        )

    def test_diamond_path_count_with_a_prime_dedup(self) -> None:
        # Post-PR-BFS-1 (A′): the diamond emits 4 raw finalizations but
        # collapses to 2 unique contributing cores. Two finalizations
        # (the «via both» orderings) are merged into the existing direct
        # routes' cores via `merge_dags()`, surfacing as
        # `total_path_permutations_collapsed == 2`.
        rule_ab1 = _rule("a_to_b1", ("a",), "b1", lambda a: a + 1)
        rule_ab2 = _rule("a_to_b2", ("a",), "b2", lambda a: a + 2)
        rule_b1c = _rule("b1_to_c", ("b1",), "c", lambda b1: b1 * 10)
        rule_b2c = _rule("b2_to_c", ("b2",), "c", lambda b2: b2 * 100)
        tree = discover_paths(
            initial_state=_state(a=1.0),
            goal=_q("c"),
            rules=(rule_ab1, rule_ab2, rule_b1c, rule_b2c),
        )
        assert len(tree.paths) == 2  # post-A′: unique cores
        assert tree.unique_cores_count == 2
        assert tree.total_path_permutations_collapsed == 2  # «via both» orderings
        assert tree.paths_saturated is False
        assert tree.states_saturated is False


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
# Cycle dedup — eager fingerprint-based, unconditional (PR-13c)
# ----------------------------------------------------------------------
class TestCycleDedup:
    def test_dedup_collapses_same_fingerprint_paths(self) -> None:
        # The 2-rule chain produces exactly one fingerprint.
        rule_ab = _rule("ab", ("a",), "b", lambda a: a + 1)
        rule_bc = _rule("bc", ("b",), "c", lambda b: b + 1)
        tree = discover_paths(
            initial_state=_state(a=1.0),
            goal=_q("c"),
            rules=(rule_ab, rule_bc),
        )
        assert len(tree.paths) == 1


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

    def test_rule_skipped_skips_step(self) -> None:
        # Per finding 3.2 (PR-A4): the BFS engine now catches `RuleSkipped`
        # specifically (not bare `ValueError`). A rule that signals «cannot
        # fire under current state» must use `RuleSkipped` (or `safe_div`,
        # which raises it). `RuleSkipped` inherits from `ValueError`, so
        # legacy compute_fns that raised plain `ValueError` would still
        # match — but that path is now considered a code smell (see
        # `test_native_value_error_propagates_as_bug` below).
        from prototype_v3.shared_kernel.domain import RuleSkipped

        def bad_compute(*, a: float) -> float:
            if a < 0:
                raise RuleSkipped(f"sqrt domain error: a={a} < 0")
            return math.sqrt(a)

        bad = _rule("bad", ("a",), "b", bad_compute)
        good = _rule("good", ("a",), "b", lambda a: a * 2)
        tree = discover_paths(
            initial_state=_state(a=-1.0),
            goal=_q("b"),
            rules=(bad, good),
        )
        assert len(tree.paths) == 1
        assert tree.paths[0].steps[0].variant_id == "good"

    def test_native_value_error_propagates_as_bug(self) -> None:
        # Post finding 3.2 (PR-A4): a bare `ValueError` from a buggy
        # compute_fn (e.g. `int("abc")` typo, `math.sqrt(-1)` because the
        # author forgot a guard) MUST propagate so the bug is surfaced.
        # The previous BFS catch of `(ArithmeticError, ValueError)` masked
        # such bugs as «rule skipped», hiding real defects.
        bad = _rule("bad", ("a",), "b", lambda a: math.sqrt(a))  # native ValueError on a<0
        with pytest.raises(ValueError, match=r"math domain error"):
            discover_paths(
                initial_state=_state(a=-1.0),
                goal=_q("b"),
                rules=(bad,),
            )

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
        # Contract (post-PR-A4 / finding 3.2): only (ArithmeticError, RuleSkipped)
        # are caught and skipped. Every other exception type must propagate —
        # they signal programmer bugs (wrong kwargs name, missing key in lookup,
        # etc.), NOT numerical degeneracies. Catching them silently would hide
        # real bugs. Note: bare `ValueError` is NO LONGER caught (see
        # `test_native_value_error_propagates_as_bug`); only `RuleSkipped`
        # (which inherits from `ValueError` for backward compat at the
        # `safe_div` boundary) is caught.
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
        rule_ab = _rule("ab", ("a",), "b", lambda a: a + 10, family="custom.fam", formula="b = a+10")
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
        # PR-13b: 200 → 400. PR-BFS-1: 400 → 20_000 (cap counts unique
        # contributing-cores post-A′; Phase 0 spike validated 1818× headroom).
        assert cfg.max_paths == 20_000
        assert cfg.max_total_states == 1_000_000  # PR-13c: replaces max_queue_size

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


# ----------------------------------------------------------------------
# PR-BFS-1 — A′ at-finalization dedup
# ----------------------------------------------------------------------
class TestAtFinalizationDedup:
    """Pins PR-BFS-1 of unified implementation plan §6 + §14.E binding spec.

    Closes findings 2.1 (paths_saturated semantic redefined to count unique
    cores) and 2.2 (states_saturated explicit field) of post-implementation
    review 2026-05-04.

    Coverage:
      - orphan permutation collapse (same core, different orphans → 1 entry)
      - distinct cores stay distinct (no over-merging)
      - merged DAG carries orphan rules from both source paths
      - `unique_cores_count` field populated
      - `total_path_permutations_collapsed` counter increments correctly
      - `states_saturated` flag fires under adversarial visited-set cap
    """

    def test_orphan_permutations_collapse_to_unique_cores(self) -> None:
        # Diamond rule library: 4 raw finalizations possible
        # (2 direct + 2 «via both» orderings), but only 2 distinct
        # contributing cores ({ab1, b1c} and {ab2, b2c}).
        rule_ab1 = _rule("a_to_b1", ("a",), "b1", lambda a: a + 1)
        rule_ab2 = _rule("a_to_b2", ("a",), "b2", lambda a: a + 2)
        rule_b1c = _rule("b1_to_c", ("b1",), "c", lambda b1: b1 * 10)
        rule_b2c = _rule("b2_to_c", ("b2",), "c", lambda b2: b2 * 100)
        tree = discover_paths(
            initial_state=_state(a=1.0),
            goal=_q("c"),
            rules=(rule_ab1, rule_ab2, rule_b1c, rule_b2c),
        )
        # 2 cores, NOT 4.
        assert tree.unique_cores_count == 2
        assert len(tree.paths) == 2
        # Each `tree.paths` entry's contributing_rules is a distinct fingerprint.
        cores = {frozenset(p.dag.contributing_rules) for p in tree.paths if p.dag}
        assert len(cores) == 2
        assert frozenset({"a_to_b1", "b1_to_c"}) in cores
        assert frozenset({"a_to_b2", "b2_to_c"}) in cores

    def test_distinct_cores_stay_distinct(self) -> None:
        # Two genuinely independent strategies → 2 cores. The cores must
        # NOT merge into each other (no over-merging of distinct cores).
        # Strategy A: a → b → goal (chain of length 2; core {ab, bc})
        # Strategy B: a → goal (direct, single-step; core {ac})
        rule_ab = _rule("ab", ("a",), "b", lambda a: a + 1)
        rule_bc = _rule("bc", ("b",), "c", lambda b: b * 2)
        rule_ac = _rule("ac", ("a",), "c", lambda a: a * 100)  # direct
        tree = discover_paths(
            initial_state=_state(a=1.0),
            goal=_q("c"),
            rules=(rule_ab, rule_bc, rule_ac),
        )
        # 2 distinct cores preserved post-A′.
        assert tree.unique_cores_count == 2
        cores = {frozenset(p.dag.contributing_rules) for p in tree.paths if p.dag}
        # The two cores remain genuinely different — neither collapsed into the other.
        assert frozenset({"ab", "bc"}) in cores
        assert frozenset({"ac"}) in cores
        # The «compute b but use ac directly» path [ab, ac] DOES collapse
        # INTO the {ac} core (with `ab` becoming an orphan), bumping the
        # counter — that is correct A′ behaviour. The pin: at least one
        # collapse occurred, demonstrating that the dedup mechanism fires
        # while still keeping the 2 distinct cores from each other.
        assert tree.total_path_permutations_collapsed >= 1

    def test_merged_dag_unions_orphans_from_both_paths(self) -> None:
        # Diamond — when «via both» path collapses into a direct-route core,
        # the merged DAG must carry the orphan rule (the unused intermediate)
        # from the «via both» path.
        rule_ab1 = _rule("a_to_b1", ("a",), "b1", lambda a: a + 1)
        rule_ab2 = _rule("a_to_b2", ("a",), "b2", lambda a: a + 2)
        rule_b1c = _rule("b1_to_c", ("b1",), "c", lambda b1: b1 * 10)
        rule_b2c = _rule("b2_to_c", ("b2",), "c", lambda b2: b2 * 100)
        tree = discover_paths(
            initial_state=_state(a=1.0),
            goal=_q("c"),
            rules=(rule_ab1, rule_ab2, rule_b1c, rule_b2c),
        )
        # Find the {ab1, b1c} core — its merged DAG should carry `a_to_b2`
        # as an orphan (from the «via both» path that landed on this core).
        target_core = frozenset({"a_to_b1", "b1_to_c"})
        matching = [p for p in tree.paths if p.dag and frozenset(p.dag.contributing_rules) == target_core]
        assert len(matching) == 1
        merged = matching[0].dag
        assert merged is not None
        assert "a_to_b2" in merged.nodes, (
            f"Expected `a_to_b2` orphan merged into core {sorted(target_core)!r}; "
            f"got nodes={sorted(merged.nodes.keys())!r}. merge_dags() failed to "
            "union orphans from the «via both» finalization."
        )
        assert merged.nodes["a_to_b2"].role == "orphan"

    def test_unique_cores_count_field_populated(self) -> None:
        # The new field must be populated by the BFS (not left at 0).
        rule_ab = _rule("ab", ("a",), "b", lambda a: a + 10)
        rule_bc = _rule("bc", ("b",), "c", lambda b: b * 2)
        tree = discover_paths(
            initial_state=_state(a=1.0),
            goal=_q("c"),
            rules=(rule_ab, rule_bc),
        )
        assert tree.unique_cores_count == 1  # single chain
        # Field is monotone with len(paths) post-A′.
        assert tree.unique_cores_count == len(tree.paths)

    def test_total_permutations_collapsed_counter(self) -> None:
        # Diamond exercises 2 collapses (the «via both» orderings each merge
        # into one of the direct routes' cores).
        rule_ab1 = _rule("a_to_b1", ("a",), "b1", lambda a: a + 1)
        rule_ab2 = _rule("a_to_b2", ("a",), "b2", lambda a: a + 2)
        rule_b1c = _rule("b1_to_c", ("b1",), "c", lambda b1: b1 * 10)
        rule_b2c = _rule("b2_to_c", ("b2",), "c", lambda b2: b2 * 100)
        tree = discover_paths(
            initial_state=_state(a=1.0),
            goal=_q("c"),
            rules=(rule_ab1, rule_ab2, rule_b1c, rule_b2c),
        )
        # 2 collapses (one «via both» ordering → core 1; another → core 2).
        assert tree.total_path_permutations_collapsed == 2

    def test_states_saturated_flag_fires_under_adversarial_cap(self) -> None:
        # Force `len(visited_partial) >= max_total_states` by setting an
        # extremely tight visited-set cap. The BFS must surface the cap event
        # via `states_saturated=True`.
        rule_ab = _rule("ab", ("a",), "b", lambda a: a + 1)
        rule_bc = _rule("bc", ("b",), "c", lambda b: b + 1)
        rule_cd = _rule("cd", ("c",), "d", lambda c: c + 1)
        tree = discover_paths(
            initial_state=_state(a=1.0),
            goal=_q("d"),  # 3-step chain
            rules=(rule_ab, rule_bc, rule_cd),
            # max_total_states=1 → visited_partial seeded with {frozenset()}
            # already; the very next iteration trips the cap.
            config=DiscoveryConfig(max_total_states=1),
        )
        assert tree.states_saturated is True
        # No paths were finalized (BFS broke before reaching goal).
        assert len(tree.paths) == 0
