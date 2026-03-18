"""
Pytest suite for the BFS path discovery engine.

Testing strategy:
- Exercise-driven: run engine against controlled fixtures, assert outcomes
- Invariant-driven: helper assertions verify structural guarantees on EVERY path
- Not brittle: checks behavior (path count, correctness, classification),
  not implementation details (queue ordering, internal state shape)

Invariants enforced:
1. Each step uses prerequisites that were available at that point
2. Each step adds exactly one new quantity
3. Returned goal value is numerically correct
4. Multiple valid paths are preserved (no over-aggressive dedup)
5. Valid paths are not dropped
6. Engine terminates (implicit — tests finish)
7. MAX_DEPTH and MAX_PATHS are respected
8. Shortest paths marked optimal_candidate, longer marked valid_suboptimal
9. Energy path appears only when g is in givens
10. No path contains a produced quantity that already existed before that step
"""

from __future__ import annotations

import pytest

from prototype.path_discovery.engine import (
    DiscoveryConfig,
    discover_paths,
)
from prototype.path_discovery.exercises import (
    ex_find_acceleration,
    ex_multi_goal_s,
    ex_multi_goal_t,
    ex_simple_velocity,
    ex_stopping_time,
    ex_vertical_throw_s,
    ex_vertical_throw_with_g,
    get_all_exercises,
)
from prototype.path_discovery.models import Path, PathTree
from prototype.path_discovery.skill_rules import get_all_skill_variants

# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------

VARIANTS = get_all_skill_variants()


def run_exercise(ex) -> PathTree:
    """Helper: run discovery on an ExerciseCase."""
    return discover_paths(ex.givens, ex.goal, VARIANTS)


# ---------------------------------------------------------------------------
# Invariant helpers — applied to every path in a tree
# ---------------------------------------------------------------------------

def assert_path_invariants(tree: PathTree, expected_value: float | None = None) -> None:
    """Check structural invariants on every path in a tree."""
    for path in tree.paths:
        known = set(tree.givens.keys())

        for step in path.steps:
            # Invariant 1: all used inputs were available
            for input_name in step.used_inputs:
                assert input_name in known, (
                    f"Step {step.variant_id} used '{input_name}' which was not "
                    f"available. Known: {known}"
                )

            # Invariant 2: produced quantity was NOT already known
            assert step.produced not in known, (
                f"Step {step.variant_id} produced '{step.produced}' which was "
                f"already known. Known: {known}"
            )

            # Add produced to known set
            known.add(step.produced)

        # Invariant 3: goal was reached
        assert tree.goal in known, (
            f"Path did not reach goal '{tree.goal}'. Known after all steps: {known}"
        )

        # Invariant 3b: goal value is numerically correct
        if expected_value is not None:
            assert path.goal_value is not None
            assert abs(path.goal_value - expected_value) < 1e-9, (
                f"Goal value {path.goal_value} != expected {expected_value}"
            )


# ---------------------------------------------------------------------------
# Test: engine returns paths for all exercises
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("ex", get_all_exercises(), ids=lambda e: e.id)
def test_engine_finds_paths(ex):
    """Engine returns at least one path for every valid exercise."""
    tree = run_exercise(ex)
    assert tree.path_count >= 1, f"No paths found for {ex.id}"


@pytest.mark.parametrize("ex", get_all_exercises(), ids=lambda e: e.id)
def test_path_invariants_hold(ex):
    """Structural invariants hold for all paths in every exercise."""
    tree = run_exercise(ex)
    assert_path_invariants(tree, expected_value=ex.expected_value)


# ---------------------------------------------------------------------------
# Test: correct numeric results
# ---------------------------------------------------------------------------

def test_vertical_throw_value():
    tree = run_exercise(ex_vertical_throw_s)
    assert all(abs(p.goal_value - 20.0) < 1e-9 for p in tree.paths)


def test_simple_velocity_value():
    tree = run_exercise(ex_simple_velocity)
    assert all(abs(p.goal_value - 20.0) < 1e-9 for p in tree.paths)


def test_stopping_time_value():
    tree = run_exercise(ex_stopping_time)
    assert all(abs(p.goal_value - 5.0) < 1e-9 for p in tree.paths)


