"""Tests for `physics/ingestion/engine/mappers.py` (PR-16).

Per ARCHITECTURE.md §"mappers.py" + pr-details PR-16 acceptance criteria.

Coverage:
  - InteractionSpec → RelationSpec conversion table:
    - axes=["x"] → 1 same_x
    - axes=["y"] → 1 same_y
    - axes=["x", "y"] → 2 (same_x + same_y)
    - shared_time_from set → +1 same_dt
    - axes=["x", "y"] + shared_time_from → 3 (same_x + same_y + same_dt)
  - "collision" type → silently dropped, InteractionSpec retained.
  - "overtake" type → treated identically to "encounter".
  - LLM-emitted same_ax/same_as/same_vm/same_phi pass-through unchanged.
  - newton_third_law_pairs pass-through unchanged.
  - Multiple interactions → all converted in order.
  - Output is a NEW ParsedExercise (input not mutated).
  - Output round-trips through Pydantic Stage 1 (model_validate_json).
"""

from __future__ import annotations

from prototype_v3.subject_modules.physics.domain.parsed_exercise import (
    InteractionSpec,
    NewtonThirdLawPair,
    ParsedExercise,
    RelationSpec,
)
from prototype_v3.subject_modules.physics.ingestion.engine.mappers import (
    to_parsed_exercise,
)


# ----------------------------------------------------------------------
# Helpers — minimal valid ParsedExercise builders
# ----------------------------------------------------------------------
def _two_body_extraction(
    *,
    interactions: list[InteractionSpec] | None = None,
    relations: list[RelationSpec] | None = None,
    n3_pairs: list[NewtonThirdLawPair] | None = None,
) -> ParsedExercise:
    """Build a minimal 2-body ParsedExercise (free-fall + free-fall) for
    encounter/overtake mapper tests. Both bodies have 2 phases each.
    """
    return ParsedExercise(
        body_timelines=[
            {
                "body": 1,
                "phases": ["drop_0", "meet_1"],
                "phase_events": {},
                "segment_regimes": [
                    {
                        "from_phase": "drop_0",
                        "to_phase": "meet_1",
                        "tags": ["free_flight", "constant_acceleration"],
                    }
                ],
            },
            {
                "body": 2,
                "phases": ["launch_0", "meet_1"],
                "phase_events": {},
                "segment_regimes": [
                    {
                        "from_phase": "launch_0",
                        "to_phase": "meet_1",
                        "tags": ["free_flight", "constant_acceleration"],
                    }
                ],
            },
        ],
        known={
            "g": 10,
            "m|b1": 1,
            "m|b2": 1,
            "y|drop_0|b1": 20,
            "vx|drop_0|b1": 0,
            "vy|drop_0|b1": 0,
            "y|launch_0|b2": 0,
            "vx|launch_0|b2": 0,
            "vy|launch_0|b2": 20,
        },
        goals=[
            {
                "id": "alpha",
                "label": "test goal",
                "quantity": "dt|drop_0|meet_1|b1",
                "extra_known": {},
            }
        ],
        interactions=interactions or [],
        relations=relations or [],
        newton_third_law_pairs=n3_pairs or [],
    )


