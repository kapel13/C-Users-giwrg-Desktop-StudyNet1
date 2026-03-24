"""First multi-step submission matcher for prototype_v2."""

from __future__ import annotations

from prototype_v2.path_discovery.domain.path import Path
from prototype_v2.path_discovery.domain.path_tree import PathTree
from prototype_v2.shared_kernel.contracts.exercise_context import ExerciseContext
from prototype_v2.shared_kernel.contracts.match_result import MatchResult, StepMatchFeedback
from prototype_v2.student_input_parser.application.dto import ParsedPhysicsStep
from prototype_v2.student_input_parser.application.use_cases.parse_submission import (
    parse_submission,
)
from prototype_v2.submission_evaluation.engine.trace_analysis import (
    EffectiveTraceStep,
    SubmissionTraceAnalysis,
    analyze_submission_trace,
)
from prototype_v2.subject_modules.physics.engine.target_resolution import (
    resolve_variant_target,
)


def _expanded_variant_ids(parsed_steps: tuple[EffectiveTraceStep, ...]) -> tuple[str, ...]:
    """Flatten parsed student steps into canonical variant ids."""

    expanded: list[str] = []
    for step in parsed_steps:
        expanded.extend(
            step.effective_canonical_variant_ids
            or ((step.effective_variant_id,) if step.effective_variant_id else tuple())
        )
    return tuple(expanded)


def _path_variant_ids(path: Path) -> tuple[str, ...]:
    """Return the canonical variant id sequence for a teacher path."""

    return tuple(step.variant_id for step in path.steps)


def _prefix_match_length(left: tuple[str, ...], right: tuple[str, ...]) -> int:
    """Return the contiguous shared prefix length between two variant sequences."""

    count = 0
    for left_id, right_id in zip(left, right):
        if left_id != right_id:
            break
        count += 1
    return count


def _teacher_variant_match(
    step: EffectiveTraceStep,
    teacher_ids: tuple[str, ...],
    teacher_cursor: int,
) -> tuple[str, ...] | None:
    """Return the matching teacher span for one parsed step at one cursor."""

    parsed_step = step.step

    if step.effective_match_variant_ids and teacher_cursor < len(teacher_ids):
        canonical_prefix = step.effective_canonical_variant_ids
        expected_prefix = teacher_ids[teacher_cursor : teacher_cursor + len(canonical_prefix)]
        if canonical_prefix and expected_prefix != canonical_prefix:
            return None

        teacher_match_index = teacher_cursor + len(canonical_prefix)
        if teacher_match_index >= len(teacher_ids):
            return None

        teacher_id = teacher_ids[teacher_match_index]
        if teacher_id in step.effective_match_variant_ids:
            return canonical_prefix + (teacher_id,)

    canonical_ids = step.effective_canonical_variant_ids or (
        (step.effective_variant_id,)
        if step.effective_variant_id and not step.effective_match_variant_ids
        else tuple()
    )
    if canonical_ids:
        expected_slice = teacher_ids[teacher_cursor : teacher_cursor + len(canonical_ids)]
        if canonical_ids == expected_slice:
            return expected_slice

    return None


def _matched_teacher_prefix_length(
    parsed_steps: tuple[EffectiveTraceStep, ...],
    teacher_ids: tuple[str, ...],
) -> tuple[int, bool]:
    """Return consumed teacher length and whether all parsed steps matched."""

    teacher_cursor = 0
    for step in parsed_steps:
        matched_teacher_ids = _teacher_variant_match(step, teacher_ids, teacher_cursor)
        if matched_teacher_ids is None:
            return teacher_cursor, False
        teacher_cursor += len(matched_teacher_ids)
    return teacher_cursor, True


def _best_matching_path(
    parsed_steps: tuple[EffectiveTraceStep, ...],
    path_tree: PathTree,
    *,
    prefix: bool,
) -> Path | None:
    """Return the best deterministic teacher path for exact/prefix matching."""

    candidates: list[tuple[int, int, str, Path]] = []

    for path in path_tree.paths:
        teacher_ids = _path_variant_ids(path)
        matched_length, all_steps_matched = _matched_teacher_prefix_length(parsed_steps, teacher_ids)
        if prefix:
            if all_steps_matched and matched_length < len(teacher_ids):
                remaining = len(teacher_ids) - matched_length
                candidates.append((remaining, len(teacher_ids), path.signature, path))
        else:
            if all_steps_matched and matched_length == len(teacher_ids):
                candidates.append((0, len(teacher_ids), path.signature, path))

    if not candidates:
        return None

    return sorted(candidates, key=lambda item: (item[0], item[1], item[2]))[0][3]


