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
6. Engine terminates (implicit â€” tests finish)
7. MAX_DEPTH and MAX_PATHS are respected
8. Shortest paths marked optimal_candidate, longer marked valid_suboptimal
9. Energy path appears only when g is in givens AND scenario allows it
10. No path contains a produced quantity that already existed before that step
11. Scenario scoping restricts variants to admissible families
"""

from __future__ import annotations

import pytest

from prototype.physics_quantities import (
    canonicalize_horizontal_force_quantity_mapping,
    canonicalize_horizontal_quantity_mapping,
    get_horizontal_force_canonical_symbol,
    get_horizontal_canonical_symbol,
)
from prototype.path_discovery.engine import (
    DiscoveryConfig,
    discover_exercise_paths,
    discover_paths,
    filter_variants_for_scope,
)
from prototype.path_discovery.exercises import (
    ex_dyn_find_Fapp,
    ex_dyn_find_mu,
    ex_dyn_kinematics_displacement,
    ex_dyn_rough_surface_find_a,
    ex_find_acceleration,
    ex_multi_goal_s,
    ex_multi_goal_t,
    ex_simple_velocity,
    ex_stopping_time,
    ex_vertical_throw_s,
    ex_vertical_throw_with_g,
    get_all_exercises,
)
from prototype.path_discovery.models import ExerciseCase, PathTree, SkillVariant
from prototype.path_discovery.scenarios import (
    HORIZONTAL_ROUGH_SURFACE,
    KINEMATICS_1D_CONST_ACCEL,
    PACK_CONST_ACCEL_KINEMATICS,
    PACK_HORIZONTAL_FRICTION_DYNAMICS,
    PACK_VERTICAL_THROW_KINEMATICS,
    PACK_VERTICAL_THROW_ENERGY,
    SCENARIO_CATALOG,
)
from prototype.path_discovery.skill_rules import get_all_skill_variants

# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------

VARIANTS = get_all_skill_variants()


def _known_has_symbol(known: set[str], symbol: str) -> bool:
    return symbol in known


def _horizontal_boundary_inputs(
    givens: dict[str, float],
    goal: str,
) -> tuple[dict[str, float], str]:
    return canonicalize_horizontal_quantity_mapping(dict(givens)), get_horizontal_canonical_symbol(goal)


def _horizontal_dynamics_boundary_inputs(
    givens: dict[str, float],
    goal: str,
) -> tuple[dict[str, float], str]:
    return (
        canonicalize_horizontal_force_quantity_mapping(dict(givens)),
        get_horizontal_force_canonical_symbol(goal),
    )


def run_exercise(ex: ExerciseCase) -> PathTree:
    """Helper: run scoped discovery on an ExerciseCase."""
    return discover_exercise_paths(ex, VARIANTS)


def run_exercise_unscoped(ex: ExerciseCase) -> PathTree:
    """Helper: run discovery WITHOUT scoping (all variants)."""
    givens = dict(ex.givens)
    goal = ex.goal
    if ex.scenario_id == "horizontal_rough_surface" or any(
        code.startswith("dynamics.") for code in ex.allowed_skill_codes
    ):
        givens, goal = _horizontal_dynamics_boundary_inputs(givens, goal)
    if ex.scenario_id == "kinematics_1d_const_accel" or any(
        code.startswith("kinematics.") for code in ex.allowed_skill_codes
    ):
        givens, goal = _horizontal_boundary_inputs(givens, goal)
    return discover_paths(givens, goal, VARIANTS)


# ---------------------------------------------------------------------------
# Invariant helpers â€” applied to every path in a tree
# ---------------------------------------------------------------------------

def assert_path_invariants(tree: PathTree, expected_value: float | None = None) -> None:
    """Check structural invariants on every path in a tree."""
    for path in tree.paths:
        known = set(tree.givens.keys())

        for step in path.steps:
            # Invariant 1: all used inputs were available
            for input_name in step.used_inputs:
                assert _known_has_symbol(known, input_name), (
                    f"Step {step.variant_id} used '{input_name}' which was not "
                    f"available. Known: {known}"
                )

            # Invariant 2: produced quantity was NOT already known
            assert not _known_has_symbol(known, step.produced), (
                f"Step {step.variant_id} produced '{step.produced}' which was "
                f"already known. Known: {known}"
            )

            # Add produced to known set
            known.add(step.produced)

        # Invariant 3: goal was reached
        assert _known_has_symbol(known, tree.goal), (
            f"Path did not reach goal '{tree.goal}'. Known after all steps: {known}"
        )

        # Invariant 3b: goal value is numerically correct
        if expected_value is not None:
            assert path.goal_value is not None
            assert abs(path.goal_value - expected_value) < 1e-9, (
                f"Goal value {path.goal_value} != expected {expected_value}"
            )


# ---------------------------------------------------------------------------
# Test: engine returns paths for all exercises (scoped)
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
# Test: energy path only when g is present AND scenario allows it
# ---------------------------------------------------------------------------

def test_energy_path_without_g():
    """Without g in givens, no energy-based path should appear."""
    tree = run_exercise(
        ExerciseCase(
            id="vertical_without_g",
            title="",
            description="",
            givens={"v0": 20.0, "v": 0.0},
            goal="h",
            scenario_id="vertical_throw_to_top",
        )
    )
    energy_steps = [
        p for p in tree.paths
        if any(s.skill_code.startswith("energy") for s in p.steps)
    ]
    assert tree.path_count == 0
    assert len(energy_steps) == 0, "Energy path appeared without g in givens"


def test_energy_path_with_g():
    """With g=10 in givens and vertical_throw_to_top scenario, energy path MUST appear."""
    tree = run_exercise(ex_vertical_throw_with_g)  # has g=10
    energy_paths = [
        p for p in tree.paths
        if any(s.skill_code.startswith("energy") for s in p.steps)
    ]
    assert len(energy_paths) >= 1, "Energy path missing when g is provided"
    # Energy path for h should produce correct value
    for p in energy_paths:
        assert abs(p.goal_value - 20.0) < 1e-9


def test_vertical_throw_with_g_no_longer_produces_horizontalized_teacher_paths():
    """Vertical teacher paths must not depend on the horizontal vx/x pack yet."""
    tree = run_exercise(ex_vertical_throw_with_g)

    assert {path.signature for path in tree.paths} == {"energy_kp_solve_h"}
    assert all(
        step.produced not in {"vx", "vx0", "x"}
        and all(input_name not in {"vx", "vx0", "x"} for input_name in step.used_inputs)
        for path in tree.paths
        for step in path.steps
    )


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
    givens, goal = _horizontal_boundary_inputs(ex_vertical_throw_s.givens, ex_vertical_throw_s.goal)
    tree = discover_paths(
        givens,
        goal,
        VARIANTS,
        config=DiscoveryConfig(max_depth=2),
    )
    for p in tree.paths:
        assert p.length <= 2, f"Path exceeds max_depth=2: length={p.length}"


def test_max_depth_1_restricts():
    """With max_depth=1, only 1-step paths survive."""
    givens, goal = _horizontal_boundary_inputs(ex_vertical_throw_s.givens, ex_vertical_throw_s.goal)
    tree = discover_paths(
        givens,
        goal,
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
                assert not _known_has_symbol(known, step.produced), (
                    f"[{ex.id}] Step {step.variant_id} re-derived "
                    f"'{step.produced}' already in {known}"
                )
                known.add(step.produced)


# ---------------------------------------------------------------------------
# Test: multi-goal as separate discovery calls (not special engine API)
# ---------------------------------------------------------------------------

def test_multi_goal_separate_calls():
    """Two separate discover calls for the same givens, different goals."""
    tree_t = run_exercise(ex_multi_goal_t)
    tree_s = run_exercise(ex_multi_goal_s)

    # Both should succeed independently
    assert tree_t.path_count >= 1
    assert tree_s.path_count >= 1

    # Different goals
    assert tree_t.goal == "t"
    assert tree_s.goal == "h"

    # Correct values
    assert all(abs(p.goal_value - 3.0) < 1e-9 for p in tree_t.paths)
    assert all(abs(p.goal_value - 45.0) < 1e-9 for p in tree_s.paths)


# ---------------------------------------------------------------------------
# Test: expected specific 1-step paths exist
# ---------------------------------------------------------------------------

def test_vertical_throw_has_vsq_path():
    """Dedicated vertical v-squared should produce a direct 1-step height path."""
    tree = run_exercise(ex_vertical_throw_s)
    vsq_paths = [p for p in tree.paths if p.variant_chain == ["kin_vsq_y_solve_h"]]
    assert len(vsq_paths) == 1


def test_simple_velocity_has_direct_path():
    """v=vâ‚€+at should be a 1-step path."""
    tree = run_exercise(ex_simple_velocity)
    direct = [p for p in tree.paths if p.variant_chain == ["kin_vel_solve_vx"]]
    assert len(direct) == 1


def test_direct_discover_paths_requires_exact_horizontal_quantities():
    """The BFS engine itself should not treat legacy scalar symbols as horizontal aliases."""
    tree = discover_paths({"v0": 0.0, "a": 2.0, "t": 10.0}, "v", VARIANTS)

    assert tree.path_count == 0


def test_horizontal_boundary_compatibility_still_finds_canonical_vx_path():
    """Exercise-level boundary interpretation should still support legacy scalar notation."""
    tree = run_exercise(ex_simple_velocity)

    assert any(p.variant_chain == ["kin_vel_solve_vx"] for p in tree.paths)


def test_stopping_time_has_direct_path():
    """t=(v-vâ‚€)/a should be a 1-step path."""
    tree = run_exercise(ex_stopping_time)
    direct = [p for p in tree.paths if p.variant_chain == ["kin_vel_solve_t"]]
    assert len(direct) == 1


def test_find_acceleration_has_direct_path():
    """a=(v-vâ‚€)/t should be a 1-step path."""
    tree = run_exercise(ex_find_acceleration)
    direct = [p for p in tree.paths if p.variant_chain == ["kin_vel_solve_a"]]
    assert len(direct) == 1


# ---------------------------------------------------------------------------
# Test: truncation flags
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


def test_truncated_by_paths_flag_when_queue_empties_mid_loop():
    """Direct-only path spaces should still record truncation when capped."""
    givens, goal = _horizontal_boundary_inputs(
        {"v0": 0.0, "a": 2.0, "t": 10.0, "v": 20.0},
        "s",
    )
    tree = discover_paths(
        givens,
        goal,
        VARIANTS,
        config=DiscoveryConfig(max_paths=1),
    )
    assert tree.path_count == 1
    assert tree.truncated_by_paths is True
    assert tree.stats.paths_limit_hit is True
    assert tree.is_complete is False


def test_truncated_by_depth_flag():
    """max_depth=1 triggers truncated_by_depth flag (deeper branches pruned)."""
    givens, goal = _horizontal_boundary_inputs(ex_vertical_throw_s.givens, ex_vertical_throw_s.goal)
    tree = discover_paths(
        givens,
        goal,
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
# Test: DiscoveryStats counters
# ---------------------------------------------------------------------------

def test_stats_populated():
    """Basic counters should be > 0 for a normal run."""
    tree = run_exercise(ex_vertical_throw_s)
    assert tree.stats.nodes_expanded > 0
    assert tree.stats.variants_applied > 0


def test_stats_depth_pruned():
    """max_depth=1 should cause depth_pruned > 0."""
    givens, goal = _horizontal_boundary_inputs(ex_vertical_throw_s.givens, ex_vertical_throw_s.goal)
    tree = discover_paths(
        givens,
        goal,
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
    """Non-finite counter should be >= 0 (sanity â€” no crash)."""
    tree = run_exercise(ex_vertical_throw_s)
    assert tree.stats.non_finite_results >= 0
    assert tree.stats.compute_exceptions >= 0


def test_stats_impossible_goal():
    """Stats should be populated even when no paths are found."""
    tree = discover_paths({"v0": 10.0}, "impossible_qty", VARIANTS)
    assert tree.path_count == 0
    assert tree.stats.nodes_expanded >= 0


def test_stats_successful_paths_found_matches_path_count():
    """Path-oriented success count should match the discovered path count."""
    tree = run_exercise(ex_vertical_throw_s)

    assert tree.stats.successful_paths_found == tree.path_count


def test_stats_depth_pruned_paths():
    """max_depth=1 should also populate the path-oriented depth-pruned counter."""
    givens, goal = _horizontal_boundary_inputs(ex_vertical_throw_s.givens, ex_vertical_throw_s.goal)
    tree = discover_paths(
        givens,
        goal,
        VARIANTS,
        config=DiscoveryConfig(max_depth=1),
    )

    assert tree.stats.depth_pruned_paths > 0


def test_stats_pending_paths_when_stopped():
    """max_paths=1 should leave pending frontier work for rich path diagnostics."""
    givens, goal = _horizontal_boundary_inputs(ex_multi_goal_s.givens, ex_multi_goal_s.goal)
    tree = discover_paths(
        givens,
        goal,
        VARIANTS,
        config=DiscoveryConfig(max_paths=1),
    )

    assert tree.stats.paths_limit_hit is True
    assert tree.stats.pending_paths_when_stopped > 0


def test_stats_dead_end_paths_on_controlled_case():
    """A deterministic dead-end branch should be counted once."""
    dead_end_variants = [
        SkillVariant(
            id="test_make_x",
            skill_code="test.dead_end",
            name="make x",
            formula_text="x = a + 1",
            needs=("a",),
            produces="x",
            compute_fn=lambda *, a: a + 1,
        )
    ]

    tree = discover_paths({"a": 1.0}, "goal", dead_end_variants)

    assert tree.path_count == 0
    assert tree.stats.dead_end_paths == 1
    assert tree.stats.successful_paths_found == 0


# ---------------------------------------------------------------------------
# Test: exhaustive signature matching (scoped)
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


# ---------------------------------------------------------------------------
# Test: dynamics â€” correct numeric results
# ---------------------------------------------------------------------------

def test_dyn_rough_surface_value():
    tree = run_exercise(ex_dyn_rough_surface_find_a)
    assert all(abs(p.goal_value - 2.0) < 1e-9 for p in tree.paths)


def test_dyn_find_Fapp_value():
    tree = run_exercise(ex_dyn_find_Fapp)
    assert all(abs(p.goal_value - 30.0) < 1e-9 for p in tree.paths)


def test_dyn_kinematics_displacement_value():
    tree = run_exercise(ex_dyn_kinematics_displacement)
    assert all(abs(p.goal_value - 50.0) < 1e-9 for p in tree.paths)


def test_dyn_find_mu_value():
    tree = run_exercise(ex_dyn_find_mu)
    assert all(abs(p.goal_value - 0.25) < 1e-9 for p in tree.paths)


# ---------------------------------------------------------------------------
# Test: dynamics â€” path structure assertions
# ---------------------------------------------------------------------------

def test_dyn_rough_surface_single_chain():
    """Full chain wâ†’Nâ†’fâ†’Fnetâ†’a: exactly 1 path, length 5."""
    tree = run_exercise(ex_dyn_rough_surface_find_a)
    assert tree.path_count == 1
    assert tree.paths[0].length == 5
    assert tree.paths[0].variant_chain == [
        "dyn_weight_solve_w",
        "dyn_normal_solve_N",
        "dyn_friction_solve_f",
        "dyn_netf_solve_Fnet",
        "dyn_n2_solve_a",
    ]
    assert "Fnet_x" in {step.produced for step in tree.paths[0].steps}
    assert "Fnet" not in {step.produced for step in tree.paths[0].steps}


def test_dyn_find_Fapp_branch_merge():
    """Branch-merge: multiple paths from interleaving independent branches."""
    tree = run_exercise(ex_dyn_find_Fapp)
    assert tree.path_count == 4
    # All paths end with dyn_netf_solve_Fapp
    for p in tree.paths:
        assert p.variant_chain[-1] == "dyn_netf_solve_Fapp"
    # All paths have length 5 (Fnet + w + N + f + Fapp)
    assert all(p.length == 5 for p in tree.paths)


def test_dyn_kinematics_cross_domain():
    """Cross-domain: dynamics produces a, kinematics finds s."""
    tree = run_exercise(ex_dyn_kinematics_displacement)
    assert tree.path_count >= 3
    # Shortest path should be 3 steps: Fnet â†’ a â†’ s
    min_len = min(p.length for p in tree.paths)
    assert min_len == 3
    # Check the optimal 3-step path exists
    optimal = [p for p in tree.paths if p.length == 3]
    assert len(optimal) == 1
    assert optimal[0].variant_chain == [
        "dyn_netf_solve_Fnet",
        "dyn_n2_solve_a",
        "kin_disp_solve_x",
    ]


def test_dyn_find_mu_reverse():
    """Reverse problem: 6 paths from interleaving independent branches."""
    tree = run_exercise(ex_dyn_find_mu)
    assert tree.path_count == 6
    # All paths end with dyn_friction_solve_mu
    for p in tree.paths:
        assert p.variant_chain[-1] == "dyn_friction_solve_mu"
    # All paths have length 5
    assert all(p.length == 5 for p in tree.paths)


# ---------------------------------------------------------------------------
# Test: dynamics variants don't interfere with kinematics exercises
# ---------------------------------------------------------------------------

def test_dynamics_no_interference_with_kinematics():
    """Dynamics variants should not fire for pure kinematics exercises."""
    kinematics_exercises = [
        ex_vertical_throw_s,
        ex_simple_velocity,
        ex_stopping_time,
        ex_find_acceleration,
        ex_multi_goal_t,
        ex_multi_goal_s,
        ex_vertical_throw_with_g,
    ]
    for ex in kinematics_exercises:
        tree = run_exercise(ex)
        for p in tree.paths:
            for step in p.steps:
                assert not step.skill_code.startswith("dynamics"), (
                    f"[{ex.id}] Dynamics step {step.variant_id} appeared in "
                    f"kinematics-only exercise"
                )


# ===========================================================================
# SCENARIO SCOPING TESTS
# ===========================================================================


# ---------------------------------------------------------------------------
# Test: discover_paths (unscoped) still works exactly as before
# ---------------------------------------------------------------------------

def test_unscoped_discover_paths_unchanged():
    """Direct discover_paths still works when called with exact canonical inputs."""
    givens, goal = _horizontal_boundary_inputs(ex_simple_velocity.givens, ex_simple_velocity.goal)
    tree = discover_paths(givens, goal, VARIANTS)
    found_sigs = {p.signature for p in tree.paths}

    assert found_sigs == {
        "kin_vel_solve_vx",
        "kin_disp_solve_x -> kin_avg_solve_vx",
        "kin_disp_solve_x -> kin_vel_solve_vx",
        "kin_disp_solve_x -> kin_vsq_solve_vx",
    }
    assert all("energy_kp_solve_g" not in sig for sig in found_sigs)


def test_direct_discover_paths_does_not_alias_fnet_surface_symbol():
    """BFS discovery must not treat Fnet and Fnet_x as interchangeable."""
    surface_tree = discover_paths({"m": 10.0, "a": 2.0}, "Fnet", VARIANTS)
    canonical_tree = discover_paths({"m": 10.0, "a": 2.0}, "Fnet_x", VARIANTS)

    assert surface_tree.path_count == 0
    assert canonical_tree.path_count == 1
    assert canonical_tree.paths[0].variant_chain == ["dyn_n2_solve_Fnet"]


def test_scoped_removes_energy_from_kinematics():
    """Scoped kinematics exercise should NOT have energy paths."""
    tree = run_exercise(ex_simple_velocity)
    for p in tree.paths:
        for step in p.steps:
            assert not step.skill_code.startswith("energy"), (
                f"Energy step {step.variant_id} appeared in scoped kinematics exercise"
            )


# ---------------------------------------------------------------------------
# Test: filter_variants_for_scope behavior
# ---------------------------------------------------------------------------

def test_filter_no_scope_returns_all():
    """Exercise with no scope fields â†’ all variants returned."""
    ex = ExerciseCase(
        id="test_no_scope", title="", description="",
        givens={"v0": 1.0}, goal="v",
    )
    filtered = filter_variants_for_scope(VARIANTS, ex)
    assert len(filtered) == len(VARIANTS)


def test_filter_scenario_only():
    """Scenario-only scoping returns only that scenario's families."""
    ex = ExerciseCase(
        id="test_scenario", title="", description="",
        givens={"v0": 1.0}, goal="v",
        scenario_id="kinematics_1d_const_accel",
    )
    filtered = filter_variants_for_scope(VARIANTS, ex)
    for v in filtered:
        assert v.skill_code.startswith("kinematics"), (
            f"Non-kinematics variant {v.id} passed filter"
        )
    assert len(filtered) > 0


