"""Subject-side target resolution helpers for family-level trace analysis."""

from __future__ import annotations

from dataclasses import dataclass

from prototype_v2.shared_kernel.contracts.exercise_context import ExerciseContext
from prototype_v2.subject_modules.physics.domain.quantity_ref import QuantityRef
from prototype_v2.subject_modules.physics.domain.skill_rules import rules_for_scenario


@dataclass(frozen=True)
class FamilyTargetResolution:
    """One canonical target variant exposed to trace analysis."""

    variant_id: str
    produces: str
    aliases: tuple[str, ...]


def _unique_aliases(*aliases: str) -> tuple[str, ...]:
    seen: set[str] = set()
    ordered: list[str] = []
    for alias in aliases:
        normalized = alias.strip().lower()
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        ordered.append(normalized)
    return tuple(ordered)


def _quantity_aliases(ref: QuantityRef) -> tuple[str, ...]:
    """Return conservative student-facing aliases for one scoped target."""

    if ref.is_global:
        return _unique_aliases(ref.name)

    if ref.is_body_constant:
        if ref.name == "m":
            return _unique_aliases("m")
        if ref.name == "mu":
            return _unique_aliases("mu", "μ")
        return _unique_aliases(ref.name, ref.render())

    if ref.is_segment:
        if ref.name == "ax":
            return _unique_aliases("ax", "a")
        if ref.name == "ay":
            return _unique_aliases("ay", "a")
        if ref.name == "dt":
            return _unique_aliases("dt", "t")
        if ref.name == "dx":
            return _unique_aliases("dx")
        if ref.name == "dy":
            return _unique_aliases("dy")
        return _unique_aliases(ref.name, ref.render())

    if ref.name == "vx":
        if ref.phase == "p0":
            return _unique_aliases("vx0", "v0", "u")
        return _unique_aliases("vx", "v")

    if ref.name == "vy":
        if ref.phase == "p0":
            return _unique_aliases("vy0", "v0", "u")
        return _unique_aliases("vy", "v")

    if ref.name == "vm":
        if ref.phase == "p0":
            return _unique_aliases("vm0", "v0", "u")
        return _unique_aliases("vm", "v")

    if ref.name == "y":
        if ref.phase == "p0":
            return _unique_aliases("y0")
        return _unique_aliases("y")

    return _unique_aliases(ref.name, ref.render())


def family_target_resolutions(
    context: ExerciseContext,
    family: str,
) -> tuple[FamilyTargetResolution, ...]:
    """Return canonical target variants for one family in one scenario."""

    resolutions: dict[str, FamilyTargetResolution] = {}
    for rule in rules_for_scenario(context.scenario_id, body=1):
        if rule.family != family:
            continue
        produces = rule.produces.render()
        resolutions[produces] = FamilyTargetResolution(
            variant_id=rule.id,
            produces=produces,
            aliases=_quantity_aliases(rule.produces),
        )
    return tuple(resolutions.values())


def resolve_family_target_alias(
    context: ExerciseContext,
    family: str,
    alias: str,
) -> FamilyTargetResolution | None:
    """Resolve one student-facing target alias inside one canonical family."""

    normalized_alias = alias.strip().lower()
    matches = tuple(
        resolution
        for resolution in family_target_resolutions(context, family)
        if normalized_alias in resolution.aliases
    )
    if len(matches) != 1:
        return None
    return matches[0]


def resolve_variant_target(
    context: ExerciseContext,
    variant_id: str,
) -> FamilyTargetResolution | None:
    """Resolve one concrete canonical variant id to its target metadata."""

    for rule in rules_for_scenario(context.scenario_id, body=1):
        if rule.id != variant_id:
            continue
        return FamilyTargetResolution(
            variant_id=rule.id,
            produces=rule.produces.render(),
            aliases=_quantity_aliases(rule.produces),
        )
    return None
