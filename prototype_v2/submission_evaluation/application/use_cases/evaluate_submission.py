"""Application use case for human-facing submission evaluation."""

from __future__ import annotations

import re

from prototype_v2.path_discovery.domain.path_tree import PathTree
from prototype_v2.shared_kernel.contracts.exercise_context import ExerciseContext
from prototype_v2.shared_kernel.contracts.match_result import MatchResult, StepMatchFeedback
from prototype_v2.submission_evaluation.application.dto import (
    HumanFeedbackLine,
    SubmissionEvaluationFeedback,
    TraceFeedbackBlock,
    TraceSupportLine,
)
from prototype_v2.submission_evaluation.application.use_cases.match_submission_to_path_tree import (
    match_submission_to_path_tree,
)

_ISOLATED_TOKEN_RE = re.compile(r"^[a-z_][a-z0-9_]*$")
_NUMERIC_LITERAL_RE = re.compile(r"^-?\d+(?:\.\d+)?$")
_CONTRACT_VERSION = "submission_evaluation.v1"


def _line_label(index: int) -> str:
    return f"{index}η γραμμή"


def _is_relation_match(step: StepMatchFeedback) -> bool:
    return step.status == "matched" and bool(step.match_variant_ids)


def _is_composed_match(step: StepMatchFeedback) -> bool:
    return step.status == "matched" and not step.match_variant_ids and len(step.teacher_variant_ids) > 1


def _is_anchor_step(step: StepMatchFeedback) -> bool:
    return step.status in {"matched", "diverged", "after_divergence"}


def _has_effective_target_shift(step: StepMatchFeedback) -> bool:
    return (
        step.status == "matched"
        and not _is_relation_match(step)
        and bool(step.effective_variant_id)
        and step.effective_variant_id != step.variant_id
    )


def _target_phrase(target: str) -> str:
    if not target:
        return "το αντίστοιχο ζητούμενο"

    quantity = target.split("_", 1)[0]
    labels = {
        "vx": "την οριζόντια ταχύτητα",
        "vy": "την κατακόρυφη ταχύτητα",
        "vm": "το μέτρο της ταχύτητας",
        "ax": "την οριζόντια επιτάχυνση",
        "ay": "την κατακόρυφη επιτάχυνση",
        "dx": "τη μετατόπιση στον άξονα x",
        "dy": "τη μετατόπιση στον άξονα y",
        "dt": "τον χρόνο",
        "fnx": "τη συνισταμένη δύναμη στον άξονα x",
        "fny": "τη συνισταμένη δύναμη στον άξονα y",
        "f": "την τριβή",
        "n": "την κάθετη αντίδραση",
        "w": "το βάρος",
        "mu": "τον συντελεστή τριβής",
        "y": "τη θέση στον άξονα y",
        "x": "τη θέση στον άξονα x",
    }
    return labels.get(quantity, f"το {target}")


def _family_label(family: str) -> str:
    labels = {
        "kinematics.velocity_x": "οριζόντιας κινηματικής ταχύτητας",
        "kinematics.displacement_x": "οριζόντιας κινηματικής μετατόπισης",
        "kinematics.average_velocity_x": "μέσης οριζόντιας ταχύτητας",
        "projectile.velocity_update_y": "κατακόρυφης μεταβολής ταχύτητας",
        "projectile.displacement_update_y": "κατακόρυφης μετατόπισης βολής",
        "projectile.decomposition_vertical_launch": "κατακόρυφης ανάλυσης της αρχικής ταχύτητας",
        "projectile.magnitude_composition": "σύνθεσης του μέτρου της ταχύτητας",
        "projectile.angle_from_components": "εύρεσης της γωνίας από τις συνιστώσες της ταχύτητας",
    }
    if not family:
        return "σχετικής φυσικής οικογένειας"
    return labels.get(family, family)


def _block_kind(anchor: StepMatchFeedback) -> str:
    if anchor.status == "diverged":
        return "diverged"
    if anchor.status == "after_divergence":
        return "after_divergence"
    if _is_relation_match(anchor):
        return "relation"
    if _is_composed_match(anchor):
        return "composed"
    if _has_effective_target_shift(anchor):
        return "target_shift"
    return "direct"