def test_filter_scenario_plus_extra_skill_code():
    """Exercise-level allowed_skill_codes add to scenario baseline."""
    ex = ExerciseCase(
        id="test_extra_code", title="", description="",
        givens={"v0": 1.0}, goal="v",
        scenario_id="kinematics_1d_const_accel",
        allowed_skill_codes=("energy.kinetic_potential",),
    )
    filtered = filter_variants_for_scope(VARIANTS, ex)
    codes = {v.skill_code for v in filtered}
    assert "energy.kinetic_potential" in codes
    assert "kinematics.velocity" in codes  # from scenario


def test_filter_scenario_plus_extra_variant_id():
    """Exercise-level allowed_variant_ids add individual variants."""
    ex = ExerciseCase(
        id="test_extra_id", title="", description="",
        givens={"v0": 1.0}, goal="v",
        scenario_id="horizontal_rough_surface",
        allowed_variant_ids=("kin_vel_solve_vx",),
    )
    filtered = filter_variants_for_scope(VARIANTS, ex)
    ids = {v.id for v in filtered}
    # Dynamics from scenario
    assert "dyn_n2_solve_Fnet" in ids
    # Extra individual variant
    assert "kin_vel_solve_vx" in ids
    # Other kinematics variants NOT included (only the specific one)
    assert "kin_vel_solve_a" not in ids


