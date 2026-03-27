"""Map parsed LLM extraction into shared exercise-context contracts."""

from __future__ import annotations

from prototype_v2.llm_ingestion.engine.response_parser import StatementExtraction
from prototype_v2.shared_kernel.contracts.exercise_context import ExerciseContext
from prototype_v2.subject_modules.physics.domain.scenario import SCENARIOS, resolve_scenario


def to_exercise_context(extraction: StatementExtraction) -> ExerciseContext:
    """Convert parsed statement extraction into a lightweight shared contract."""

    if extraction.scenario_id in SCENARIOS:
        scenario = resolve_scenario(extraction.scenario_id)
        return ExerciseContext(
            scenario_id=scenario.id,
            body_count=max(scenario.body_count, extraction.body_count),
            phase_count=scenario.phase_count,
        )

    return ExerciseContext(
        scenario_id=extraction.scenario_id,
        body_count=extraction.body_count,
        phase_count=extraction.phase_count,
    )
