"""Tests for the llm_context evaluation harness."""

from __future__ import annotations

from prototype.llm_context.eval_cases import (
    get_adversarial_eval_cases,
    EvalCase,
    EvalResult,
    get_all_eval_cases,
    get_challenge_eval_cases,
    get_core_eval_cases,
    get_eval_cases,
    get_in_scope_stress_eval_cases,
)
from prototype.llm_context.eval_runner import StatementContextEvalRunner
from prototype.llm_context.models import StatementContext
from prototype.llm_context.run_eval import format_failed_result, format_summary_block
from prototype.path_discovery.scenarios import PACK_CONST_ACCEL_KINEMATICS, SCENARIO_CATALOG


class FakeExtractor:
    """Small fake extractor for deterministic eval-runner tests."""

    def __init__(self, responses: dict[str, StatementContext]) -> None:
        self._responses = responses

    def extract(self, statement: str) -> StatementContext:
        if statement not in self._responses:
            raise KeyError(f"No fake response for statement: {statement}")
        return self._responses[statement]


def _make_case(
    *,
    statement: str = "v0=0, a=2, t=10. Find v.",
    expected_scenario_id: str = "kinematics_1d_const_accel",
    expected_givens: dict[str, float] | None = None,
    expected_goal: str = "v",
    expected_allowed_skill_codes: tuple[str, ...] = (),
) -> EvalCase:
    return EvalCase(
        id="case_1",
        statement=statement,
        expected_scenario_id=expected_scenario_id,
        expected_givens=expected_givens or {"v0": 0.0, "a": 2.0, "t": 10.0},
        expected_goal=expected_goal,
        expected_allowed_skill_codes=expected_allowed_skill_codes,
    )


def _make_context(
    *,
    scenario_id: str = "kinematics_1d_const_accel",
    givens: dict[str, float] | None = None,
    goal: str = "v",
    allowed_skill_codes: tuple[str, ...] = (),
    confidence: float | None = 0.9,
    notes: tuple[str, ...] = (),
) -> StatementContext:
    return StatementContext(
        scenario_id=scenario_id,
        givens=givens or {"v0": 0.0, "a": 2.0, "t": 10.0},
        goal=goal,
        allowed_skill_codes=allowed_skill_codes,
        confidence=confidence,
        notes=notes,
    )