def test_filter_skill_codes_only_no_scenario():
    """allowed_skill_codes without scenario_id still activates scoping."""
    ex = ExerciseCase(
        id="test_codes_only", title="", description="",
        givens={"v0": 1.0}, goal="v",
        allowed_skill_codes=("kinematics.velocity",),
    )
    filtered = filter_variants_for_scope(VARIANTS, ex)
    for v in filtered:
        assert v.skill_code == "kinematics.velocity", (
            f"Unexpected variant {v.id} with code {v.skill_code}"
        )


# ---------------------------------------------------------------------------
# Test: energy excluded from horizontal dynamics exercises
# ---------------------------------------------------------------------------

def test_horizontal_dynamics_no_energy():
    """Horizontal dynamics exercises must not contain energy steps."""
    horizontal_exercises = [
        ex_dyn_rough_surface_find_a,
        ex_dyn_find_Fapp,
        ex_dyn_find_mu,
    ]
    for ex in horizontal_exercises:
        tree = run_exercise(ex)
        for p in tree.paths:
            for step in p.steps:
                assert step.skill_code != "energy.kinetic_potential", (
                    f"[{ex.id}] Energy step {step.variant_id} appeared in "
                    f"horizontal dynamics exercise"
                )


def test_cross_domain_no_energy():
    """Cross-domain exercise (dynamics+kinematics) must not contain energy steps."""
    tree = run_exercise(ex_dyn_kinematics_displacement)
    for p in tree.paths:
        for step in p.steps:
            assert step.skill_code != "energy.kinetic_potential", (
                f"Energy step {step.variant_id} appeared in cross-domain exercise"
            )