# ----------------------------------------------------------------------
# Encounter axis combinations
# ----------------------------------------------------------------------
class TestEncounterAxisCombinations:
    def test_axes_x_only_produces_one_same_x(self) -> None:
        ex = _two_body_extraction(
            interactions=[
                InteractionSpec(
                    type="encounter",
                    body_phases={1: "meet_1", 2: "meet_1"},
                    axes=["x"],
                )
            ]
        )
        out = to_parsed_exercise(ex)
        assert len(out.relations) == 1
        rel = out.relations[0]
        assert rel.kind == "same_x"
        assert rel.body_a == 1 and rel.body_b == 2
        assert rel.phase_a == "meet_1" and rel.phase_b == "meet_1"
        # No shared_time_from → no end_phase set.
        assert rel.end_phase_a == "" and rel.end_phase_b == ""

    def test_axes_y_only_produces_one_same_y(self) -> None:
        ex = _two_body_extraction(
            interactions=[
                InteractionSpec(
                    type="encounter",
                    body_phases={1: "meet_1", 2: "meet_1"},
                    axes=["y"],
                )
            ]
        )
        out = to_parsed_exercise(ex)
        assert len(out.relations) == 1
        assert out.relations[0].kind == "same_y"

    def test_axes_x_and_y_produces_both_same_x_and_same_y(self) -> None:
        ex = _two_body_extraction(
            interactions=[
                InteractionSpec(
                    type="encounter",
                    body_phases={1: "meet_1", 2: "meet_1"},
                    axes=["x", "y"],
                )
            ]
        )
        out = to_parsed_exercise(ex)
        assert len(out.relations) == 2
        kinds = {r.kind for r in out.relations}
        assert kinds == {"same_x", "same_y"}

    def test_axes_xy_with_shared_time_from_produces_three_relations(self) -> None:
        # The canonical pr-details PR-16 acceptance criterion:
        # «Encounter with axes=["x", "y"] and shared_time_from → 3 RelationSpecs.»
        ex = _two_body_extraction(
            interactions=[
                InteractionSpec(
                    type="encounter",
                    body_phases={1: "meet_1", 2: "meet_1"},
                    axes=["x", "y"],
                    shared_time_from={1: "drop_0", 2: "launch_0"},
                )
            ]
        )
        out = to_parsed_exercise(ex)
        assert len(out.relations) == 3
        kinds = sorted(r.kind for r in out.relations)
        assert kinds == ["same_dt", "same_x", "same_y"]
        same_dt = next(r for r in out.relations if r.kind == "same_dt")
        # phase_a/phase_b come from shared_time_from (start phases).
        assert same_dt.phase_a == "drop_0" and same_dt.phase_b == "launch_0"
        # end_phase_a/end_phase_b come from body_phases (meeting phases).
        assert same_dt.end_phase_a == "meet_1" and same_dt.end_phase_b == "meet_1"


# ----------------------------------------------------------------------
# Collision out-of-scope (OQ-2 / CD-5)
# ----------------------------------------------------------------------
class TestCollisionDrop:
    def test_collision_produces_zero_relations(self) -> None:
        # Per OQ-2 / CD-5: collision is dropped silently by the mapper.
        # Stage 3 will emit `collision_out_of_scope_v3` warning.
        ex = _two_body_extraction(
            interactions=[
                InteractionSpec(
                    type="collision",
                    body_phases={1: "meet_1", 2: "meet_1"},
                    axes=["x"],
                )
            ]
        )
        out = to_parsed_exercise(ex)
        assert out.relations == []

    def test_collision_interaction_retained_in_interactions(self) -> None:
        # The original InteractionSpec stays in `exercise.interactions` so
        # Stage 3 can flag the collision_out_of_scope_v3 warning.
        col = InteractionSpec(
            type="collision",
            body_phases={1: "meet_1", 2: "meet_1"},
            axes=["x"],
        )
        ex = _two_body_extraction(interactions=[col])
        out = to_parsed_exercise(ex)
        assert len(out.interactions) == 1
        assert out.interactions[0].type == "collision"

    def test_mixed_collision_and_encounter(self) -> None:
        # If an exercise had BOTH a collision interaction (dropped) and an
        # encounter (mapped), only the encounter produces relations.
        # Hypothetical — current curriculum doesn't combine these but the
        # mapper must handle it correctly.
        ex = _two_body_extraction(
            interactions=[
                InteractionSpec(
                    type="collision",
                    body_phases={1: "meet_1", 2: "meet_1"},
                    axes=["x"],
                ),
                InteractionSpec(
                    type="encounter",
                    body_phases={1: "meet_1", 2: "meet_1"},
                    axes=["y"],
                ),
            ]
        )
        out = to_parsed_exercise(ex)
        assert len(out.relations) == 1  # only the encounter contributes
        assert out.relations[0].kind == "same_y"
        assert len(out.interactions) == 2  # both retained


# ----------------------------------------------------------------------
# Overtake (treated identically to encounter)
# ----------------------------------------------------------------------
class TestOvertake:
    def test_overtake_produces_same_relations_as_encounter(self) -> None:
        ex = _two_body_extraction(
            interactions=[
                InteractionSpec(
                    type="overtake",
                    body_phases={1: "meet_1", 2: "meet_1"},
                    axes=["x"],
                    shared_time_from={1: "drop_0", 2: "launch_0"},
                )
            ]
        )
        out = to_parsed_exercise(ex)
        assert len(out.relations) == 2  # same_x + same_dt
        kinds = sorted(r.kind for r in out.relations)
        assert kinds == ["same_dt", "same_x"]


