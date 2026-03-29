"""Application use case for teacher statement ingestion contract hardening."""

from __future__ import annotations

import json
from dataclasses import replace
import re
import unicodedata

from prototype_v2.exercise.domain.exercise import ExerciseDefinition
from prototype_v2.llm_ingestion.application.dto import (
    ExerciseCandidate,
    IngestionIssue,
    PathPreparation,
    StatementExtractionSnapshot,
    StatementScenarioHint,
    StatementSymbolHint,
    TeacherStatementIngestionResult,
)
from prototype_v2.llm_ingestion.engine.mappers import to_exercise_context
from prototype_v2.llm_ingestion.engine.regime_rule_registry import (
    KNOWN_REGIME_TAGS,
    build_dynamic_scenario_def,
    resolve_rule_families_from_segments,
    resolve_segment_rule_families,
)
from prototype_v2.llm_ingestion.engine.response_parser import (
    StatementGiven,
    StatementExtraction,
    StatementInteraction,
    StatementPhaseEvent,
    StatementRegimeSegment,
    StatementScopedQuantity,
    parse_statement_extraction_json,
)
from prototype_v2.llm_ingestion.engine.scoped_quantity_builder import (
    ScopedBuildResult,
    build_quantity_ref,
)
from prototype_v2.subject_modules.physics.domain.quantities import (
    body_constant,
    gravity,
    segment,
    state,
)
from prototype_v2.subject_modules.physics.domain.quantity_ref import QuantityRef
from prototype_v2.subject_modules.physics.domain.relation_spec import RelationSpec
from prototype_v2.subject_modules.physics.domain.scenario import (
    PhaseIndex,
    SCENARIOS,
    ScenarioDef,
    resolve_scenario,
)

_CONTRACT_VERSION = "teacher_statement_ingestion.v1"
_KNOWN_SYMBOLS = {
    "a",
    "ax",
    "ay",
    "dt",
    "dx",
    "dy",
    "f",
    "fnx",
    "fny",
    "fx",
    "g",
    "m",
    "mu",
    "n",
    "t",
    "theta",
    "th",
    "u",
    "v",
    "v0",
    "v_avg",
    "v_mean",
    "vavg",
    "vavgx",
    "vmean",
    "vmeanx",
    "vm",
    "vm0",
    "vx",
    "vx_avg",
    "vx_mean",
    "vx0",
    "vy",
    "vy0",
    "w",
    "x",
    "x0",
    "y",
    "y0",
    "average_velocity",
    "averagevelocity",
    "mean_velocity",
    "meanvelocity",
}

# Scenarios where the body ONLY descends vertically (vy ≤ 0 after launch).
_ALWAYS_DESCENDING_VY_SCENARIOS: frozenset[str] = frozenset({
    "horizontal_launch",
    "free_fall",
})

# Phase events where the body is past launch / in descent.
_DESCENDING_PHASE_EVENTS: frozenset[str] = frozenset({
    "after_given_time",
    "impact",
})

_RESULTANT_FORCE_KEYWORDS: frozenset[str] = frozenset({
    "συνισταμ",
    "resultant",
    "net force",
    "netforce",
})

_ATOMIC_WEIGHT_SYMBOLS: frozenset[str] = frozenset({
    "m",
    "g",
    "w",
})

_ATOMIC_FORCE_ANALYSIS_SYMBOLS: frozenset[str] = frozenset({
    "m",
    "g",
    "w",
    "n",
    "mu",
    "f",
    "fx",
    "fnx",
    "ax",
})

_INDEXED_FORCE_SYMBOL_PATTERN = re.compile(r"f\d+")

_VERTICAL_ONLY_SPEED_GOAL_SCENARIOS: frozenset[str] = frozenset({
    "free_fall",
    "vertical_throw_to_top",
})

_SPEED_MAGNITUDE_KEYWORDS: frozenset[str] = frozenset({
    "magnitude",
    "metron taxytitas",
    "speed",
    "μετρο",
})

_CONTACT_SURFACE_KEYWORDS: frozenset[str] = frozenset({
    "δαπεδ",
    "επιφαν",
    "floor",
    "surface",
    "table",
    "contact",
    "οριζοντ",
    "horizontal",
})

_NORMAL_FORCE_KEYWORDS: frozenset[str] = frozenset({
    "κανονικ",
    "normal",
})

_ACCELERATION_KEYWORDS: frozenset[str] = frozenset({
    "επιταχυν",
    "acceleration",
})

_NO_FRICTION_KEYWORDS: frozenset[str] = frozenset({
    "λειο",
    "λεια",
    "λειος",
    "χωρις τριβ",
    "χωρις αντισταση",
    "smooth",
    "no friction",
    "without friction",
})

_ROUGH_SURFACE_KEYWORDS: frozenset[str] = frozenset({
    "τριβ",
    "τραχυ",
    "τραχεια",
    "συντελεστης τριβ",
    "friction",
    "rough",
})

_OPPOSITE_FORCE_KEYWORDS: frozenset[str] = frozenset({
    "αντιθετ",
    "opposite",
})

_SAME_DIRECTION_FORCE_KEYWORDS: frozenset[str] = frozenset({
    "ιδια κατευθυν",
    "same direction",
})


def _apply_descending_vy_sign(
    givens: dict[QuantityRef, float],
    phase_events: tuple[StatementPhaseEvent, ...],
    scenario_id: str,
) -> None:
    """Negate positive vy givens that contradict the scenario's descent convention.

    In horizontal-launch and free-fall scenarios vy is always ≤ 0 after the
    launch phase (ay = −g, starting from vy₀ = 0).  The LLM often extracts the
    magnitude as a positive number.  This helper flips the sign in-place so
    that the downstream solver receives the correct signed value.
    """
    if scenario_id not in _ALWAYS_DESCENDING_VY_SCENARIOS:
        return

    descending_phases: set[str] = {
        ev.phase_id
        for ev in phase_events
        if ev.event in _DESCENDING_PHASE_EVENTS
    }
    if not descending_phases:
        return

    for ref in list(givens):
        if ref.name == "vy" and ref.phase in descending_phases and givens[ref] > 0:
            givens[ref] = -givens[ref]


def _apply_default_origin_givens(
    givens: dict[QuantityRef, float],
    phase_events: tuple[StatementPhaseEvent, ...],
    body_count: int,
) -> None:
    """Apply the platform convention that a single body starts at the origin."""
    if body_count != 1:
        return

    origin_phase = phase_events[0].phase_id if phase_events else "p0"
    if not origin_phase:
        origin_phase = "p0"

    givens.setdefault(state("x", origin_phase, 1), 0.0)
    givens.setdefault(state("y", origin_phase, 1), 0.0)