# ---------------------------------------------------------------------------
# REGRESSION: known wrong-value Fnet bug
# ---------------------------------------------------------------------------
# Bug: on a horizontal dynamics exercise with g and v0 in givens, the
# unscoped engine allows energy_kp_solve_h to fire (s = v0Â²/2g), then
# kinematics derives a wrong 'a' from that spurious 's', and Newton2
# produces a wrong Fnet.  With scoping, energy is excluded and all
# paths agree on the correct Fnet.
# ---------------------------------------------------------------------------

# Regression exercise: horizontal friction with g AND v0 in givens.
# Correct: w=100, N=100, f=30, Fnet=Fapp-f=50-30=20.
# Bug path (unscoped): energy_kp_solve_h â†’ s=v0Â²/(2g)=1/(20)=0.05,
# then kin_disp_solve_a â†’ wrong a, then dyn_n2_solve_Fnet â†’ wrong Fnet.
# Composition: horizontal_rough_surface + kinematics pack (no energy).
_REGRESSION_FNET_EXERCISE = ExerciseCase(
    id="regression_fnet_horizontal",
    title="Regression: horizontal friction with v0+g (must not trigger energy)",
    description=(
        "m=10, g=10, mu=0.3, Fapp=50, v0=1, t=3. "
        "Goal: Fnet. Correct: Fnet = Fapp - f = 50 - 30 = 20."
    ),
    givens={"m": 10.0, "g": 10.0, "mu": 0.3, "Fapp": 50.0, "v0": 1.0, "t": 3.0},
    goal="Fnet",
    expected_value=20.0,
    scenario_id="horizontal_rough_surface",
    allowed_skill_codes=PACK_CONST_ACCEL_KINEMATICS,
)