def _best_reference_path(
    parsed_steps: tuple[EffectiveTraceStep, ...],
    path_tree: PathTree,
) -> Path | None:
    """Return the best teacher path to align against, even on mismatch."""

    exact = _best_matching_path(parsed_steps, path_tree, prefix=False)
    if exact is not None:
        return exact

    prefix = _best_matching_path(parsed_steps, path_tree, prefix=True)
    if prefix is not None:
        return prefix

    if not path_tree.paths:
        return None

    scored: list[tuple[int, int, str, Path]] = []
    for path in path_tree.paths:
        teacher_ids = _path_variant_ids(path)
        prefix_len, _ = _matched_teacher_prefix_length(parsed_steps, teacher_ids)
        scored.append((-prefix_len, len(teacher_ids), path.signature, path))

    return sorted(scored, key=lambda item: (item[0], item[1], item[2]))[0][3]


def _build_step_feedback(
    parsed_steps: tuple[ParsedPhysicsStep, ...],
    trace: SubmissionTraceAnalysis,
    context: ExerciseContext,
    reference_path: Path | None,
) -> tuple[StepMatchFeedback, ...]:
    """Build line-by-line feedback against the chosen reference path."""

    teacher_ids = _path_variant_ids(reference_path) if reference_path is not None else tuple()
    teacher_cursor = 0
    feedback_items: list[StepMatchFeedback] = []
    divergence_seen = False
    analyzed_by_index = {
        analyzed.step.index: analyzed
        for analyzed in trace.anchor_steps
    }
    support_links = {
        linked.index: linked.linked_to_step_index
        for linked in trace.supporting_lines
    }

    for step in parsed_steps:
        analyzed = analyzed_by_index.get(step.index)
        if analyzed is None and step.index in support_links:
            feedback_items.append(
                StepMatchFeedback(
                    index=step.index,
                    raw_text=step.raw_text,
                    recognized=step.recognized,
                    status="after_divergence" if divergence_seen else "supporting",
                    recognition_mode=step.recognition_mode,
                    recognition_issue_code=step.recognition_issue_code,
                    interpreted_text=step.interpreted_text,
                    surface_id=step.surface_id,
                    variant_id=step.variant_id,
                    family=step.family,
                    produces=step.produces,
                    canonical_variant_ids=step.canonical_variant_ids,
                    match_variant_ids=step.match_variant_ids,
                    linked_to_step_index=support_links[step.index],
                )
            )
            continue

        canonical_ids = step.canonical_variant_ids or ((step.variant_id,) if step.recognized else tuple())
        effective_ids = (
            analyzed.effective_canonical_variant_ids
            if analyzed is not None
            else canonical_ids
        )

        if not step.recognized:
            feedback_items.append(
                StepMatchFeedback(
                    index=step.index,
                    raw_text=step.raw_text,
                    recognized=False,
                    status="unrecognized",
                    recognition_issue_code=step.recognition_issue_code,
                )
            )
            divergence_seen = True
            continue

        if divergence_seen:
            feedback_items.append(
                StepMatchFeedback(
                    index=step.index,
                    raw_text=step.raw_text,
                    recognized=True,
                    status="after_divergence",
                    recognition_mode=step.recognition_mode,
                    recognition_issue_code=step.recognition_issue_code,
                    interpreted_text=step.interpreted_text,
                    surface_id=step.surface_id,
                    variant_id=step.variant_id,
                    family=step.family,
                    produces=step.produces,
                    canonical_variant_ids=canonical_ids,
                    match_variant_ids=step.match_variant_ids,
                    effective_variant_id=analyzed.effective_variant_id if analyzed is not None else step.variant_id,
                    effective_produces=analyzed.effective_produces if analyzed is not None else step.produces,
                    effective_canonical_variant_ids=effective_ids,
                    effective_match_variant_ids=analyzed.effective_match_variant_ids if analyzed is not None else step.match_variant_ids,
                )
            )
            continue

        matched_teacher_ids = _teacher_variant_match(analyzed or _default_effective_trace_step(step), teacher_ids, teacher_cursor)
        if matched_teacher_ids is not None:
            span_start = teacher_cursor
            span_end = teacher_cursor + len(matched_teacher_ids) - 1
            effective_variant_id = analyzed.effective_variant_id if analyzed is not None else step.variant_id
            effective_produces = analyzed.effective_produces if analyzed is not None else step.produces
            effective_canonical_ids = effective_ids
            effective_match_variant_ids = (
                analyzed.effective_match_variant_ids if analyzed is not None else step.match_variant_ids
            )

            if step.match_variant_ids:
                resolved_teacher = resolve_variant_target(context, matched_teacher_ids[-1])
                if resolved_teacher is not None:
                    effective_variant_id = resolved_teacher.variant_id
                    effective_produces = resolved_teacher.produces
                    effective_canonical_ids = matched_teacher_ids
                    effective_match_variant_ids = ()

            feedback_items.append(
                StepMatchFeedback(
                    index=step.index,
                    raw_text=step.raw_text,
                    recognized=True,
                    status="matched",
                    recognition_mode=step.recognition_mode,
                    recognition_issue_code=step.recognition_issue_code,
                    interpreted_text=step.interpreted_text,
                    surface_id=step.surface_id,
                    variant_id=step.variant_id,
                    family=step.family,
                    produces=step.produces,
                    canonical_variant_ids=canonical_ids,
                    match_variant_ids=step.match_variant_ids,
                    effective_variant_id=effective_variant_id,
                    effective_produces=effective_produces,
                    effective_canonical_variant_ids=effective_canonical_ids,
                    effective_match_variant_ids=effective_match_variant_ids,
                    teacher_variant_ids=matched_teacher_ids,
                    teacher_span_start=span_start,
                    teacher_span_end=span_end,
                )
            )
            teacher_cursor += len(matched_teacher_ids)
            continue

        feedback_items.append(
            StepMatchFeedback(
                index=step.index,
                raw_text=step.raw_text,
                recognized=True,
                status="diverged",
                recognition_mode=step.recognition_mode,
                recognition_issue_code=step.recognition_issue_code,
                interpreted_text=step.interpreted_text,
                surface_id=step.surface_id,
                variant_id=step.variant_id,
                family=step.family,
                produces=step.produces,
                canonical_variant_ids=canonical_ids,
                match_variant_ids=step.match_variant_ids,
                effective_variant_id=analyzed.effective_variant_id if analyzed is not None else step.variant_id,
                effective_produces=analyzed.effective_produces if analyzed is not None else step.produces,
                effective_canonical_variant_ids=effective_ids,
                effective_match_variant_ids=analyzed.effective_match_variant_ids if analyzed is not None else step.match_variant_ids,
                teacher_variant_ids=teacher_ids[teacher_cursor : teacher_cursor + max(len(effective_ids), 1)],
            )
        )
        divergence_seen = True

    return tuple(feedback_items)


