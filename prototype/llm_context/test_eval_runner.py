"""Tests for the llm_context evaluation harness."""

from __future__ import annotations

from prototype.llm_context.eval_cases import EvalCase, EvalResult, get_eval_cases
from prototype.llm_context.eval_runner import StatementContextEvalRunner
from prototype.llm_context.models import StatementContext
from prototype.llm_context.run_eval import format_failed_result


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

    def test_run_case_givens_mismatch_extra_key(self):
        case = _make_case()
        extractor = FakeExtractor({
            case.statement: _make_context(
                givens={"v0": 0.0, "a": 2.0, "t": 10.0, "s": 100.0}
            )
        })
        result = StatementContextEvalRunner(extractor).run_case(case)
        assert result.givens.passed is False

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

    def test_eval_case_ids_are_unique(self):
        cases = get_eval_cases()
        ids = [case.id for case in cases]
        assert len(ids) == len(set(ids))


class TestRunEvalFormatting:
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