def test_regression_fnet_all_paths_agree():
    """All scoped paths must agree on the same correct Fnet value."""
    tree = run_exercise(_REGRESSION_FNET_EXERCISE)
    assert tree.path_count >= 1
    assert tree.goal == "Fnet_x"
    for p in tree.paths:
        assert abs(p.goal_value - 20.0) < 1e-9, (
            f"Path {p.signature} produced Fnet={p.goal_value}, expected 20.0"
        )


def test_regression_fnet_no_energy():
    """Regression exercise must not activate energy.kinetic_potential."""
    tree = run_exercise(_REGRESSION_FNET_EXERCISE)
    for p in tree.paths:
        for step in p.steps:
            assert step.skill_code != "energy.kinetic_potential", (
                f"Energy step {step.variant_id} leaked into horizontal exercise"
            )


def test_regression_fnet_unscoped_has_wrong_values():
    """Unscoped exercise-boundary discovery no longer leaks energy into Fnet paths."""
    tree = run_exercise_unscoped(_REGRESSION_FNET_EXERCISE)
    goal_values = {round(p.goal_value, 9) for p in tree.paths}
    assert goal_values == {20.0}
    assert not any(
        step.skill_code == "energy.kinetic_potential"
        for p in tree.paths
        for step in p.steps
    )


# ---------------------------------------------------------------------------
# Test: mixed scenario (dynamics â†’ kinematics) with scoping
# ---------------------------------------------------------------------------

def test_mixed_dynamics_kinematics_finds_displacement():
    """Cross-domain scoped exercise: dynamics computes a, kinematics computes s."""
    tree = run_exercise(ex_dyn_kinematics_displacement)
    assert tree.path_count >= 1
    # All paths must reach correct s
    for p in tree.paths:
        assert abs(p.goal_value - 50.0) < 1e-9
    # The shortest path should be dynamicsâ†’kinematics
    optimal = [p for p in tree.paths if p.optimal_candidate]
    assert len(optimal) >= 1
    # First steps should be dynamics, later steps kinematics
    for p in optimal:
        codes = [s.skill_code for s in p.steps]
        dynamics_idx = [i for i, c in enumerate(codes) if c.startswith("dynamics")]
        kinematics_idx = [i for i, c in enumerate(codes) if c.startswith("kinematics")]
        assert dynamics_idx, "No dynamics steps in optimal cross-domain path"
        assert kinematics_idx, "No kinematics steps in optimal cross-domain path"
        assert max(dynamics_idx) < min(kinematics_idx), (
            "Dynamics steps should precede kinematics steps"
        )


# ---------------------------------------------------------------------------
# Test: has_scope property
# ---------------------------------------------------------------------------

def test_has_scope_empty():
    ex = ExerciseCase(id="t", title="", description="", givens={}, goal="x")
    assert not ex.has_scope


def test_has_scope_scenario():
    ex = ExerciseCase(
        id="t", title="", description="", givens={}, goal="x",
        scenario_id="kinematics_1d_const_accel",
    )
    assert ex.has_scope


def test_has_scope_codes():
    ex = ExerciseCase(
        id="t", title="", description="", givens={}, goal="x",
        allowed_skill_codes=("kinematics.velocity",),
    )
    assert ex.has_scope


def test_has_scope_variant_ids():
    ex = ExerciseCase(
        id="t", title="", description="", givens={}, goal="x",
        allowed_variant_ids=("kin_vel_solve_vx",),
    )
    assert ex.has_scope


# ===========================================================================
# HARDENING: scoping semantics, edge cases, invariants
# ===========================================================================


# ---------------------------------------------------------------------------
# Test: unknown scenario_id raises clear error
# ---------------------------------------------------------------------------

def test_filter_unknown_scenario_raises():
    """Unknown scenario_id should raise ValueError with context."""
    ex = ExerciseCase(
        id="test_bad_scenario", title="", description="",
        givens={"v0": 1.0}, goal="v",
        scenario_id="nonexistent_scenario",
    )
    with pytest.raises(ValueError, match="Unknown scenario_id"):
        filter_variants_for_scope(VARIANTS, ex)


