"""Focused tests for statement-to-scoped-discovery integration."""

from __future__ import annotations

from unittest.mock import MagicMock

from prototype.llm_context.eval_cases import get_in_scope_stress_eval_cases
from prototype.llm_context.extractor import (
    EXTRACTION_STATUS_INVALID_MODEL_OUTPUT,
    EXTRACTION_STATUS_OK,
    EXTRACTION_STATUS_PROVIDER_FAILURE,
    EXTRACTION_STATUS_UNSUPPORTED,
    ExtractionOutcome,
    OpenAIStatementContextExtractor,
)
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
        response = self._responses[statement]
        if isinstance(response, ExtractionOutcome):
            return response.context
        return response

    def extract_outcome(self, statement: str) -> ExtractionOutcome:
        response = self._responses[statement]
        if isinstance(response, ExtractionOutcome):
            return response
        return ExtractionOutcome(context=response, status=EXTRACTION_STATUS_OK)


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
    assert result.extraction_status == EXTRACTION_STATUS_OK
    assert result.exercise is not None
    assert result.exercise.scenario_id == "kinematics_1d_const_accel"
    assert result.path_count >= 1
    assert any(abs(path.goal_value - 20.0) < 1e-9 for path in result.paths)


def test_supported_vertical_throw_statement_discovers_paths():
    statement = "A body is thrown vertically upward with v0=20 m/s and g=10 m/s^2. Find h."
    extractor = FakeExtractor({
        statement: StatementContext(
            scenario_id="vertical_throw_to_top",
            givens={"v0": 20.0, "g": 10.0},
            goal="h",
        ),
    })

    result = StatementDiscoveryIntegrator(extractor).run(statement)

    assert result.discovery_attempted is True
    assert result.extraction_status == EXTRACTION_STATUS_OK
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
    assert result.extraction_status == EXTRACTION_STATUS_OK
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
    assert result.extraction_status == EXTRACTION_STATUS_OK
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
    assert result.extraction_status == EXTRACTION_STATUS_OK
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
    assert result.extraction_status == EXTRACTION_STATUS_OK
    assert result.path_tree is not None
    assert result.path_count == 0
    assert result.paths == []


def test_low_confidence_goal_in_givens_zero_step_path_is_guarded():
    statement = "Find a."
    extractor = FakeExtractor({
        statement: StatementContext(
            scenario_id="kinematics_1d_const_accel",
            givens={"a": 2.0},
            goal="a",
            confidence=0.2,
        ),
    })

    result = StatementDiscoveryIntegrator(extractor).run(statement)

    assert result.discovery_attempted is True
    assert result.extraction_status == EXTRACTION_STATUS_OK
    assert result.goal_in_givens_guarded is True
    assert result.path_tree is not None
    assert result.path_count == 0
    assert result.paths == []


def test_corrected_in_scope_kinematic_paraphrase_eval_cases_are_engine_sufficient():
    cases_by_id = {case.id: case for case in get_in_scope_stress_eval_cases()}

    for case_id in (
        "in_scope_kin_rest_paraphrase",
        "in_scope_kin_comes_to_rest",
    ):
        case = cases_by_id[case_id]
        extractor = FakeExtractor({
            case.statement: StatementContext(
                scenario_id=case.expected_scenario_id,
                givens=dict(case.expected_givens),
                goal=case.expected_goal,
                allowed_skill_codes=case.expected_allowed_skill_codes,
                confidence=0.9,
            ),
        })

        result = StatementDiscoveryIntegrator(extractor).run(case.statement)

        assert result.discovery_attempted is True
        assert result.goal_in_givens_guarded is False
        assert result.path_count >= 1, case_id


def test_added_in_scope_edge_cases_are_engine_sufficient():
    cases_by_id = {case.id: case for case in get_in_scope_stress_eval_cases()}

    for case_id in (
        "in_scope_kin_angle_reference_supported",
        "in_scope_kin_reverse_v0_wordy",
        "in_scope_rough_motion_wording_no_extra_pack",
        "in_scope_mixed_direct_fnet_displacement",
    ):
        case = cases_by_id[case_id]
        extractor = FakeExtractor({
            case.statement: StatementContext(
                scenario_id=case.expected_scenario_id,
                givens=dict(case.expected_givens),
                goal=case.expected_goal,
                allowed_skill_codes=case.expected_allowed_skill_codes,
                confidence=0.9,
            ),
        })

        result = StatementDiscoveryIntegrator(extractor).run(case.statement)

        assert result.discovery_attempted is True
        assert result.goal_in_givens_guarded is False
        assert result.path_count >= 1, case_id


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
    assert result.extraction_status == EXTRACTION_STATUS_OK
    assert result.path_count >= 1


def test_provider_failure_is_distinguishable_from_unsupported_fallback():
    client = MagicMock()
    client.chat.completions.create.side_effect = RuntimeError("network error")
    extractor = OpenAIStatementContextExtractor(client=client)

    result = StatementDiscoveryIntegrator(extractor).run("Find v with v0=0, a=2, t=10.")

    assert result.discovery_attempted is False
    assert result.extraction_status == EXTRACTION_STATUS_PROVIDER_FAILURE
    assert result.exercise is None
    assert result.path_tree is None


def test_unsupported_fallback_is_distinguishable_from_provider_failure():
    client = MagicMock()
    extractor = OpenAIStatementContextExtractor(client=client)

    result = StatementDiscoveryIntegrator(extractor).run(
        "A pendulum swings from one point to another. Find its speed at the lowest point."
    )

    assert result.discovery_attempted is False
    assert result.extraction_status == EXTRACTION_STATUS_UNSUPPORTED
    assert result.exercise is None
    assert result.path_tree is None
    client.chat.completions.create.assert_not_called()


def test_invalid_model_output_is_distinguishable_from_unsupported_fallback():
    extractor = FakeExtractor({
        "Find v.": ExtractionOutcome(
            context=StatementContext(
                scenario_id="",
                givens={},
                goal="",
                allowed_skill_codes=(),
                confidence=0.0,
                notes=("invalid output",),
            ),
            status=EXTRACTION_STATUS_INVALID_MODEL_OUTPUT,
        ),
    })

    result = StatementDiscoveryIntegrator(extractor).run("Find v.")

    assert result.discovery_attempted is False
    assert result.extraction_status == EXTRACTION_STATUS_INVALID_MODEL_OUTPUT
    assert result.exercise is None
    assert result.path_tree is None
