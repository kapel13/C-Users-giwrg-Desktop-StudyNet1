"""Evaluation runner for llm_context extractor calibration."""

from __future__ import annotations

from prototype.llm_context.eval_cases import (
    EvalCase,
    EvalResult,
    EvalSummary,
    FieldComparison,
    get_eval_cases,
)
from prototype.llm_context.extractor import _make_fallback


class StatementContextEvalRunner:
    """Run extractor eval cases and compare actual vs expected fields."""

    def __init__(self, extractor: object) -> None:
        self._extractor = extractor

    def run_case(self, case: EvalCase) -> EvalResult:
        """Run one eval case and return field-by-field comparisons."""
        try:
            actual_context = self._extractor.extract(case.statement)
        except Exception as exc:
            actual_context = _make_fallback(f"Extractor raised: {exc}")

        scenario_cmp = FieldComparison(
            field_name="scenario_id",
            expected=case.expected_scenario_id,
            actual=actual_context.scenario_id,
            passed=case.expected_scenario_id == actual_context.scenario_id,
        )

        givens_cmp = FieldComparison(
            field_name="givens",
            expected=self._normalize_givens(case.expected_givens),
            actual=self._normalize_givens(actual_context.givens),
            passed=self._givens_match(
                case=case,
                actual_givens=actual_context.givens,
            ),
        )

        goal_cmp = FieldComparison(
            field_name="goal",
            expected=case.expected_goal,
            actual=actual_context.goal,
            passed=case.expected_goal == actual_context.goal,
        )

        allowed_cmp = FieldComparison(
            field_name="allowed_skill_codes",
            expected=self._normalize_skill_codes(case.expected_allowed_skill_codes),
            actual=self._normalize_skill_codes(actual_context.allowed_skill_codes),
            passed=self._normalize_skill_codes(case.expected_allowed_skill_codes)
            == self._normalize_skill_codes(actual_context.allowed_skill_codes),
        )

        return EvalResult(
            case_id=case.id,
            statement=case.statement,
            scenario_id=scenario_cmp,
            givens=givens_cmp,
            goal=goal_cmp,
            allowed_skill_codes=allowed_cmp,
            confidence=actual_context.confidence,
            notes=actual_context.notes,
        )

    def run_all(self, cases: list[EvalCase] | None = None) -> list[EvalResult]:
        """Run all provided eval cases, or the default dataset."""
        eval_cases = cases if cases is not None else get_eval_cases()
        return [self.run_case(case) for case in eval_cases]

    def summarize_results(self, results: list[EvalResult]) -> EvalSummary:
        """Compute an aggregate summary across all eval results."""
        total_cases = len(results)
        passed_cases = sum(1 for result in results if result.passed)
        return EvalSummary(
            total_cases=total_cases,
            passed_cases=passed_cases,
            failed_cases=total_cases - passed_cases,
            scenario_matches=sum(1 for result in results if result.scenario_id.passed),
            givens_matches=sum(1 for result in results if result.givens.passed),
            goal_matches=sum(1 for result in results if result.goal.passed),
            allowed_skill_codes_matches=sum(
                1 for result in results if result.allowed_skill_codes.passed
            ),
        )

    @staticmethod
    def _normalize_givens(raw: dict[str, float]) -> dict[str, float]:
        """Normalize givens to plain float values for deterministic equality."""
        return {key: float(value) for key, value in raw.items()}

    @classmethod
    def _givens_match(
        cls,
        *,
        case: EvalCase,
        actual_givens: dict[str, float],
    ) -> bool:
        """Compare givens using current eval semantics.

        Supported cases use minimum-required subset semantics:
        every expected given must be present with the same numeric value,
        but extra explicit givens are allowed.

        Canonical unsupported fallback cases remain strict and must match
        the empty fallback shape exactly.
        """
        expected = cls._normalize_givens(case.expected_givens)
        actual = cls._normalize_givens(actual_givens)

        if cls._expects_canonical_fallback(case):
            return expected == actual

        for key, value in expected.items():
            if key not in actual or actual[key] != value:
                return False
        return True

    @staticmethod
    def _expects_canonical_fallback(case: EvalCase) -> bool:
        """Return True when the eval case expects the strict fallback shape."""
        return (
            case.expected_scenario_id == ""
            and case.expected_givens == {}
            and case.expected_goal == ""
            and case.expected_allowed_skill_codes == ()
        )

    @staticmethod
    def _normalize_skill_codes(raw: tuple[str, ...] | list[str]) -> tuple[str, ...]:
        """Normalize skill codes for deterministic equality."""
        return tuple(sorted(str(item) for item in raw))
