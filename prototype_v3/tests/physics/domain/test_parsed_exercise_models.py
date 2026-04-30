"""Stage 1 / Pydantic-level tests for parsed_exercise.py models.

Per ARCHITECTURE.md §"Core Data Structures" — covers construction,
field constraints, format checks, and the model-validator's 14 cross-
reference rules. Tests target what Pydantic enforces; cross-reference
catalogue (Stage 2) lives in test_parsed_exercise_stage2.py.

Conventions:
  - Each model has its own TestX class.
  - Each rule of validate_structure has its own test method.
  - Construction tests use minimal valid inputs; failure tests vary
    one field at a time.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from prototype_v3.subject_modules.physics.domain.parsed_exercise import (
    _PLACEHOLDER_REGIME_TAGS,
    BodyTimeline,
    GoalSpec,
    InteractionSpec,
    NewtonThirdLawPair,
    ParsedExercise,
    RelationSpec,
    SegmentRegime,
)


# ----------------------------------------------------------------------
# Helpers — minimal valid models for composition
# ----------------------------------------------------------------------
def _minimal_segment(
    from_phase: str = "p0",
    to_phase: str = "p1",
    tags: tuple[str, ...] = ("free_flight",),
) -> SegmentRegime:
    return SegmentRegime(from_phase=from_phase, to_phase=to_phase, tags=list(tags))


def _minimal_timeline(body: int = 1) -> BodyTimeline:
    return BodyTimeline(
        body=body,
        phases=["p0", "p1"],
        phase_events={},
        segment_regimes=[_minimal_segment()],
    )


def _minimal_goal(id: str = "alpha", quantity: str = "vy|p1|b1") -> GoalSpec:
    return GoalSpec(id=id, label="ταχύτητα", quantity=quantity)


def _minimal_exercise(
    *,
    timelines: list[BodyTimeline] | None = None,
    known: dict[str, float] | None = None,
    goals: list[GoalSpec] | None = None,
    interactions: list[InteractionSpec] | None = None,
    relations: list[RelationSpec] | None = None,
    n3_pairs: list[NewtonThirdLawPair] | None = None,
) -> ParsedExercise:
    return ParsedExercise(
        body_timelines=timelines or [_minimal_timeline()],
        known=known or {"m|b1": 1.0, "g": 9.81},
        goals=goals or [_minimal_goal()],
        interactions=interactions or [],
        relations=relations or [],
        newton_third_law_pairs=n3_pairs or [],
    )


# ----------------------------------------------------------------------
# SegmentRegime
# ----------------------------------------------------------------------
class TestSegmentRegime:
    def test_minimal_construction(self) -> None:
        s = SegmentRegime(from_phase="p0", to_phase="p1", tags=["free_flight"])
        assert s.from_phase == "p0"
        assert s.to_phase == "p1"
        assert s.tags == ["free_flight"]

    def test_empty_from_phase_rejected(self) -> None:
        with pytest.raises(ValidationError):
            SegmentRegime(from_phase="", to_phase="p1", tags=["free_flight"])

    def test_empty_to_phase_rejected(self) -> None:
        with pytest.raises(ValidationError):
            SegmentRegime(from_phase="p0", to_phase="", tags=["free_flight"])

    @pytest.mark.parametrize("bad_tag", ["unknown_regime", "FREE_FLIGHT", "free flight"])
    def test_unknown_tag_rejected(self, bad_tag: str) -> None:
        with pytest.raises(ValidationError):
            SegmentRegime(from_phase="p0", to_phase="p1", tags=[bad_tag])

    def test_all_placeholder_tags_accepted(self) -> None:
        # Sanity: every tag in the placeholder set is acceptable individually
        for tag in _PLACEHOLDER_REGIME_TAGS:
            SegmentRegime(from_phase="p0", to_phase="p1", tags=[tag])

    def test_multiple_tags_accepted(self) -> None:
        s = SegmentRegime(
            from_phase="p0", to_phase="p1", tags=["rough_surface", "moving_right"]
        )
        assert "rough_surface" in s.tags
        assert "moving_right" in s.tags


# ----------------------------------------------------------------------
# BodyTimeline
# ----------------------------------------------------------------------
class TestBodyTimeline:
    def test_minimal_construction(self) -> None:
        t = _minimal_timeline()
        assert t.body == 1
        assert t.phases == ["p0", "p1"]

    def test_body_must_be_positive(self) -> None:
        with pytest.raises(ValidationError):
            BodyTimeline(body=0, phases=["p0"], phase_events={}, segment_regimes=[])

    def test_negative_body_rejected(self) -> None:
        with pytest.raises(ValidationError):
            BodyTimeline(body=-1, phases=["p0"], phase_events={}, segment_regimes=[])

    def test_empty_phases_rejected(self) -> None:
        with pytest.raises(ValidationError):
            BodyTimeline(body=1, phases=[], phase_events={}, segment_regimes=[])

    def test_phase_event_keys_must_be_in_phases(self) -> None:
        # Rule 2: every phase_events key must be in phases
        with pytest.raises(ValidationError, match="phase"):
            BodyTimeline(
                body=1,
                phases=["p0", "p1"],
                phase_events={"p99": "apex"},  # p99 not in phases
                segment_regimes=[_minimal_segment()],
            )

    def test_phase_event_values_must_be_known_event(self) -> None:
        # Rule 3: every phase_events value must be a member of PhysicsEvent
        with pytest.raises(ValidationError, match="event"):
            BodyTimeline(
                body=1,
                phases=["p0", "p1"],
                phase_events={"p1": "unknown_event"},
                segment_regimes=[_minimal_segment()],
            )

    @pytest.mark.parametrize("event", ["apex", "ground_impact", "same_level"])
    def test_known_events_accepted(self, event: str) -> None:
        BodyTimeline(
            body=1,
            phases=["p0", "p1"],
            phase_events={"p1": event},
            segment_regimes=[_minimal_segment()],
        )

    def test_segment_from_phase_must_be_in_phases(self) -> None:
        # Rule 4: from_phase must be in phases
        with pytest.raises(ValidationError, match="phase"):
            BodyTimeline(
                body=1,
                phases=["p0", "p1"],
                phase_events={},
                segment_regimes=[_minimal_segment(from_phase="p99", to_phase="p1")],
            )

    def test_segment_to_phase_must_be_in_phases(self) -> None:
        # Rule 4: to_phase must be in phases (covers the second branch in
        # the validate_structure loop that the from_phase test misses)
        with pytest.raises(ValidationError, match="phase"):
            BodyTimeline(
                body=1,
                phases=["p0", "p1"],
                phase_events={},
                segment_regimes=[_minimal_segment(from_phase="p0", to_phase="p99")],
            )


# ----------------------------------------------------------------------
# GoalSpec
# ----------------------------------------------------------------------
class TestGoalSpec:
    def test_minimal_construction(self) -> None:
        g = GoalSpec(id="alpha", label="ταχύτητα", quantity="vy|p1|b1")
        assert g.id == "alpha"
        assert g.extra_known == {}

    def test_extra_known_optional(self) -> None:
        g = GoalSpec(id="alpha", label="x", quantity="vy|p1|b1")
        assert g.extra_known == {}

    def test_extra_known_populated(self) -> None:
        g = GoalSpec(
            id="beta",
            label="x",
            quantity="vy|p1|b1",
            extra_known={"mu|b1": 0.5},
        )
        assert g.extra_known == {"mu|b1": 0.5}

    @pytest.mark.parametrize(
        "bad_id",
        [
            "",  # empty
            "Alpha",  # uppercase letter
            "1alpha",  # starts with digit
            "alpha-1",  # hyphen
            "alpha 1",  # whitespace
            "αλφα",  # non-ASCII
            "_alpha",  # starts with underscore
        ],
    )
    def test_id_regex_enforced_in_pydantic(self, bad_id: str) -> None:
        # Reading A: format checks live in Pydantic (Stage 1). Cross-reference
        # uniqueness lives in Stage 2 (test_parsed_exercise_stage2.py).
        with pytest.raises(ValidationError):
            GoalSpec(id=bad_id, label="x", quantity="vy|p1|b1")

    @pytest.mark.parametrize("ok_id", ["alpha", "q1", "alpha_1", "x_y_z", "a", "z9"])
    def test_id_regex_accepts_valid_identifiers(self, ok_id: str) -> None:
        GoalSpec(id=ok_id, label="x", quantity="vy|p1|b1")


# ----------------------------------------------------------------------
# RelationSpec
# ----------------------------------------------------------------------
class TestRelationSpec:
    @pytest.mark.parametrize(
        "kind",
        ["same_x", "same_y", "same_dt", "same_ax", "same_as", "same_vm", "same_phi"],
    )
    def test_canonical_kinds_accepted(self, kind: str) -> None:
        r = RelationSpec(
            kind=kind, body_a=1, body_b=2, phase_a="p0", phase_b="p0"
        )
        assert r.kind == kind

    def test_unknown_kind_rejected(self) -> None:
        with pytest.raises(ValidationError):
            RelationSpec(
                kind="same_unknown", body_a=1, body_b=2, phase_a="p0", phase_b="p0"
            )

    def test_default_end_phases_empty_strings(self) -> None:
        r = RelationSpec(kind="same_x", body_a=1, body_b=2, phase_a="p0", phase_b="p0")
        assert r.end_phase_a == ""
        assert r.end_phase_b == ""


# ----------------------------------------------------------------------
# NewtonThirdLawPair
# ----------------------------------------------------------------------
class TestNewtonThirdLawPair:
    def test_minimal_construction(self) -> None:
        n = NewtonThirdLawPair(
            segment=("p0", "p1"),
            body_a=1,
            force_index_a=1,
            body_b=2,
            force_index_b=2,
        )
        assert n.body_a == 1
        assert n.body_b == 2
        assert n.segment == ("p0", "p1")

    def test_body_a_must_be_positive(self) -> None:
        with pytest.raises(ValidationError):
            NewtonThirdLawPair(
                segment=("p0", "p1"),
                body_a=0,
                force_index_a=1,
                body_b=1,
                force_index_b=2,
            )

    def test_force_indices_must_be_positive(self) -> None:
        with pytest.raises(ValidationError):
            NewtonThirdLawPair(
                segment=("p0", "p1"),
                body_a=1,
                force_index_a=0,
                body_b=2,
                force_index_b=1,
            )


# ----------------------------------------------------------------------
# InteractionSpec
# ----------------------------------------------------------------------
class TestInteractionSpec:
    @pytest.mark.parametrize("itype", ["encounter", "overtake", "collision"])
    def test_canonical_types_accepted(self, itype: str) -> None:
        i = InteractionSpec(
            type=itype, body_phases={1: "p0", 2: "p0"}, axes=["x"]
        )
        assert i.type == itype

    def test_unknown_type_rejected(self) -> None:
        with pytest.raises(ValidationError):
            InteractionSpec(
                type="random", body_phases={1: "p0", 2: "p0"}, axes=["x"]
            )

    @pytest.mark.parametrize("axes", [["x"], ["y"], ["x", "y"]])
    def test_canonical_axes(self, axes: list[str]) -> None:
        InteractionSpec(type="encounter", body_phases={1: "p0", 2: "p0"}, axes=axes)


# ----------------------------------------------------------------------
# ParsedExercise — top-level + computed fields + structure invariants
# ----------------------------------------------------------------------
class TestParsedExercise:
    def test_minimal_construction(self) -> None:
        ex = _minimal_exercise()
        assert ex.body_count == 1
        assert len(ex.goals) == 1

    def test_body_count_derived_from_timelines(self) -> None:
        ex = _minimal_exercise(
            timelines=[_minimal_timeline(body=1), _minimal_timeline(body=2)]
        )
        assert ex.body_count == 2

    def test_body_count_silently_stripped_from_inputs(self) -> None:
        # body_count is a computed_field. Round-trip robustness requires
        # accepting (and ignoring) it on input — see _strip_computed_fields
        # model_validator. Asserting the input is silently stripped, not
        # rejected, is the documented contract.
        ex = ParsedExercise.model_validate(
            {
                "body_timelines": [_minimal_timeline().model_dump()],
                "known": {},
                "goals": [_minimal_goal().model_dump()],
                "body_count": 99,  # silently stripped
            }
        )
        # Computed field reflects actual body_timelines length, not the input
        assert ex.body_count == 1

    def test_empty_body_timelines_rejected(self) -> None:
        # Rule 1: body_timelines non-empty
        with pytest.raises(ValidationError):
            ParsedExercise(
                body_timelines=[],
                known={},
                goals=[_minimal_goal()],
            )

    def test_empty_goals_rejected_at_pydantic_level(self) -> None:
        # Reading A: empty goals is Stage 1 (Pydantic min_length=1)
        with pytest.raises(ValidationError):
            ParsedExercise(
                body_timelines=[_minimal_timeline()],
                known={},
                goals=[],
            )

    def test_body_indices_must_be_unique(self) -> None:
        # Rule 1: body indices unique
        with pytest.raises(ValidationError, match=r"unique|body"):
            ParsedExercise(
                body_timelines=[
                    _minimal_timeline(body=1),
                    _minimal_timeline(body=1),  # duplicate
                ],
                known={},
                goals=[_minimal_goal()],
            )

    def test_body_indices_must_form_contiguous_range(self) -> None:
        # Rule 1: body indices form 1..body_count (no gaps)
        with pytest.raises(ValidationError, match=r"1\.\.|contiguous|body"):
            ParsedExercise(
                body_timelines=[
                    _minimal_timeline(body=1),
                    _minimal_timeline(body=3),  # gap at 2
                ],
                known={},
                goals=[_minimal_goal()],
            )

    def test_invalid_known_render_string_rejected(self) -> None:
        # Rule 6: every known key must parse via QuantityRef.from_render
        with pytest.raises(ValidationError, match=r"known|render|parse"):
            ParsedExercise(
                body_timelines=[_minimal_timeline()],
                known={"invalid|key|with|extra|parts": 1.0},
                goals=[_minimal_goal()],
            )

    def test_invalid_goal_quantity_render_rejected(self) -> None:
        # Rule 6: goal.quantity must parse via QuantityRef.from_render.
        # A string with empty parts (e.g. "x|||") is malformed per IBD-1.
        with pytest.raises(ValidationError, match=r"quantity|render|parse|empty"):
            ParsedExercise(
                body_timelines=[_minimal_timeline()],
                known={},
                goals=[_minimal_goal(quantity="x|||")],
            )

    def test_invalid_goal_extra_known_render_rejected(self) -> None:
        # Rule 6: every goal.extra_known key must parse via QuantityRef.from_render.
        with pytest.raises(ValidationError, match=r"extra_known|render|parse|empty"):
            ParsedExercise(
                body_timelines=[_minimal_timeline()],
                known={},
                goals=[
                    GoalSpec(
                        id="alpha",
                        label="x",
                        quantity="vy|p1|b1",
                        extra_known={"x|||": 1.0},
                    )
                ],
            )

    def test_n3_pair_with_same_body_a_and_b_rejected(self) -> None:
        # Rule 10: NewtonThirdLawPair body_a != body_b
        with pytest.raises(ValidationError, match=r"distinct|same|body"):
            ParsedExercise(
                body_timelines=[_minimal_timeline()],
                known={"m|b1": 1.0, "fx1|p0|p1|b1": 5.0},
                goals=[_minimal_goal()],
                newton_third_law_pairs=[
                    NewtonThirdLawPair(
                        segment=("p0", "p1"),
                        body_a=1,
                        force_index_a=1,
                        body_b=1,  # same as body_a
                        force_index_b=1,
                    )
                ],
            )

    def test_extras_forbidden_known_keys_round_trip(self) -> None:
        # Sanity: well-formed render strings are accepted
        ex = ParsedExercise(
            body_timelines=[_minimal_timeline()],
            known={"vx|p0|b1": 5.0, "g": 9.81, "m|b1": 2.0},
            goals=[_minimal_goal(quantity="vy|p1|b1")],
        )
        assert ex.known["g"] == 9.81


# ----------------------------------------------------------------------
# Placeholder tags — forward-reference pattern
# ----------------------------------------------------------------------
class TestPlaceholderTags:
    def test_placeholder_set_populated_with_13_entries(self) -> None:
        # pr-details PR-05 §9: ~13 entries verbatim from PR-13 spec
        assert len(_PLACEHOLDER_REGIME_TAGS) == 13

    def test_expected_tags_present(self) -> None:
        expected = {
            "free_flight",
            "constant_acceleration",
            "uniform_velocity",
            "constant_acceleration_shared",
            "contact",
            "no_friction",
            "rough_surface",
            "moving_right",
            "moving_left",
            "inclined_plane",
            "sliding_down",
            "sliding_up",
            "projectile_launch",
        }
        assert frozenset(expected) == _PLACEHOLDER_REGIME_TAGS

    def test_placeholder_is_frozenset(self) -> None:
        # Defensive: must not be a mutable set that callers could pollute
        assert isinstance(_PLACEHOLDER_REGIME_TAGS, frozenset)
