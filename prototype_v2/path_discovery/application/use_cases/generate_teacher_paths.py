"""Application use case for hardened teacher path generation results."""

from __future__ import annotations

from prototype_v2.exercise.domain.exercise import ExerciseDefinition
from prototype_v2.path_discovery.application.dto import (
    TeacherPathGenerationIssue,
    TeacherPathGenerationOutcomeCode,
    TeacherPathGenerationResult,
    TeacherPathPreparationStatus,
    TeacherPathPreview,
)
from prototype_v2.path_discovery.engine.discovery_engine import DiscoveryConfig, discover_paths
from prototype_v2.subject_modules.physics.domain.skill_rules import (
    all_physics_rules,
    rules_for_scenario,
)

_CONTRACT_VERSION = "teacher_path_generation.v1"


def _normalize_status(
    status: TeacherPathPreparationStatus | str,
) -> TeacherPathPreparationStatus:
    if isinstance(status, TeacherPathPreparationStatus):
        return status
    return TeacherPathPreparationStatus(status)


def _guarded_result(
    *,
    status: TeacherPathPreparationStatus,
    max_paths: int | None,
    issues: tuple[TeacherPathGenerationIssue, ...],
    summary: str,
) -> TeacherPathGenerationResult:
    return TeacherPathGenerationResult(
        contract_version=_CONTRACT_VERSION,
        outcome_code=TeacherPathGenerationOutcomeCode.GUARDED,
        path_preparation_status=status,
        summary=summary,
        path_count=0,
        has_paths=False,
        was_capped=False,
        max_paths=max_paths,
        issues=issues,
        path_previews=tuple(),
        path_tree=None,
    )


def _path_preview(index: int, step_count: int) -> TeacherPathPreview:
    if step_count == 0:
        summary = "already_at_goal"
    elif step_count == 1:
        summary = "1_step_path"
    else:
        summary = f"{step_count}_step_path"
    return TeacherPathPreview(index=index, step_count=step_count, summary=summary)


def _summary(
    outcome_code: TeacherPathGenerationOutcomeCode,
    status: TeacherPathPreparationStatus,
    path_count: int,
    was_capped: bool,
) -> str:
    if outcome_code is TeacherPathGenerationOutcomeCode.GUARDED:
        if path_count == 0:
            return "Teacher path generation is guarded because no safe teacher paths were produced."
        return "Teacher path generation is guarded and should not be treated as safely usable."
    if outcome_code is TeacherPathGenerationOutcomeCode.FALLBACK:
        return (
            "Teacher path generation produced fallback-grade output; review is recommended before downstream use."
        )
    if outcome_code is TeacherPathGenerationOutcomeCode.WEAK:
        if was_capped:
            return (
                "Teacher path generation succeeded, but the result was capped by the configured path limit."
            )
        if status is TeacherPathPreparationStatus.WEAK:
            return (
                "Teacher path generation succeeded from a weak preparation status and should be reviewed."
            )
        return "Teacher path generation succeeded with review-needed metadata."
    if path_count == 1:
        return "Teacher path generation produced one usable path."
    return f"Teacher path generation produced {path_count} usable paths."


def _outcome_code(
    status: TeacherPathPreparationStatus,
    *,
    path_count: int,
    was_capped: bool,
) -> TeacherPathGenerationOutcomeCode:
    if path_count == 0:
        return TeacherPathGenerationOutcomeCode.GUARDED
    if status is TeacherPathPreparationStatus.FALLBACK:
        return TeacherPathGenerationOutcomeCode.FALLBACK
    if status is TeacherPathPreparationStatus.WEAK or was_capped:
        return TeacherPathGenerationOutcomeCode.WEAK
    return TeacherPathGenerationOutcomeCode.READY


