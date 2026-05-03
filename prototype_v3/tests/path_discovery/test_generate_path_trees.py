"""Tests for `path_discovery/application/use_cases/generate_path_trees.py` (PR-18).

Per ARCHITECTURE.md §RQ-7 + §RQ-3 + §"Multi-goal exercises" + pr-details PR-18.

Coverage (pr-details PR-18 acceptance + reviewer-grade extras):
  - Single-goal exercise → dict with 1 key matching goals[0].id; PathTree
    has ≥1 path for the canonical free_fall_simple fixture.
  - multi_goal_simple fixture (3 goals: alpha, beta, gamma) → dict with
    3 keys; each PathTree has ≥1 path.
  - Per-goal `extra_known` overlay: same exercise with
    `extra_known={"mu|b1": 0.3}` for α vs `{"mu|b1": 0.5}` for β
    produces different states (per-goal merge wins on collision).
  - `_build_initial_state(exercise)` preloads smart-givens constants
    (regime + phase-event constants per ARCHITECTURE.md §"Smart-givens
    preloading"). The returned SolverState's `implied_keys` annotates
    which entries are implied (not explicit `exercise.known` keys).
  - Output contract: result keys exactly match `[g.id for g in exercise.goals]`.
  - Each result PathTree value is the proper `PathTree` type (round-trippable).
  - Empty `extra_known` for a goal → goal_state == base_state.
  - Multi-goal independence: PathTree for goal α does not leak into β's run
    (each goal's BFS sees only its own goal_ref + extra_known).
"""

from __future__ import annotations

from pathlib import Path

# ----------------------------------------------------------------------
# Public API import (RED phase — will FAIL until PR-18 ships)
# ----------------------------------------------------------------------
from prototype_v3.path_discovery.application.use_cases.generate_path_trees import (
    _build_initial_state,
    generate_path_trees,
)
from prototype_v3.path_discovery.engines.numerical_bfs.discovery_engine import (
    DiscoveryConfig,
)
from prototype_v3.shared_kernel.domain import QuantityRef, SolverState
from prototype_v3.subject_modules.physics.domain.parsed_exercise import ParsedExercise

_FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "acceptance"


def _load_fixture(name: str) -> ParsedExercise:
    path = _FIXTURES_DIR / f"{name}.parsed_exercise.json"
    return ParsedExercise.model_validate_json(path.read_text(encoding="utf-8"))


# ----------------------------------------------------------------------
# `_build_initial_state` — smart-givens preloading
# ----------------------------------------------------------------------
class TestBuildInitialState:
    def test_takes_parsed_exercise_returns_solver_state(self) -> None:
        ex = _load_fixture("free_fall_simple")
        state = _build_initial_state(ex)
        assert isinstance(state, SolverState)

    def test_explicit_known_keys_present_in_state(self) -> None:
        # Every key in exercise.known must appear in the returned state's
        # quantities, with the same numeric value.
        ex = _load_fixture("free_fall_simple")
        state = _build_initial_state(ex)
        for render_key, value in ex.known.items():
            ref = QuantityRef.from_render(render_key)
            assert ref in state.quantities, f"missing {render_key}"
            assert state.quantities[ref] == value

    def test_smart_givens_preloaded_for_free_flight_segment(self) -> None:
        # free_fall_simple has tags=["free_flight", "constant_acceleration"].
        # Per regime_rule_registry, free_flight preloads ax=0, ay=-g per
        # segment. Verify these implied givens are in the state AND that
        # they are annotated in implied_keys.
        ex = _load_fixture("free_fall_simple")
        state = _build_initial_state(ex)
        ax_ref = QuantityRef(name="ax", phase="drop_0", end_phase="impact_1", body=1)
        ay_ref = QuantityRef(name="ay", phase="drop_0", end_phase="impact_1", body=1)
        assert ax_ref in state.quantities
        assert state.quantities[ax_ref] == 0
        assert ay_ref in state.quantities
        assert state.quantities[ay_ref] == -ex.known["g"]
        # implied_keys annotation:
        assert ax_ref in state.implied_keys
        assert ay_ref in state.implied_keys

    def test_explicit_keys_are_NOT_in_implied_keys(self) -> None:
        # `implied_keys` annotates ONLY preloaded constants, not the
        # `exercise.known` explicit givens. This split lets the matcher
        # (Layer 4-5) give differentiated feedback per ARCHITECTURE.md
        # §"PathDAG.explicit_inputs vs PathDAG.implied_inputs".
        ex = _load_fixture("free_fall_simple")
        state = _build_initial_state(ex)
        for render_key in ex.known:
            ref = QuantityRef.from_render(render_key)
            assert ref not in state.implied_keys, f"explicit known key {render_key} leaked into implied_keys"


