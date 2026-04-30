"""Central data model for the physics exercise pipeline.

Per ARCHITECTURE.md §"Core Data Structures" + §"Validation strategy"
(Stages 1/2/3) + §"Multi-goal exercises" + pr-details PR-05.

Output of LLM ingestion, input to the BFS solver.

Pydantic v2 model (used as `response_format` in Anthropic tool-use
extraction — see PR-04). Stage 1 validation is built into Pydantic
itself (types, range checks, enum membership, format regex). Stage 2
cross-reference validation lives in `validate_parsed_exercise()`.
Stage 3 reachability + outcome classification lives in
`check_solve_preconditions()` + `_classify_outcome()`.

Multi-goal model: ONE ParsedExercise carries `list[GoalSpec]` so a
single LLM extraction supports α/β/γ/... sub-questions in a Greek
high-school statement. The orchestrator (`generate_path_trees`) runs
ONE BFS per goal, returning `dict[goal_id, PathTree]`. Per-goal
`extra_known` overlays the shared `known` dict for parameter-variation
sub-questions (α: μ=0.3, β: μ=0.5).

KNOWN_REGIME_TAGS forward-reference: PR-13 ships the canonical set in
`regime_rule_registry.py`. PR-05 uses `_PLACEHOLDER_REGIME_TAGS`
(verbatim copy of the 13-entry set) so Stage 1 validation works
without circular imports. PR-13 acceptance asserts the placeholder
is removed and the import is rewired (drift guard).

Stage 3 forward-reference: per-goal reachability requires
`all_rules_for_exercise()` from PR-12. PR-05 ships the framework
(PreconditionReport dataclass, function signatures, _classify_outcome)
plus the production-ready non-reachability checks (given consistency,
collision warning). The reachability walk is a stub returning "ready"
for every goal until PR-12 wires it.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    computed_field,
    field_validator,
    model_validator,
)

from prototype_v3.shared_kernel.domain import (
    InvariantViolation,
    QuantityRef,
)

# ----------------------------------------------------------------------
# Forward-reference: KNOWN_REGIME_TAGS placeholder (cleaned up in PR-13)
# ----------------------------------------------------------------------
# Verbatim copy of the canonical set defined in PR-13's
# `regime_rule_registry.py`. PR-13 deletes this placeholder and
# rewires the import — see plan-deviations.md for the cleanup contract.
_PLACEHOLDER_REGIME_TAGS: frozenset[str] = frozenset(
    {
        "free_flight",
        "constant_acceleration",
        "uniform_velocity",
        "constant_acceleration_shared",
        "contact",
        "no_friction",
        "rough_surface",
        "moving_right",  # flat-frame motion direction
        "moving_left",  # flat-frame motion direction
        "inclined_plane",
        "sliding_down",  # inclined-frame motion direction
        "sliding_up",  # inclined-frame motion direction
        "projectile_launch",
    }
)

# Allowed PhaseEvent values (lowercase string enum per spec)
_KNOWN_EVENTS: frozenset[str] = frozenset({"apex", "ground_impact", "same_level"})

# RelationSpec.kind canonical list per ARCHITECTURE.md §"RelationSpec.kind"
_RELATION_KINDS: frozenset[str] = frozenset(
    {"same_x", "same_y", "same_dt", "same_ax", "same_as", "same_vm", "same_phi"}
)

# InteractionSpec.type canonical list (collision is OUT OF SCOPE for v3.0
# but accepted at Stage 1; Stage 3 emits collision_out_of_scope_v3 warning)
_INTERACTION_TYPES: frozenset[str] = frozenset({"encounter", "overtake", "collision"})

# Inclined-frame tag set — used by frame coherence checks
_INCLINED_DIRECTION_TAGS: frozenset[str] = frozenset({"sliding_down", "sliding_up"})
_FLAT_DIRECTION_TAGS: frozenset[str] = frozenset({"moving_right", "moving_left"})

# GoalSpec.id format per spec (pr-details PR-05 §7)
_GOAL_ID_PATTERN = r"^[a-z][a-z0-9_]*$"


# ----------------------------------------------------------------------
# Stage 2 ValidationError + suggestion templates
# ----------------------------------------------------------------------
@dataclass(frozen=True)
class ValidationError:
    """One Stage 2 cross-reference violation.

    severity: "error" blocks the pipeline; "warning" is informational
    (e.g. goal_extra_known_overrides_known is a warning per spec).
    """

    field: str
    code: str
    message: str
    suggestion: str = ""
    severity: Literal["error", "warning"] = "error"


# Suggestion templates per code. Each callable receives the partially-
# constructed ValidationError context and returns a one-line hint.
# Format-only here — the catalogue is the contract; concrete Greek/English
# wording is implementation-time work that can be refined without breaking
# the contract.
_SUGGESTION_TEMPLATES: dict[str, Callable[[dict[str, Any]], str]] = {
    "unknown_phase_in_regime": lambda ctx: (
        f"use a phase id that exists in body {ctx.get('body')}'s timeline: " f"{ctx.get('valid_phases', [])}"
    ),
    "unknown_phase_in_event": lambda ctx: (
        f"phase_events keys must be members of body {ctx.get('body')}'s phases: "
        f"{ctx.get('valid_phases', [])}"
    ),
    "unknown_body_in_relation": lambda ctx: (f"body indices must be in 1..{ctx.get('body_count', 0)}"),
    "unknown_phase_in_relation": lambda ctx: (
        f"phase {ctx.get('bad_phase')!r} is not declared in body " f"{ctx.get('body')}'s timeline"
    ),
    "unknown_body_in_n3_pair": lambda ctx: (
        f"NewtonThirdLawPair body indices must be in 1..{ctx.get('body_count', 0)}"
    ),
    "unknown_segment_in_n3_pair": lambda ctx: (
        "the segment (start, end) must appear as a SegmentRegime in BOTH bodies' timelines"
    ),
    "unknown_force_index_in_n3_pair": lambda ctx: (
        f"force index {ctx.get('idx')} must be referenced in known/goals/extra_known "
        "as f[xysn]<i> or F<i>/th_F<i>"
    ),
    "unknown_body_in_interaction": lambda ctx: (
        f"interaction body indices must be in 1..{ctx.get('body_count', 0)}"
    ),
    "unknown_phase_in_interaction": lambda ctx: (
        f"phase {ctx.get('bad_phase')!r} is not declared in body {ctx.get('body')}'s timeline"
    ),
    "timeline_gap": lambda ctx: (
        "consecutive segments must form a contiguous chain (no missing intermediate phase)"
    ),
    "timeline_overlap": lambda ctx: ("no two segments may share a phase other than their shared boundary"),
    "tag_coherence_inclined_free_flight": lambda ctx: (
        "remove either inclined_plane or free_flight (mutually exclusive frame regimes)"
    ),
    "tag_coherence_contact_free_flight": lambda ctx: (
        "remove either contact or free_flight (a body cannot be in contact and in free flight)"
    ),
    "tag_coherence_friction_no_friction": lambda ctx: (
        "remove either rough_surface or no_friction (contradictory)"
    ),
    "tag_coherence_direction_exclusive": lambda ctx: (
        "a segment cannot have both moving_right and moving_left, " "or both sliding_down and sliding_up"
    ),
    "tag_coherence_flat_direction_on_inclined": lambda ctx: (
        "use sliding_down/sliding_up on inclined segments (moving_right/_left are flat-only)"
    ),
    "tag_coherence_inclined_direction_on_flat": lambda ctx: (
        "sliding_down/sliding_up require inclined_plane on the same segment"
    ),
    "tag_coherence_direction_requires_friction": lambda ctx: (
        "motion-direction tags only meaningful with rough_surface; on no_friction segments they are no-ops"
    ),
    "tag_coherence_frame_conflict": lambda ctx: (
        "inclined_plane and any flat_surface tag are mutually exclusive"
    ),
    "frame_mismatch_in_relation": lambda ctx: (
        "same_ax requires both bodies in flat frame; same_as requires both in inclined frame"
    ),
    "same_phi_requires_unique_incline": lambda ctx: (
        "each body in a same_phi relation must have exactly one inclined segment"
    ),
    "force_index_unreferenced": lambda ctx: (
        f"force index {ctx.get('idx')} is referenced in known/goals but no segment carries it (or vice versa)"
    ),
    "invalid_goal_quantity": lambda ctx: (
        f"goal.quantity {ctx.get('quantity')!r} must reference an existing body and phase"
    ),
    "duplicate_goal_id": lambda ctx: (
        f"goal id {ctx.get('id')!r} appears more than once — every goal id must be unique"
    ),
    "goal_extra_known_overrides_known": lambda ctx: (
        f"key {ctx.get('key')!r} is in shared known with a different value; "
        "confirm intentional per-goal override"
    ),
}


# ----------------------------------------------------------------------
# Pydantic models
# ----------------------------------------------------------------------
class SegmentRegime(BaseModel):
    """Regime tags for a segment between two phases of the same body."""

    model_config = ConfigDict(extra="forbid")

    from_phase: str = Field(min_length=1)
    to_phase: str = Field(min_length=1)
    tags: list[str]

    @field_validator("tags")
    @classmethod
    def _tags_in_known_set(cls, v: list[str]) -> list[str]:
        unknown = set(v) - _PLACEHOLDER_REGIME_TAGS
        if unknown:
            raise ValueError(
                f"unknown regime tags: {sorted(unknown)}; " f"valid tags: {sorted(_PLACEHOLDER_REGIME_TAGS)}"
            )
        return v


class BodyTimeline(BaseModel):
    """Per-body phase structure: ordered phases + events + segment regimes."""

    model_config = ConfigDict(extra="forbid")

    body: int = Field(gt=0)
    phases: list[str] = Field(min_length=1)
    phase_events: dict[str, str]
    segment_regimes: list[SegmentRegime]

    @field_validator("phase_events")
    @classmethod
    def _events_must_be_known(cls, v: dict[str, str]) -> dict[str, str]:
        for phase_id, event in v.items():
            if event not in _KNOWN_EVENTS:
                raise ValueError(
                    f"unknown event {event!r} for phase {phase_id!r}; "
                    f"valid events: {sorted(_KNOWN_EVENTS)}"
                )
        return v

    @model_validator(mode="after")
    def _phases_consistent(self) -> BodyTimeline:
        phases = set(self.phases)
        # Rule 2: every phase_events key must be in phases
        for key in self.phase_events:
            if key not in phases:
                raise ValueError(f"phase_events key {key!r} not in body {self.body}'s phases {self.phases}")
        # Rule 4: every segment from_phase/to_phase must be in phases
        for seg in self.segment_regimes:
            if seg.from_phase not in phases:
                raise ValueError(f"segment from_phase {seg.from_phase!r} not in body {self.body}'s phases")
            if seg.to_phase not in phases:
                raise ValueError(f"segment to_phase {seg.to_phase!r} not in body {self.body}'s phases")
        return self


class InteractionSpec(BaseModel):
    """High-level cross-body interaction extracted by the LLM."""

    model_config = ConfigDict(extra="forbid")

    type: str
    body_phases: dict[int, str]
    axes: list[str]
    shared_time_from: dict[int, str] = Field(default_factory=dict)

    @field_validator("type")
    @classmethod
    def _type_in_canonical(cls, v: str) -> str:
        if v not in _INTERACTION_TYPES:
            raise ValueError(f"unknown InteractionSpec.type {v!r}; valid: {sorted(_INTERACTION_TYPES)}")
        return v


class RelationSpec(BaseModel):
    """Cross-body equality constraint (mapper-derived or LLM-emitted)."""

    model_config = ConfigDict(extra="forbid")

    kind: str
    body_a: int = Field(gt=0)
    body_b: int = Field(gt=0)
    phase_a: str
    phase_b: str
    end_phase_a: str = ""
    end_phase_b: str = ""

    @field_validator("kind")
    @classmethod
    def _kind_in_canonical(cls, v: str) -> str:
        if v not in _RELATION_KINDS:
            raise ValueError(f"unknown RelationSpec.kind {v!r}; valid: {sorted(_RELATION_KINDS)}")
        return v


class NewtonThirdLawPair(BaseModel):
    """Cross-body Newton 3rd-law action/reaction pair on a segment."""

    model_config = ConfigDict(extra="forbid")

    segment: tuple[str, str]
    body_a: int = Field(gt=0)
    force_index_a: int = Field(gt=0)
    body_b: int = Field(gt=0)
    force_index_b: int = Field(gt=0)


class GoalSpec(BaseModel):
    """One sub-question of an exercise."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=_GOAL_ID_PATTERN)
    label: str
    quantity: str
    extra_known: dict[str, float] = Field(default_factory=dict)


