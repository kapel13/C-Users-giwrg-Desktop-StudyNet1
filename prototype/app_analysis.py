"""Thin app-facing orchestration helpers for the Streamlit prototype UI."""

from __future__ import annotations

from dataclasses import dataclass, replace

from prototype.llm_context.extractor import (
    EXTRACTION_STATUS_OK,
    ExtractionOutcome,
    OpenAIStatementContextExtractor,
)
from prototype.llm_context.integration import (
    _should_guard_goal_in_givens_zero_step_success,
    is_canonical_fallback_context,
    statement_context_to_exercise,
)
from prototype.llm_context.models import StatementContext
from prototype.path_discovery.engine import DiscoveryConfig
from prototype.path_discovery.models import ExerciseCase
from prototype.recognizer.analysis_bundle import analyze_attempt
from prototype.recognizer.analysis_models import AttemptAnalysisResult

INPUT_MODE_PRESET_EXERCISE = "Preset Exercise"
INPUT_MODE_CUSTOM_STATEMENT = "Custom Statement"


@dataclass(frozen=True)
class AppAnalysisResult:
    mode: str
    student_text: str
    statement_text: str | None = None
    extracted_llm_context: StatementContext | None = None
    effective_llm_context: StatementContext | None = None
    extraction_status: str | None = None
    goal_in_givens_guarded: bool = False
    used_llm_scenario_id: bool = False
    used_llm_allowed_skill_codes: bool = False
    effective_exercise: ExerciseCase | None = None
    attempt_analysis: AttemptAnalysisResult | None = None
    warning_message: str | None = None


def _build_discovery_config(
    *,
    max_depth: int | None,
    max_paths: int | None,
) -> DiscoveryConfig | None:
    if max_depth is None and max_paths is None:
        return None
    return DiscoveryConfig(
        max_depth=max_depth if max_depth is not None else DiscoveryConfig().max_depth,
        max_paths=max_paths if max_paths is not None else DiscoveryConfig().max_paths,
    )


def _extract_statement_context(
    statement_text: str,
    extractor: object | None = None,
) -> ExtractionOutcome:
    active_extractor = extractor or OpenAIStatementContextExtractor()
    if hasattr(active_extractor, "extract_outcome"):
        return active_extractor.extract_outcome(statement_text)
    return ExtractionOutcome(
        context=active_extractor.extract(statement_text),
        status=EXTRACTION_STATUS_OK,
    )


def apply_llm_context_overrides(
    context: StatementContext,
    *,
    use_llm_scenario_id: bool,
    use_llm_allowed_skill_codes: bool,
) -> StatementContext:
    """Apply the UI's explicit scenario/allowed-skill-code override toggles."""

    return replace(
        context,
        scenario_id=context.scenario_id if use_llm_scenario_id else "",
        allowed_skill_codes=(
            context.allowed_skill_codes if use_llm_allowed_skill_codes else ()
        ),
    )


def analyze_preset_exercise(
    exercise: ExerciseCase,
    student_text: str,
    *,
    config: DiscoveryConfig | None = None,
) -> AppAnalysisResult:
    """Analyze a built-in exercise fixture without any LLM extraction."""

    return AppAnalysisResult(
        mode=INPUT_MODE_PRESET_EXERCISE,
        student_text=student_text,
        effective_exercise=exercise,
        attempt_analysis=analyze_attempt(exercise, student_text, config=config),
    )


def analyze_custom_statement(
    statement_text: str,
    student_text: str,
    *,
    extractor: object | None = None,
    use_llm_scenario_id: bool = True,
    use_llm_allowed_skill_codes: bool = True,
    config: DiscoveryConfig | None = None,
) -> AppAnalysisResult:
    """Extract one teacher statement, override selected LLM fields, then analyze."""

    outcome = _extract_statement_context(statement_text, extractor=extractor)
    extracted_context = outcome.context
    effective_context = apply_llm_context_overrides(
        extracted_context,
        use_llm_scenario_id=use_llm_scenario_id,
        use_llm_allowed_skill_codes=use_llm_allowed_skill_codes,
    )

    base_result = AppAnalysisResult(
        mode=INPUT_MODE_CUSTOM_STATEMENT,
        student_text=student_text,
        statement_text=statement_text,
        extracted_llm_context=extracted_context,
        effective_llm_context=effective_context,
        extraction_status=outcome.status,
        used_llm_scenario_id=use_llm_scenario_id,
        used_llm_allowed_skill_codes=use_llm_allowed_skill_codes,
    )

    if is_canonical_fallback_context(extracted_context):
        return replace(
            base_result,
            warning_message=(
                "LLM extraction did not produce a usable teacher context for "
                "path discovery."
            ),
        )

    effective_exercise = statement_context_to_exercise(statement_text, effective_context)
    attempt_analysis = analyze_attempt(
        effective_exercise,
        student_text,
        config=config,
    )

    if _should_guard_goal_in_givens_zero_step_success(
        effective_context,
        attempt_analysis.teacher_path_tree,
    ):
        return replace(
            base_result,
            goal_in_givens_guarded=True,
            effective_exercise=effective_exercise,
            warning_message=(
                "Low-confidence extraction would otherwise succeed only via "
                "goal_in_givens, so downstream attempt analysis was not shown."
            ),
        )

    return replace(
        base_result,
        effective_exercise=effective_exercise,
        attempt_analysis=attempt_analysis,
    )


def run_app_analysis(
    *,
    mode: str,
    student_text: str,
    exercise: ExerciseCase | None = None,
    statement_text: str | None = None,
    extractor: object | None = None,
    use_llm_scenario_id: bool = True,
    use_llm_allowed_skill_codes: bool = True,
    max_depth: int | None = None,
    max_paths: int | None = None,
) -> AppAnalysisResult:
    """Dispatch the app's selected teacher-input mode to the right analysis flow."""

    config = _build_discovery_config(max_depth=max_depth, max_paths=max_paths)

    if mode == INPUT_MODE_PRESET_EXERCISE:
        if exercise is None:
            raise ValueError("Preset Exercise mode requires an exercise.")
        return analyze_preset_exercise(exercise, student_text, config=config)

    if mode == INPUT_MODE_CUSTOM_STATEMENT:
        if statement_text is None:
            raise ValueError("Custom Statement mode requires statement_text.")
        return analyze_custom_statement(
            statement_text,
            student_text,
            extractor=extractor,
            use_llm_scenario_id=use_llm_scenario_id,
            use_llm_allowed_skill_codes=use_llm_allowed_skill_codes,
            config=config,
        )

    raise ValueError(f"Unknown app analysis mode: {mode!r}")
