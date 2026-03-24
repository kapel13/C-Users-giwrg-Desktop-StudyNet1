"""Application-level submission parsing orchestration."""

from __future__ import annotations

from prototype_v2.shared_kernel.contracts.exercise_context import ExerciseContext
from prototype_v2.student_input_parser.application.dto import ParsedPhysicsStep
from prototype_v2.student_input_parser.engine.parsed_step_builder import (
    parse_submission_to_physics_steps,
)


def parse_submission(
    submission_text: str,
    context: ExerciseContext,
    *,
    enable_llm_fallback: bool = False,
) -> tuple[ParsedPhysicsStep, ...]:
    """Parse one submission into bound physics steps."""

    return parse_submission_to_physics_steps(
        submission_text,
        context,
        enable_llm_fallback=enable_llm_fallback,
    )