class TestEvalRunnerCaseComparison:
    def test_run_case_scenario_match(self):
        case = _make_case()
        extractor = FakeExtractor({case.statement: _make_context()})
        result = StatementContextEvalRunner(extractor).run_case(case)
        assert result.scenario_id.passed is True

    def test_run_case_scenario_mismatch(self):
        case = _make_case()
        extractor = FakeExtractor({
            case.statement: _make_context(scenario_id="horizontal_rough_surface")
        })
        result = StatementContextEvalRunner(extractor).run_case(case)
        assert result.scenario_id.passed is False
        assert result.passed is False

    def test_run_case_goal_match(self):
        case = _make_case(expected_goal="a")
        extractor = FakeExtractor({
            case.statement: _make_context(
                givens={"v0": 10.0, "v": 30.0, "t": 5.0},
                goal="a",
            )
        })
        result = StatementContextEvalRunner(extractor).run_case(case)
        assert result.goal.passed is True

    def test_run_case_goal_mismatch(self):
        case = _make_case(expected_goal="a")
        extractor = FakeExtractor({case.statement: _make_context(goal="v")})
        result = StatementContextEvalRunner(extractor).run_case(case)
        assert result.goal.passed is False

    def test_run_case_givens_match_exact_values(self):
        case = _make_case(expected_givens={"v0": 0, "a": 2, "t": 10})
        extractor = FakeExtractor({
            case.statement: _make_context(givens={"v0": 0.0, "a": 2.0, "t": 10.0})
        })
        result = StatementContextEvalRunner(extractor).run_case(case)
        assert result.givens.passed is True

    def test_run_case_givens_mismatch_missing_key(self):
        case = _make_case()
        extractor = FakeExtractor({
            case.statement: _make_context(givens={"v0": 0.0, "a": 2.0})
        })
        result = StatementContextEvalRunner(extractor).run_case(case)
        assert result.givens.passed is False

    def test_run_case_givens_allows_extra_key_for_supported_case(self):
        case = _make_case()
        extractor = FakeExtractor({
            case.statement: _make_context(
                givens={"v0": 0.0, "a": 2.0, "t": 10.0, "s": 100.0}
            )
        })
        result = StatementContextEvalRunner(extractor).run_case(case)
        assert result.givens.passed is True

    def test_run_case_givens_fallback_case_remains_strict(self):
        case = EvalCase(
            id="fallback_case",
            statement="Unsupported statement",
            expected_scenario_id="",
            expected_givens={},
            expected_goal="",
            expected_allowed_skill_codes=(),
        )
        extractor = FakeExtractor({
            case.statement: _make_context(
                scenario_id="",
                givens={"g": 10.0},
                goal="",
                allowed_skill_codes=(),
                confidence=0.0,
                notes=("fallback",),
            )
        })
        result = StatementContextEvalRunner(extractor).run_case(case)
        assert result.givens.passed is False
        assert result.passed is False

    def test_run_case_allowed_skill_codes_match(self):
        case = _make_case(
            expected_scenario_id="horizontal_rough_surface",
            expected_givens={"f": 40.0, "Fapp": 80.0, "v0": 0.0, "t": 5.0},
            expected_goal="s",
            expected_allowed_skill_codes=(
                "kinematics.velocity",
                "kinematics.displacement",
            ),
        )
        extractor = FakeExtractor({
            case.statement: _make_context(
                scenario_id="horizontal_rough_surface",
                givens={"f": 40.0, "Fapp": 80.0, "v0": 0.0, "t": 5.0},
                goal="s",
                allowed_skill_codes=(
                    "kinematics.velocity",
                    "kinematics.displacement",
                ),
            )
        })
        result = StatementContextEvalRunner(extractor).run_case(case)
        assert result.allowed_skill_codes.passed is True

    def test_run_case_allowed_skill_codes_mismatch(self):
        case = _make_case(
            expected_scenario_id="horizontal_rough_surface",
            expected_givens={"f": 40.0, "Fapp": 80.0, "v0": 0.0, "t": 5.0},
            expected_goal="s",
            expected_allowed_skill_codes=("kinematics.displacement",),
        )
        extractor = FakeExtractor({
            case.statement: _make_context(
                scenario_id="horizontal_rough_surface",
                givens={"f": 40.0, "Fapp": 80.0, "v0": 0.0, "t": 5.0},
                goal="s",
                allowed_skill_codes=(),
            )
        })
        result = StatementContextEvalRunner(extractor).run_case(case)
        assert result.allowed_skill_codes.passed is False

    def test_extractor_exception_produces_failed_result(self):
        case = _make_case()
        extractor = FakeExtractor({})
        result = StatementContextEvalRunner(extractor).run_case(case)
        assert result.passed is False
        assert result.scenario_id.actual == ""
        assert result.notes


class TestEvalRunnerAggregateSummary:
    def test_run_all_returns_one_result_per_case(self):
        cases = [
            _make_case(statement="stmt1"),
            _make_case(statement="stmt2"),
        ]
        extractor = FakeExtractor({
            "stmt1": _make_context(),
            "stmt2": _make_context(),
        })
        results = StatementContextEvalRunner(extractor).run_all(cases)
        assert len(results) == 2
        assert all(isinstance(result, EvalResult) for result in results)

    def test_summary_counts_are_correct(self):
        cases = [
            _make_case(statement="stmt1"),
            _make_case(statement="stmt2", expected_goal="a"),
        ]
        extractor = FakeExtractor({
            "stmt1": _make_context(),
            "stmt2": _make_context(goal="v"),
        })
        runner = StatementContextEvalRunner(extractor)
        results = runner.run_all(cases)
        summary = runner.summarize_results(results)

        assert summary.total_cases == 2
        assert summary.passed_cases == 1
        assert summary.failed_cases == 1
        assert summary.scenario_matches == 2
        assert summary.goal_matches == 1
        assert summary.givens_matches == 2
        assert summary.allowed_skill_codes_matches == 2