def test_find_acceleration_value():
    tree = run_exercise(ex_find_acceleration)
    assert all(abs(p.goal_value - 4.0) < 1e-9 for p in tree.paths)


def test_multi_goal_t_value():
    tree = run_exercise(ex_multi_goal_t)
    assert all(abs(p.goal_value - 3.0) < 1e-9 for p in tree.paths)


def test_multi_goal_s_value():
    tree = run_exercise(ex_multi_goal_s)
    assert all(abs(p.goal_value - 45.0) < 1e-9 for p in tree.paths)


# ---------------------------------------------------------------------------
# Test: multiple valid paths preserved (no over-aggressive dedup)
# ---------------------------------------------------------------------------

def test_vertical_throw_multiple_paths():
    """Vertical throw with 3 givens should find >= 3 distinct paths."""
    tree = run_exercise(ex_vertical_throw_s)
    assert tree.path_count >= 3, (
        f"Expected >= 3 paths for vertical throw, got {tree.path_count}"
    )
    # Paths should have distinct variant chains
    chains = set(tuple(p.variant_chain) for p in tree.paths)
    assert len(chains) == tree.path_count, "Duplicate paths found"


def test_multi_goal_s_multiple_paths():
    """Multi-goal s should find multiple paths including 1-step and 2-step."""
    tree = run_exercise(ex_multi_goal_s)
    assert tree.path_count >= 3
    lengths = {p.length for p in tree.paths}
    assert 1 in lengths, "Missing 1-step path"
    assert 2 in lengths, "Missing 2-step paths"


# ---------------------------------------------------------------------------
# Test: energy path only when g is present
# ---------------------------------------------------------------------------

def test_energy_path_without_g():
    """Without g in givens, no energy-based path should appear."""
    tree = run_exercise(ex_vertical_throw_s)  # no g
    energy_steps = [
        p for p in tree.paths
        if any(s.skill_code.startswith("energy") for s in p.steps)
    ]
    assert len(energy_steps) == 0, "Energy path appeared without g in givens"


def test_energy_path_with_g():
    """With g=10 in givens, energy-based path MUST appear."""
    tree = run_exercise(ex_vertical_throw_with_g)  # has g=10
    energy_paths = [
        p for p in tree.paths
        if any(s.skill_code.startswith("energy") for s in p.steps)
    ]
    assert len(energy_paths) >= 1, "Energy path missing when g is provided"
    # Energy path for s should produce correct value
    for p in energy_paths:
        assert abs(p.goal_value - 20.0) < 1e-9


# ---------------------------------------------------------------------------
# Test: classification (optimal / suboptimal)
# ---------------------------------------------------------------------------

def test_classification_shortest_is_optimal():
    """Shortest paths should be marked optimal_candidate."""
    tree = run_exercise(ex_vertical_throw_s)
    min_len = min(p.length for p in tree.paths)
    for p in tree.paths:
        if p.length == min_len:
            assert p.optimal_candidate, f"Shortest path not marked optimal: {p}"
            assert not p.valid_suboptimal
        else:
            assert p.valid_suboptimal, f"Longer path not marked suboptimal: {p}"
            assert not p.optimal_candidate


def test_single_step_is_optimal():
    """Simple velocity has a 1-step path that should be optimal."""
    tree = run_exercise(ex_simple_velocity)
    optimal = tree.optimal_paths
    assert len(optimal) >= 1
    assert any(p.length == 1 for p in optimal)


# ---------------------------------------------------------------------------
# Test: MAX_DEPTH respected
# ---------------------------------------------------------------------------

def test_max_depth_limit():
    """No path should exceed MAX_DEPTH."""
    tree = discover_paths(
        ex_vertical_throw_s.givens,
        ex_vertical_throw_s.goal,
        VARIANTS,
        config=DiscoveryConfig(max_depth=2),
    )
    for p in tree.paths:
        assert p.length <= 2, f"Path exceeds max_depth=2: length={p.length}"


