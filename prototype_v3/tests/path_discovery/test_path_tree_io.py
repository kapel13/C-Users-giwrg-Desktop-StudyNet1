"""Tests for PathTree JSON dump/load round-trip.

PR-02 acceptance criteria:
  - Dump/load round-trip preserves all fields including Greek formula_text
  - Loader correctly handles schema_version: 1 (forward-migrate) and v2.
  - Loader rejects unknown schema_version with clear error
  - Forward-compat: missing paths_saturated defaults to False; v1 blobs with
    legacy `dedup_activated` and missing `rule_needs`/`dag` migrate cleanly.
"""

from __future__ import annotations

import json

import pytest

from prototype_v3.path_discovery.domain import (
    CURRENT_SCHEMA_VERSION,
    Path,
    PathStep,
    PathTree,
    dump_path_trees,
    load_path_trees,
)
from prototype_v3.shared_kernel.domain import InvariantViolation, QuantityRef


# ----------------------------------------------------------------------
# Helpers — small fixtures
# ----------------------------------------------------------------------
def _step_vy_impact() -> PathStep:
    return PathStep(
        variant_id="kinematics.const_accel::vy_end_from_vy_start::launch_0::impact_1::b1",
        family="kinematics.const_accel",
        produced=QuantityRef(name="vy", phase="impact_1", body=1),
        produced_value=-24.494897427831779,
        formula_text="v = v₀ + a·t",
    )


def _step_with_greek_formula() -> PathStep:
    return PathStep(
        variant_id="energy.work_gravity::w_grav_segment::launch_0::impact_1::b1",
        family="energy.work_gravity",
        produced=QuantityRef(name="W_gravity", phase="launch_0", end_phase="impact_1", body=1),
        produced_value=300.0,
        formula_text="έργο βάρους: W = m·g·(y₀−y₁)",
    )