class TestEvalDataset:
    def test_eval_dataset_size_is_reasonable(self):
        cases = get_eval_cases()
        assert 15 <= len(cases) <= 25

    def test_core_set_still_exists_and_is_non_empty(self):
        assert get_core_eval_cases()

    def test_challenge_set_exists_and_is_non_empty(self):
        challenge_cases = get_challenge_eval_cases()
        assert challenge_cases
        assert 8 <= len(challenge_cases) <= 10

    def test_adversarial_set_exists_and_is_non_empty(self):
        adversarial_cases = get_adversarial_eval_cases()
        assert adversarial_cases
        assert 8 <= len(adversarial_cases) <= 12

    def test_in_scope_stress_set_exists_and_is_non_empty(self):
        stress_cases = get_in_scope_stress_eval_cases()
        assert stress_cases
        assert 10 <= len(stress_cases) <= 16

    def test_combined_set_helper_contains_core_plus_challenge(self):
        core_cases = get_core_eval_cases()
        challenge_cases = get_challenge_eval_cases()
        adversarial_cases = get_adversarial_eval_cases()
        stress_cases = get_in_scope_stress_eval_cases()
        combined_cases = get_all_eval_cases()

        assert len(combined_cases) == (
            len(core_cases)
            + len(challenge_cases)
            + len(adversarial_cases)
            + len(stress_cases)
        )
        assert combined_cases[: len(core_cases)] == core_cases
        assert combined_cases[
            len(core_cases): len(core_cases) + len(challenge_cases)
        ] == challenge_cases
        adversarial_start = len(core_cases) + len(challenge_cases)
        adversarial_end = adversarial_start + len(adversarial_cases)
        assert combined_cases[adversarial_start:adversarial_end] == adversarial_cases
        assert combined_cases[adversarial_end:] == stress_cases

    def test_default_eval_cases_preserve_core_regression_set(self):
        assert get_eval_cases() == get_core_eval_cases()

    def test_eval_case_ids_are_unique(self):
        cases = get_eval_cases()
        ids = [case.id for case in cases]
        assert len(ids) == len(set(ids))

    def test_challenge_case_ids_are_unique(self):
        cases = get_challenge_eval_cases()
        ids = [case.id for case in cases]
        assert len(ids) == len(set(ids))

    def test_adversarial_case_ids_are_unique(self):
        cases = get_adversarial_eval_cases()
        ids = [case.id for case in cases]
        assert len(ids) == len(set(ids))

    def test_in_scope_stress_case_ids_are_unique(self):
        cases = get_in_scope_stress_eval_cases()
        ids = [case.id for case in cases]
        assert len(ids) == len(set(ids))

    def test_challenge_cases_use_valid_scenarios_or_canonical_fallback(self):
        valid_ids = set(SCENARIO_CATALOG)
        for case in get_challenge_eval_cases():
            if case.expected_scenario_id == "":
                assert case.expected_givens == {}
                assert case.expected_goal == ""
                assert case.expected_allowed_skill_codes == ()
            else:
                assert case.expected_scenario_id in valid_ids

    def test_adversarial_cases_use_valid_scenarios_or_canonical_fallback(self):
        valid_ids = set(SCENARIO_CATALOG)
        for case in get_adversarial_eval_cases():
            if case.expected_scenario_id == "":
                assert case.expected_givens == {}
                assert case.expected_goal == ""
                assert case.expected_allowed_skill_codes == ()
            else:
                assert case.expected_scenario_id in valid_ids

    def test_mixed_challenge_cases_expect_full_kinematics_pack_exactly(self):
        mixed_cases = [
            case
            for case in get_challenge_eval_cases()
            if case.id.startswith("challenge_mixed_")
        ]
        assert mixed_cases
        for case in mixed_cases:
            assert case.expected_allowed_skill_codes == PACK_CONST_ACCEL_KINEMATICS

    def test_mixed_adversarial_cases_expect_full_kinematics_pack_exactly(self):
        mixed_cases = [
            case
            for case in get_adversarial_eval_cases()
            if case.id.startswith("adversarial_mixed_")
        ]
        assert mixed_cases
        for case in mixed_cases:
            assert case.expected_allowed_skill_codes == PACK_CONST_ACCEL_KINEMATICS

    def test_mixed_in_scope_stress_cases_expect_full_kinematics_pack_exactly(self):
        mixed_cases = [
            case
            for case in get_in_scope_stress_eval_cases()
            if case.id.startswith("in_scope_mixed_")
        ]
        assert mixed_cases
        for case in mixed_cases:
            assert case.expected_allowed_skill_codes == PACK_CONST_ACCEL_KINEMATICS

    def test_in_scope_kinematic_paraphrase_cases_include_implied_engine_ready_givens(self):
        cases_by_id = {case.id: case for case in get_in_scope_stress_eval_cases()}
        assert cases_by_id["in_scope_kin_rest_paraphrase"].expected_givens == {
            "v0": 0.0,
            "a": 3.0,
            "t": 6.0,
        }
        assert cases_by_id["in_scope_kin_comes_to_rest"].expected_givens == {
            "v0": 12.0,
            "a": -3.0,
            "v": 0.0,
        }

    def test_added_in_scope_edge_cases_exist(self):
        cases_by_id = {case.id: case for case in get_in_scope_stress_eval_cases()}
        for case_id in (
            "in_scope_kin_angle_reference_supported",
            "in_scope_kin_reverse_v0_wordy",
            "in_scope_rough_motion_wording_no_extra_pack",
            "in_scope_mixed_direct_fnet_displacement",
        ):
            assert case_id in cases_by_id

    def test_default_runner_behavior_still_targets_core_set_only(self):
        core_cases = get_core_eval_cases()
        responses = {
            case.statement: _make_context(
                scenario_id=case.expected_scenario_id,
                givens=case.expected_givens,
                goal=case.expected_goal,
                allowed_skill_codes=case.expected_allowed_skill_codes,
            )
            for case in core_cases
        }
        results = StatementContextEvalRunner(FakeExtractor(responses)).run_all()
        assert len(results) == len(core_cases)
        assert all(result.passed for result in results)


class TestRunEvalFormatting:
    def test_summary_block_includes_totals(self):
        cases = [_make_case(statement="stmt1"), _make_case(statement="stmt2", expected_goal="a")]
        extractor = FakeExtractor({
            "stmt1": _make_context(),
            "stmt2": _make_context(goal="v"),
        })
        runner = StatementContextEvalRunner(extractor)
        summary = runner.summarize_results(runner.run_all(cases))

        output = format_summary_block("Core Summary", summary)
        assert "Core Summary" in output
        assert "Semantic priority: scenario_id + allowed_skill_codes stay strict." in output
        assert "Givens policy: supported cases allow extra explicit facts." in output
        assert "Total cases: 2" in output
        assert "Passed cases: 1" in output
        assert "Failed cases: 1" in output

    def test_failed_case_report_includes_expected_differences(self):
        case = _make_case(expected_goal="a")
        extractor = FakeExtractor({case.statement: _make_context(goal="v")})
        result = StatementContextEvalRunner(extractor).run_case(case)

        output = format_failed_result(result)
        assert "Case: case_1" in output
        assert "Statement:" in output
        assert "goal:" in output
        assert "'a' -> 'v'" in output
        assert "confidence:" in output
        assert "notes:" in output