def test_max_depth_1_restricts():
    """With max_depth=1, only 1-step paths survive."""
    tree = discover_paths(
        ex_vertical_throw_s.givens,
        ex_vertical_throw_s.goal,
        VARIANTS,
        config=DiscoveryConfig(max_depth=1),
    )
    assert tree.path_count >= 1
    assert all(p.length == 1 for p in tree.paths)


# ---------------------------------------------------------------------------
# Test: MAX_PATHS respected
# ---------------------------------------------------------------------------

def test_max_paths_limit():
    """Engine respects MAX_PATHS cap."""
    tree = discover_paths(
        ex_vertical_throw_with_g.givens,
        ex_vertical_throw_with_g.goal,
        VARIANTS,
        config=DiscoveryConfig(max_paths=2),
    )
    assert tree.path_count <= 2


# ---------------------------------------------------------------------------
# Test: goal already in givens (edge case)
# ---------------------------------------------------------------------------

def test_goal_already_in_givens():
    """If goal is already in givens, return a zero-step path."""
    tree = discover_paths({"v0": 20.0, "v": 10.0}, "v", VARIANTS)
    assert tree.path_count >= 1
    zero_step = [p for p in tree.paths if p.length == 0]
    assert len(zero_step) == 1, "Expected exactly one zero-step path"


# ---------------------------------------------------------------------------
# Test: impossible goal
# ---------------------------------------------------------------------------

def test_impossible_goal_no_crash():
    """Engine should return 0 paths for an unreachable goal, not crash."""
    tree = discover_paths({"v0": 10.0}, "impossible_qty", VARIANTS)
    assert tree.path_count == 0


# ---------------------------------------------------------------------------
# Test: each step adds exactly one new quantity
# ---------------------------------------------------------------------------

def test_each_step_adds_one_quantity():
    """Explicit check: every step in every exercise adds exactly one quantity."""
    for ex in get_all_exercises():
        tree = run_exercise(ex)
        for path in tree.paths:
            known = set(tree.givens.keys())
            for step in path.steps:
                assert step.produced not in known, (
                    f"[{ex.id}] Step {step.variant_id} re-derived "
                    f"'{step.produced}' already in {known}"
                )
                known.add(step.produced)


# ---------------------------------------------------------------------------
# Test: multi-goal as separate discovery calls (not special engine API)
# ---------------------------------------------------------------------------

def test_multi_goal_separate_calls():
    """Two separate discover_paths calls for the same givens, different goals."""
    tree_t = run_exercise(ex_multi_goal_t)
    tree_s = run_exercise(ex_multi_goal_s)

    # Both should succeed independently
    assert tree_t.path_count >= 1
    assert tree_s.path_count >= 1

    # Different goals
    assert tree_t.goal == "t"
    assert tree_s.goal == "s"

    # Correct values
    assert all(abs(p.goal_value - 3.0) < 1e-9 for p in tree_t.paths)
    assert all(abs(p.goal_value - 45.0) < 1e-9 for p in tree_s.paths)


# ---------------------------------------------------------------------------
# Test: expected specific 1-step paths exist
# ---------------------------------------------------------------------------

def test_vertical_throw_has_vsq_path():
    """v²=v₀²+2as → solve s should be a 1-step path."""
    tree = run_exercise(ex_vertical_throw_s)
    vsq_paths = [p for p in tree.paths if p.variant_chain == ["kin_vsq_solve_s"]]
    assert len(vsq_paths) == 1


def test_simple_velocity_has_direct_path():
    """v=v₀+at should be a 1-step path."""
    tree = run_exercise(ex_simple_velocity)
    direct = [p for p in tree.paths if p.variant_chain == ["kin_vel_solve_v"]]
    assert len(direct) == 1


def test_stopping_time_has_direct_path():
    """t=(v-v₀)/a should be a 1-step path."""
    tree = run_exercise(ex_stopping_time)
    direct = [p for p in tree.paths if p.variant_chain == ["kin_vel_solve_t"]]
    assert len(direct) == 1


def test_find_acceleration_has_direct_path():
    """a=(v-v₀)/t should be a 1-step path."""
    tree = run_exercise(ex_find_acceleration)
    direct = [p for p in tree.paths if p.variant_chain == ["kin_vel_solve_a"]]
    assert len(direct) == 1