# ----------------------------------------------------------------------
# Round-trip — basic + Greek + multi-goal
# ----------------------------------------------------------------------
class TestRoundTrip:
    def test_empty_path_trees_round_trips(self) -> None:
        out = dump_path_trees(exercise_id="ex1", path_trees={})
        loaded = load_path_trees(out)
        assert loaded == {}

    def test_single_goal_single_path_round_trips(self) -> None:
        tree = PathTree(paths=(Path(steps=(_step_vy_impact(),)),))
        blob = dump_path_trees(exercise_id="free_fall_simple", path_trees={"alpha": tree})
        loaded = load_path_trees(blob)
        assert loaded == {"alpha": tree}

    def test_greek_formula_text_survives_json(self) -> None:
        tree = PathTree(paths=(Path(steps=(_step_with_greek_formula(),)),))
        blob = dump_path_trees(exercise_id="energy_demo", path_trees={"alpha": tree})
        # Round-trip THROUGH actual JSON serialization (not just dict)
        json_str = json.dumps(blob, ensure_ascii=False)
        # Greek must NOT be ascii-escaped
        assert "έργο" in json_str
        loaded_blob = json.loads(json_str)
        loaded = load_path_trees(loaded_blob)
        step = loaded["alpha"].paths[0].steps[0]
        assert step.formula_text == "έργο βάρους: W = m·g·(y₀−y₁)"
        # Full equality
        assert loaded["alpha"] == tree

    def test_multi_goal_round_trips(self) -> None:
        tree_alpha = PathTree(paths=(Path(steps=(_step_vy_impact(),)),))
        tree_beta = PathTree(paths=(Path(steps=(_step_with_greek_formula(),)),))
        blob = dump_path_trees(exercise_id="multi_goal", path_trees={"alpha": tree_alpha, "beta": tree_beta})
        loaded = load_path_trees(blob)
        assert loaded == {"alpha": tree_alpha, "beta": tree_beta}

    def test_saturated_flag_round_trips(self) -> None:
        # PR-13c: `dedup_activated` field dropped (eager dedup is unconditional).
        # Only `paths_saturated` survives on PathTree.
        tree = PathTree(
            paths=(Path(steps=(_step_vy_impact(),)),),
            paths_saturated=True,
        )
        blob = dump_path_trees(exercise_id="ex", path_trees={"alpha": tree})
        loaded = load_path_trees(blob)
        assert loaded["alpha"].paths_saturated is True

    def test_tags_round_trip_when_populated(self) -> None:
        # v3.0 always emits tags=(), but the loader must support populated tags
        # for the future matcher cycle.
        tagged_step = PathStep(
            variant_id="kinematics.const_accel::v_from_t::p0::p1::b1",
            family="kinematics.const_accel",
            produced=QuantityRef(name="vx", phase="p1", body=1),
            produced_value=10.0,
            formula_text="v = v₀ + a·t",
            tags=("textbook_form", "skill:kinematics_1d"),
        )
        tree = PathTree(paths=(Path(steps=(tagged_step,)),))
        blob = dump_path_trees(exercise_id="ex", path_trees={"alpha": tree})
        loaded = load_path_trees(blob)
        assert loaded["alpha"].paths[0].steps[0].tags == ("textbook_form", "skill:kinematics_1d")

    def test_path_with_dag_round_trips(self) -> None:
        # PR-13c: the per-Path DAG block is persisted and reloaded.
        from prototype_v3.shared_kernel.domain import SolverState

        rule_needs_step = PathStep(
            variant_id="ax_from_mu",
            family="dynamics.friction",
            produced=QuantityRef(name="ax", phase="start_0", end_phase="end_1", body=1),
            produced_value=-3.0,
            formula_text="a = -μg",
            rule_needs=(
                QuantityRef(name="mu", body=1),
                QuantityRef(name="g"),
            ),
        )
        produce_v_step = PathStep(
            variant_id="v_from_a_dx",
            family="kinematics.const_accel",
            produced=QuantityRef(name="vx", phase="end_1", body=1),
            produced_value=2.0,
            formula_text="v² = v₀² + 2·a·s",
            rule_needs=(
                QuantityRef(name="vx", phase="start_0", body=1),
                QuantityRef(name="ax", phase="start_0", end_phase="end_1", body=1),
                QuantityRef(name="dx", phase="start_0", end_phase="end_1", body=1),
            ),
        )
        steps = (rule_needs_step, produce_v_step)
        initial = SolverState(
            quantities={
                QuantityRef(name="mu", body=1): 0.3,
                QuantityRef(name="g"): 10.0,
                QuantityRef(name="vx", phase="start_0", body=1): 5.0,
                QuantityRef(name="dx", phase="start_0", end_phase="end_1", body=1): 4.0,
            }
        )
        goal = QuantityRef(name="vx", phase="end_1", body=1)
        path_with_dag = Path.from_steps(steps, initial, goal)
        assert path_with_dag.dag is not None  # sanity

        tree = PathTree(paths=(path_with_dag,))
        blob = dump_path_trees(exercise_id="ex_dag", path_trees={"alpha": tree})

        # Wire-level: per-path `dag` block is present with all four fields.
        path_blob = blob["path_trees"]["alpha"]["paths"][0]
        assert "dag" in path_blob
        dag_blob = path_blob["dag"]
        assert set(dag_blob.keys()) == {
            "rules",
            "contributing_rules",
            "dependencies",
            "initial_inputs",
        }

        # Round-trip equality (dataclass eq compares all fields including dag).
        loaded = load_path_trees(blob)
        assert loaded["alpha"] == tree
        loaded_dag = loaded["alpha"].paths[0].dag
        assert loaded_dag is not None
        assert loaded_dag == path_with_dag.dag


# ----------------------------------------------------------------------
# Wire schema — exact field names
# ----------------------------------------------------------------------
class TestWireSchema:
    def test_top_level_has_schema_version_and_path_trees(self) -> None:
        blob = dump_path_trees(exercise_id="ex", path_trees={})
        assert blob["schema_version"] == CURRENT_SCHEMA_VERSION
        assert blob["exercise_id"] == "ex"
        assert blob["path_trees"] == {}

    def test_step_persists_render_string_not_quantity_ref(self) -> None:
        tree = PathTree(paths=(Path(steps=(_step_vy_impact(),)),))
        blob = dump_path_trees(exercise_id="ex", path_trees={"alpha": tree})
        step_blob = blob["path_trees"]["alpha"]["paths"][0]["steps"][0]
        # produced is a render string, not a dict / nested object
        assert isinstance(step_blob["produced"], str)
        assert step_blob["produced"] == "vy|impact_1|b1"

    def test_step_does_not_persist_compute_fn(self) -> None:
        tree = PathTree(paths=(Path(steps=(_step_vy_impact(),)),))
        blob = dump_path_trees(exercise_id="ex", path_trees={"alpha": tree})
        step_blob = blob["path_trees"]["alpha"]["paths"][0]["steps"][0]
        assert "compute_fn" not in step_blob
        # PR-13c: `rule_needs` IS persisted (required for matcher DAG rebuild
        # without re-looking-up RuleVariants); `needs` (the v2-era field name)
        # is not. Persisted set is exactly the documented 7 fields.
        assert "needs" not in step_blob
        assert set(step_blob.keys()) == {
            "variant_id",
            "family",
            "produced",
            "produced_value",
            "formula_text",
            "tags",
            "rule_needs",
        }

    def test_tags_persist_as_list_not_tuple(self) -> None:
        # JSON has no tuple type; tags serialize as list and load back as tuple.
        tree = PathTree(paths=(Path(steps=(_step_vy_impact(),)),))
        blob = dump_path_trees(exercise_id="ex", path_trees={"alpha": tree})
        step_blob = blob["path_trees"]["alpha"]["paths"][0]["steps"][0]
        assert isinstance(step_blob["tags"], list)
        assert step_blob["tags"] == []