# ---------------------------------------------------------------------------
# Test: exact bidirectional path signature match for scoped exercises
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "ex",
    [e for e in get_all_exercises() if e.has_scope],
    ids=lambda e: e.id,
)
def test_scoped_exact_path_signatures(ex):
    """Scoped exercises must produce EXACTLY the expected paths â€” no more, no less.

    This catches scoping leaks (extra paths from inadmissible families)
    and scoping over-restriction (missing valid paths).
    """
    tree = run_exercise(ex)
    found_sigs = {p.signature for p in tree.paths}
    expected_sigs = set(ex.expected_path_signatures)
    assert found_sigs == expected_sigs, (
        f"[{ex.id}] Path signatures mismatch.\n"
        f"  Missing: {sorted(expected_sigs - found_sigs)}\n"
        f"  Extra:   {sorted(found_sigs - expected_sigs)}"
    )


# ---------------------------------------------------------------------------
# Test: general scoping invariant â€” every step uses only allowed families
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("ex", get_all_exercises(), ids=lambda e: e.id)
def test_scoped_paths_only_use_allowed_families(ex):
    """Every step in a scoped exercise must use a variant from an allowed family."""
    if not ex.has_scope:
        return

    allowed_codes: set[str] = set()
    if ex.scenario_id:
        allowed_codes.update(SCENARIO_CATALOG[ex.scenario_id].allowed_skill_codes)
    allowed_codes.update(ex.allowed_skill_codes)
    allowed_ids = set(ex.allowed_variant_ids)

    tree = run_exercise(ex)
    for p in tree.paths:
        for step in p.steps:
            assert step.skill_code in allowed_codes or step.variant_id in allowed_ids, (
                f"[{ex.id}] Step {step.variant_id} (code={step.skill_code}) "
                f"is not in allowed set. "
                f"Allowed codes: {sorted(allowed_codes)}, "
                f"Allowed ids: {sorted(allowed_ids)}"
            )


# ---------------------------------------------------------------------------
# Test: additions preserve the FULL scenario baseline
# ---------------------------------------------------------------------------

def test_skill_code_additions_preserve_full_baseline():
    """Adding extra skill codes must not remove ANY scenario baseline codes."""
    ex = ExerciseCase(
        id="test_preserve", title="", description="",
        givens={"v0": 1.0}, goal="v",
        scenario_id="kinematics_1d_const_accel",
        allowed_skill_codes=("dynamics.newton2",),
    )
    filtered = filter_variants_for_scope(VARIANTS, ex)
    codes = {v.skill_code for v in filtered}

    # All scenario baseline codes must still be present
    for baseline_code in KINEMATICS_1D_CONST_ACCEL.allowed_skill_codes:
        assert baseline_code in codes, (
            f"Scenario baseline code {baseline_code!r} missing after adding extras"
        )
    # Extra code must also be present
    assert "dynamics.newton2" in codes
    # Codes NOT in baseline or extras must NOT be present
    assert "energy.kinetic_potential" not in codes
    assert "dynamics.weight" not in codes


def test_variant_id_additions_preserve_full_baseline():
    """Adding extra variant IDs must not remove ANY scenario baseline families."""
    ex = ExerciseCase(
        id="test_preserve_ids", title="", description="",
        givens={"v0": 1.0}, goal="v",
        scenario_id="horizontal_rough_surface",
        allowed_variant_ids=("kin_vel_solve_vx",),
    )
    filtered = filter_variants_for_scope(VARIANTS, ex)
    codes = {v.skill_code for v in filtered}
    ids = {v.id for v in filtered}

    # All scenario baseline codes must still be present
    for baseline_code in HORIZONTAL_ROUGH_SURFACE.allowed_skill_codes:
        assert baseline_code in codes, (
            f"Scenario baseline code {baseline_code!r} missing after adding variant IDs"
        )
    # Extra variant must be present
    assert "kin_vel_solve_vx" in ids
    # But only that specific variant, not its whole family
    assert "kin_vel_solve_a" not in ids


# ---------------------------------------------------------------------------
# Test: config passthrough in discover_exercise_paths
# ---------------------------------------------------------------------------

def test_discover_exercise_paths_config_passthrough():
    """DiscoveryConfig passes through discover_exercise_paths correctly."""
    tree = discover_exercise_paths(
        ex_vertical_throw_with_g,
        VARIANTS,
        config=DiscoveryConfig(max_paths=2),
    )
    assert tree.path_count <= 2


def test_pytest_terminal_summary_show_paths_uses_scoped_discovery(monkeypatch):
    """Debug path printing should respect exercise scoping."""
    import prototype.path_discovery.conftest as path_conftest

    calls: list[str] = []

    def fake_discover_exercise_paths(exercise, variants):
        calls.append(exercise.id)
        return PathTree(goal=exercise.goal, givens=dict(exercise.givens))

    def fake_get_all_exercises():
        return [
            ExerciseCase(
                id="debug_case",
                title="Debug Case",
                description="",
                givens={"v0": 0.0, "a": 2.0, "t": 10.0},
                goal="v",
                scenario_id="kinematics_1d_const_accel",
            )
        ]

    class FakeConfig:
        @staticmethod
        def getoption(name):
            return name == "--show-paths"

    class FakeTerminalReporter:
        def __init__(self):
            self.lines: list[str] = []

        def section(self, title):
            self.lines.append(title)

        def write(self, text):
            self.lines.append(text)

    monkeypatch.setattr(
        path_conftest, "discover_exercise_paths", fake_discover_exercise_paths
    )
    monkeypatch.setattr(path_conftest, "get_all_exercises", fake_get_all_exercises)
    monkeypatch.setattr(path_conftest, "get_all_skill_variants", lambda: VARIANTS)
    monkeypatch.setattr(path_conftest, "print_tree", lambda tree, writer: writer("ok"))

    reporter = FakeTerminalReporter()
    path_conftest.pytest_terminal_summary(reporter, FakeConfig())

    assert calls == ["debug_case"]


def test_discover_exercise_paths_depth_config():
    """max_depth passes through discover_exercise_paths correctly."""
    tree = discover_exercise_paths(
        ex_vertical_throw_with_g,
        VARIANTS,
        config=DiscoveryConfig(max_depth=1),
    )
    assert all(p.length <= 1 for p in tree.paths)


