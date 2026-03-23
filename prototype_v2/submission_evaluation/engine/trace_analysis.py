"""Trace-level base/effective interpretation for matched student steps."""

from __future__ import annotations

from dataclasses import dataclass, field
import re

from prototype_v2.shared_kernel.contracts.exercise_context import ExerciseContext
from prototype_v2.student_input_parser.application.dto import ParsedPhysicsStep
from prototype_v2.subject_modules.physics.engine.target_resolution import (
    FamilyTargetResolution,
    family_target_resolutions,
    resolve_family_target_alias,
    resolve_variant_target,
)

_ISOLATED_TOKEN_RE = re.compile(r"^[a-z_][a-z0-9_]*$")
_SYMBOL_TOKEN_RE = re.compile(r"[a-z_][a-z0-9_]*")
_NUMERIC_LITERAL_RE = re.compile(r"^-?\d+(?:\.\d+)?$")


@dataclass(frozen=True)
class EffectiveTraceStep:
    """One recognized parser step plus its effective target interpretation."""

    step: ParsedPhysicsStep
    effective_variant_id: str
    effective_produces: str
    effective_canonical_variant_ids: tuple[str, ...]
    effective_match_variant_ids: tuple[str, ...]
    supporting_step_indexes: tuple[int, ...] = field(default_factory=tuple)
    notes: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class SupportingTraceLine:
    """One non-formula line linked to the formula block it supports."""

    index: int
    linked_to_step_index: int


@dataclass(frozen=True)
class SubmissionTraceAnalysis:
    """Trace-level interpretation of the parsed submission."""

    anchor_steps: tuple[EffectiveTraceStep, ...]
    supporting_lines: tuple[SupportingTraceLine, ...]


def _canonical_prefix(step: ParsedPhysicsStep) -> tuple[str, ...]:
    if step.match_variant_ids:
        return step.canonical_variant_ids
    if step.variant_id and step.canonical_variant_ids and step.canonical_variant_ids[-1] == step.variant_id:
        return step.canonical_variant_ids[:-1]
    return step.canonical_variant_ids


def _default_effective_step(step: ParsedPhysicsStep) -> EffectiveTraceStep:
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


_RELATION_LIKE_SURFACES = {
    "surface_kin_vel_update_x",
    "surface_scalar_kin_vel_update_x",
    "surface_kin_disp_update_x",
    "surface_proj_vel_update_y_with_ay",
    "surface_proj_vel_update_y_with_g",
    "surface_proj_vel_update_scalar_vertical_with_ay",
    "surface_proj_vel_update_scalar_vertical_with_g",
    "surface_proj_disp_update_y_with_ay",
    "surface_proj_disp_update_y_with_g",
    "surface_proj_disp_update_scalar_vertical_with_g",
}


def _extract_isolated_alias(line: str) -> tuple[str, str] | None:
    if line.count("=") != 1:
        return None

    left, right = (part.strip() for part in line.split("=", 1))
    left_isolated = _ISOLATED_TOKEN_RE.fullmatch(left) is not None
    right_isolated = _ISOLATED_TOKEN_RE.fullmatch(right) is not None

    if left_isolated == right_isolated:
        return None
    if left_isolated:
        return left, right
    return right, left


def _looks_like_solve_work(expression: str) -> bool:
    return any(char.isdigit() for char in expression) or any(token in expression for token in "+-*/()^")


def _is_numeric_literal(expression: str) -> bool:
    return _NUMERIC_LITERAL_RE.fullmatch(expression) is not None


def _mentions_any_alias(line: str, aliases: tuple[str, ...]) -> bool:
    tokens = set(_SYMBOL_TOKEN_RE.findall(line))
    return any(alias in tokens for alias in aliases)


def _family_aliases(
    context: ExerciseContext,
    family: str,
) -> tuple[str, ...]:
    aliases: list[str] = []
    seen: set[str] = set()
    for resolution in family_target_resolutions(context, family):
        for alias in resolution.aliases:
            if alias in seen:
                continue
            seen.add(alias)
            aliases.append(alias)
    return tuple(aliases)


def _is_relation_like_step(step: ParsedPhysicsStep) -> bool:
    return bool(step.match_variant_ids) or step.surface_id in _RELATION_LIKE_SURFACES


def _collect_support_steps(
    base_step: ParsedPhysicsStep,
    candidate_steps: tuple[ParsedPhysicsStep, ...],
    context: ExerciseContext,
) -> tuple[ParsedPhysicsStep, ...]:
    if not base_step.family:
        return tuple()

    family_aliases = _family_aliases(context, base_step.family)
    collected: list[ParsedPhysicsStep] = []
    for candidate in candidate_steps:
        if candidate.recognized and candidate.family == base_step.family:
            collected.append(candidate)
            continue
        isolated = _extract_isolated_alias(candidate.normalized_text)
        if isolated is not None:
            _, expression = isolated
            if _is_numeric_literal(expression) and not collected:
                break
        if (
            not candidate.recognized
            and "=" in candidate.normalized_text
            and _looks_like_solve_work(candidate.normalized_text)
            and _mentions_any_alias(candidate.normalized_text, family_aliases)
        ):
            collected.append(candidate)
            continue
        break

    return tuple(collected)