def _default_effective_trace_step(step: ParsedPhysicsStep) -> EffectiveTraceStep:
    canonical_ids = (
        step.canonical_variant_ids
        if step.match_variant_ids
        else step.canonical_variant_ids or ((step.variant_id,) if step.variant_id else tuple())
    )
    return EffectiveTraceStep(
        step=step,
        effective_variant_id=step.variant_id,
        effective_produces=step.produces,
        effective_canonical_variant_ids=canonical_ids,
        effective_match_variant_ids=step.match_variant_ids,
    )


def match_submission_to_path_tree(
    submission_text: str,
    context: ExerciseContext,
    path_tree: PathTree,
    *,
    enable_llm_fallback: bool = False,
) -> MatchResult:
    """Match a small student submission against discovered teacher paths."""

    parsed_steps = parse_submission(
        submission_text,
        context,
        enable_llm_fallback=enable_llm_fallback,
    )
    trace = analyze_submission_trace(parsed_steps, context)
    support_indexes = {linked.index for linked in trace.supporting_lines}
    unrecognized = tuple(
        step.index for step in parsed_steps
        if not step.recognized and step.index not in support_indexes
    )
    expanded_ids = _expanded_variant_ids(trace.anchor_steps)
    reference_path = _best_reference_path(trace.anchor_steps, path_tree)
    step_feedback = _build_step_feedback(parsed_steps, trace, context, reference_path)
    matched_prefix_length = sum(
        len(step.teacher_variant_ids)
        for step in step_feedback
        if step.status == "matched"
    )
    first_problematic = next(
        (step.index for step in step_feedback if step.status in {"diverged", "unrecognized"}),
        None,
    )
    reference_signature = reference_path.signature if reference_path is not None else ""

    if unrecognized:
        return MatchResult(
            match_kind="unrecognized",
            matched=False,
            expanded_variant_ids=expanded_ids,
            reference_path_signature=reference_signature,
            matched_canonical_prefix_length=matched_prefix_length,
            first_problematic_step_index=first_problematic,
            unrecognized_step_indexes=unrecognized,
            step_feedback=step_feedback,
        )

    exact_path = _best_matching_path(trace.anchor_steps, path_tree, prefix=False)
    if exact_path is not None:
        return MatchResult(
            match_kind="exact",
            matched=True,
            expanded_variant_ids=expanded_ids,
            matched_path_signature=exact_path.signature,
            reference_path_signature=reference_signature,
            matched_canonical_prefix_length=matched_prefix_length,
            first_problematic_step_index=first_problematic,
            step_feedback=step_feedback,
        )

    prefix_path = _best_matching_path(trace.anchor_steps, path_tree, prefix=True)
    if prefix_path is not None:
        return MatchResult(
            match_kind="prefix",
            matched=True,
            expanded_variant_ids=expanded_ids,
            matched_path_signature=prefix_path.signature,
            reference_path_signature=reference_signature,
            matched_canonical_prefix_length=matched_prefix_length,
            first_problematic_step_index=first_problematic,
            step_feedback=step_feedback,
        )

    return MatchResult(
        match_kind="no_match",
        matched=False,
        expanded_variant_ids=expanded_ids,
        reference_path_signature=reference_signature,
        matched_canonical_prefix_length=matched_prefix_length,
        first_problematic_step_index=first_problematic,
        step_feedback=step_feedback,
    )