def _apply_default_single_body_binding(
    scoped: StatementScopedQuantity,
    body_count: int,
) -> StatementScopedQuantity:
    """Default omitted body bindings to body 1 for single-body statements."""
    if (
        body_count == 1
        and scoped.body is None
        and scoped.scope_kind in {"state", "segment", "body_constant"}
    ):
        return replace(scoped, body=1)
    return scoped


def _interactions_to_relations(
    interactions: tuple[StatementInteraction, ...],
    phase_events: tuple[StatementPhaseEvent, ...],
    regime_segments: tuple[StatementRegimeSegment, ...],
) -> tuple[RelationSpec, ...]:
    """Convert supported interactions into relation specs.

    For encounter/overtake interactions:
    - Maps same_x / same_y at the specified interaction phase.
    - Maps same_dt from the first phase to the interaction phase, only when
      the segment can be resolved unambiguously as one direct segment from
      the first phase to the interaction phase.
    """
    if not interactions or not phase_events:
        return ()

    first_phase = phase_events[0].phase_id if phase_events else ""

    relations: list[RelationSpec] = []
    for interaction in interactions:
        if interaction.interaction_type not in ("encounter", "overtake"):
            continue
        if len(interaction.interaction_bodies) < 2:
            continue
        if not interaction.interaction_phase:
            continue

        body_a = interaction.interaction_bodies[0]
        body_b = interaction.interaction_bodies[1]
        phase = interaction.interaction_phase

        for axis in interaction.interaction_axes:
            if axis in ("x", "y"):
                relations.append(RelationSpec(
                    kind=f"same_{axis}",
                    body_a=body_a,
                    body_b=body_b,
                    phase=phase,
                ))

        direct_segment_count = sum(
            1
            for seg in regime_segments
            if seg.from_phase == first_phase and seg.to_phase == phase
        )
        if first_phase and first_phase != phase and direct_segment_count == 1:
            relations.append(RelationSpec(
                kind="same_dt",
                body_a=body_a,
                body_b=body_b,
                phase=first_phase,
                end_phase=phase,
            ))

    return tuple(relations)


_SCENARIO_EVENT_RULE_FAMILIES: dict[str, dict[str, tuple[str, ...]]] = {
    "horizontal_launch": {
        "launch": ("projectile.constraint_horizontal_launch",),
        "after_given_time": ("projectile.inverse_magnitude_vy_downward",),
        "impact": (
            "projectile.constraint_ground_impact_height",
            "projectile.inverse_magnitude_vy_downward",
        ),
    },
    "oblique_launch": {
        "apex": ("projectile.constraint_top_vertical_velocity",),
    },
    "oblique_lower_landing": {
        "impact": ("projectile.constraint_ground_impact_height",),
        "lower_landing": ("projectile.constraint_ground_impact_height",),
    },
    "projectile_same_level": {
        "same_level_return": ("projectile.constraint_same_level",),
    },
    "vertical_throw_to_top": {
        "apex": (
            "projectile.constraint_top_vertical_velocity",
            "projectile.constraint_top_speed_zero",
        ),
    },
    "free_fall": {
        "impact": ("projectile.constraint_ground_impact_height",),
    },
}


# ── Symbol normalization ─────────────────────────────────────────

def _normalize_symbol(symbol: str) -> str:
    normalized = symbol.strip().lower()
    for source, target in (
        ("\\theta", "theta"),
        ("\u0398", "theta"),
        ("\u00ce\u00b8", "theta"),
        ("\u039c", "mu"),
        ("\u00b5", "mu"),
        ("\u2080", "0"),
        ("\u00b2", "^2"),
        ("\u03b4x", "dx"),
        ("\u03b4y", "dy"),
        ("\u03b4t", "dt"),
        (" ", ""),
    ):
        normalized = normalized.replace(source, target)
    return normalized


def _is_indexed_force_symbol(symbol: str) -> bool:
    return bool(_INDEXED_FORCE_SYMBOL_PATTERN.fullmatch(_normalize_symbol(symbol)))


def _is_known_symbol(symbol: str) -> bool:
    normalized = _normalize_symbol(symbol)
    return normalized in _KNOWN_SYMBOLS or _is_indexed_force_symbol(normalized)


def _normalize_symbols(
    raw_symbols: tuple[StatementGiven, ...],
    role: str,
) -> tuple[StatementSymbolHint, ...]:
    hints: list[StatementSymbolHint] = []
    seen: set[str] = set()
    for raw_symbol in raw_symbols:
        normalized = _normalize_symbol(raw_symbol.symbol)
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        hints.append(
            StatementSymbolHint(
                raw_symbol=raw_symbol.symbol,
                normalized_symbol=normalized,
                role=role,
                recognized=_is_known_symbol(normalized),
                numeric_value=raw_symbol.value if role == "given" else None,
                unit=raw_symbol.unit if role == "given" else "",
            )
        )
    return tuple(hints)


def _normalize_goal(raw_goal: str) -> StatementSymbolHint | None:
    normalized = _normalize_symbol(raw_goal)
    if not normalized:
        return None
    return StatementSymbolHint(
        raw_symbol=raw_goal,
        normalized_symbol=normalized,
        role="goal",
        recognized=_is_known_symbol(normalized),
    )