# ---------------------------------------------------------------------------
# Test: truncation flags (Change 1)
# ---------------------------------------------------------------------------

def test_truncated_by_paths_flag():
    """max_paths=1 triggers truncated_by_paths flag."""
    tree = discover_paths(
        ex_vertical_throw_with_g.givens,
        ex_vertical_throw_with_g.goal,
        VARIANTS,
        config=DiscoveryConfig(max_paths=1),
    )
    assert tree.truncated_by_paths is True
    assert tree.is_complete is False


def test_truncated_by_depth_flag():
    """max_depth=1 triggers truncated_by_depth flag (deeper branches pruned)."""
    tree = discover_paths(
        ex_vertical_throw_s.givens,
        ex_vertical_throw_s.goal,
        VARIANTS,
        config=DiscoveryConfig(max_depth=1),
    )
    assert tree.truncated_by_depth is True
    assert tree.is_complete is False


def test_complete_flag_when_no_truncation():
    """Default limits should yield a complete search for simple exercises."""
    tree = run_exercise(ex_simple_velocity)
    assert tree.is_complete is True


def test_goal_in_givens_is_complete():
    """Goal already in givens: search is trivially complete."""
    tree = discover_paths({"v0": 20.0, "v": 10.0}, "v", VARIANTS)
    assert tree.is_complete is True


# ---------------------------------------------------------------------------
# Test: DiscoveryStats counters (Change 3)
# ---------------------------------------------------------------------------

def test_stats_populated():
    """Basic counters should be > 0 for a normal run."""
    tree = run_exercise(ex_vertical_throw_s)
    assert tree.stats.nodes_expanded > 0
    assert tree.stats.variants_applied > 0


def test_stats_depth_pruned():
    """max_depth=1 should cause depth_pruned > 0."""
    tree = discover_paths(
        ex_vertical_throw_s.givens,
        ex_vertical_throw_s.goal,
        VARIANTS,
        config=DiscoveryConfig(max_depth=1),
    )
    assert tree.stats.depth_pruned > 0


def test_stats_paths_limit_hit():
    """max_paths=1 should set paths_limit_hit."""
    tree = discover_paths(
        ex_vertical_throw_with_g.givens,
        ex_vertical_throw_with_g.goal,
        VARIANTS,
        config=DiscoveryConfig(max_paths=1),
    )
    assert tree.stats.paths_limit_hit is True


def test_stats_non_finite_counted():
    """Non-finite counter should be >= 0 (sanity — no crash)."""
    tree = run_exercise(ex_vertical_throw_s)
    assert tree.stats.non_finite_results >= 0
    assert tree.stats.compute_exceptions >= 0


def test_stats_impossible_goal():
    """Stats should be populated even when no paths are found."""
    tree = discover_paths({"v0": 10.0}, "impossible_qty", VARIANTS)
    assert tree.path_count == 0
    assert tree.stats.nodes_expanded >= 0


# ---------------------------------------------------------------------------
# Test: exhaustive signature matching (Change 2)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("ex", get_all_exercises(), ids=lambda e: e.id)
def test_expected_path_signatures_found(ex):
    """Every expected path signature must appear in the discovered paths."""
    tree = run_exercise(ex)
    found_sigs = {p.signature for p in tree.paths}
    for expected_sig in ex.expected_path_signatures:
        assert expected_sig in found_sigs, (
            f"[{ex.id}] Expected path signature missing: '{expected_sig}'\n"
            f"  Found: {sorted(found_sigs)}"
        )


@pytest.mark.parametrize("ex", get_all_exercises(), ids=lambda e: e.id)
def test_no_unexpected_path_signatures(ex):
    """Warn (not fail) if engine discovers paths outside the expected list."""
    if not ex.expected_path_signatures:
        return  # no expected list to compare against
    tree = run_exercise(ex)
    expected_set = set(ex.expected_path_signatures)
    found_sigs = {p.signature for p in tree.paths}
    unexpected = found_sigs - expected_set
    if unexpected:
        import warnings
        warnings.warn(
            f"[{ex.id}] Unexpected path signatures found: {sorted(unexpected)}. "
            f"Consider adding them to expected_path_signatures.",
            stacklevel=1,
        )