def _support_outcome_code(role: str) -> str:
    mapping = {
        "solve_trail": "supporting_solve_trail",
        "result_expression": "supporting_result_expression",
        "result_numeric": "supporting_result_numeric",
    }
    return mapping.get(role, "supporting_other")


def _line_outcome_code(
    step: StepMatchFeedback,
    support_role_by_index: dict[int, str],
    anchor_outcome_by_index: dict[int, str],
) -> str:
    anchor_outcome = anchor_outcome_by_index.get(step.index)
    if step.status == "matched":
        if anchor_outcome is not None:
            return anchor_outcome
        if _is_relation_match(step):
            return "correct_equivalent"
        if _is_composed_match(step):
            return "correct_composed"
        if _has_effective_target_shift(step):
            return "correct_retargeted"
        return "correct_direct"
    if step.status == "diverged":
        if anchor_outcome is not None:
            return anchor_outcome
        return "recognized_diverged"
    if step.status == "after_divergence":
        linked_role = support_role_by_index.get(step.index)
        if linked_role is not None:
            return _support_outcome_code(linked_role)
        return "skipped_after_divergence"
    if step.status == "supporting":
        linked_role = support_role_by_index.get(step.index)
        if linked_role is not None:
            return _support_outcome_code(linked_role)
        return "supporting_other"
    if step.status == "unrecognized":
        return "unrecognized"
    return "unknown"


def _block_outcome_code(
    anchor: StepMatchFeedback,
    supporting_lines: tuple[StepMatchFeedback, ...],
) -> str:
    if anchor.status == "matched":
        if _is_relation_match(anchor):
            return "correct_equivalent"
        if _is_composed_match(anchor):
            return "correct_composed"
        if _has_effective_target_shift(anchor):
            return "correct_retargeted"
        if supporting_lines:
            return "correct_direct_with_trail"
        return "correct_direct"
    if anchor.status == "diverged":
        return "recognized_incomplete" if supporting_lines else "recognized_diverged"
    if anchor.status == "after_divergence":
        return "skipped_after_divergence"
    return "unknown"


def _evaluation_outcome_code(result: MatchResult) -> str:
    if result.match_kind == "exact":
        return "correct_complete"
    if result.match_kind == "prefix":
        return "correct_incomplete"
    if result.match_kind == "unrecognized":
        return "contains_unrecognized"
    if result.match_kind == "no_match":
        return "contains_divergence"
    return "unknown"


def _target_aliases(target: str) -> tuple[str, ...]:
    quantity = target.split("_", 1)[0] if target else ""
    aliases = {
        "vx": ("vx", "v"),
        "vy": ("vy", "v"),
        "vm": ("vm", "v"),
        "ax": ("ax", "a"),
        "ay": ("ay", "a"),
        "dx": ("dx",),
        "dy": ("dy",),
        "dt": ("dt", "t"),
        "x": ("x",),
        "y": ("y",),
        "f": ("f",),
        "n": ("n",),
        "w": ("w",),
        "mu": ("mu",),
    }
    return aliases.get(quantity, (quantity,)) if quantity else tuple()


def _extract_isolated_alias(line: str) -> tuple[str, str] | None:
    if line.count("=") != 1:
        return None

    left, right = (part.strip().lower() for part in line.split("=", 1))
    left_isolated = _ISOLATED_TOKEN_RE.fullmatch(left) is not None
    right_isolated = _ISOLATED_TOKEN_RE.fullmatch(right) is not None
    if left_isolated == right_isolated:
        return None
    if left_isolated:
        return left, right
    return right, left


def _classify_support_role(
    anchor: StepMatchFeedback,
    support: StepMatchFeedback,
) -> str:
    if support.recognized:
        if support.produces and support.produces == anchor.effective_produces:
            return "result_expression"
        return "solve_trail"

    isolated = _extract_isolated_alias(support.raw_text)
    if isolated is None:
        return "solve_trail"

    alias, expression = isolated
    if alias not in _target_aliases(anchor.effective_produces):
        return "solve_trail"
    if _NUMERIC_LITERAL_RE.fullmatch(expression):
        return "result_numeric"
    return "result_expression"