def _fold_keyword_text(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(
        char
        for char in decomposed
        if not unicodedata.combining(char)
    )


def _statement_explicitly_requests_speed_magnitude(statement_text: str) -> bool:
    folded = _fold_keyword_text(statement_text)
    return any(keyword in folded for keyword in _SPEED_MAGNITUDE_KEYWORDS)


def _statement_requests_resultant_force(statement_text: str) -> bool:
    folded = _fold_keyword_text(statement_text)
    return any(keyword in folded for keyword in _RESULTANT_FORCE_KEYWORDS)


def _statement_mentions_contact_surface(statement_text: str) -> bool:
    folded = _fold_keyword_text(statement_text)
    return any(keyword in folded for keyword in _CONTACT_SURFACE_KEYWORDS)


def _statement_requests_normal_force(statement_text: str) -> bool:
    folded = _fold_keyword_text(statement_text)
    return any(keyword in folded for keyword in _NORMAL_FORCE_KEYWORDS)


def _statement_requests_acceleration(statement_text: str) -> bool:
    folded = _fold_keyword_text(statement_text)
    return any(keyword in folded for keyword in _ACCELERATION_KEYWORDS)


def _statement_mentions_applied_force(statement_text: str) -> bool:
    folded = _fold_keyword_text(statement_text)
    return (
        ("ασκειτ" in folded and "δυναμ" in folded)
        or "applied force" in folded
        or "horizontal force" in folded
        or "ωθει" in folded
        or "push" in folded
    )


def _statement_mentions_no_friction(statement_text: str) -> bool:
    folded = _fold_keyword_text(statement_text)
    return any(keyword in folded for keyword in _NO_FRICTION_KEYWORDS)


def _statement_mentions_friction_or_rough_surface(statement_text: str) -> bool:
    folded = _fold_keyword_text(statement_text)
    return any(keyword in folded for keyword in _ROUGH_SURFACE_KEYWORDS)


def _statement_mentions_opposite_forces(statement_text: str) -> bool:
    folded = _fold_keyword_text(statement_text)
    return any(keyword in folded for keyword in _OPPOSITE_FORCE_KEYWORDS)


def _statement_mentions_same_direction_forces(statement_text: str) -> bool:
    folded = _fold_keyword_text(statement_text)
    return any(keyword in folded for keyword in _SAME_DIRECTION_FORCE_KEYWORDS)


def _normalize_collinear_force_terms(
    extraction: StatementExtraction,
    statement_text: str,
) -> StatementExtraction:
    """Normalize indexed collinear force terms and infer signs from Greek wording."""
    normalized_scoped_givens = [replace(scoped, symbol=_normalize_symbol(scoped.symbol)) for scoped in extraction.scoped_givens]
    normalized_given_details = [
        replace(detail, symbol=_normalize_symbol(detail.symbol))
        for detail in extraction.given_details
    ]

    scoped_indexed = [
        (index, scoped.symbol)
        for index, scoped in enumerate(normalized_scoped_givens)
        if _is_indexed_force_symbol(scoped.symbol)
    ]
    detail_indexed = [
        (index, detail.symbol)
        for index, detail in enumerate(normalized_given_details)
        if _is_indexed_force_symbol(detail.symbol)
    ]

    if not scoped_indexed and not detail_indexed:
        return extraction

    mentions_opposite = _statement_mentions_opposite_forces(statement_text)
    mentions_same_direction = _statement_mentions_same_direction_forces(statement_text)

    def _force_order(symbol: str) -> int:
        return int(symbol[1:])

    if mentions_opposite and len(scoped_indexed) == 2:
        for order, (index, _) in enumerate(sorted(scoped_indexed, key=lambda item: _force_order(item[1]))):
            value = normalized_scoped_givens[index].value
            if value is None:
                continue
            signed_value = abs(value) if order == 0 else -abs(value)
            normalized_scoped_givens[index] = replace(normalized_scoped_givens[index], value=signed_value)

    if mentions_opposite and len(detail_indexed) == 2:
        for order, (index, _) in enumerate(sorted(detail_indexed, key=lambda item: _force_order(item[1]))):
            value = normalized_given_details[index].value
            if value is None:
                continue
            signed_value = abs(value) if order == 0 else -abs(value)
            normalized_given_details[index] = replace(normalized_given_details[index], value=signed_value)
    elif mentions_same_direction and detail_indexed:
        for index, _ in detail_indexed:
            value = normalized_given_details[index].value
            if value is None:
                continue
            normalized_given_details[index] = replace(normalized_given_details[index], value=abs(value))

    if mentions_same_direction and scoped_indexed:
        for index, _ in scoped_indexed:
            value = normalized_scoped_givens[index].value
            if value is None:
                continue
            normalized_scoped_givens[index] = replace(normalized_scoped_givens[index], value=abs(value))

    scoped_givens_tuple = tuple(normalized_scoped_givens)
    given_details_tuple = tuple(normalized_given_details)
    givens_tuple = tuple(detail.symbol for detail in given_details_tuple)

    if (
        scoped_givens_tuple == extraction.scoped_givens
        and given_details_tuple == extraction.given_details
        and givens_tuple == extraction.givens
    ):
        return extraction

    return replace(
        extraction,
        scoped_givens=scoped_givens_tuple,
        given_details=given_details_tuple,
        givens=givens_tuple,
    )


def _normalize_contact_surface_scenario(
    extraction: StatementExtraction,
    statement_text: str,
) -> StatementExtraction:
    """Align smooth/rough surface hints with explicit teacher wording."""
    regime_tags = {
        tag
        for segment in extraction.regime_segments
        for tag in segment.tags
    }
    mentions_no_friction = _statement_mentions_no_friction(statement_text)
    mentions_rough_surface = _statement_mentions_friction_or_rough_surface(statement_text)
    contact_context = (
        extraction.scenario_id in {
            "horizontal_rough_surface",
            "horizontal_smooth_surface",
            "kinematics_1d_const_accel",
        }
        or bool(regime_tags & {"contact", "rough_surface", "no_friction"})
        or _statement_mentions_contact_surface(statement_text)
    )
    if not contact_context:
        return extraction

    normalized_scenario_id = extraction.scenario_id
    normalized_segments = extraction.regime_segments

    if mentions_no_friction and not mentions_rough_surface:
        if extraction.scenario_id in {
            "",
            "horizontal_rough_surface",
            "horizontal_smooth_surface",
        }:
            normalized_scenario_id = "kinematics_1d_const_accel"

        normalized_segments = tuple(
            replace(
                seg,
                tags=tuple(sorted((set(seg.tags) - {"rough_surface"}) | {"contact", "no_friction"})),
            )
            if {"contact", "rough_surface", "no_friction"} & set(seg.tags)
            else seg
            for seg in extraction.regime_segments
        )
    elif mentions_rough_surface and not mentions_no_friction:
        if extraction.scenario_id in {
            "",
            "horizontal_smooth_surface",
            "kinematics_1d_const_accel",
        }:
            normalized_scenario_id = "horizontal_rough_surface"

        normalized_segments = tuple(
            replace(
                seg,
                tags=tuple(sorted((set(seg.tags) - {"no_friction"}) | {"contact", "rough_surface"})),
            )
            if {"contact", "rough_surface", "no_friction"} & set(seg.tags)
            else seg
            for seg in extraction.regime_segments
        )

    if (
        normalized_scenario_id == extraction.scenario_id
        and normalized_segments == extraction.regime_segments
    ):
        return extraction

    return replace(
        extraction,
        scenario_id=normalized_scenario_id,
        regime_segments=normalized_segments,
    )


def _normalize_rough_surface_force_symbols(
    extraction: StatementExtraction,
    statement_text: str,
    scenario_id: str,
) -> StatementExtraction:
    """Normalize horizontal-force role confusions without global aliases."""
    regime_tags = {
        tag
        for segment in extraction.regime_segments
        for tag in segment.tags
    }

    requests_resultant_force = _statement_requests_resultant_force(statement_text)
    mentions_applied_force = _statement_mentions_applied_force(statement_text)
    mentions_no_friction = _statement_mentions_no_friction(statement_text)
    mentions_friction = _statement_mentions_friction_or_rough_surface(statement_text)
    force_context = (
        scenario_id == "horizontal_rough_surface"
        or "rough_surface" in regime_tags
        or "contact" in regime_tags
        or "no_friction" in regime_tags
        or mentions_applied_force
        or requests_resultant_force
        or mentions_no_friction
    )
    if not force_context:
        return extraction

    goal_symbol = extraction.goal
    scoped_goal = extraction.scoped_goal
    if requests_resultant_force and _normalize_symbol(goal_symbol) in {"f", "fx"}:
        goal_symbol = "fnx"
    if (
        scoped_goal is not None
        and requests_resultant_force
        and _normalize_symbol(scoped_goal.symbol) in {"f", "fx"}
    ):
        scoped_goal = replace(scoped_goal, symbol="fnx")

    scoped_givens = extraction.scoped_givens
    given_details = extraction.given_details
    givens = extraction.givens

    normalized_given_symbols = tuple(
        _normalize_symbol(scoped_given.symbol)
        for scoped_given in scoped_givens
    )
    fnx_given_indices = tuple(
        index
        for index, normalized_symbol in enumerate(normalized_given_symbols)
        if normalized_symbol == "fnx"
    )
    has_friction_given = any(
        normalized_symbol == "f"
        for normalized_symbol in normalized_given_symbols
    )
    has_applied_force_given = any(
        normalized_symbol == "fx"
        for normalized_symbol in normalized_given_symbols
    )
    generic_force_given_indices = tuple(
        index
        for index, scoped_given in enumerate(scoped_givens)
        if scoped_given.symbol.strip() == "F"
    )

    if (
        not has_applied_force_given
        and len(generic_force_given_indices) == 1
        and not (requests_resultant_force and not mentions_applied_force)
        and (
            mentions_applied_force
            or "no_friction" in regime_tags
            or mentions_no_friction
            or not has_friction_given
            or not mentions_friction
        )
    ):
        target_index = generic_force_given_indices[0]
        scoped_givens = tuple(
            replace(scoped_given, symbol="fx")
            if index == target_index else scoped_given
            for index, scoped_given in enumerate(scoped_givens)
        )
        if len(given_details) == len(extraction.scoped_givens):
            given_details = tuple(
                replace(detail, symbol=scoped_givens[index].symbol)
                for index, detail in enumerate(given_details)
            )
            givens = tuple(detail.symbol for detail in given_details)

    if (
        mentions_applied_force
        and has_friction_given
        and not has_applied_force_given
        and len(fnx_given_indices) == 1
    ):
        target_index = fnx_given_indices[0]
        scoped_givens = tuple(
            replace(scoped_given, symbol="fx")
            if index == target_index else scoped_given
            for index, scoped_given in enumerate(scoped_givens)
        )
        if len(given_details) == len(extraction.scoped_givens):
            given_details = tuple(
                replace(detail, symbol=scoped_givens[index].symbol)
                for index, detail in enumerate(given_details)
            )
            givens = tuple(detail.symbol for detail in given_details)

    return replace(
        extraction,
        goal=goal_symbol,
        scoped_goal=scoped_goal,
        givens=givens,
        given_details=given_details,
        scoped_givens=scoped_givens,
    )


def _prefer_vy_goal_for_vertical_motion(
    extraction: StatementExtraction,
    statement_text: str,
    scenario_id: str,
) -> StatementExtraction:
    """Rewrite ambiguous vertical-only vm goals to vy unless magnitude is explicit."""
    if scenario_id not in _VERTICAL_ONLY_SPEED_GOAL_SCENARIOS:
        return _normalize_rough_surface_force_symbols(
            extraction,
            statement_text,
            scenario_id,
        )
    if _normalize_symbol(extraction.goal) != "vm":
        return _normalize_rough_surface_force_symbols(
            extraction,
            statement_text,
            scenario_id,
        )
    if _statement_explicitly_requests_speed_magnitude(statement_text):
        return _normalize_rough_surface_force_symbols(
            extraction,
            statement_text,
            scenario_id,
        )

    scoped_goal = extraction.scoped_goal
    if scoped_goal is not None and _normalize_symbol(scoped_goal.symbol) == "vm":
        scoped_goal = replace(scoped_goal, symbol="vy")

    return _normalize_rough_surface_force_symbols(
        replace(extraction, goal="vy", scoped_goal=scoped_goal),
        statement_text,
        scenario_id,
    )



# ── Regime segment validation ────────────────────────────────────

def _validate_regime_segments(
    regime_segments: tuple[StatementRegimeSegment, ...],
) -> list[IngestionIssue]:
    """Validate regime segments and report unknown tags."""
    issues: list[IngestionIssue] = []
    for seg in regime_segments:
        for tag in seg.tags:
            if tag not in KNOWN_REGIME_TAGS:
                issues.append(IngestionIssue(
                    code="unknown_regime_tag",
                    severity="warning",
                    field=f"regime_segment:{seg.from_phase}_{seg.to_phase}",
                    message=(
                        f"Regime tag '{tag}' in segment "
                        f"{seg.from_phase}\u2192{seg.to_phase} is not recognized."
                    ),
                ))
    return issues


# ── Resolve allowed rule families ────────────────────────────────

def _resolve_allowed_rule_families(
    scenario_id: str,
    regime_segments: tuple[StatementRegimeSegment, ...],
    phase_events: tuple[StatementPhaseEvent, ...] = (),
) -> tuple[str, ...]:
    """Resolve allowed rule families.

    If regime_segments exist, use segment-based resolution.
    Otherwise fall back to ScenarioDef (legacy path).
    """
    if regime_segments:
        allowed = set(resolve_rule_families_from_segments(regime_segments))
        scenario_event_rules = _SCENARIO_EVENT_RULE_FAMILIES.get(scenario_id, {})
        for event in phase_events:
            allowed.update(scenario_event_rules.get(event.event, ()))
        return tuple(sorted(allowed))

    # Legacy fallback: use ScenarioDef
    if scenario_id in SCENARIOS:
        return resolve_scenario(scenario_id).allowed_rule_families

    return ()


def _build_atomic_weight_magnitude_exercise(
    statement_text: str,
    extraction: StatementExtraction,
) -> tuple[ExerciseDefinition | None, list[IngestionIssue]]:
    """Build a tiny synthetic dynamic exercise for atomic weight formulas."""
    issues: list[IngestionIssue] = []

    if extraction.phase_events or extraction.regime_segments:
        return None, issues
    if extraction.body_count not in (0, 1):
        return None, issues

    normalized_goal = _normalize_symbol(extraction.goal)
    if normalized_goal not in _ATOMIC_WEIGHT_SYMBOLS:
        return None, issues

    normalized_givens: dict[str, StatementGiven] = {}
    for detail in extraction.given_details:
        normalized = _normalize_symbol(detail.symbol)
        if normalized not in _ATOMIC_WEIGHT_SYMBOLS:
            return None, issues
        normalized_givens.setdefault(normalized, detail)

    required_pairs = {
        "w": frozenset({"m", "g"}),
        "m": frozenset({"w", "g"}),
        "g": frozenset({"w", "m"}),
    }
    if frozenset(normalized_givens) != required_pairs[normalized_goal]:
        return None, issues
    if any(detail.value is None for detail in normalized_givens.values()):
        return None, issues

    synthetic_scenario = ScenarioDef(
        id="_dynamic",
        phases=(PhaseIndex("p0"), PhaseIndex("p1")),
        body_count=1,
        allowed_rule_families=("dynamics.weight_magnitude",),
    )

    givens: dict[QuantityRef, float] = {}
    for symbol, detail in normalized_givens.items():
        if symbol == "m":
            givens[body_constant("m", 1)] = float(detail.value)
        elif symbol == "g":
            givens[gravity()] = float(detail.value)
        elif symbol == "w":
            givens[segment("w", "p0", "p1", 1)] = float(detail.value)

    goal_map = {
        "m": body_constant("m", 1),
        "g": gravity(),
        "w": segment("w", "p0", "p1", 1),
    }

    try:
        exercise = ExerciseDefinition(
            id=f"atomic_weight_dynamic_{normalized_goal}",
            title=f"Ingested atomic weight statement: {statement_text[:60].strip()}",
            scenario_id="_dynamic",
            givens=givens,
            goal=goal_map[normalized_goal],
            allowed_rule_families=("dynamics.weight_magnitude",),
            segment_rule_families={"p0:p1": ("dynamics.weight_magnitude",)},
            scenario_override=synthetic_scenario,
        )
    except Exception:
        return None, issues

    return exercise, issues


def _build_atomic_force_analysis_exercise(
    statement_text: str,
    extraction: StatementExtraction,
) -> tuple[ExerciseDefinition | None, list[IngestionIssue]]:
    """Build a synthetic single-segment exercise for atomic force analysis."""
    issues: list[IngestionIssue] = []

    if extraction.phase_events or extraction.regime_segments:
        return None, issues
    if extraction.body_count not in (0, 1):
        return None, issues

    normalized_goal = _normalize_symbol(extraction.goal)
    if (
        normalized_goal not in _ATOMIC_FORCE_ANALYSIS_SYMBOLS
        and not _is_indexed_force_symbol(normalized_goal)
    ):
        return None, issues

    normalized_givens: dict[str, StatementGiven] = {}
    for detail in extraction.given_details:
        normalized = _normalize_symbol(detail.symbol)
        if (
            normalized not in _ATOMIC_FORCE_ANALYSIS_SYMBOLS
            and not _is_indexed_force_symbol(normalized)
        ):
            return None, issues
        normalized_givens.setdefault(normalized, detail)

    if not normalized_givens or any(detail.value is None for detail in normalized_givens.values()):
        return None, issues
    if set(normalized_givens) | {normalized_goal} <= _ATOMIC_WEIGHT_SYMBOLS:
        return None, issues

    mentions_contact_surface = _statement_mentions_contact_surface(statement_text)
    requests_normal_force = _statement_requests_normal_force(statement_text)
    requests_resultant_force = _statement_requests_resultant_force(statement_text)
    requests_acceleration = _statement_requests_acceleration(statement_text)
    mentions_applied_force = _statement_mentions_applied_force(statement_text)
    mentions_friction = _statement_mentions_friction_or_rough_surface(statement_text)

    all_symbols = set(normalized_givens) | {normalized_goal}
    indexed_force_symbols = {symbol for symbol in all_symbols if _is_indexed_force_symbol(symbol)}
    contact_context = (
        mentions_contact_surface
        or requests_normal_force
        or mentions_friction
        or any(symbol in all_symbols for symbol in {"n", "mu"})
    )

    families: set[str] = set()

    if any(symbol in all_symbols for symbol in {"m", "g", "w"}):
        families.add("dynamics.weight_magnitude")

    if contact_context and any(symbol in all_symbols for symbol in {"n", "w", "mu", "f", "fx", "fnx"}):
        families.add("rough_surface.constraint_normal_horizontal")

    if contact_context and any(symbol in all_symbols for symbol in {"mu", "f", "n"}):
        families.add("dynamics.friction")

    if indexed_force_symbols:
        families.add("dynamics.collinear_force_sum_x")

    if any(symbol in all_symbols for symbol in {"fx", "f", "fnx"}) or indexed_force_symbols:
        if contact_context and (
            any(symbol in all_symbols for symbol in {"f", "mu", "n"})
            or requests_resultant_force
            or mentions_friction
        ):
            families.add("rough_surface.constraint_horizontal_net_force")
        elif "f" not in all_symbols and "mu" not in all_symbols and "n" not in all_symbols:
            families.add("kinematics.constraint_net_equals_applied")

    if any(symbol in all_symbols for symbol in {"fnx", "ax"}):
        families.add("dynamics.newton_x")
    elif requests_acceleration and ("fx" in all_symbols or indexed_force_symbols) and "m" in all_symbols:
        families.update((
            "dynamics.newton_x",
            "kinematics.constraint_net_equals_applied",
        ))

    if not families:
        return None, issues

    synthetic_scenario = ScenarioDef(
        id="_dynamic",
        phases=(PhaseIndex("p0"), PhaseIndex("p1")),
        body_count=1,
        allowed_rule_families=tuple(sorted(families)),
    )

    def _ref_for(symbol: str) -> QuantityRef:
        if symbol == "m":
            return body_constant("m", 1)
        if symbol == "mu":
            return body_constant("mu", 1)
        if symbol == "g":
            return gravity()
        return segment(symbol, "p0", "p1", 1)

    givens = {
        _ref_for(symbol): float(detail.value)
        for symbol, detail in normalized_givens.items()
    }

    try:
        exercise = ExerciseDefinition(
            id=f"atomic_force_dynamic_{normalized_goal}",
            title=f"Ingested atomic force statement: {statement_text[:60].strip()}",
            scenario_id="_dynamic",
            givens=givens,
            goal=_ref_for(normalized_goal),
            allowed_rule_families=tuple(sorted(families)),
            segment_rule_families={"p0:p1": tuple(sorted(families))},
            scenario_override=synthetic_scenario,
        )
    except Exception:
        return None, issues

    return exercise, issues


# ── Scoped exercise builder ──────────────────────────────────────

def _build_scoped_exercise(
    statement_text: str,
    extraction: StatementExtraction,
    scenario_id: str,
    allowed_rule_families: tuple[str, ...],
) -> tuple[ExerciseDefinition | None, list[IngestionIssue]]:
    """Build ExerciseDefinition from scoped quantities (new path).

    Returns (exercise_or_none, issues).
    """
    issues: list[IngestionIssue] = []

    atomic_exercise, atomic_issues = _build_atomic_weight_magnitude_exercise(
        statement_text,
        extraction,
    )
    if atomic_exercise is not None:
        return atomic_exercise, atomic_issues

    atomic_force_exercise, atomic_force_issues = _build_atomic_force_analysis_exercise(
        statement_text,
        extraction,
    )
    if atomic_force_exercise is not None:
        return atomic_force_exercise, atomic_force_issues

    if not extraction.scoped_givens or extraction.scoped_goal is None:
        return None, issues

    dynamic_scenario = None
    body_count_scenario = None
    extracted_segment_rule_families = resolve_segment_rule_families(extraction.regime_segments)
    extraction_phase_count = len(extraction.phase_events)

    if scenario_id and scenario_id in SCENARIOS:
        registered = resolve_scenario(scenario_id)
        if extraction_phase_count > 0 and extraction_phase_count != registered.phase_count:
            # Registered scenario doesn't fit the structural data — use dynamic
            if extraction.phase_events and extraction.regime_segments:
                try:
                    dynamic_scenario = build_dynamic_scenario_def(
                        extraction.phase_events,
                        extraction.regime_segments,
                        extraction.body_count,
                    )
                    scenario_id = "_dynamic"
                except Exception:
                    return None, issues
            else:
                return None, issues
        elif extraction.body_count > registered.body_count:
            # Phase structure matches but extraction reports more bodies.
            # Clone registered scenario with updated body_count to preserve
            # its curated phase structure and allowed rule families.
            body_count_scenario = replace(registered, body_count=extraction.body_count)
        # else: registered scenario fits, use it as-is
    elif extraction.phase_events and extraction.regime_segments:
        # No registered scenario but structural data exists — build dynamic
        try:
            dynamic_scenario = build_dynamic_scenario_def(
                extraction.phase_events,
                extraction.regime_segments,
                extraction.body_count,
            )
            scenario_id = "_dynamic"
        except Exception:
            return None, issues
    else:
        return None, issues

    # ── Segment-local tag lookup ──────────────────────────────────
    # Instead of a global union of all regime tags, we resolve tags
    # LOCAL to the segment(s) a quantity belongs to.  This prevents
    # cross-regime canonicalization errors (e.g. a quantity in a
    # rough_surface segment being influenced by a free_flight tag
    # from a different segment).

    def _segment_tags_for_phase(phase_id: str) -> frozenset[str]:
        """Tags of segment(s) adjacent to a state-phase checkpoint."""
        tags: set[str] = set()
        for seg in extraction.regime_segments:
            if seg.from_phase == phase_id or seg.to_phase == phase_id:
                tags.update(seg.tags)
        return frozenset(tags)

    def _segment_tags_for_interval(
        from_phase: str, to_phase: str,
    ) -> frozenset[str]:
        """Tags of the specific segment spanning from_phase \u2192 to_phase."""
        for seg in extraction.regime_segments:
            if seg.from_phase == from_phase and seg.to_phase == to_phase:
                return frozenset(seg.tags)
        # Multi-segment span: union only of the spanned segments
        tags: set[str] = set()
        collecting = False
        for seg in extraction.regime_segments:
            if seg.from_phase == from_phase:
                collecting = True
            if collecting:
                tags.update(seg.tags)
            if seg.to_phase == to_phase:
                break
        return frozenset(tags)

    def _local_regime_tags(sq: StatementScopedQuantity) -> frozenset[str]:
        """Resolve the regime tags relevant to a single scoped quantity."""
        if sq.scope_kind == "state" and sq.phase:
            return _segment_tags_for_phase(sq.phase)
        if sq.scope_kind == "segment" and sq.from_phase and sq.to_phase:
            return _segment_tags_for_interval(sq.from_phase, sq.to_phase)
        # global / body_constant → no regime context needed
        return frozenset()

    # Build goal ref
    scoped_goal = _apply_default_single_body_binding(
        extraction.scoped_goal,
        extraction.body_count,
    )
    goal_result = build_quantity_ref(
        scoped_goal,
        regime_tags=_local_regime_tags(scoped_goal),
        field_prefix="goal",
    )
    if goal_result.issue:
        issues.append(goal_result.issue)
    if goal_result.ref is None:
        return None, issues

    # Build given refs
    givens: dict[QuantityRef, float] = {}
    for scoped_given in extraction.scoped_givens:
        scoped_given = _apply_default_single_body_binding(
            scoped_given,
            extraction.body_count,
        )
        result = build_quantity_ref(
            scoped_given,
            regime_tags=_local_regime_tags(scoped_given),
            field_prefix="given",
        )
        if result.issue:
            issues.append(result.issue)
            continue
        if result.ref is None:
            continue
        if scoped_given.value is None:
            issues.append(IngestionIssue(
                code="missing_given_value",
                severity="warning",
                field=f"given:{scoped_given.symbol}",
                message=f"Given '{scoped_given.symbol}' has no numeric value.",
            ))
            continue
        if result.ref in givens and givens[result.ref] != scoped_given.value:
            issues.append(IngestionIssue(
                code="conflicting_given_value",
                severity="error",
                field=f"given:{scoped_given.symbol}",
                message=(
                    f"Given '{scoped_given.symbol}' maps to "
                    f"{result.ref.render()} but conflicts with existing value."
                ),
            ))
            return None, issues
        givens[result.ref] = scoped_given.value

    # ── Sign correction for descending vy ──────────────────────
    _apply_descending_vy_sign(givens, extraction.phase_events, scenario_id)
    _apply_default_origin_givens(givens, extraction.phase_events, extraction.body_count)

    if not givens:
        return None, issues

    # Determine exercise-level allowed_rule_families override.
    #
    # For registered scenarios we intentionally keep this empty so the
    # prepared exercise uses the full curated scenario slice. Regime-derived
    # families are still useful as extraction/debug metadata, but they are
    # too incomplete to safely replace the scenario rule set because they do
    # not capture every valid scenario-specific constraint/invariant.
    exercise_families = ()  # empty = use scenario defaults
    segment_rule_families: dict[str, tuple[str, ...]] = {}
    if dynamic_scenario is not None:
        exercise_families = allowed_rule_families
        segment_rule_families = extracted_segment_rule_families

    relations = _interactions_to_relations(
        extraction.interactions,
        extraction.phase_events,
        extraction.regime_segments,
    )

    try:
        exercise = ExerciseDefinition(
            id=f"ingested_{scenario_id}_{goal_result.ref.render()}",
            title=f"Ingested teacher statement: {statement_text[:60].strip()}",
            scenario_id=scenario_id,
            givens=givens,
            goal=goal_result.ref,
            allowed_rule_families=exercise_families,
            segment_rule_families=segment_rule_families,
            scenario_override=dynamic_scenario or body_count_scenario,
            relations=relations,
        )
    except Exception:
        return None, issues

    return exercise, issues


# ── Scenario hint ────────────────────────────────────────────────

def _scenario_hint(extraction: StatementExtraction) -> StatementScenarioHint:
    raw_scenario_id = extraction.scenario_id.strip()
    if raw_scenario_id in SCENARIOS:
        scenario = resolve_scenario(raw_scenario_id)
        return StatementScenarioHint(
            raw_scenario_id=raw_scenario_id,
            resolved_scenario_id=scenario.id,
            body_count=max(scenario.body_count, extraction.body_count),
            phase_count=scenario.phase_count,
            used_registered_shape=(
                extraction.body_count != scenario.body_count
                or extraction.phase_count != scenario.phase_count
            ),
            regime_segments_used=bool(extraction.regime_segments),
        )

    return StatementScenarioHint(
        raw_scenario_id=raw_scenario_id,
        resolved_scenario_id="",
        body_count=max(extraction.body_count, 1),
        phase_count=max(extraction.phase_count, 0),
        used_registered_shape=False,
        regime_segments_used=bool(extraction.regime_segments),
    )


# ── Candidate issues ─────────────────────────────────────────────

def _candidate_issues(
    scenario: StatementScenarioHint,
    givens: tuple[StatementSymbolHint, ...],
    goal: StatementSymbolHint | None,
) -> tuple[IngestionIssue, ...]:
    issues: list[IngestionIssue] = []

    if not scenario.raw_scenario_id:
        issues.append(
            IngestionIssue(
                code="missing_scenario_id",
                severity="error",
                field="scenario_id",
                message="No scenario hint was extracted from the teacher statement payload.",
            )
        )
    elif not scenario.resolved_scenario_id:
        issues.append(
            IngestionIssue(
                code="unknown_scenario_id",
                severity="warning",
                field="scenario_id",
                message="The extracted scenario_id does not match a registered prototype_v2 scenario.",
            )
        )
    elif scenario.used_registered_shape:
        issues.append(
            IngestionIssue(
                code="registered_scenario_shape_applied",
                severity="info",
                field="scenario_shape",
                message="The registered scenario shape was used instead of the raw body/phase counts suggested by the extraction.",
            )
        )

    if not givens:
        issues.append(
            IngestionIssue(
                code="missing_givens",
                severity="error",
                field="givens",
                message="No givens were extracted for the exercise candidate.",
            )
        )
    for hint in givens:
        if not hint.recognized:
            issues.append(
                IngestionIssue(
                    code="unresolved_given_symbol",
                    severity="warning",
                    field=f"givens:{hint.normalized_symbol}",
                    message=f"The given symbol '{hint.raw_symbol}' remained unresolved in the teacher-side candidate.",
                )
            )

    if goal is None:
        issues.append(
            IngestionIssue(
                code="missing_goal",
                severity="error",
                field="goal",
                message="No goal was extracted for the exercise candidate.",
            )
        )
    elif not goal.recognized:
        issues.append(
            IngestionIssue(
                code="unresolved_goal_symbol",
                severity="warning",
                field=f"goal:{goal.normalized_symbol}",
                message=f"The goal symbol '{goal.raw_symbol}' remained unresolved in the teacher-side candidate.",
            )
        )

    return tuple(issues)


def _exercise_candidate(
    scenario: StatementScenarioHint,
    givens: tuple[StatementSymbolHint, ...],
    goal: StatementSymbolHint | None,
) -> ExerciseCandidate:
    missing_fields: list[str] = []
    unresolved_fields: list[str] = []

    if not scenario.raw_scenario_id:
        missing_fields.append("scenario_id")
    elif not scenario.resolved_scenario_id:
        unresolved_fields.append(f"scenario_id:{scenario.raw_scenario_id}")

    if not givens:
        missing_fields.append("givens")
    unresolved_fields.extend(
        f"given:{hint.normalized_symbol}"
        for hint in givens
        if not hint.recognized
    )

    if goal is None:
        missing_fields.append("goal")
    elif not goal.recognized:
        unresolved_fields.append(f"goal:{goal.normalized_symbol}")

    return ExerciseCandidate(
        scenario=scenario,
        givens=givens,
        goal=goal,
        missing_fields=tuple(missing_fields),
        unresolved_fields=tuple(unresolved_fields),
    )


# ── Path preparation (modified to accept override_exercise) ──────

def _path_preparation(
    statement_text: str,
    extraction: StatementExtraction,
    candidate: ExerciseCandidate,
    issues: tuple[IngestionIssue, ...],
    *,
    override_exercise: ExerciseDefinition | None = None,
    scoped_path_used: bool = False,
) -> PathPreparation:
    prepared_exercise = override_exercise

    # Dynamic scenario: override_exercise has scenario_override → treat as resolved
    is_dynamic = (
        override_exercise is not None
        and getattr(override_exercise, "scenario_override", None) is not None
    )

    if is_dynamic and candidate.goal and candidate.givens:
        warning_codes = tuple(issue.code for issue in issues if issue.severity in {"warning", "info"})
        return PathPreparation(
            outcome_code="weak" if candidate.unresolved_fields else "ready",
            summary="Dynamic scenario resolved from regime segments and phase events.",
            prepared_context=to_exercise_context(extraction),
            prepared_exercise=prepared_exercise,
            blocking_fields=tuple(),
            warning_codes=warning_codes,
            scoped_path_used=scoped_path_used,
        )

    if candidate.scenario.resolved_scenario_id and candidate.goal and candidate.givens:
        warning_codes = tuple(issue.code for issue in issues if issue.severity in {"warning", "info"})
        if candidate.unresolved_fields:
            return PathPreparation(
                outcome_code="weak",
                summary="There is a resolved scenario and usable candidate skeleton, but unresolved symbols still need review before the next step.",
                prepared_context=to_exercise_context(extraction),
                prepared_exercise=prepared_exercise,
                blocking_fields=tuple(),
                warning_codes=warning_codes,
                scoped_path_used=scoped_path_used,
            )
        return PathPreparation(
            outcome_code="ready",
            summary="There is a resolved scenario, goal, and givens candidate shape for downstream path-generation preparation.",
            prepared_context=to_exercise_context(extraction),
            prepared_exercise=prepared_exercise,
            blocking_fields=tuple(),
            warning_codes=warning_codes,
            scoped_path_used=scoped_path_used,
        )

    if candidate.scenario.raw_scenario_id or candidate.goal or candidate.givens:
        blocking_fields = candidate.missing_fields + candidate.unresolved_fields
        return PathPreparation(
            outcome_code="fallback" if not candidate.scenario.resolved_scenario_id else "guarded",
            summary=(
                "The teacher statement produced only fallback candidate hints."
                if not candidate.scenario.resolved_scenario_id
                else "The candidate is not yet complete enough for safe downstream path-generation preparation."
            ),
            prepared_context=None,
            prepared_exercise=None,
            blocking_fields=blocking_fields,
            warning_codes=tuple(issue.code for issue in issues),
            scoped_path_used=scoped_path_used,
        )

    return PathPreparation(
        outcome_code="guarded",
        summary="Teacher statement ingestion is guarded and should not be used for downstream path-generation preparation.",
        prepared_context=None,
        prepared_exercise=None,
        blocking_fields=candidate.missing_fields + candidate.unresolved_fields,
        warning_codes=tuple(issue.code for issue in issues),
        scoped_path_used=scoped_path_used,
    )


def _overall_outcome_code(path_preparation: PathPreparation) -> str:
    mapping = {
        "ready": "usable",
        "weak": "weak",
        "fallback": "fallback",
        "guarded": "guarded",
    }
    return mapping[path_preparation.outcome_code]


def _summary(outcome_code: str, path_preparation: PathPreparation) -> str:
    prefixes = {
        "usable": "The teacher statement produced a usable exercise candidate.",
        "weak": "The teacher statement produced a weak-but-usable exercise candidate.",
        "fallback": "The teacher statement produced a fallback exercise candidate.",
        "guarded": "Teacher statement ingestion remained guarded.",
    }
    return f"{prefixes[outcome_code]} {path_preparation.summary}"


def _guarded_parse_failure(
    statement_text: str,
    payload: str,
    error: Exception,
) -> TeacherStatementIngestionResult:
    scenario = StatementScenarioHint(raw_scenario_id="", resolved_scenario_id="", body_count=1, phase_count=0)
    snapshot = StatementExtractionSnapshot(scenario=scenario, givens=tuple(), goal=None)
    candidate = ExerciseCandidate(
        scenario=scenario,
        givens=tuple(),
        goal=None,
        missing_fields=("scenario_id", "givens", "goal"),
        unresolved_fields=tuple(),
    )
    path_preparation = PathPreparation(
        outcome_code="guarded",
        summary="The extraction payload could not be parsed, so there is no safe teacher-side candidate for downstream use.",
        prepared_context=None,
        prepared_exercise=None,
        blocking_fields=("payload",),
        warning_codes=("invalid_extraction_payload",),
    )
    return TeacherStatementIngestionResult(
        contract_version=_CONTRACT_VERSION,
        outcome_code="guarded",
        summary="Teacher statement ingestion remained guarded because the extraction payload could not be parsed.",
        statement_text=statement_text,
        extraction_snapshot=snapshot,
        exercise_candidate=candidate,
        path_preparation=path_preparation,
        raw_extraction_payload=payload,
        issues=(
            IngestionIssue(
                code="invalid_extraction_payload",
                severity="error",
                field="payload",
                message=f"The extraction payload could not be parsed: {error}",
            ),
        ),
    )


# ── Main entry point ─────────────────────────────────────────────

def ingest_exercise_statement(
    statement_text: str,
    extraction_payload: str,
) -> TeacherStatementIngestionResult:
    """Parse one extracted statement payload into a stable application contract."""
    try:
        extraction = parse_statement_extraction_json(extraction_payload)
    except (json.JSONDecodeError, TypeError, ValueError) as exc:
        return _guarded_parse_failure(statement_text, extraction_payload, exc)

    extraction = _normalize_collinear_force_terms(extraction, statement_text)
    extraction = _normalize_contact_surface_scenario(extraction, statement_text)
    scenario = _scenario_hint(extraction)
    extraction = _prefer_vy_goal_for_vertical_motion(
        extraction,
        statement_text,
        scenario.resolved_scenario_id,
    )

    # ── Regime validation ──
    regime_issues = _validate_regime_segments(extraction.regime_segments)

    # ── Allowed rule families (new path or legacy fallback) ──
    allowed_families = _resolve_allowed_rule_families(
        scenario.resolved_scenario_id,
        extraction.regime_segments,
        extraction.phase_events,
    )

    # ── Symbol normalization (legacy path, still used for candidate) ──
    givens = _normalize_symbols(
        extraction.given_details,
        role="given",
    )
    goal = _normalize_goal(extraction.goal)

    # ── Candidate + issues ──
    base_issues = _candidate_issues(scenario, givens, goal)
    all_issues = tuple(list(base_issues) + regime_issues)

    candidate = _exercise_candidate(scenario, givens, goal)

    # ── Exercise building: scoped path ──
    scoped_exercise, scoped_issues = _build_scoped_exercise(
        statement_text, extraction,
        scenario.resolved_scenario_id,
        allowed_families,
    )
    all_issues = tuple(list(all_issues) + scoped_issues)

    prepared_exercise = scoped_exercise
    scoped_path_used = scoped_exercise is not None

    path_preparation = _path_preparation(
        statement_text, extraction, candidate, all_issues,
        override_exercise=prepared_exercise,
        scoped_path_used=scoped_path_used,
    )

    outcome_code = _overall_outcome_code(path_preparation)

    return TeacherStatementIngestionResult(
        contract_version=_CONTRACT_VERSION,
        outcome_code=outcome_code,
        summary=_summary(outcome_code, path_preparation),
        statement_text=statement_text,
        raw_extraction_payload=extraction_payload,
        extraction_snapshot=StatementExtractionSnapshot(
            scenario=scenario,
            givens=givens,
            goal=goal,
            phase_events=extraction.phase_events,
            regime_segments=extraction.regime_segments,
            regime_derived_families=allowed_families,
        ),
        exercise_candidate=candidate,
        path_preparation=path_preparation,
        issues=all_issues,
    )