def generate_teacher_paths(
    exercise: ExerciseDefinition | None,
    *,
    path_preparation_status: TeacherPathPreparationStatus | str = TeacherPathPreparationStatus.READY,
    max_paths: int | None = None,
    max_depth: int | None = None,
) -> TeacherPathGenerationResult:
    """Generate teacher paths behind a stable application-facing result contract."""

    normalized_status = _normalize_status(path_preparation_status)
    default_config = DiscoveryConfig()
    resolved_max_paths = default_config.max_paths if max_paths is None else max_paths
    resolved_max_depth = default_config.max_depth if max_depth is None else max_depth

    if resolved_max_paths <= 0:
        return _guarded_result(
            status=normalized_status,
            max_paths=resolved_max_paths,
            issues=(
                TeacherPathGenerationIssue(
                    code="invalid_max_paths",
                    message="max_paths must be positive for teacher path generation.",
                    severity="error",
                ),
            ),
            summary="Teacher path generation is guarded because the configured path limit is invalid.",
        )

    if resolved_max_depth <= 0:
        return _guarded_result(
            status=normalized_status,
            max_paths=resolved_max_paths,
            issues=(
                TeacherPathGenerationIssue(
                    code="invalid_max_depth",
                    message="max_depth must be positive for teacher path generation.",
                    severity="error",
                ),
            ),
            summary="Teacher path generation is guarded because the configured search depth is invalid.",
        )

    if exercise is None:
        return _guarded_result(
            status=TeacherPathPreparationStatus.GUARDED,
            max_paths=resolved_max_paths,
            issues=(
                TeacherPathGenerationIssue(
                    code="missing_exercise",
                    message="No exercise definition was provided for teacher path generation.",
                    severity="error",
                ),
            ),
            summary="Teacher path generation is guarded because there is no resolved exercise input.",
        )

    if normalized_status is TeacherPathPreparationStatus.GUARDED:
        return _guarded_result(
            status=normalized_status,
            max_paths=resolved_max_paths,
            issues=(
                TeacherPathGenerationIssue(
                    code="guarded_preparation",
                    message="Teacher-side preparation is guarded, so path generation was not executed.",
                    severity="error",
                ),
            ),
            summary="Teacher path generation is guarded because the upstream preparation contract blocked execution.",
        )

    config = DiscoveryConfig(max_depth=resolved_max_depth, max_paths=resolved_max_paths)
    body_count = exercise.scenario.body_count
    rules_list: list = []
    for body in range(1, body_count + 1):
        if exercise.scenario_override is not None and exercise.segment_rule_families:
            # Dynamic scenario with segment-local rule gating
            rules_list.extend(all_physics_rules(
                exercise.scenario_override.phase_ids,
                body=body,
                segment_rule_families=exercise.segment_rule_families,
            ))
        else:
            # Registered scenario (with or without body_count override)
            rules_list.extend(rules_for_scenario(exercise.scenario_id, body=body))
    rules = tuple(rules_list)

    if exercise.relations:
        from prototype_v2.subject_modules.physics.domain.encounter_rules import (
            encounter_linking_rules,
        )
        rules = rules + encounter_linking_rules(exercise.relations)

    path_tree = discover_paths(exercise, rules, config=config)
    path_count = len(path_tree.paths)
    was_capped = path_count >= resolved_max_paths

    issues: list[TeacherPathGenerationIssue] = []
    if normalized_status is TeacherPathPreparationStatus.WEAK:
        issues.append(
            TeacherPathGenerationIssue(
                code="weak_preparation",
                message="Teacher path generation ran from a weak preparation status.",
                severity="warning",
            )
        )
    elif normalized_status is TeacherPathPreparationStatus.FALLBACK:
        issues.append(
            TeacherPathGenerationIssue(
                code="fallback_preparation",
                message="Teacher path generation ran from a fallback preparation status.",
                severity="warning",
            )
        )

    if path_count == 0:
        issues.append(
            TeacherPathGenerationIssue(
                code="no_paths_generated",
                message="Teacher path generation completed without producing any goal-reaching paths.",
                severity="error",
            )
        )

    if was_capped:
        issues.append(
            TeacherPathGenerationIssue(
                code="path_limit_hit",
                message="Teacher path generation hit the configured path limit.",
                severity="warning",
            )
        )

    outcome_code = _outcome_code(
        normalized_status,
        path_count=path_count,
        was_capped=was_capped,
    )
    path_previews = tuple(
        _path_preview(index=index, step_count=len(path.steps))
        for index, path in enumerate(path_tree.paths, start=1)
    )

    return TeacherPathGenerationResult(
        contract_version=_CONTRACT_VERSION,
        outcome_code=outcome_code,
        path_preparation_status=normalized_status,
        summary=_summary(outcome_code, normalized_status, path_count, was_capped),
        path_count=path_count,
        has_paths=path_count > 0,
        was_capped=was_capped,
        max_paths=resolved_max_paths,
        issues=tuple(issues),
        path_previews=path_previews,
        path_tree=path_tree,
    )