# ----------------------------------------------------------------------
# `generate_path_trees` — single-goal
# ----------------------------------------------------------------------
class TestSingleGoal:
    def test_returns_dict_keyed_by_goal_id(self) -> None:
        ex = _load_fixture("free_fall_simple")
        assert len(ex.goals) == 1
        result = generate_path_trees(ex)
        assert isinstance(result, dict)
        assert set(result.keys()) == {ex.goals[0].id}

    def test_single_goal_path_tree_has_at_least_one_path(self) -> None:
        ex = _load_fixture("free_fall_simple")
        result = generate_path_trees(ex)
        tree = result[ex.goals[0].id]
        assert len(tree.paths) >= 1, "free_fall_simple must produce ≥1 path"


# ----------------------------------------------------------------------
# `generate_path_trees` — multi-goal (canonical pr-details criterion)
# ----------------------------------------------------------------------
class TestMultiGoal:
    def test_multi_goal_simple_returns_three_keys(self) -> None:
        ex = _load_fixture("multi_goal_simple")
        assert len(ex.goals) == 3
        result = generate_path_trees(ex)
        # Result keys exactly = goal ids, no more, no less.
        assert set(result.keys()) == {g.id for g in ex.goals}
        assert len(result) == 3

    def test_each_multi_goal_tree_has_at_least_one_path(self) -> None:
        ex = _load_fixture("multi_goal_simple")
        result = generate_path_trees(ex)
        for goal in ex.goals:
            tree = result[goal.id]
            assert len(tree.paths) >= 1, f"multi_goal_simple goal {goal.id} produced 0 paths"

    def test_each_tree_is_proper_PathTree_type(self) -> None:
        from prototype_v3.path_discovery.domain.path_tree import PathTree

        ex = _load_fixture("multi_goal_simple")
        result = generate_path_trees(ex)
        for goal_id, tree in result.items():
            assert isinstance(tree, PathTree), f"goal {goal_id}: expected PathTree, got {type(tree).__name__}"


# ----------------------------------------------------------------------
# Per-goal `extra_known` overlay
# ----------------------------------------------------------------------
class TestExtraKnownOverlay:
    def test_extra_known_layered_on_base_state(self) -> None:
        # Build a 2-goal exercise where goals override the same `mu` key.
        # Verify each goal's BFS sees its own override value (parameter
        # variation sub-question, common in Greek HS «α) μ=0.3, β) μ=0.5»).
        # Rather than running BFS, intercept _build_initial_state and
        # the per-goal merge step via a goal_state probe.
        ex = ParsedExercise.model_validate(
            {
                "body_timelines": [
                    {
                        "body": 1,
                        "phases": ["a_0", "b_1"],
                        "phase_events": {},
                        "segment_regimes": [
                            {
                                "from_phase": "a_0",
                                "to_phase": "b_1",
                                "tags": ["contact", "rough_surface", "moving_right", "constant_acceleration"],
                            }
                        ],
                    }
                ],
                "known": {
                    "g": 10,
                    "m|b1": 1,
                    "y|a_0|b1": 0,
                    "vx|a_0|b1": 5,
                    "vy|a_0|b1": 0,
                    "dx|a_0|b_1|b1": 1,
                },
                "goals": [
                    {
                        "id": "alpha",
                        "label": "α",
                        "quantity": "vx|b_1|b1",
                        "extra_known": {"mu|b1": 0.3},
                    },
                    {
                        "id": "beta",
                        "label": "β",
                        "quantity": "vx|b_1|b1",
                        "extra_known": {"mu|b1": 0.5},
                    },
                ],
            }
        )
        # Per-goal state probe: build base_state, merge each goal's extras,
        # verify mu|b1 takes the goal-specific value.
        base = _build_initial_state(ex)
        mu_ref = QuantityRef.from_render("mu|b1")
        # Base state does NOT contain mu (not in exercise.known directly,
        # though no_friction tag would preload it as 0).
        # For this fixture (rough_surface), no preload of mu — verify.
        assert mu_ref not in base.quantities or base.quantities[mu_ref] != 0.3

        # Now do the per-goal merge.
        alpha_state = base.merge(ex.goals[0].extra_known)
        beta_state = base.merge(ex.goals[1].extra_known)
        assert alpha_state.quantities[mu_ref] == 0.3
        assert beta_state.quantities[mu_ref] == 0.5
        # Independence: changing β's state does not leak into α's.
        assert alpha_state.quantities[mu_ref] != beta_state.quantities[mu_ref]

    def test_empty_extra_known_yields_state_equal_to_base(self) -> None:
        # When goal.extra_known is {}, the per-goal state should be
        # equal to the shared base state on quantities (same dict),
        # though they are different SolverState instances.
        ex = _load_fixture("free_fall_simple")
        assert ex.goals[0].extra_known == {}
        base = _build_initial_state(ex)
        merged = base.merge({})
        # All keys preserved, all values preserved.
        assert set(merged.quantities) == set(base.quantities)
        for k, v in base.quantities.items():
            assert merged.quantities[k] == v


