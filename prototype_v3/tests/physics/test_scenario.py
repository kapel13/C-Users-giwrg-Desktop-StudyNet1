"""Tests for `physics/domain/scenario.py` — organizational ScenarioDef.

Per pr-details PR-06 §4 + ARCHITECTURE.md §RQ-14 + plan-deviations PR-06
(SCENARIOS dict ships empty; teacher tooling populates on demand).

`ScenarioDef` is organizational only — Guard 3 of `test_import_graph.py`
forbids any teacher hot-path module from importing this file.
"""

from __future__ import annotations

import pytest

from prototype_v3.shared_kernel.domain import InvariantViolation
from prototype_v3.subject_modules.physics.domain.scenario import (
    SCENARIOS,
    ScenarioDef,
    resolve_scenario,
)


# ----------------------------------------------------------------------
# ScenarioDef — frozen dataclass shape
# ----------------------------------------------------------------------
class TestScenarioDef:
    def test_minimal_construction(self) -> None:
        s = ScenarioDef(
            id="kinematics_1d_uniform",
            label="Ομαλή ευθύγραμμη κίνηση",
            phases=("start_0", "end_1"),
            body_count=1,
            phase_events={},
            segment_regimes={("start_0", "end_1"): ["uniform_velocity"]},
        )
        assert s.id == "kinematics_1d_uniform"
        assert s.body_count == 1
        assert s.phases == ("start_0", "end_1")

    def test_phases_is_tuple_not_phase_index(self) -> None:
        # v3 dropped PhaseIndex; phases are plain strings in a tuple
        s = ScenarioDef(
            id="x",
            label="x",
            phases=("p0", "p1"),
            body_count=1,
            phase_events={},
            segment_regimes={},
        )
        assert isinstance(s.phases, tuple)
        assert all(isinstance(p, str) for p in s.phases)

    def test_semantic_phase_names_accepted(self) -> None:
        # v3 allows semantic phase names like "launch_0", "apex_1"
        s = ScenarioDef(
            id="projectile",
            label="x",
            phases=("launch_0", "apex_1", "impact_2"),
            body_count=1,
            phase_events={"apex_1": "apex", "impact_2": "ground_impact"},
            segment_regimes={
                ("launch_0", "apex_1"): ["free_flight"],
                ("apex_1", "impact_2"): ["free_flight"],
            },
        )
        assert "launch_0" in s.phases
        assert "apex_1" in s.phases

    def test_empty_id_rejected(self) -> None:
        with pytest.raises(InvariantViolation):
            ScenarioDef(
                id="",
                label="x",
                phases=("p0",),
                body_count=1,
                phase_events={},
                segment_regimes={},
            )

    def test_empty_phases_rejected(self) -> None:
        with pytest.raises(InvariantViolation):
            ScenarioDef(
                id="x",
                label="x",
                phases=(),
                body_count=1,
                phase_events={},
                segment_regimes={},
            )

    def test_zero_body_count_rejected(self) -> None:
        with pytest.raises(InvariantViolation):
            ScenarioDef(
                id="x",
                label="x",
                phases=("p0",),
                body_count=0,
                phase_events={},
                segment_regimes={},
            )

    def test_negative_body_count_rejected(self) -> None:
        with pytest.raises(InvariantViolation):
            ScenarioDef(
                id="x",
                label="x",
                phases=("p0",),
                body_count=-1,
                phase_events={},
                segment_regimes={},
            )

    def test_is_frozen(self) -> None:
        import dataclasses

        s = ScenarioDef(
            id="x",
            label="x",
            phases=("p0",),
            body_count=1,
            phase_events={},
            segment_regimes={},
        )
        with pytest.raises(dataclasses.FrozenInstanceError):
            s.id = "y"  # type: ignore[misc]


# ----------------------------------------------------------------------
# SCENARIOS dict — empty in v3.0 per plan-deviations PR-06 (Recommendation B)
# ----------------------------------------------------------------------
class TestScenariosRegistry:
    def test_scenarios_dict_starts_empty(self) -> None:
        # Recommendation B: ship empty registry; teacher tooling populates on demand
        assert SCENARIOS == {}

    def test_scenarios_dict_is_a_dict(self) -> None:
        assert isinstance(SCENARIOS, dict)


# ----------------------------------------------------------------------
# resolve_scenario(id) — raises on unknown id
# ----------------------------------------------------------------------
class TestResolveScenario:
    def test_unknown_id_raises_invariant_violation(self) -> None:
        with pytest.raises(InvariantViolation, match=r"scenario|Unknown"):
            resolve_scenario("nonexistent")

    def test_empty_id_raises(self) -> None:
        with pytest.raises(InvariantViolation):
            resolve_scenario("")

    def test_resolves_when_added_at_runtime(self) -> None:
        # If teacher tool registers a scenario, resolve_scenario finds it.
        # We add and remove to avoid polluting the global SCENARIOS dict
        # for other tests.
        s = ScenarioDef(
            id="test_scenario",
            label="x",
            phases=("p0", "p1"),
            body_count=1,
            phase_events={},
            segment_regimes={("p0", "p1"): []},
        )
        SCENARIOS[s.id] = s
        try:
            resolved = resolve_scenario("test_scenario")
            assert resolved is s
        finally:
            del SCENARIOS["test_scenario"]