# ----------------------------------------------------------------------
# Schema version handling — DF-3 policy
# ----------------------------------------------------------------------
class TestSchemaVersionHandling:
    def test_unknown_version_raises_invariant_violation(self) -> None:
        bad_blob = {
            "schema_version": 99,
            "exercise_id": "ex",
            "path_trees": {},
        }
        with pytest.raises(InvariantViolation, match="Unknown PathTree schema_version"):
            load_path_trees(bad_blob)

    def test_missing_schema_version_raises(self) -> None:
        with pytest.raises(InvariantViolation, match="missing 'schema_version'"):
            load_path_trees({"exercise_id": "ex", "path_trees": {}})

    def test_missing_path_trees_raises(self) -> None:
        with pytest.raises(InvariantViolation, match="missing 'path_trees'"):
            load_path_trees({"schema_version": 1, "exercise_id": "ex"})

    def test_non_dict_blob_raises(self) -> None:
        with pytest.raises(InvariantViolation, match="must be a dict"):
            load_path_trees("not a dict")  # type: ignore[arg-type]


# ----------------------------------------------------------------------
# Path.signature — display property
# ----------------------------------------------------------------------
class TestPathSignature:
    def test_signature_joins_variant_ids_with_arrow(self) -> None:
        step1 = _step_vy_impact()
        step2 = _step_with_greek_formula()
        path = Path(steps=(step1, step2))
        assert path.signature == f"{step1.variant_id} -> {step2.variant_id}"

    def test_empty_path_signature_is_empty_string(self) -> None:
        assert Path().signature == ""


# ----------------------------------------------------------------------
# Forward-compat — missing fields default per spec
# ----------------------------------------------------------------------
class TestForwardCompat:
    def test_missing_paths_saturated_defaults_to_false(self) -> None:
        # v1 blob: `dedup_activated` may be present (and is silently dropped on
        # load post-PR-13c); `paths_saturated` defaults to False when absent.
        blob = {
            "schema_version": 1,
            "exercise_id": "ex",
            "path_trees": {
                "alpha": {
                    "paths": [],
                    # paths_saturated and dedup_activated intentionally absent
                }
            },
        }
        loaded = load_path_trees(blob)
        assert loaded["alpha"].paths_saturated is False
        # `dedup_activated` was dropped in PR-13c — the field no longer exists.
        assert not hasattr(loaded["alpha"], "dedup_activated")

    def test_missing_step_tags_defaults_to_empty_tuple(self) -> None:
        blob = {
            "schema_version": 1,
            "exercise_id": "ex",
            "path_trees": {
                "alpha": {
                    "paths": [
                        {
                            "steps": [
                                {
                                    "variant_id": "x::y::z",
                                    "family": "kinematics.uniform",
                                    "produced": "vx|p1|b1",
                                    "produced_value": 5.0,
                                    "formula_text": "",
                                    # tags intentionally absent
                                }
                            ]
                        }
                    ],
                    "dedup_activated": False,
                    "paths_saturated": False,
                }
            },
        }
        loaded = load_path_trees(blob)
        assert loaded["alpha"].paths[0].steps[0].tags == ()

    def test_missing_formula_text_defaults_to_empty_string(self) -> None:
        blob = {
            "schema_version": 1,
            "exercise_id": "ex",
            "path_trees": {
                "alpha": {
                    "paths": [
                        {
                            "steps": [
                                {
                                    "variant_id": "x::y::z",
                                    "family": "kinematics.uniform",
                                    "produced": "vx|p1|b1",
                                    "produced_value": 5.0,
                                    "tags": [],
                                    # formula_text intentionally absent
                                }
                            ]
                        }
                    ],
                    "dedup_activated": False,
                    "paths_saturated": False,
                }
            },
        }
        loaded = load_path_trees(blob)
        assert loaded["alpha"].paths[0].steps[0].formula_text == ""