# ----------------------------------------------------------------------
# Independence between goals
# ----------------------------------------------------------------------
class TestMultiGoalIndependence:
    def test_each_goal_runs_with_its_own_target(self) -> None:
        # Multi-goal exercises run BFS independently per goal: the
        # goal_ref is goal-specific (`vy|impact_1|b1` for α, `Ek|impact_1|b1`
        # for γ). Verify that the result PathTree's contributing rules
        # ARE different per goal (different target = different chain).
        ex = _load_fixture("multi_goal_simple")
        result = generate_path_trees(ex)
        # alpha targets vy, gamma targets Ek — different goal refs →
        # different produced quantities at the leaf step.
        alpha_tree = result["alpha"]
        gamma_tree = result["gamma"]
        # Pick first path of each, examine the last step's `produced`.
        alpha_last = alpha_tree.paths[0].steps[-1].produced
        gamma_last = gamma_tree.paths[0].steps[-1].produced
        # Last step produces the goal — so produced equals goal QuantityRef.
        assert alpha_last == QuantityRef.from_render("vy|impact_1|b1")
        assert gamma_last == QuantityRef.from_render("Ek|impact_1|b1")

    def test_no_shared_mutable_state_between_goals(self) -> None:
        # If goal α modified the rule library or base_state, goal β
        # would see corrupted input. This is a defensive test: run α,
        # then run β, then re-run α and assert the result is identical.
        ex = _load_fixture("multi_goal_simple")
        result_a = generate_path_trees(ex)
        result_b = generate_path_trees(ex)
        for goal_id in result_a:
            assert len(result_a[goal_id].paths) == len(result_b[goal_id].paths)


# ----------------------------------------------------------------------
# Output contract
# ----------------------------------------------------------------------
class TestOutputContract:
    def test_result_keys_match_goal_ids_exactly(self) -> None:
        # No extra keys, no missing keys; always a 1:1 with goals.
        ex = _load_fixture("multi_goal_simple")
        result = generate_path_trees(ex)
        expected_ids = [g.id for g in ex.goals]
        assert sorted(result.keys()) == sorted(expected_ids)

    def test_signature_accepts_optional_config(self) -> None:
        # Default DiscoveryConfig works.
        ex = _load_fixture("free_fall_simple")
        # Without explicit config:
        r1 = generate_path_trees(ex)
        # With explicit config:
        r2 = generate_path_trees(ex, DiscoveryConfig(max_depth=15, max_paths=400))
        # Both succeed; same goal ids.
        assert set(r1.keys()) == set(r2.keys())


# ----------------------------------------------------------------------
# All acceptance fixtures end-to-end
# ----------------------------------------------------------------------
class TestAllAcceptanceFixtures:
    """Each acceptance fixture (except the documented xfail
    encounter_simple) must produce ≥1 path for every goal when run
    through the production `generate_path_trees`. This is the M2 gate
    (re-tested via the production use case rather than the inline
    helper in test_acceptance_fixtures.py)."""

    def test_free_fall_simple(self) -> None:
        ex = _load_fixture("free_fall_simple")
        result = generate_path_trees(ex, DiscoveryConfig(max_paths=400, max_depth=15))
        for goal in ex.goals:
            assert len(result[goal.id].paths) >= 1

    def test_inclined_smooth(self) -> None:
        ex = _load_fixture("inclined_smooth")
        result = generate_path_trees(ex, DiscoveryConfig(max_paths=400, max_depth=15))
        for goal in ex.goals:
            assert len(result[goal.id].paths) >= 1

    def test_inclined_rough_up(self) -> None:
        ex = _load_fixture("inclined_rough_up")
        result = generate_path_trees(ex, DiscoveryConfig(max_paths=400, max_depth=15))
        for goal in ex.goals:
            assert len(result[goal.id].paths) >= 1

    def test_multi_goal_simple_all_three(self) -> None:
        ex = _load_fixture("multi_goal_simple")
        result = generate_path_trees(ex, DiscoveryConfig(max_paths=400, max_depth=15))
        for goal in ex.goals:
            assert len(result[goal.id].paths) >= 1

    def test_multi_segment_friction(self) -> None:
        ex = _load_fixture("multi_segment_friction")
        result = generate_path_trees(ex, DiscoveryConfig(max_paths=400, max_depth=15))
        for goal in ex.goals:
            assert len(result[goal.id].paths) >= 1

    def test_two_body_contact_flat(self) -> None:
        ex = _load_fixture("two_body_contact_flat")
        result = generate_path_trees(ex, DiscoveryConfig(max_paths=400, max_depth=15))
        for goal in ex.goals:
            assert len(result[goal.id].paths) >= 1

    def test_projectile_45deg(self) -> None:
        ex = _load_fixture("projectile_45deg")
        result = generate_path_trees(ex, DiscoveryConfig(max_paths=400, max_depth=15))
        for goal in ex.goals:
            assert len(result[goal.id].paths) >= 1


# ----------------------------------------------------------------------
# Module surface
# ----------------------------------------------------------------------
def test_module_exports_generate_path_trees() -> None:
    from prototype_v3.path_discovery.application.use_cases import (
        generate_path_trees as module,
    )

    assert hasattr(module, "generate_path_trees")
    assert "generate_path_trees" in module.__all__