def _has_prior_solve_evidence(
    previous_steps: tuple[ParsedPhysicsStep, ...],
    aliases: tuple[str, ...],
) -> bool:
    return any(
        _mentions_any_alias(step.normalized_text, aliases) and _looks_like_solve_work(step.normalized_text)
        for step in previous_steps
    )


def _recognized_support_resolution(
    base_step: ParsedPhysicsStep,
    support_step: ParsedPhysicsStep,
    context: ExerciseContext,
) -> FamilyTargetResolution | None:
    if not support_step.recognized:
        return None
    if not base_step.family or support_step.family != base_step.family:
        return None
    if not support_step.variant_id:
        return None
    if not _is_relation_like_step(base_step):
        return None
    if _is_relation_like_step(support_step):
        return None

    resolution = resolve_variant_target(context, support_step.variant_id)
    if resolution is None:
        return None
    if resolution.variant_id == base_step.variant_id and resolution.produces == base_step.produces:
        return None
    return resolution


def _infer_effective_target(
    base_step: ParsedPhysicsStep,
    support_steps: tuple[ParsedPhysicsStep, ...],
    context: ExerciseContext,
) -> tuple[FamilyTargetResolution | None, tuple[int, ...]]:
    if not support_steps or not base_step.family:
        return None, ()

    for offset in range(len(support_steps) - 1, -1, -1):
        support = support_steps[offset]
        recognized_resolution = _recognized_support_resolution(base_step, support, context)
        if recognized_resolution is not None:
            return recognized_resolution, tuple(step.index for step in support_steps[: offset + 1])

        isolated = _extract_isolated_alias(support.normalized_text)
        if isolated is None:
            continue

        alias, other_side = isolated
        if not _looks_like_solve_work(other_side):
            continue

        resolution = resolve_family_target_alias(context, base_step.family, alias)
        if resolution is None:
            continue

        if resolution.variant_id == base_step.variant_id:
            return resolution, tuple(step.index for step in support_steps[: offset + 1])

        if not _is_relation_like_step(base_step):
            continue
        if support.recognized and _is_relation_like_step(support):
            continue

        if not _is_numeric_literal(other_side):
            return resolution, tuple(step.index for step in support_steps[: offset + 1])

        if not _has_prior_solve_evidence(support_steps[:offset], resolution.aliases):
            continue

        return resolution, tuple(step.index for step in support_steps[: offset + 1])

    return None, ()


def _analyze_anchor_step(
    step: ParsedPhysicsStep,
    candidate_steps: tuple[ParsedPhysicsStep, ...],
    context: ExerciseContext,
) -> EffectiveTraceStep:
    support_steps = _collect_support_steps(step, candidate_steps, context)
    default = _default_effective_step(step)
    resolution, supporting_indexes = _infer_effective_target(step, support_steps, context)
    if resolution is None:
        if not support_steps:
            return default
        return EffectiveTraceStep(
            step=default.step,
            effective_variant_id=default.effective_variant_id,
            effective_produces=default.effective_produces,
            effective_canonical_variant_ids=default.effective_canonical_variant_ids,
            effective_match_variant_ids=default.effective_match_variant_ids,
            supporting_step_indexes=tuple(item.index for item in support_steps),
            notes=("supporting solve trail detected",),
        )

    effective_canonical_ids = _canonical_prefix(step) + (resolution.variant_id,)
    notes: tuple[str, ...] = ()
    if resolution.variant_id != step.variant_id:
        notes = (f"effective target inferred as {resolution.produces}",)

    return EffectiveTraceStep(
        step=step,
        effective_variant_id=resolution.variant_id,
        effective_produces=resolution.produces,
        effective_canonical_variant_ids=effective_canonical_ids,
        effective_match_variant_ids=(),
        supporting_step_indexes=supporting_indexes,
        notes=notes,
    )


def analyze_submission_trace(
    parsed_steps: tuple[ParsedPhysicsStep, ...],
    context: ExerciseContext,
) -> SubmissionTraceAnalysis:
    """Infer effective targets and supporting lines from parsed step blocks."""

    anchors: list[EffectiveTraceStep] = []
    support_links: list[SupportingTraceLine] = []
    index = 0

    while index < len(parsed_steps):
        step = parsed_steps[index]
        if not step.recognized:
            index += 1
            continue

        next_index = index + 1
        candidate_steps: list[ParsedPhysicsStep] = []
        while next_index < len(parsed_steps):
            candidate = parsed_steps[next_index]
            if not candidate.recognized or candidate.family == step.family:
                candidate_steps.append(candidate)
                next_index += 1
                continue
            break

        analyzed = _analyze_anchor_step(step, tuple(candidate_steps), context)
        supporting_index_set = set(analyzed.supporting_step_indexes)
        consumed_candidate_positions = [
            position
            for position, candidate in enumerate(candidate_steps)
            if candidate.index in supporting_index_set
        ]
        anchors.append(analyzed)
        for support_index in analyzed.supporting_step_indexes:
            support_links.append(
                SupportingTraceLine(
                    index=support_index,
                    linked_to_step_index=step.index,
                )
            )

        if consumed_candidate_positions:
            index = index + 1 + max(consumed_candidate_positions) + 1
            continue
        index += 1

    return SubmissionTraceAnalysis(
        anchor_steps=tuple(anchors),
        supporting_lines=tuple(support_links),
    )