def _line_message(step: StepMatchFeedback) -> str:
    label = _line_label(step.index)

    if step.status == "matched":
        if _is_relation_match(step):
            return f"Η {label} είναι σωστή ως αλγεβρικά ισοδύναμη μορφή."
        if _is_composed_match(step):
            return f"Η {label} είναι σωστή και συμπυκνώνει περισσότερα από ένα βήματα."
        if _has_effective_target_shift(step):
            return f"Η {label} είναι σωστή και τελικά χρησιμοποιήθηκε για να βρεθεί άλλο ζητούμενο της ίδιας σχέσης."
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


def _block_summary(
    anchor: StepMatchFeedback,
    supporting_lines: tuple[StepMatchFeedback, ...],
) -> str:
    family_label = _family_label(anchor.family)
    base_target = _target_phrase(anchor.produces)
    effective_target = _target_phrase(anchor.effective_produces)
    support_roles = tuple(_classify_support_role(anchor, line) for line in supporting_lines)
    has_solve_trail = any(role == "solve_trail" for role in support_roles)
    has_result_expression = any(role == "result_expression" for role in support_roles)
    has_result_numeric = any(role == "result_numeric" for role in support_roles)

    if anchor.status == "matched":
        if _is_relation_match(anchor):
            return (
                f"Η γραμμή αναγνωρίστηκε ως αλγεβρικά ισοδύναμη μορφή της οικογένειας {family_label} "
                f"με στόχο {effective_target}."
            )
        if _is_composed_match(anchor):
            return (
                f"Η γραμμή συμπυκνώνει περισσότερα canonical βήματα της οικογένειας {family_label} "
                f"και οδηγεί σε {effective_target}."
            )
        if _has_effective_target_shift(anchor):
            if supporting_lines:
                tail_phrase = "μέσα από το block"
                if has_solve_trail and has_result_numeric:
                    tail_phrase = "μέσα από ενδιάμεσα βήματα επίλυσης και τελική αριθμητική γραμμή"
                elif has_solve_trail and has_result_expression:
                    tail_phrase = "μέσα από ενδιάμεσα βήματα επίλυσης και τελική λυμένη μορφή"
                elif has_result_numeric:
                    tail_phrase = "μέσα από τελική αριθμητική γραμμή"
                elif has_result_expression:
                    tail_phrase = "μέσα από τελική λυμένη μορφή"
                return (
                    f"Η βασική σχέση της οικογένειας {family_label} γράφτηκε αρχικά για {base_target}, "
                    f"αλλά {tail_phrase} φαίνεται ότι χρησιμοποιήθηκε τελικά για να βρεθεί {effective_target}."
                )
            return (
                f"Η βασική σχέση της οικογένειας {family_label} ερμηνεύτηκε τελικά ως βήμα για {effective_target}."
            )
        if supporting_lines:
            if has_solve_trail and has_result_numeric:
                return (
                    f"Η βασική σχέση της οικογένειας {family_label} εφαρμόστηκε για {effective_target}, "
                    "στηρίχθηκε από ενδιάμεσα βήματα επίλυσης και ολοκληρώθηκε με τελική αριθμητική γραμμή."
                )
            if has_solve_trail and has_result_expression:
                return (
                    f"Η βασική σχέση της οικογένειας {family_label} εφαρμόστηκε για {effective_target} "
                    "μέσα από ενδιάμεσα βήματα επίλυσης και κατέληξε σε τελική λυμένη μορφή."
                )
            if has_result_numeric:
                return (
                    f"Η βασική σχέση της οικογένειας {family_label} εφαρμόστηκε για {effective_target} "
                    "και ολοκληρώθηκε με τελική αριθμητική γραμμή."
                )
            return (
                f"Η βασική σχέση της οικογένειας {family_label} εφαρμόστηκε για {effective_target} "
                f"και στηρίχθηκε από ενδιάμεσα βήματα."
            )
        return (
            f"Η βασική σχέση της οικογένειας {family_label} εφαρμόστηκε άμεσα για {effective_target}."
        )

    if anchor.status == "diverged":
        if supporting_lines:
            if has_solve_trail or has_result_expression or has_result_numeric:
                return (
                    f"Η σχέση της οικογένειας {family_label} αναγνωρίστηκε και ακολουθούν ενδιάμεσα βήματα επίλυσης, "
                    "αλλά το block δεν ολοκληρώνεται ακόμη σε τελικό αποτέλεσμα που να ταιριάζει με το αναμενόμενο μονοπάτι."
                )
        return (
            f"Η γραμμή αναγνωρίστηκε ως σχέση της οικογένειας {family_label}, "
            f"αλλά το block δεν ταίριαξε με το αναμενόμενο μονοπάτι."
        )

    return (
        f"Η γραμμή ανήκει στην οικογένεια {family_label}, "
        "αλλά δεν αξιολογήθηκε περαιτέρω επειδή είχε προηγηθεί απόκλιση."
    )