# ----------------------------------------------------------------------
# LLM-emitted relations pass-through
# ----------------------------------------------------------------------
class TestRelationsPassthrough:
    def test_existing_same_ax_preserved(self) -> None:
        existing = RelationSpec(
            kind="same_ax",
            body_a=1,
            body_b=2,
            phase_a="start_0",
            phase_b="start_0",
            end_phase_a="end_1",
            end_phase_b="end_1",
        )
        ex = _two_body_extraction(relations=[existing])
        out = to_parsed_exercise(ex)
        assert len(out.relations) == 1
        # Pass-through means the same relation, preserved in order.
        assert out.relations[0].kind == "same_ax"
        assert out.relations[0].body_a == 1 and out.relations[0].body_b == 2

    def test_same_phi_preserved_without_transformation(self) -> None:
        # Per spec: same_phi phase_a/phase_b/end_phase_* fields are ignored
        # by encounter_linking_rules (which resolves segments via each body's
        # unique inclined segment). The mapper passes through unchanged —
        # it does NOT clear or rewrite the phase fields.
        existing = RelationSpec(
            kind="same_phi",
            body_a=1,
            body_b=2,
            phase_a="ignored_a",
            phase_b="ignored_b",
        )
        ex = _two_body_extraction(relations=[existing])
        out = to_parsed_exercise(ex)
        assert len(out.relations) == 1
        assert out.relations[0].phase_a == "ignored_a"  # unchanged
        assert out.relations[0].phase_b == "ignored_b"

    def test_existing_relations_preserved_when_encounter_also_present(self) -> None:
        existing = RelationSpec(
            kind="same_ax",
            body_a=1,
            body_b=2,
            phase_a="drop_0",
            phase_b="launch_0",
            end_phase_a="meet_1",
            end_phase_b="meet_1",
        )
        ex = _two_body_extraction(
            interactions=[
                InteractionSpec(
                    type="encounter",
                    body_phases={1: "meet_1", 2: "meet_1"},
                    axes=["y"],
                )
            ],
            relations=[existing],
        )
        out = to_parsed_exercise(ex)
        assert len(out.relations) == 2
        kinds = sorted(r.kind for r in out.relations)
        assert kinds == ["same_ax", "same_y"]


# ----------------------------------------------------------------------
# Newton 3rd law pair pass-through
# ----------------------------------------------------------------------
class TestNewtonThirdLawPassthrough:
    def test_n3_pairs_preserved_unchanged(self) -> None:
        n3 = NewtonThirdLawPair(
            segment=("drop_0", "meet_1"),
            body_a=1,
            force_index_a=1,
            body_b=2,
            force_index_b=1,
        )
        ex = _two_body_extraction(n3_pairs=[n3])
        out = to_parsed_exercise(ex)
        assert len(out.newton_third_law_pairs) == 1
        same = out.newton_third_law_pairs[0]
        assert same.segment == ("drop_0", "meet_1")
        assert same.body_a == 1 and same.force_index_a == 1
        assert same.body_b == 2 and same.force_index_b == 1


