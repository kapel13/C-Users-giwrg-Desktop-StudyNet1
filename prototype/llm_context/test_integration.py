"""Focused tests for statement-to-scoped-discovery integration."""

from __future__ import annotations

from prototype.llm_context.integration import (
    StatementDiscoveryIntegrator,
    discover_paths_from_statement,
    is_canonical_fallback_context,
    statement_context_to_exercise,
)
from prototype.llm_context.models import StatementContext
from prototype.path_discovery.scenarios import PACK_CONST_ACCEL_KINEMATICS


class FakeExtractor:
    """Small fake extractor for deterministic integration tests."""

    def __init__(self, responses: dict[str, StatementContext]) -> None:
        self._responses = responses

    def extract(self, statement: str) -> StatementContext:
        return self._responses[statement]


def test_statement_context_to_exercise_preserves_scope_and_givens():
    statement = "A car starts from rest with a=2 m/s^2 for t=10 s. Find v."
    context = StatementContext(
        scenario_id="kinematics_1d_const_accel",
        givens={"v0": 0.0, "a": 2.0, "t": 10.0, "g": 9.8},
        goal="v",
    )

    exercise = statement_context_to_exercise(statement, context)

    assert exercise.description == statement
    assert exercise.givens == context.givens
    assert exercise.goal == "v"
    assert exercise.scenario_id == "kinematics_1d_const_accel"
    assert exercise.allowed_skill_codes == ()


def test_supported_kinematics_statement_discovers_paths():
    statement = "A car starts from rest with a=2 m/s^2 for t=10 s. Find v."
    extractor = FakeExtractor({
        statement: StatementContext(
            scenario_id="kinematics_1d_const_accel",
            givens={"v0": 0.0, "a": 2.0, "t": 10.0},
            goal="v",
        ),
    })

    result = StatementDiscoveryIntegrator(extractor).run(statement)

    assert result.discovery_attempted is True
    assert result.exercise is not None
    assert result.exercise.scenario_id == "kinematics_1d_const_accel"
    assert result.path_count >= 1
    assert any(abs(path.goal_value - 20.0) < 1e-9 for path in result.paths)


def test_supported_vertical_throw_statement_discovers_paths():
    statement = "A body is thrown vertically upward with v0=20 m/s and g=10 m/s^2. Find s."
    extractor = FakeExtractor({
        statement: StatementContext(
            scenario_id="vertical_throw_to_top",
            givens={"v0": 20.0, "g": 10.0},
            goal="s",
        ),
    })

    result = StatementDiscoveryIntegrator(extractor).run(statement)

    assert result.discovery_attempted is True
    assert result.exercise is not None
    assert result.exercise.scenario_id == "vertical_throw_to_top"
    assert result.path_count >= 1
    assert all(abs(path.goal_value - 20.0) < 1e-9 for path in result.paths)


def test_supported_rough_surface_statement_discovers_paths():
    statement = "A 10 kg block on a rough horizontal surface has mu=0.3, g=10 m/s^2, Fapp=50 N. Find a."
    extractor = FakeExtractor({
        statement: StatementContext(
            scenario_id="horizontal_rough_surface",
            givens={"m": 10.0, "mu": 0.3, "g": 10.0, "Fapp": 50.0},
            goal="a",
        ),
    })

    result = StatementDiscoveryIntegrator(extractor).run(statement)

    assert result.discovery_attempted is True
    assert result.exercise is not None
    assert result.exercise.scenario_id == "horizontal_rough_surface"
    assert result.path_count >= 1
    assert all(abs(path.goal_value - 2.0) < 1e-9 for path in result.paths)


def test_mixed_statement_uses_extra_kinematics_pack_for_scoped_discovery():
    statement = (
        "A block on a rough horizontal surface has f=40 N, Fapp=80 N, "
        "m=10 kg, v0=0 m/s, t=5 s. Find displacement s."
    )
    extractor = FakeExtractor({
        statement: StatementContext(
            scenario_id="horizontal_rough_surface",
            givens={"f": 40.0, "Fapp": 80.0, "m": 10.0, "v0": 0.0, "t": 5.0},
            goal="s",
            allowed_skill_codes=PACK_CONST_ACCEL_KINEMATICS,
        ),
    })

    result = StatementDiscoveryIntegrator(extractor).run(statement)

    assert result.discovery_attempted is True
    assert result.exercise is not None
    assert result.exercise.allowed_skill_codes == PACK_CONST_ACCEL_KINEMATICS
    assert result.path_count >= 1
    assert any(
        any(step.skill_code.startswith("dynamics.") for step in path.steps)
        and any(step.skill_code.startswith("kinematics.") for step in path.steps)
        for path in result.paths
    )
    assert all(abs(path.goal_value - 50.0) < 1e-9 for path in result.paths)


def test_canonical_fallback_context_skips_discovery():
    statement = "Unsupported statement"
    fallback = StatementContext(
        scenario_id="",
        givens={},
        goal="",
        allowed_skill_codes=(),
        confidence=0.0,
        notes=("fallback",),
    )
    extractor = FakeExtractor({statement: fallback})

    result = StatementDiscoveryIntegrator(extractor).run(statement)

    assert is_canonical_fallback_context(result.context) is True
    assert result.discovery_attempted is False
    assert result.exercise is None
    assert result.path_tree is None
    assert result.paths == []


def test_successful_extraction_with_zero_paths_returns_empty_tree_cleanly():
    statement = "A body has only v0=10 m/s. Find v."
    extractor = FakeExtractor({
        statement: StatementContext(
            scenario_id="kinematics_1d_const_accel",
            givens={"v0": 10.0},
            goal="v",
        ),
    })

    result = StatementDiscoveryIntegrator(extractor).run(statement)

    assert result.discovery_attempted is True
    assert result.path_tree is not None
    assert result.path_count == 0
    assert result.paths == []


def test_convenience_wrapper_uses_provided_extractor():
    statement = "A car starts from rest with a=2 m/s^2 for t=10 s. Find v."
    extractor = FakeExtractor({
        statement: StatementContext(
            scenario_id="kinematics_1d_const_accel",
            givens={"v0": 0.0, "a": 2.0, "t": 10.0},
            goal="v",
        ),
    })

    result = discover_paths_from_statement(statement, extractor=extractor)

    assert result.discovery_attempted is True
    assert result.path_count >= 1
