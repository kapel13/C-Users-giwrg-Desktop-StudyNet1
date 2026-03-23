"""Application use case for human-facing submission evaluation."""

from __future__ import annotations

from prototype_v2.path_discovery.domain.path_tree import PathTree
from prototype_v2.shared_kernel.contracts.exercise_context import ExerciseContext
from prototype_v2.shared_kernel.contracts.match_result import MatchResult, StepMatchFeedback
from prototype_v2.submission_evaluation.application.dto import (
    HumanFeedbackLine,
    SubmissionEvaluationFeedback,
)
from prototype_v2.submission_evaluation.application.use_cases.match_submission_to_path_tree import (
    match_submission_to_path_tree,
)


def _line_label(index: int) -> str:
    return f"{index}η γραμμή"


def _line_message(step: StepMatchFeedback) -> str:
    label = _line_label(step.index)

    if step.status == "matched":
        return f"Η {label} ταιριάζει με σωστό βήμα."
    if step.status == "diverged":
        return f"Η {label} αποκλίνει από το αναμενόμενο μονοπάτι εδώ."
    if step.status == "after_divergence":
        return f"Η {label} δεν αξιολογήθηκε περαιτέρω επειδή έχει ήδη προηγηθεί απόκλιση."
    if step.status == "unrecognized":
        return f"Η {label} δεν αναγνωρίστηκε ακόμη."

    return f"Η {label} έχει άγνωστη κατάσταση αξιολόγησης."


def _summary_message(result: MatchResult) -> str:
    if result.match_kind == "exact":
        return "Η λύση ταιριάζει πλήρως με ένα έγκυρο μονοπάτι."
    if result.match_kind == "prefix":
        return "Η λύση είναι σωστή μέχρι εδώ, αλλά δεν έχει ολοκληρωθεί ακόμη."
    if result.match_kind == "unrecognized":
        return "Υπάρχουν γραμμές που δεν αναγνωρίστηκαν, οπότε η αξιολόγηση είναι μερική."
    if result.match_kind == "no_match":
        return "Η λύση αποκλίνει από τα έγκυρα μονοπάτια επίλυσης."
    return "Η αξιολόγηση ολοκληρώθηκε."


def evaluate_submission(
    submission_text: str,
    context: ExerciseContext,
    path_tree: PathTree,
) -> SubmissionEvaluationFeedback:
    """Evaluate a submission and return first human-facing feedback wording."""

    match_result = match_submission_to_path_tree(submission_text, context, path_tree)
    line_feedback = tuple(
        HumanFeedbackLine(
            index=step.index,
            status=step.status,
            message=_line_message(step),
            raw_text=step.raw_text,
        )
        for step in match_result.step_feedback
    )

    return SubmissionEvaluationFeedback(
        match_kind=match_result.match_kind,
        matched=match_result.matched,
        summary=_summary_message(match_result),
        line_feedback=line_feedback,
        matched_path_signature=match_result.matched_path_signature,
        reference_path_signature=match_result.reference_path_signature,
        first_problematic_step_index=match_result.first_problematic_step_index,
    )