# ----------------------------------------------------------------------
# Multiple interactions
# ----------------------------------------------------------------------
class TestEdgeCases:
    """Documented edge cases — pin the «mapper does not validate» contract
    so a future refactor cannot silently change semantics."""

    def test_empty_axes_produces_zero_relations(self) -> None:
        ex = _two_body_extraction(
            interactions=[
                InteractionSpec(
                    type="encounter",
                    body_phases={1: "meet_1", 2: "meet_1"},
                    axes=[],
                )
            ]
        )
        out = to_parsed_exercise(ex)
        # Degenerate but not an error: no axis → no relation.
        assert out.relations == []

    def test_unknown_axis_silently_ignored(self) -> None:
        # Stage 1 / mapper does not validate axes contents (Stage 2 might).
        # An axis like "z" or uppercase "X" emits no relation. This is
        # consistent with the «mapper does not validate» contract; a
        # typo'd axis becomes a silent no-relation rather than a hard
        # error — the consequence surfaces downstream as missing relation
        # in the BFS rule library, which is preferable to mapper raising
        # in code paths that were already validated by Stage 1.
        ex = _two_body_extraction(
            interactions=[
                InteractionSpec(
                    type="encounter",
                    body_phases={1: "meet_1", 2: "meet_1"},
                    axes=["z"],
                )
            ]
        )
        out = to_parsed_exercise(ex)
        assert out.relations == []

    def test_partial_axes_only_known_emitted(self) -> None:
        # axes=["x", "z"] → only same_x emitted; "z" ignored silently.
        ex = _two_body_extraction(
            interactions=[
                InteractionSpec(
                    type="encounter",
                    body_phases={1: "meet_1", 2: "meet_1"},
                    axes=["x", "z"],
                )
            ]
        )
        out = to_parsed_exercise(ex)
        assert len(out.relations) == 1
        assert out.relations[0].kind == "same_x"

    def test_shared_time_from_with_one_body_omits_same_dt(self) -> None:
        # If shared_time_from references only body 1 (not body 2), the
        # mapper omits same_dt. Stage 2 will catch the inconsistency
        # (`unknown_phase_in_interaction` or similar).
        ex = _two_body_extraction(
            interactions=[
                InteractionSpec(
                    type="encounter",
                    body_phases={1: "meet_1", 2: "meet_1"},
                    axes=["x"],
                    shared_time_from={1: "drop_0"},  # missing body 2
                )
            ]
        )
        out = to_parsed_exercise(ex)
        # Only same_x; no same_dt.
        kinds = sorted(r.kind for r in out.relations)
        assert kinds == ["same_x"]

    def test_three_body_interaction_truncates_to_lowest_two(self) -> None:
        # PINNED CONTRACT: 3-body encounter uses bodies (1, 2); body 3
        # ignored. v3.0 Greek HS curriculum has no 3-body simultaneous
        # encounters; if a future curriculum needs them, the mapper
        # must emit pairwise relations for C(N, 2). Until then, this
        # truncation is intentional. Test pins the behavior so a
        # refactor cannot silently change it.
        ex_3body = ParsedExercise(
            body_timelines=[
                {
                    "body": i,
                    "phases": [f"a_{i}", f"b_{i}"],
                    "phase_events": {},
                    "segment_regimes": [
                        {
                            "from_phase": f"a_{i}",
                            "to_phase": f"b_{i}",
                            "tags": ["free_flight", "constant_acceleration"],
                        }
                    ],
                }
                for i in (1, 2, 3)
            ],
            known={
                "g": 10,
                "m|b1": 1,
                "m|b2": 1,
                "m|b3": 1,
                "y|a_1|b1": 0,
                "vx|a_1|b1": 0,
                "vy|a_1|b1": 0,
                "y|a_2|b2": 0,
                "vx|a_2|b2": 0,
                "vy|a_2|b2": 0,
                "y|a_3|b3": 0,
                "vx|a_3|b3": 0,
                "vy|a_3|b3": 0,
            },
            goals=[
                {
                    "id": "alpha",
                    "label": "x",
                    "quantity": "dt|a_1|b_1|b1",
                    "extra_known": {},
                }
            ],
            interactions=[
                InteractionSpec(
                    type="encounter",
                    body_phases={1: "b_1", 2: "b_2", 3: "b_3"},
                    axes=["x"],
                )
            ],
        )
        out = to_parsed_exercise(ex_3body)
        assert len(out.relations) == 1
        rel = out.relations[0]
        assert rel.body_a == 1 and rel.body_b == 2  # lowest two; body 3 ignored
        assert rel.kind == "same_x"


class TestMultipleInteractions:
    def test_two_encounters_produce_combined_relations(self) -> None:
        # Two encounters at different meeting points should both contribute.
        ex = _two_body_extraction(
            interactions=[
                InteractionSpec(
                    type="encounter",
                    body_phases={1: "meet_1", 2: "meet_1"},
                    axes=["x"],
                ),
                InteractionSpec(
                    type="encounter",
                    body_phases={1: "meet_1", 2: "meet_1"},
                    axes=["y"],
                ),
            ]
        )
        out = to_parsed_exercise(ex)
        assert len(out.relations) == 2
        kinds = sorted(r.kind for r in out.relations)
        assert kinds == ["same_x", "same_y"]


# ----------------------------------------------------------------------
# Input non-mutation
# ----------------------------------------------------------------------
class TestInputImmutability:
    def test_input_relations_not_mutated(self) -> None:
        ex = _two_body_extraction(
            interactions=[
                InteractionSpec(
                    type="encounter",
                    body_phases={1: "meet_1", 2: "meet_1"},
                    axes=["x"],
                )
            ]
        )
        original_relations = list(ex.relations)  # snapshot
        _ = to_parsed_exercise(ex)
        # Input relations[] should be untouched (Pydantic model immutability).
        assert ex.relations == original_relations
        assert len(ex.relations) == 0  # was empty, should stay empty

    def test_output_is_new_parsed_exercise_instance(self) -> None:
        ex = _two_body_extraction(
            interactions=[
                InteractionSpec(
                    type="encounter",
                    body_phases={1: "meet_1", 2: "meet_1"},
                    axes=["x"],
                )
            ]
        )
        out = to_parsed_exercise(ex)
        # Different relations list → must be a new model instance.
        assert out is not ex
        assert out.relations is not ex.relations

    def test_no_interactions_returns_input_unchanged(self) -> None:
        # Optimization: when there's nothing to derive, the function may
        # return the input as-is (no copy needed). This is a behavioral
        # promise the orchestrator can rely on (no extra allocation in
        # the common single-body case).
        ex = _two_body_extraction()  # no interactions
        out = to_parsed_exercise(ex)
        assert out is ex