class ParsedExercise(BaseModel):
    """Top-level exercise model — input to the BFS solver."""

    model_config = ConfigDict(extra="forbid")

    body_timelines: list[BodyTimeline] = Field(min_length=1)
    known: dict[str, float]
    goals: list[GoalSpec] = Field(min_length=1)
    interactions: list[InteractionSpec] = Field(default_factory=list)
    relations: list[RelationSpec] = Field(default_factory=list)
    newton_third_law_pairs: list[NewtonThirdLawPair] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _strip_computed_fields(cls, data: Any) -> Any:
        """Round-trip robustness: strip `body_count` from inputs.

        `body_count` is a computed_field — Pydantic includes it in
        `model_dump_json()` by default. Re-loading that JSON would otherwise
        fail because `extra="forbid"`. Strip it here so dump/load round-trips
        cleanly.
        """
        if isinstance(data, dict) and "body_count" in data:
            data = {k: v for k, v in data.items() if k != "body_count"}
        return data

    @computed_field
    @property
    def body_count(self) -> int:
        """Derived from body_timelines length — never carried as a separate field."""
        return len(self.body_timelines)

    @model_validator(mode="after")
    def validate_structure(self) -> ParsedExercise:
        """14 cross-reference rules per spec lines 315–340."""
        # Rule 1: body indices unique and form 1..body_count
        body_indices = [t.body for t in self.body_timelines]
        if len(body_indices) != len(set(body_indices)):
            raise ValueError("body indices in body_timelines must be unique")
        expected = list(range(1, len(body_indices) + 1))
        if sorted(body_indices) != expected:
            raise ValueError(
                f"body indices must form contiguous range 1..{len(body_indices)}; got {sorted(body_indices)}"
            )

        # Rule 6: every QuantityRef render in `known`, every `goal.quantity`,
        # every `goal.extra_known` key must parse cleanly.
        for key in self.known:
            try:
                QuantityRef.from_render(key)
            except InvariantViolation as exc:
                raise ValueError(f"known key {key!r} cannot parse as QuantityRef render: {exc}") from exc
        for goal in self.goals:
            try:
                QuantityRef.from_render(goal.quantity)
            except InvariantViolation as exc:
                raise ValueError(
                    f"goal.quantity {goal.quantity!r} cannot parse as QuantityRef render: {exc}"
                ) from exc
            for key in goal.extra_known:
                try:
                    QuantityRef.from_render(key)
                except InvariantViolation as exc:
                    raise ValueError(f"goal.extra_known key {key!r} cannot parse: {exc}") from exc

        # Rule 10: NewtonThirdLawPair body_a != body_b; both ≤ body_count
        for n3 in self.newton_third_law_pairs:
            if n3.body_a == n3.body_b:
                raise ValueError(
                    f"NewtonThirdLawPair body_a == body_b ({n3.body_a}) — must be distinct bodies"
                )

        return self