# ---------------------------------------------------------------------------
# Test: backward compatibility â€” unscoped exercise = discover_paths
# ---------------------------------------------------------------------------

def test_unscoped_exercise_matches_discover_paths():
    """Exercise with no scope gives identical results through both code paths."""
    ex = ExerciseCase(
        id="test_unscoped", title="", description="",
        givens={"v0": 20.0, "a": -10.0, "v": 0.0},
        goal="s",
        # No scenario_id, no allowed_skill_codes, no allowed_variant_ids
    )
    tree_via_exercise = discover_exercise_paths(ex, VARIANTS)
    tree_via_direct = discover_paths(ex.givens, ex.goal, VARIANTS)

    sigs_exercise = {p.signature for p in tree_via_exercise.paths}
    sigs_direct = {p.signature for p in tree_via_direct.paths}
    assert sigs_exercise == sigs_direct, (
        f"Unscoped exercise and direct discover_paths differ.\n"
        f"  Only in exercise: {sorted(sigs_exercise - sigs_direct)}\n"
        f"  Only in direct:   {sorted(sigs_direct - sigs_exercise)}"
    )


# ---------------------------------------------------------------------------
# Test: scenario catalog covers all registered skill_codes
# ---------------------------------------------------------------------------

def test_all_registered_skill_codes_have_scenario():
    """Every skill_code in the variant registry appears in at least one scenario.

    This prevents orphaned families that no exercise can activate via scenarios.
    If a new family is added to skill_rules.py, it must appear in at least one
    scenario in the catalog (or be used via explicit allowed_skill_codes).
    """
    all_codes = {v.skill_code for v in VARIANTS}
    covered: set[str] = set()
    for scenario in SCENARIO_CATALOG.values():
        covered.update(scenario.allowed_skill_codes)

    uncovered = all_codes - covered
    assert not uncovered, (
        f"Skill codes not in any scenario: {sorted(uncovered)}. "
        f"Add them to an existing scenario or create a new one."
    )


# ===========================================================================
# SCENARIO ONTOLOGY TESTS â€” catalog structure and composition semantics
# ===========================================================================


# ---------------------------------------------------------------------------
# Test: scenario catalog stays small (exactly 3 first-class scenarios)
# ---------------------------------------------------------------------------

def test_scenario_catalog_size():
    """Catalog must have exactly 3 first-class scenarios.

    Convenience combinations should be expressed through exercise-level
    composition (allowed_skill_codes), not by adding new scenarios.
    """
    assert len(SCENARIO_CATALOG) == 3
    assert set(SCENARIO_CATALOG.keys()) == {
        "kinematics_1d_const_accel",
        "vertical_throw_to_top",
        "horizontal_rough_surface",
    }


# ---------------------------------------------------------------------------
# Test: skill-code packs include what they should
# ---------------------------------------------------------------------------

def test_pack_const_accel_kinematics_contents():
    """Kinematics pack contains exactly the 4 constant-acceleration families."""
    assert set(PACK_CONST_ACCEL_KINEMATICS) == {
        "kinematics.velocity",
        "kinematics.displacement",
        "kinematics.v_squared",
        "kinematics.avg_velocity",
    }


def test_pack_horizontal_friction_dynamics_contents():
    """Dynamics pack contains exactly the 5 horizontal-friction families."""
    assert set(PACK_HORIZONTAL_FRICTION_DYNAMICS) == {
        "dynamics.newton2",
        "dynamics.weight",
        "dynamics.normal_horizontal",
        "dynamics.friction",
        "dynamics.net_force_horizontal",
    }


def test_pack_vertical_throw_energy_contents():
    """Energy pack contains exactly the 1 vertical-throw energy shortcut."""
    assert set(PACK_VERTICAL_THROW_ENERGY) == {
        "energy.kinetic_potential",
    }


def test_pack_vertical_throw_kinematics_contents():
    """Vertical kinematics pack contains only the dedicated vy/h/g families."""
    assert set(PACK_VERTICAL_THROW_KINEMATICS) == {
        "kinematics.vertical_velocity",
        "kinematics.vertical_displacement",
        "kinematics.vertical_v_squared",
    }


# ---------------------------------------------------------------------------
# Test: scenarios are composed from packs correctly
# ---------------------------------------------------------------------------

def test_kinematics_scenario_matches_kinematics_pack():
    """kinematics_1d_const_accel is exactly the kinematics pack."""
    scenario = SCENARIO_CATALOG["kinematics_1d_const_accel"]
    assert set(scenario.allowed_skill_codes) == set(PACK_CONST_ACCEL_KINEMATICS)


def test_vertical_throw_scenario_uses_dedicated_vertical_pack():
    """vertical_throw_to_top should use dedicated vertical kinematics plus energy."""
    scenario = SCENARIO_CATALOG["vertical_throw_to_top"]
    expected = set(PACK_VERTICAL_THROW_KINEMATICS + PACK_VERTICAL_THROW_ENERGY)
    assert set(scenario.allowed_skill_codes) == expected


def test_horizontal_scenario_matches_dynamics_pack():
    """horizontal_rough_surface is exactly the dynamics pack."""
    scenario = SCENARIO_CATALOG["horizontal_rough_surface"]
    assert set(scenario.allowed_skill_codes) == set(PACK_HORIZONTAL_FRICTION_DYNAMICS)


# ---------------------------------------------------------------------------
# Test: horizontal scenario excludes energy and kinematics
# ---------------------------------------------------------------------------

def test_horizontal_scenario_excludes_energy():
    """Horizontal rough surface must not include energy families."""
    scenario = SCENARIO_CATALOG["horizontal_rough_surface"]
    for code in scenario.allowed_skill_codes:
        assert not code.startswith("energy"), (
            f"Energy family {code!r} found in horizontal scenario"
        )


