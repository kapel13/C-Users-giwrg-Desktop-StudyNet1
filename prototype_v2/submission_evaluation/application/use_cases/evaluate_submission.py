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


def _is_relation_match(step: StepMatchFeedback) -> bool:
    return step.status == "matched" and bool(step.match_variant_ids)


def _is_composed_match(step: StepMatchFeedback) -> bool:
    return step.status == "matched" and not step.match_variant_ids and len(step.teacher_variant_ids) > 1


def _has_effective_target_shift(step: StepMatchFeedback) -> bool:
    return (
        step.status == "matched"
        and bool(step.effective_variant_id)
        and step.effective_variant_id != step.variant_id
    )


def _line_message(step: StepMatchFeedback) -> str:
    label = _line_label(step.index)

    if step.status == "matched":
        if _has_effective_target_shift(step):
            return f"Η {label} είναι σωστή και τελικά χρησιμοποιήθηκε για να βρεθεί άλλο ζητούμενο της ίδιας σχέσης."
        if _is_relation_match(step):
            return f"Η {label} είναι σωστή ως αλγεβρικά ισοδύναμη μορφή."
        if _is_composed_match(step):
            return f"Η {label} είναι σωστή και συμπυκνώνει περισσότερα από ένα βήματα."
        return f"Η {label} ταιριάζει με σωστό βήμα."
    if step.status == "diverged":
        return f"Η {label} αναγνωρίστηκε, αλλά αποκλίνει από το αναμενόμενο μονοπάτι εδώ."
    if step.status == "after_divergence":
        return f"Η {label} δεν αξιολογήθηκε περαιτέρω επειδή έχει ήδη προηγηθεί απόκλιση."
    if step.status == "supporting":
        linked_label = _line_label(step.linked_to_step_index) if step.linked_to_step_index is not None else "σχετικής γραμμής"
        return f"Η {label} αξιοποιήθηκε ως ενδιάμεσο βήμα που στηρίζει την {linked_label}."
    if step.status == "unrecognized":
        return f"Η {label} δεν αναγνωρίστηκε ακόμη."

    return f"Η {label} έχει άγνωστη κατάσταση αξιολόγησης."


def _problem_suffix(result: MatchResult) -> str:
    if result.first_problematic_step_index is None:
        return ""
    return f" Το πρώτο πρόβλημα εμφανίζεται στη {_line_label(result.first_problematic_step_index)}."


def _summary_message(result: MatchResult) -> str:
    relation_lines = sum(1 for step in result.step_feedback if _is_relation_match(step))
    composed_lines = sum(1 for step in result.step_feedback if _is_composed_match(step))
    target_shift_lines = sum(1 for step in result.step_feedback if _has_effective_target_shift(step))

    if result.match_kind == "exact":
        if relation_lines or composed_lines or target_shift_lines:
            return (
                "Η λύση ταιριάζει πλήρως με έγκυρο μονοπάτι. "
                "Αναγνωρίστηκαν σωστά και ισοδύναμες, συμπτυγμένες ή block-level ερμηνευμένες γραφές."
            )
        return "Η λύση ταιριάζει πλήρως με έγκυρο μονοπάτι."
    if result.match_kind == "prefix":
        return "Η λύση είναι σωστή μέχρι εδώ, αλλά δεν έχει ολοκληρωθεί ακόμη."
    if result.match_kind == "unrecognized":
        return (
            "Υπάρχουν γραμμές που δεν αναγνωρίστηκαν, οπότε η αξιολόγηση είναι μερική."
            f"{_problem_suffix(result)}"
        )
    if result.match_kind == "no_match":
        return (
            "Η λύση αποκλίνει από τα έγκυρα μονοπάτια επίλυσης."
            f"{_problem_suffix(result)}"
        )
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