# ----------------------------------------------------------------------
# Stage 2 — validate_parsed_exercise
# ----------------------------------------------------------------------
def _suggestion(code: str, ctx: dict[str, Any]) -> str:
    template = _SUGGESTION_TEMPLATES.get(code)
    return template(ctx) if template else ""


def _force_index_pattern() -> re.Pattern[str]:
    """Match force-related render strings: f[xysn]{i}, F{i}, th_F{i} (any scope)."""
    return re.compile(r"^(?:f[xysn]|F|th_F)(\d+)(?:\||$)")


def _segment_inclined(seg: SegmentRegime) -> bool:
    return "inclined_plane" in seg.tags


def validate_parsed_exercise(exercise: ParsedExercise) -> list[ValidationError]:
    """Run Stage 2 cross-reference checks. Returns one ValidationError per violation."""
    errors: list[ValidationError] = []
    body_count = exercise.body_count
    timelines_by_body = {t.body: t for t in exercise.body_timelines}

    # Tag coherence — inspected per segment per body
    for ti, timeline in enumerate(exercise.body_timelines):
        for si, seg in enumerate(timeline.segment_regimes):
            tag_set = set(seg.tags)
            field = f"body_timelines[{ti}].segment_regimes[{si}].tags"
            ctx = {"body": timeline.body, "tags": list(seg.tags)}

            if "inclined_plane" in tag_set and "free_flight" in tag_set:
                errors.append(
                    ValidationError(
                        field=field,
                        code="tag_coherence_inclined_free_flight",
                        message="segment has both inclined_plane and free_flight",
                        suggestion=_suggestion("tag_coherence_inclined_free_flight", ctx),
                    )
                )
            if "contact" in tag_set and "free_flight" in tag_set:
                errors.append(
                    ValidationError(
                        field=field,
                        code="tag_coherence_contact_free_flight",
                        message="segment has both contact and free_flight",
                        suggestion=_suggestion("tag_coherence_contact_free_flight", ctx),
                    )
                )
            if "rough_surface" in tag_set and "no_friction" in tag_set:
                errors.append(
                    ValidationError(
                        field=field,
                        code="tag_coherence_friction_no_friction",
                        message="segment has both rough_surface and no_friction",
                        suggestion=_suggestion("tag_coherence_friction_no_friction", ctx),
                    )
                )
            # Direction exclusivity — both flat (right+left) or both inclined (down+up)
            flat_dirs = tag_set & _FLAT_DIRECTION_TAGS
            inc_dirs = tag_set & _INCLINED_DIRECTION_TAGS
            if len(flat_dirs) > 1 or len(inc_dirs) > 1:
                errors.append(
                    ValidationError(
                        field=field,
                        code="tag_coherence_direction_exclusive",
                        message="segment has mutually exclusive direction tags",
                        suggestion=_suggestion("tag_coherence_direction_exclusive", ctx),
                    )
                )
            # Flat-direction on inclined segment
            if "inclined_plane" in tag_set and flat_dirs:
                errors.append(
                    ValidationError(
                        field=field,
                        code="tag_coherence_flat_direction_on_inclined",
                        message=f"flat-frame direction tag on inclined segment: {sorted(flat_dirs)}",
                        suggestion=_suggestion("tag_coherence_flat_direction_on_inclined", ctx),
                    )
                )
            # Inclined-direction without inclined_plane
            if inc_dirs and "inclined_plane" not in tag_set:
                errors.append(
                    ValidationError(
                        field=field,
                        code="tag_coherence_inclined_direction_on_flat",
                        message=f"inclined-frame direction tag without inclined_plane: {sorted(inc_dirs)}",
                        suggestion=_suggestion("tag_coherence_inclined_direction_on_flat", ctx),
                    )
                )
            # Direction tags require friction (semantically) — but the spec
            # describes the effect as "no-op" rather than a hard error.
            # Some acceptance fixtures (e.g. inclined_smooth) document the
            # motion direction even on no-friction segments. Downgraded to
            # warning so fixtures pass while still surfacing noisy specs.
            all_dirs = flat_dirs | inc_dirs
            if all_dirs and "rough_surface" not in tag_set:
                errors.append(
                    ValidationError(
                        field=field,
                        code="tag_coherence_direction_requires_friction",
                        message=f"direction tag without rough_surface (no-op): {sorted(all_dirs)}",
                        suggestion=_suggestion("tag_coherence_direction_requires_friction", ctx),
                        severity="warning",
                    )
                )

    # Cross-checks for the model_construct path (inconsistencies that bypass
    # Pydantic's field validators because of model_construct usage).
    for ti, timeline in enumerate(exercise.body_timelines):
        phase_set = set(timeline.phases)
        for si, seg in enumerate(timeline.segment_regimes):
            if seg.from_phase not in phase_set or seg.to_phase not in phase_set:
                errors.append(
                    ValidationError(
                        field=f"body_timelines[{ti}].segment_regimes[{si}]",
                        code="unknown_phase_in_regime",
                        message=(
                            f"segment phases ({seg.from_phase}, {seg.to_phase}) "
                            f"not in body {timeline.body}'s phases {timeline.phases}"
                        ),
                        suggestion=_suggestion(
                            "unknown_phase_in_regime",
                            {"body": timeline.body, "valid_phases": list(timeline.phases)},
                        ),
                    )
                )
        for phase_id in timeline.phase_events:
            if phase_id not in phase_set:
                errors.append(
                    ValidationError(
                        field=f"body_timelines[{ti}].phase_events.{phase_id}",
                        code="unknown_phase_in_event",
                        message=(
                            f"phase_events key {phase_id!r} not in body "
                            f"{timeline.body}'s phases {timeline.phases}"
                        ),
                        suggestion=_suggestion(
                            "unknown_phase_in_event",
                            {"body": timeline.body, "valid_phases": list(timeline.phases)},
                        ),
                    )
                )

    # Relations: body and phase consistency, frame mismatch, same_phi uniqueness
    for ri, rel in enumerate(exercise.relations):
        for body in (rel.body_a, rel.body_b):
            if body < 1 or body > body_count:
                errors.append(
                    ValidationError(
                        field=f"relations[{ri}]",
                        code="unknown_body_in_relation",
                        message=f"body index {body} not in 1..{body_count}",
                        suggestion=_suggestion("unknown_body_in_relation", {"body_count": body_count}),
                    )
                )
        # Skip phase checks for same_phi (its phase fields are ignored per spec)
        if rel.kind != "same_phi":
            for body, phase in (
                (rel.body_a, rel.phase_a),
                (rel.body_b, rel.phase_b),
                (rel.body_a, rel.end_phase_a),
                (rel.body_b, rel.end_phase_b),
            ):
                if phase == "":
                    continue  # optional end_phase fields
                tl = timelines_by_body.get(body)
                if tl is None or phase not in tl.phases:
                    errors.append(
                        ValidationError(
                            field=f"relations[{ri}]",
                            code="unknown_phase_in_relation",
                            message=f"phase {phase!r} not in body {body}'s timeline",
                            suggestion=_suggestion(
                                "unknown_phase_in_relation",
                                {"body": body, "bad_phase": phase},
                            ),
                        )
                    )
        # Frame mismatch
        if rel.kind in ("same_ax", "same_as"):
            tl_a = timelines_by_body.get(rel.body_a)
            tl_b = timelines_by_body.get(rel.body_b)
            if tl_a and tl_b:
                seg_a = next(
                    (
                        s
                        for s in tl_a.segment_regimes
                        if s.from_phase == rel.phase_a and s.to_phase == rel.end_phase_a
                    ),
                    None,
                )
                seg_b = next(
                    (
                        s
                        for s in tl_b.segment_regimes
                        if s.from_phase == rel.phase_b and s.to_phase == rel.end_phase_b
                    ),
                    None,
                )
                if seg_a and seg_b:
                    a_inclined = _segment_inclined(seg_a)
                    b_inclined = _segment_inclined(seg_b)
                    if rel.kind == "same_ax" and (a_inclined or b_inclined):
                        errors.append(
                            ValidationError(
                                field=f"relations[{ri}]",
                                code="frame_mismatch_in_relation",
                                message="same_ax requires both bodies in flat frame",
                                suggestion=_suggestion("frame_mismatch_in_relation", {}),
                            )
                        )
                    if rel.kind == "same_as" and not (a_inclined and b_inclined):
                        errors.append(
                            ValidationError(
                                field=f"relations[{ri}]",
                                code="frame_mismatch_in_relation",
                                message="same_as requires both bodies in inclined frame",
                                suggestion=_suggestion("frame_mismatch_in_relation", {}),
                            )
                        )
        # same_phi unique-incline check
        if rel.kind == "same_phi":
            for body in (rel.body_a, rel.body_b):
                tl = timelines_by_body.get(body)
                if tl:
                    inclined_segs = [s for s in tl.segment_regimes if _segment_inclined(s)]
                    if len(inclined_segs) != 1:
                        errors.append(
                            ValidationError(
                                field=f"relations[{ri}]",
                                code="same_phi_requires_unique_incline",
                                message=(
                                    f"body {body} has {len(inclined_segs)} inclined segments; "
                                    "same_phi requires exactly 1"
                                ),
                                suggestion=_suggestion("same_phi_requires_unique_incline", {"body": body}),
                            )
                        )

    # NewtonThirdLawPair consistency
    force_idx_re = _force_index_pattern()
    referenced_force_indices: set[int] = set()
    for source in (
        list(exercise.known.keys()),
        [g.quantity for g in exercise.goals],
        *(list(g.extra_known.keys()) for g in exercise.goals),
    ):
        for key in source:
            m = force_idx_re.match(key)
            if m:
                referenced_force_indices.add(int(m.group(1)))

    for ni, n3 in enumerate(exercise.newton_third_law_pairs):
        for body in (n3.body_a, n3.body_b):
            if body < 1 or body > body_count:
                errors.append(
                    ValidationError(
                        field=f"newton_third_law_pairs[{ni}]",
                        code="unknown_body_in_n3_pair",
                        message=f"body index {body} not in 1..{body_count}",
                        suggestion=_suggestion("unknown_body_in_n3_pair", {"body_count": body_count}),
                    )
                )
        # Segment must appear in both bodies' timelines
        tl_a = timelines_by_body.get(n3.body_a)
        tl_b = timelines_by_body.get(n3.body_b)
        seg_pair = n3.segment

        def _has_segment(tl: BodyTimeline | None, sp: tuple[str, str]) -> bool:
            if tl is None:
                return False
            return any((s.from_phase, s.to_phase) == sp for s in tl.segment_regimes)

        if not (_has_segment(tl_a, seg_pair) and _has_segment(tl_b, seg_pair)):
            errors.append(
                ValidationError(
                    field=f"newton_third_law_pairs[{ni}]",
                    code="unknown_segment_in_n3_pair",
                    message=(f"segment {seg_pair} not present in both body {n3.body_a} and body {n3.body_b}"),
                    suggestion=_suggestion("unknown_segment_in_n3_pair", {}),
                )
            )
        # Force-index existence in known/goals/extra_known
        for idx in (n3.force_index_a, n3.force_index_b):
            if idx not in referenced_force_indices:
                errors.append(
                    ValidationError(
                        field=f"newton_third_law_pairs[{ni}]",
                        code="unknown_force_index_in_n3_pair",
                        message=(f"force index {idx} not referenced in known/goals/extra_known"),
                        suggestion=_suggestion("unknown_force_index_in_n3_pair", {"idx": idx}),
                    )
                )

    # Interactions
    for ii, inter in enumerate(exercise.interactions):
        for body in inter.body_phases:
            if body < 1 or body > body_count:
                errors.append(
                    ValidationError(
                        field=f"interactions[{ii}].body_phases",
                        code="unknown_body_in_interaction",
                        message=f"body index {body} not in 1..{body_count}",
                        suggestion=_suggestion("unknown_body_in_interaction", {"body_count": body_count}),
                    )
                )
        for body, phase in inter.body_phases.items():
            tl = timelines_by_body.get(body)
            if tl and phase not in tl.phases:
                errors.append(
                    ValidationError(
                        field=f"interactions[{ii}].body_phases.{body}",
                        code="unknown_phase_in_interaction",
                        message=f"phase {phase!r} not in body {body}'s timeline",
                        suggestion=_suggestion(
                            "unknown_phase_in_interaction",
                            {"body": body, "bad_phase": phase},
                        ),
                    )
                )

    # Goal cross-reference checks
    seen_ids: dict[str, int] = {}
    for gi, goal in enumerate(exercise.goals):
        # Quantity must reference existing body+phase
        try:
            ref = QuantityRef.from_render(goal.quantity)
        except InvariantViolation:
            ref = None
        if ref is not None:
            valid_quantity = True
            if ref.body is not None and (ref.body < 1 or ref.body > body_count):
                valid_quantity = False
            if ref.body is not None and ref.phase is not None:
                tl = timelines_by_body.get(ref.body)
                if tl is None or ref.phase not in tl.phases:
                    valid_quantity = False
                if ref.end_phase and tl and ref.end_phase not in tl.phases:
                    valid_quantity = False
            if not valid_quantity:
                errors.append(
                    ValidationError(
                        field=f"goals[{gi}].quantity",
                        code="invalid_goal_quantity",
                        message=f"goal.quantity {goal.quantity!r} references non-existent body/phase",
                        suggestion=_suggestion("invalid_goal_quantity", {"quantity": goal.quantity}),
                    )
                )
        # Duplicate id
        if goal.id in seen_ids:
            errors.append(
                ValidationError(
                    field=f"goals[{gi}].id",
                    code="duplicate_goal_id",
                    message=f"goal id {goal.id!r} appears more than once",
                    suggestion=_suggestion("duplicate_goal_id", {"id": goal.id}),
                )
            )
        seen_ids[goal.id] = gi
        # extra_known overrides
        for key, value in goal.extra_known.items():
            if key in exercise.known and exercise.known[key] != value:
                errors.append(
                    ValidationError(
                        field=f"goals[{gi}].extra_known.{key}",
                        code="goal_extra_known_overrides_known",
                        message=(f"key {key!r} overrides shared known " f"({exercise.known[key]} → {value})"),
                        suggestion=_suggestion("goal_extra_known_overrides_known", {"key": key}),
                        severity="warning",
                    )
                )

    return errors


