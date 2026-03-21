from __future__ import annotations

from prototype.app_analysis import (
    INPUT_MODE_CUSTOM_STATEMENT,
    INPUT_MODE_PRESET_EXERCISE,
    run_app_analysis,
)
from prototype.llm_context.extractor import (
    EXTRACTION_STATUS_OK,
    EXTRACTION_STATUS_UNSUPPORTED,
    ExtractionOutcome,
)
from prototype.llm_context.models import StatementContext
from prototype.path_discovery.exercises import get_all_exercises
from prototype.path_discovery.scenarios import PACK_CONST_ACCEL_KINEMATICS


class FakeExtractor:
    def __init__(self, outcome: ExtractionOutcome) -> None:
        self._outcome = outcome

    def extract_outcome(self, statement: str) -> ExtractionOutcome:
        return self._outcome


def _get_exercise(exercise_id: str):
    return next(ex for ex in get_all_exercises() if ex.id == exercise_id)


def test_preset_mode_analysis_path_still_works() -> None:
    exercise = _get_exercise("simple_velocity")

    result = run_app_analysis(
        mode=INPUT_MODE_PRESET_EXERCISE,
        exercise=exercise,
        student_text="v = v0 + a*t\n20 = 0 + 2*10\nv = 20",
    )

    assert result.mode == INPUT_MODE_PRESET_EXERCISE
    assert result.extracted_llm_context is None
    assert result.effective_llm_context is None
    assert result.effective_exercise == exercise
    assert result.attempt_analysis is not None


def test_preset_mode_passes_selected_search_limits_to_attempt_analysis() -> None:
    exercise = _get_exercise("simple_velocity")

    result = run_app_analysis(
        mode=INPUT_MODE_PRESET_EXERCISE,
        exercise=exercise,
        student_text="v = v0 + a*t\n20 = 0 + 2*10\nv = 20",
        max_depth=30,
        max_paths=200,
    )

    assert result.attempt_analysis is not None
    assert result.attempt_analysis.discovery_config_used.max_depth == 30
    assert result.attempt_analysis.discovery_config_used.max_paths == 200


def test_custom_statement_mode_preserves_raw_and_effective_llm_context() -> None:
    extractor = FakeExtractor(
        ExtractionOutcome(
            context=StatementContext(
                scenario_id="kinematics_1d_const_accel",
                givens={"v0": 0.0, "a": 2.0, "t": 10.0},
                goal="v",
                notes=("teacher note",),
                confidence=0.9,
            ),
            status=EXTRACTION_STATUS_OK,
        )
    )

    result = run_app_analysis(
        mode=INPUT_MODE_CUSTOM_STATEMENT,
        statement_text="A car starts from rest with a=2 m/s^2 for t=10 s. Find v.",
        student_text="v = v0 + a*t\n20 = 0 + 2*10\nv = 20",
        extractor=extractor,
    )

    assert result.extracted_llm_context is not None
    assert result.effective_llm_context is not None
    assert result.extracted_llm_context.notes == ("teacher note",)
    assert result.extracted_llm_context.confidence == 0.9
    assert result.effective_exercise is not None
    assert result.effective_exercise.scenario_id == "kinematics_1d_const_accel"
    assert result.effective_exercise.givens == {"v0": 0.0, "a": 2.0, "t": 10.0}
    assert result.effective_exercise.goal == "v"
    assert result.attempt_analysis is not None


def test_custom_statement_toggle_off_scenario_id_removes_it_from_effective_exercise() -> None:
    extractor = FakeExtractor(
        ExtractionOutcome(
            context=StatementContext(
                scenario_id="kinematics_1d_const_accel",
                givens={"v0": 0.0, "a": 2.0, "t": 10.0},
                goal="v",
            ),
            status=EXTRACTION_STATUS_OK,
        )
    )

    result = run_app_analysis(
        mode=INPUT_MODE_CUSTOM_STATEMENT,
        statement_text="Find v.",
        student_text="v = v0 + a*t\n20 = 0 + 2*10\nv = 20",
        extractor=extractor,
        use_llm_scenario_id=False,
    )

    assert result.effective_llm_context is not None
    assert result.effective_llm_context.scenario_id == ""
    assert result.effective_exercise is not None
    assert result.effective_exercise.scenario_id == ""


def test_custom_statement_toggle_off_allowed_skill_codes_removes_them_from_effective_exercise() -> None:
    extractor = FakeExtractor(
        ExtractionOutcome(
            context=StatementContext(
                scenario_id="horizontal_rough_surface",
                givens={"f": 40.0, "Fapp": 80.0, "m": 10.0, "v0": 0.0, "t": 5.0},
                goal="s",
                allowed_skill_codes=PACK_CONST_ACCEL_KINEMATICS,
            ),
            status=EXTRACTION_STATUS_OK,
        )
    )

    result = run_app_analysis(
        mode=INPUT_MODE_CUSTOM_STATEMENT,
        statement_text="Find displacement on a rough surface.",
        student_text="s = v0*t + 0.5*a*t^2",
        extractor=extractor,
        use_llm_allowed_skill_codes=False,
    )

    assert result.extracted_llm_context is not None
    assert result.extracted_llm_context.allowed_skill_codes == PACK_CONST_ACCEL_KINEMATICS
    assert result.effective_llm_context is not None
    assert result.effective_llm_context.allowed_skill_codes == ()
    assert result.effective_exercise is not None
    assert result.effective_exercise.allowed_skill_codes == ()


def test_custom_statement_fallback_context_is_preserved_without_attempt_analysis() -> None:
    extractor = FakeExtractor(
        ExtractionOutcome(
            context=StatementContext(
                scenario_id="",
                givens={},
                goal="",
                allowed_skill_codes=(),
                notes=("fallback",),
                confidence=0.0,
            ),
            status=EXTRACTION_STATUS_UNSUPPORTED,
        )
    )

    result = run_app_analysis(
        mode=INPUT_MODE_CUSTOM_STATEMENT,
        statement_text="Unsupported statement",
        student_text="v = v0 + a*t",
        extractor=extractor,
    )

    assert result.extracted_llm_context is not None
    assert result.extracted_llm_context.notes == ("fallback",)
    assert result.extraction_status == EXTRACTION_STATUS_UNSUPPORTED
    assert result.effective_exercise is None
    assert result.attempt_analysis is None
    assert result.warning_message is not None
