"""End-to-end builder from student text lines to bound physics steps."""

from __future__ import annotations

from prototype_v2.shared_kernel.contracts.exercise_context import ExerciseContext
from prototype_v2.student_input_parser.application.dto import ParsedPhysicsStep
from prototype_v2.student_input_parser.engine.openai_student_surface_fallback import (
    get_live_student_surface_fallback_adapter,
    recognize_llm_fallback_skill,
    StudentSurfaceFallbackError,
)
from prototype_v2.student_input_parser.engine.symbolic_recognizer import (
    recognize_symbolic_skill,
)
from prototype_v2.student_input_parser.engine.step_splitter import split_submission_steps
from prototype_v2.student_input_parser.engine.skill_recognizer import recognize_skill
from prototype_v2.subject_modules.physics.engine.rule_selector import select_bound_step


def parse_submission_to_physics_steps(
    submission_text: str,
    context: ExerciseContext,
    *,
    enable_llm_fallback: bool = False,
) -> tuple[ParsedPhysicsStep, ...]:
    """Split, recognize, and bind a submission into scoped physics steps."""

    parsed_submission = split_submission_steps(submission_text)
    parsed_steps: list[ParsedPhysicsStep] = []
    fallback_adapter = get_live_student_surface_fallback_adapter(
        enabled=enable_llm_fallback,
    )
    vertical_hint_active = context.scenario_id == "vertical_throw_to_top"
    vertical_surface_ids = {
        "surface_proj_decomp_y_with_vmag",
        "surface_proj_vel_update_y_with_ay",
        "surface_proj_vel_update_y_with_g",
        "surface_proj_vel_solve_vy0_with_g",
        "surface_proj_vel_solve_t_with_g",
        "surface_proj_vel_relation_y_with_g",
        "surface_proj_disp_update_y_with_ay",
        "surface_proj_disp_update_y_with_g",
        "surface_proj_disp_solve_vy0_with_g",
        "surface_proj_disp_relation_y_with_g",
        "surface_proj_vel_update_scalar_vertical_with_ay",
        "surface_proj_vel_update_scalar_vertical_with_g",
        "surface_proj_vel_solve_scalar_v0_with_g",
        "surface_proj_vel_solve_scalar_t_with_g",
        "surface_proj_vel_relation_scalar_vertical_with_g",
        "surface_proj_disp_update_scalar_vertical_with_g",
        "surface_proj_disp_solve_scalar_v0_with_g",
        "surface_proj_disp_relation_scalar_vertical_with_g",
        "surface_vert_top_vy_zero",
        "surface_oblique_top_vy_zero",
        "surface_hlaunch_vy0_zero",
    }

    for step in parsed_submission.steps:
        recognition_mode = ""
        recognition_issue_code = ""
        interpreted_text = ""
        recognition = recognize_skill(
            step,
            context,
            allow_scalar_vertical_aliases=vertical_hint_active,
        )
        if recognition is not None:
            recognition_mode = "deterministic"
            interpreted_text = recognition.normalized_text
        if recognition is None:
            recognition = recognize_symbolic_skill(
                step,
                context,
                allow_scalar_vertical_aliases=vertical_hint_active,
            )
            if recognition is not None:
                recognition_mode = "symbolic"
                interpreted_text = recognition.normalized_text
        if recognition is None and fallback_adapter is not None:
            try:
                fallback_recognition = recognize_llm_fallback_skill(
                    step,
                    context,
                    allow_scalar_vertical_aliases=vertical_hint_active,
                    adapter=fallback_adapter,
                )
            except StudentSurfaceFallbackError:
                fallback_recognition = None
                recognition_issue_code = "llm_fallback_provider_failure"
            if fallback_recognition is not None:
                recognition = fallback_recognition.recognition
                recognition_mode = "llm_fallback"
                interpreted_text = fallback_recognition.interpreted_text
        if recognition is None:
            parsed_steps.append(
                ParsedPhysicsStep(
                    index=step.index,
                    raw_text=step.raw_text,
                    normalized_text=step.normalized_text,
                    recognized=False,
                    recognition_issue_code=recognition_issue_code,
                )
            )
            continue

        try:
            bound_step = select_bound_step(recognition.surface_id, context)
        except ValueError:
            parsed_steps.append(
                ParsedPhysicsStep(
                    index=step.index,
                    raw_text=step.raw_text,
                    normalized_text=step.normalized_text,
                    recognized=False,
                    recognition_issue_code=recognition_issue_code,
                )
            )
            continue

        if bound_step.surface_id in vertical_surface_ids:
            vertical_hint_active = True

        parsed_steps.append(
            ParsedPhysicsStep(
                index=step.index,
                raw_text=step.raw_text,
                normalized_text=step.normalized_text,
                recognized=True,
                recognition_mode=recognition_mode,
                recognition_issue_code=recognition_issue_code,
                interpreted_text=interpreted_text,
                surface_id=bound_step.surface_id,
                variant_id=bound_step.variant_id,
                family=bound_step.family,
                needs=tuple(ref.render() for ref in bound_step.needs),
                produces=bound_step.produces.render() if bound_step.produces is not None else "",
                canonical_variant_ids=bound_step.canonical_variant_ids,
                match_variant_ids=bound_step.match_variant_ids,
            )
        )

    return tuple(parsed_steps)