# ----------------------------------------------------------------------
# Stage 3 — PreconditionReport + check_solve_preconditions + _classify_outcome
# ----------------------------------------------------------------------
@dataclass(frozen=True)
class IngestionIssue:
    """One operational issue surfaced to the application layer."""

    code: str
    severity: Literal["error", "warning", "info"]
    field: str
    message: str


@dataclass(frozen=True)
class PreconditionReport:
    """Stage 3 report on solve preconditions per goal + exercise-wide warnings."""

    ok: bool
    summary: str
    blocking_fields: dict[str, tuple[str, ...]]
    warning_codes: tuple[str, ...]
    issues: tuple[IngestionIssue, ...]
    per_goal_outcome: dict[str, str]


def check_solve_preconditions(exercise: ParsedExercise) -> PreconditionReport:
    """Stage 3 — diagnostic-only.

    Real checks: given consistency (already enforced by Stage 1 for known
    parseability) + collision out-of-scope warning.

    Stub: per-goal reachability returns "ready" for every goal until PR-12
    wires `all_rules_for_exercise()`. The framework around it (
    `per_goal_outcome` keyed by goal_id, `blocking_fields` per goal,
    aggregate `ok` flag) is fully production-ready.
    """
    warning_codes: list[str] = []
    issues: list[IngestionIssue] = []

    # Out-of-scope interactions — collision (OQ-2)
    for ii, inter in enumerate(exercise.interactions):
        if inter.type == "collision":
            warning_codes.append("collision_out_of_scope_v3")
            issues.append(
                IngestionIssue(
                    code="collision_out_of_scope_v3",
                    severity="warning",
                    field=f"interactions[{ii}].type",
                    message="collision physics is deferred to v3.x; this exercise needs review",
                )
            )
            break  # one warning is enough at exercise level

    # Per-goal reachability — STUB until PR-12. Every goal is "ready" with
    # no blocking fields. PR-12 replaces this loop with the actual rule-graph
    # walk over `all_rules_for_exercise(exercise)`.
    per_goal_outcome: dict[str, str] = {}
    blocking_fields: dict[str, tuple[str, ...]] = {}
    for goal in exercise.goals:
        per_goal_outcome[goal.id] = "ready"
        blocking_fields[goal.id] = ()

    # Aggregate ok = every goal ready AND no warnings
    any_unreachable = any(v == "fallback" for v in per_goal_outcome.values())
    ok = (not any_unreachable) and (not warning_codes)

    summary = "ready" if ok else "needs_review" if not any_unreachable else "fallback"
    return PreconditionReport(
        ok=ok,
        summary=summary,
        blocking_fields=blocking_fields,
        warning_codes=tuple(warning_codes),
        issues=tuple(issues),
        per_goal_outcome=per_goal_outcome,
    )


def _classify_outcome(report: PreconditionReport) -> str:
    """Decision rules per ARCHITECTURE.md §"_classify_outcome".

    Total over PreconditionReport input domain. `guarded` is upstream-only
    (Stage 1/2 unrecoverable failures); `weak` is reserved.
    """
    any_goal_unreachable = any(outcome == "fallback" for outcome in report.per_goal_outcome.values())
    if any_goal_unreachable:
        return "fallback"
    if report.warning_codes:
        return "needs_review"
    return "ready"


__all__ = [
    "_PLACEHOLDER_REGIME_TAGS",
    "_SUGGESTION_TEMPLATES",
    "BodyTimeline",
    "GoalSpec",
    "IngestionIssue",
    "InteractionSpec",
    "NewtonThirdLawPair",
    "ParsedExercise",
    "PreconditionReport",
    "RelationSpec",
    "SegmentRegime",
    "ValidationError",
    "_classify_outcome",
    "check_solve_preconditions",
    "validate_parsed_exercise",
]