def test_horizontal_scenario_excludes_kinematics():
    """Horizontal rough surface must not include kinematics families."""
    scenario = SCENARIO_CATALOG["horizontal_rough_surface"]
    for code in scenario.allowed_skill_codes:
        assert not code.startswith("kinematics"), (
            f"Kinematics family {code!r} found in horizontal scenario"
        )


# ---------------------------------------------------------------------------
# Test: vertical-throw scenario allows energy shortcut
# ---------------------------------------------------------------------------

def test_vertical_throw_scenario_allows_energy():
    """Vertical throw to top must include energy.kinetic_potential."""
    scenario = SCENARIO_CATALOG["vertical_throw_to_top"]
    assert "energy.kinetic_potential" in scenario.allowed_skill_codes


# ---------------------------------------------------------------------------
# Test: mixed exercise works via composition, not via dedicated scenario
# ---------------------------------------------------------------------------

def test_mixed_exercise_uses_composition():
    """The cross-domain exercise (dynamicsâ†’kinematics) must use composition,
    not a dedicated mixed scenario.

    It should have:
    - scenario_id pointing to horizontal_rough_surface (base context)
    - allowed_skill_codes adding kinematics families (composition layer)
    """
    assert ex_dyn_kinematics_displacement.scenario_id == "horizontal_rough_surface"
    assert len(ex_dyn_kinematics_displacement.allowed_skill_codes) > 0
    # The additions should include the kinematics pack
    for code in PACK_CONST_ACCEL_KINEMATICS:
        assert code in ex_dyn_kinematics_displacement.allowed_skill_codes, (
            f"Kinematics code {code!r} missing from exercise composition"
        )


def test_no_dedicated_mixed_scenario_exists():
    """No first-class scenario should mix dynamics.* and kinematics.* families.

    Such combinations are convenience compositions, not real physics contexts.
    They must be expressed through exercise-level allowed_skill_codes instead.
    """
    for scenario_id, scenario in SCENARIO_CATALOG.items():
        codes = set(scenario.allowed_skill_codes)
        has_dynamics = any(c.startswith("dynamics.") for c in codes)
        has_kinematics = any(c.startswith("kinematics.") for c in codes)
        assert not (has_dynamics and has_kinematics), (
            f"Scenario {scenario_id!r} mixes dynamics and kinematics families: "
            f"{sorted(codes)}. Mixed cases should use exercise-level composition."
        )


def test_mixed_exercise_composition_produces_correct_paths():
    """Composed exercise (horizontal_rough_surface + kinematics) finds
    the same paths as the old dedicated mixed scenario would have."""
    tree = run_exercise(ex_dyn_kinematics_displacement)
    found_sigs = {p.signature for p in tree.paths}
    expected_sigs = set(ex_dyn_kinematics_displacement.expected_path_signatures)
    assert found_sigs == expected_sigs, (
        f"Composition path mismatch.\n"
        f"  Missing: {sorted(expected_sigs - found_sigs)}\n"
        f"  Extra:   {sorted(found_sigs - expected_sigs)}"
    )


# ---------------------------------------------------------------------------
# Test: ontology guards â€” structural integrity of catalog and packs
# ---------------------------------------------------------------------------

def test_packs_have_no_duplicate_entries():
    """No pack should contain duplicate skill_code entries."""
    packs = {
        "PACK_CONST_ACCEL_KINEMATICS": PACK_CONST_ACCEL_KINEMATICS,
        "PACK_VERTICAL_THROW_KINEMATICS": PACK_VERTICAL_THROW_KINEMATICS,
        "PACK_HORIZONTAL_FRICTION_DYNAMICS": PACK_HORIZONTAL_FRICTION_DYNAMICS,
        "PACK_VERTICAL_THROW_ENERGY": PACK_VERTICAL_THROW_ENERGY,
    }
    for name, pack in packs.items():
        assert len(pack) == len(set(pack)), (
            f"{name} contains duplicate entries: {pack}"
        )


def test_packs_reference_real_skill_codes():
    """Every skill_code in every pack must correspond to at least one
    actual variant in skill_rules.py.

    Catches typos in pack definitions that would silently allow zero variants.
    """
    real_codes = {v.skill_code for v in VARIANTS}
    all_packs = {
        "PACK_CONST_ACCEL_KINEMATICS": PACK_CONST_ACCEL_KINEMATICS,
        "PACK_VERTICAL_THROW_KINEMATICS": PACK_VERTICAL_THROW_KINEMATICS,
        "PACK_HORIZONTAL_FRICTION_DYNAMICS": PACK_HORIZONTAL_FRICTION_DYNAMICS,
        "PACK_VERTICAL_THROW_ENERGY": PACK_VERTICAL_THROW_ENERGY,
    }
    for name, pack in all_packs.items():
        for code in pack:
            assert code in real_codes, (
                f"{name} references skill_code {code!r} which has no variants "
                f"in skill_rules.py. Known codes: {sorted(real_codes)}"
            )


def test_all_exercises_reference_valid_scenarios():
    """Every exercise with a scenario_id must reference a valid catalog entry.

    Catches stale references to removed scenarios (e.g. the old
    horizontal_rough_surface_with_motion).
    """
    for ex in get_all_exercises():
        if ex.scenario_id:
            assert ex.scenario_id in SCENARIO_CATALOG, (
                f"Exercise {ex.id!r} references scenario_id={ex.scenario_id!r} "
                f"which is not in the catalog. "
                f"Known: {sorted(SCENARIO_CATALOG.keys())}"
            )


def test_scenario_ids_are_machine_friendly():
    """Scenario ids must be ASCII, lowercase, underscore-separated.

    These are stable identifiers that a future LLM classifier will target.
    They must not contain spaces, special characters, or mixed case.
    """
    import re
    pattern = re.compile(r"^[a-z][a-z0-9_]*$")
    for scenario_id in SCENARIO_CATALOG:
        assert pattern.match(scenario_id), (
            f"Scenario id {scenario_id!r} is not machine-friendly. "
            f"Expected: lowercase ASCII with underscores."
        )

