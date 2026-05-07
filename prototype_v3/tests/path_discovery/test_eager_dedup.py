"""Tests for eager dedup behavior in `discovery_engine.discover_paths`.

Per ARCHITECTURE.md §"Eager dedup (post-PR-13c)" + pr-details PR-13c.

Verifies:
  - dedup activates from BFS round 1 (not lazy-on-overflow)
  - All distinct rule subsets that reach the goal are still discovered
  - PathTree has no `dedup_activated` field anymore
  - DiscoveryConfig.max_queue_size is dropped
  - max_total_states cap is honored as adversarial-input safety net
  - Each Path carries a non-None `dag` per PR-13c contract
"""

from __future__ import annotations

import pytest

from prototype_v3.path_discovery.engines.numerical_bfs.discovery_engine import (
    DiscoveryConfig,
    discover_paths,
)
from prototype_v3.shared_kernel.domain import QuantityRef, RuleVariant, SolverState


def _ref(name: str) -> QuantityRef:
    return QuantityRef(name=name)


def _rule(rid: str, needs: tuple[str, ...], produces: str, value: float = 0.0) -> RuleVariant:
    return RuleVariant(
        id=rid,
        family=rid.split("::", 1)[0] if "::" in rid else rid,
        needs=tuple(_ref(n) for n in needs),
        produces=_ref(produces),
        compute_fn=lambda **_: value,
        formula_text="",
        input_names=tuple(needs),
        tags=(),
    )


# ======================================================================
# DiscoveryConfig — post-PR-13c shape
# ======================================================================
class TestDiscoveryConfigShape:
    def test_max_queue_size_dropped(self) -> None:
        # Constructor must NOT accept max_queue_size anymore
        with pytest.raises(TypeError):
            DiscoveryConfig(max_queue_size=500)  # type: ignore[call-arg]

    def test_default_max_paths(self) -> None:
        # PR-BFS-1: raised 400 → 20_000 (cap=20_000 single value cloud-first
        # per §3 sealed plan). Counts unique contributing-cores post-A′.
        cfg = DiscoveryConfig()
        assert cfg.max_paths == 20_000

    def test_default_max_depth_10(self) -> None:
        cfg = DiscoveryConfig()
        assert cfg.max_depth == 10

    def test_max_total_states_field(self) -> None:
        cfg = DiscoveryConfig(max_total_states=100)
        assert cfg.max_total_states == 100


# ======================================================================
# Eager dedup — paths with same rule set deduped from round 1
# ======================================================================
class TestEagerDedupRound1:
    def test_two_paths_same_rule_set_collapse(self) -> None:
        """R1 and R2 both fire from initial state, producing distinct
        intermediates needed by R3 (the goal step). Two orderings exist;
        they must collapse to ONE discovered path."""
        # State: a=1, b=1 → R1: produces c. R2: produces d. R3 needs c,d → produces goal.
        rules = (
            _rule("R1", ("a",), "c", value=10.0),
            _rule("R2", ("b",), "d", value=20.0),
            _rule("R3", ("c", "d"), "goal", value=30.0),
        )
        initial = SolverState(quantities={_ref("a"): 1.0, _ref("b"): 1.0})
        cfg = DiscoveryConfig(max_paths=10, max_depth=5)

        tree = discover_paths(initial, _ref("goal"), rules, cfg)

        # Both orderings [R1, R2, R3] and [R2, R1, R3] have fingerprint {R1, R2, R3}
        # Eager dedup keeps only one.
        assert len(tree.paths) == 1
        assert tree.paths[0].dag is not None
        assert tree.paths[0].dag.rules == {"R1", "R2", "R3"}

    def test_distinct_rule_sets_kept(self) -> None:
        """Two strategies (different rule subsets) reach the goal — both kept."""
        # Strategy A: a → goal via R1
        # Strategy B: a → goal via R2 (different rule)
        rules = (
            _rule("R1", ("a",), "goal", value=10.0),
            _rule("R2", ("a",), "goal", value=20.0),
        )
        initial = SolverState(quantities={_ref("a"): 1.0})
        cfg = DiscoveryConfig(max_paths=10, max_depth=5)

        tree = discover_paths(initial, _ref("goal"), rules, cfg)

        # Both rules can reach goal → 2 distinct paths
        assert len(tree.paths) == 2
        rule_sets = {frozenset(s.variant_id for s in p.steps) for p in tree.paths}
        assert rule_sets == {frozenset({"R1"}), frozenset({"R2"})}


# ======================================================================
# PathTree shape — no dedup_activated
# ======================================================================
class TestPathTreeShapePostPR13c:
    def test_no_dedup_activated_field(self) -> None:
        rules = (_rule("R1", ("a",), "goal", value=1.0),)
        initial = SolverState(quantities={_ref("a"): 1.0})

        tree = discover_paths(initial, _ref("goal"), rules)

        assert not hasattr(tree, "dedup_activated")

    def test_paths_saturated_still_present(self) -> None:
        rules = (_rule("R1", ("a",), "goal", value=1.0),)
        initial = SolverState(quantities={_ref("a"): 1.0})

        tree = discover_paths(initial, _ref("goal"), rules)

        assert hasattr(tree, "paths_saturated")


# ======================================================================
# DAG attached to every discovered Path
# ======================================================================
class TestDAGAttachedToPaths:
    def test_each_path_has_dag(self) -> None:
        rules = (
            _rule("R1", ("a",), "x", value=5.0),
            _rule("R2", ("x",), "goal", value=10.0),
        )
        initial = SolverState(quantities={_ref("a"): 1.0})

        tree = discover_paths(initial, _ref("goal"), rules)

        assert all(p.dag is not None for p in tree.paths)
        assert tree.paths[0].dag.rules == {"R1", "R2"}
        assert tree.paths[0].dag.contributing_rules == {"R1", "R2"}


# ======================================================================
# max_total_states — adversarial cap
# ======================================================================
class TestMaxTotalStatesCap:
    def test_cap_terminates_pathological_input(self) -> None:
        """Set max_total_states very low; even a large rule set should
        terminate without hanging."""
        # Contrive 5 mutually-fireable rules from `a`
        rules = tuple(_rule(f"R{i}", ("a",), f"out{i}", value=float(i)) for i in range(1, 6))
        initial = SolverState(quantities={_ref("a"): 1.0})
        cfg = DiscoveryConfig(max_paths=10, max_depth=5, max_total_states=20)

        tree = discover_paths(initial, _ref("nonexistent_goal"), rules, cfg)

        # No path found, but importantly: we returned in finite time
        assert isinstance(tree.paths, tuple)