def _build_trace_blocks(result: MatchResult) -> tuple[TraceFeedbackBlock, ...]:
    support_by_anchor: dict[int, list[StepMatchFeedback]] = {}
    for step in result.step_feedback:
        if step.linked_to_step_index is not None:
            support_by_anchor.setdefault(step.linked_to_step_index, []).append(step)

    blocks: list[TraceFeedbackBlock] = []
    for step in result.step_feedback:
        if step.linked_to_step_index is not None:
            continue
        if not _is_anchor_step(step):
            continue

        supporting_lines = tuple(support_by_anchor.get(step.index, ()))
        structured_support = tuple(
            TraceSupportLine(
                index=item.index,
                raw_text=item.raw_text,
                role=_classify_support_role(step, item),
                outcome_code=_support_outcome_code(_classify_support_role(step, item)),
            )
            for item in supporting_lines
        )
        solve_trail_lines = tuple(
            item for item in structured_support if item.role == "solve_trail"
        )
        result_line = next(
            (item for item in reversed(structured_support) if item.role in {"result_expression", "result_numeric"}),
            None,
        )
        blocks.append(
            TraceFeedbackBlock(
                anchor_index=step.index,
                anchor_raw_text=step.raw_text,
                status=step.status,
                kind=_block_kind(step),
                outcome_code=_block_outcome_code(step, supporting_lines),
                family=step.family,
                base_variant_id=step.variant_id,
                base_produces=step.produces,
                effective_variant_id=step.effective_variant_id or step.variant_id,
                effective_produces=step.effective_produces or step.produces,
                summary=_block_summary(step, supporting_lines),
                solve_trail_lines=solve_trail_lines,
                result_line=result_line,
                supporting_lines=structured_support,
            )
        )

    return tuple(blocks)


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
    *,
    enable_llm_fallback: bool = False,
) -> SubmissionEvaluationFeedback:
    """Evaluate a submission and return first human-facing feedback wording."""

    match_result = match_submission_to_path_tree(
        submission_text,
        context,
        path_tree,
        enable_llm_fallback=enable_llm_fallback,
    )
    trace_blocks = _build_trace_blocks(match_result)
    support_role_by_index = {
        support.index: support.role
        for block in trace_blocks
        for support in block.supporting_lines
    }
    anchor_outcome_by_index = {
        block.anchor_index: block.outcome_code
        for block in trace_blocks
    }
    line_feedback = tuple(
        HumanFeedbackLine(
            index=step.index,
            status=step.status,
            outcome_code=_line_outcome_code(step, support_role_by_index, anchor_outcome_by_index),
            message=_line_message(step),
            raw_text=step.raw_text,
            recognition_mode=step.recognition_mode,
            recognition_issue_code=step.recognition_issue_code,
            interpreted_text=step.interpreted_text,
        )
        for step in match_result.step_feedback
    )

    return SubmissionEvaluationFeedback(
        contract_version=_CONTRACT_VERSION,
        match_kind=match_result.match_kind,
        outcome_code=_evaluation_outcome_code(match_result),
        matched=match_result.matched,
        summary=_summary_message(match_result),
        line_feedback=line_feedback,
        trace_blocks=trace_blocks,
        matched_path_signature=match_result.matched_path_signature,
        reference_path_signature=match_result.reference_path_signature,
        first_problematic_step_index=match_result.first_problematic_step_index,
    )