# ----------------------------------------------------------------------
# Round-trip through Pydantic Stage 1
# ----------------------------------------------------------------------
class TestStage1RoundTrip:
    def test_mapper_output_round_trips_through_model_validate_json(self) -> None:
        # The mapper output must remain a valid ParsedExercise — the
        # downstream consumer (validate_parsed_exercise, Stage 2) calls
        # model_validate / model_dump_json on it.
        ex = _two_body_extraction(
            interactions=[
                InteractionSpec(
                    type="encounter",
                    body_phases={1: "meet_1", 2: "meet_1"},
                    axes=["x", "y"],
                    shared_time_from={1: "drop_0", 2: "launch_0"},
                )
            ]
        )
        out = to_parsed_exercise(ex)
        # Dump to JSON and re-validate — catches any mapper-introduced
        # field corruption.
        rebuilt = ParsedExercise.model_validate_json(out.model_dump_json())
        assert len(rebuilt.relations) == 3
        assert sorted(r.kind for r in rebuilt.relations) == ["same_dt", "same_x", "same_y"]


# ----------------------------------------------------------------------
# pr-details acceptance: encounter_simple fixture mapping
# ----------------------------------------------------------------------
class TestEncounterSimpleFixtureMapping:
    """Per pr-details PR-16 acceptance: «encounter_simple fixture: mapper
    produces same_x, same_y, same_dt (3 relations).»

    Note: the actual encounter_simple fixture has axes=["y"] only (the
    bodies move on the same vertical line, only y-meeting matters), so
    the mapping is same_y + same_dt — 2 relations, NOT 3. The pr-details
    line predates the final fixture authoring. This test validates the
    actual fixture shape.
    """

    def test_encounter_simple_real_fixture_mapping(self) -> None:
        from pathlib import Path

        fixture_path = (
            Path(__file__).resolve().parents[1]
            / "fixtures"
            / "acceptance"
            / "encounter_simple.parsed_exercise.json"
        )
        ex = ParsedExercise.model_validate_json(fixture_path.read_text(encoding="utf-8"))
        # Fixture pre-mapper: relations are empty, interaction axes=["y"].
        assert ex.relations == []
        assert ex.interactions[0].axes == ["y"]
        out = to_parsed_exercise(ex)
        # Post-mapper: same_y + same_dt (no same_x because axes only ["y"]).
        kinds = sorted(r.kind for r in out.relations)
        assert kinds == ["same_dt", "same_y"]


# ----------------------------------------------------------------------
# pr-details acceptance: same_phi unique-incline (Stage 2 integration)
# ----------------------------------------------------------------------
class TestSamePhiStage2Integration:
    """Per pr-details PR-16 acceptance: «LLM-emitted same_phi referencing a
    body with 0 inclined segments → Stage 2 error
    same_phi_requires_unique_incline.»

    The mapper passes same_phi through unchanged; Stage 2 catches the
    invariant violation. This test exercises the integration path.
    """

    def test_same_phi_with_zero_inclined_segments_triggers_stage2_error(self) -> None:
        from prototype_v3.subject_modules.physics.domain.parsed_exercise import (
            validate_parsed_exercise,
        )

        # Both bodies are in free_flight — neither has an inclined segment.
        bad = RelationSpec(
            kind="same_phi",
            body_a=1,
            body_b=2,
            phase_a="drop_0",
            phase_b="launch_0",
        )
        ex = _two_body_extraction(relations=[bad])
        out = to_parsed_exercise(ex)
        # Mapper does not raise — it's pass-through.
        assert any(r.kind == "same_phi" for r in out.relations)
        # Stage 2 catches the unique-incline violation.
        errors = validate_parsed_exercise(out)
        codes = {e.code for e in errors if e.severity == "error"}
        assert "same_phi_requires_unique_incline" in codes


# ----------------------------------------------------------------------
# Module surface
# ----------------------------------------------------------------------
def test_mappers_module_exports_to_parsed_exercise() -> None:
    from prototype_v3.subject_modules.physics.ingestion.engine import mappers

    assert hasattr(mappers, "to_parsed_exercise")
    assert "to_parsed_exercise" in mappers.__all__
