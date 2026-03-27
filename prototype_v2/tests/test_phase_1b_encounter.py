"""Phase 1B targeted tests: encounter-relation layer through teacher-side pipeline."""

from __future__ import annotations

import json
from dataclasses import replace

from prototype_v2.exercise.domain.exercise import ExerciseDefinition
from prototype_v2.llm_ingestion.application.use_cases.ingest_exercise_statement import (
    ingest_exercise_statement,
)
from prototype_v2.llm_ingestion.application.use_cases.generate_teacher_paths_from_statement import (
    generate_teacher_paths_from_statement,
)
from prototype_v2.llm_ingestion.engine.prompt_builder import (
    build_statement_ingestion_prompt,
)
from prototype_v2.llm_ingestion.engine.response_parser import (
    parse_statement_extraction_json,
)
from prototype_v2.path_discovery.application.use_cases.generate_teacher_paths import (
    generate_teacher_paths,
)
from prototype_v2.subject_modules.physics.domain.encounter_rules import (
    encounter_linking_rules,
)
from prototype_v2.subject_modules.physics.domain.quantities import segment, state
from prototype_v2.subject_modules.physics.domain.relation_spec import RelationSpec
from prototype_v2.subject_modules.physics.domain.scenario import resolve_scenario


# ── Shared test data ──────────────────────────────────────────────

_ENCOUNTER_PAYLOAD = json.dumps({
    "scenario_id": "kinematics_1d_const_accel",
    "body_count": 2,
    "phase_events": [
        {"phase_id": "p0", "event": "launch"},
        {"phase_id": "p1", "event": "encounter"},
    ],
    "regime_segments": [
        {"from_phase": "p0", "to_phase": "p1", "tags": ["constant_acceleration"]},
    ],
    "givens": [
        {"symbol": "v0", "scope_kind": "state", "phase": "p0", "body": 1,
         "value": 0, "unit": "m/s"},
        {"symbol": "a", "scope_kind": "segment", "from_phase": "p0",
         "to_phase": "p1", "body": 1, "value": 5, "unit": "m/s^2"},
        {"symbol": "dt", "scope_kind": "segment", "from_phase": "p0",
         "to_phase": "p1", "body": 1, "value": 10, "unit": "s"},
        {"symbol": "v0", "scope_kind": "state", "phase": "p0", "body": 2,
         "value": 20, "unit": "m/s"},
        {"symbol": "a", "scope_kind": "segment", "from_phase": "p0",
         "to_phase": "p1", "body": 2, "value": 2, "unit": "m/s^2"},
    ],
    "goal": {"symbol": "v", "scope_kind": "state", "phase": "p1", "body": 2},
    "interactions": [
        {"type": "encounter", "phase": "p1", "bodies": [1, 2], "axes": ["x"]},
    ],
})

_STATEMENT = "Two bodies start simultaneously and meet after 10 s."


# ── Test 1: interaction metadata parsed correctly from JSON ───────

def test_interaction_parsed_from_json():
    extraction = parse_statement_extraction_json(_ENCOUNTER_PAYLOAD)

    assert len(extraction.interactions) == 1
    ix = extraction.interactions[0]
    assert ix.interaction_type == "encounter"
    assert ix.interaction_phase == "p1"
    assert ix.interaction_bodies == (1, 2)
    assert ix.interaction_axes == ("x",)


def test_no_interactions_parsed_as_empty():
    payload = json.dumps({
        "scenario_id": "kinematics_1d_const_accel",
        "body_count": 1,
        "phase_events": [
            {"phase_id": "p0", "event": "launch"},
            {"phase_id": "p1", "event": "after_given_time"},
        ],
        "regime_segments": [
            {"from_phase": "p0", "to_phase": "p1", "tags": ["constant_acceleration"]},
        ],
        "givens": [],
        "goal": {"symbol": "v", "scope_kind": "state", "phase": "p1", "body": 1},
    })
    extraction = parse_statement_extraction_json(payload)
    assert extraction.interactions == ()


def test_interaction_with_alternative_key_names():
    """Parser accepts both short (type/phase/bodies/axes) and long key names."""
    payload = json.dumps({
        "scenario_id": "kinematics_1d_const_accel",
        "body_count": 2,
        "phase_events": [
            {"phase_id": "p0", "event": "launch"},
            {"phase_id": "p1", "event": "encounter"},
        ],
        "regime_segments": [],
        "givens": [],
        "goal": {"symbol": "v", "scope_kind": "state", "phase": "p1", "body": 1},
        "interactions": [
            {
                "interaction_type": "overtake",
                "interaction_phase": "p1",
                "interaction_bodies": [1, 2],
                "interaction_axes": ["x"],
            },
        ],
    })
    extraction = parse_statement_extraction_json(payload)
    assert len(extraction.interactions) == 1
    assert extraction.interactions[0].interaction_type == "overtake"


def test_prompt_builder_includes_interaction_guidance():
    prompt = build_statement_ingestion_prompt(_STATEMENT)

    assert '"interactions": []' in prompt
    assert "optional array of cross-body interactions" in prompt
    assert "Allowed type values: encounter, overtake." in prompt
    assert 'Shape: {{"type": "encounter", "phase": "p1", ' in prompt


# ── Test 2: interactions propagate into ExerciseDefinition ────────

def test_interaction_propagates_to_exercise_relations():
    result = ingest_exercise_statement(_STATEMENT, _ENCOUNTER_PAYLOAD)
    exercise = result.path_preparation.prepared_exercise

    assert exercise is not None
    assert len(exercise.relations) > 0
    kinds = {rel.kind for rel in exercise.relations}
    assert "same_x" in kinds
    assert "same_dt" in kinds


# ── Test 3: encounter creates correct relation specs ──────────────

def test_encounter_creates_same_x_and_same_dt():
    result = ingest_exercise_statement(_STATEMENT, _ENCOUNTER_PAYLOAD)
    exercise = result.path_preparation.prepared_exercise
    assert exercise is not None

    same_x_rels = [r for r in exercise.relations if r.kind == "same_x"]
    assert len(same_x_rels) == 1
    assert same_x_rels[0].phase == "p1"
    assert same_x_rels[0].body_a == 1
    assert same_x_rels[0].body_b == 2

    same_dt_rels = [r for r in exercise.relations if r.kind == "same_dt"]
    assert len(same_dt_rels) == 1
    assert same_dt_rels[0].phase == "p0"
    assert same_dt_rels[0].end_phase == "p1"


def test_encounter_y_axis_creates_same_y():
    payload = json.dumps({
        "scenario_id": "kinematics_1d_const_accel",
        "body_count": 2,
        "phase_events": [
            {"phase_id": "p0", "event": "launch"},
            {"phase_id": "p1", "event": "encounter"},
        ],
        "regime_segments": [
            {"from_phase": "p0", "to_phase": "p1", "tags": ["constant_acceleration"]},
        ],
        "givens": [
            {"symbol": "v0", "scope_kind": "state", "phase": "p0", "body": 1,
             "value": 0, "unit": "m/s"},
            {"symbol": "a", "scope_kind": "segment", "from_phase": "p0",
             "to_phase": "p1", "body": 1, "value": 5, "unit": "m/s^2"},
            {"symbol": "dt", "scope_kind": "segment", "from_phase": "p0",
             "to_phase": "p1", "body": 1, "value": 10, "unit": "s"},
            {"symbol": "v0", "scope_kind": "state", "phase": "p0", "body": 2,
             "value": 20, "unit": "m/s"},
            {"symbol": "a", "scope_kind": "segment", "from_phase": "p0",
             "to_phase": "p1", "body": 2, "value": 2, "unit": "m/s^2"},
        ],
        "goal": {"symbol": "v", "scope_kind": "state", "phase": "p1", "body": 2},
        "interactions": [
            {"type": "encounter", "phase": "p1", "bodies": [1, 2], "axes": ["y"]},
        ],
    })
    result = ingest_exercise_statement("Vertical encounter test", payload)
    exercise = result.path_preparation.prepared_exercise
    assert exercise is not None
    kinds = {r.kind for r in exercise.relations}
    assert "same_y" in kinds
    assert "same_x" not in kinds
    assert "same_dt" in kinds


def test_same_dt_skipped_when_interaction_interval_is_ambiguous():
    payload = json.dumps({
        "scenario_id": "kinematics_1d_const_accel",
        "body_count": 2,
        "phase_events": [
            {"phase_id": "p0", "event": "launch"},
            {"phase_id": "p1", "event": "after_given_time"},
            {"phase_id": "p2", "event": "encounter"},
        ],
        "regime_segments": [
            {"from_phase": "p0", "to_phase": "p1", "tags": ["constant_acceleration"]},
            {"from_phase": "p1", "to_phase": "p2", "tags": ["constant_acceleration"]},
        ],
        "givens": [
            {"symbol": "v0", "scope_kind": "state", "phase": "p0", "body": 1,
             "value": 0, "unit": "m/s"},
            {"symbol": "a", "scope_kind": "segment", "from_phase": "p0",
             "to_phase": "p1", "body": 1, "value": 5, "unit": "m/s^2"},
            {"symbol": "dt", "scope_kind": "segment", "from_phase": "p0",
             "to_phase": "p1", "body": 1, "value": 10, "unit": "s"},
            {"symbol": "a", "scope_kind": "segment", "from_phase": "p1",
             "to_phase": "p2", "body": 1, "value": 0, "unit": "m/s^2"},
            {"symbol": "v0", "scope_kind": "state", "phase": "p0", "body": 2,
             "value": 20, "unit": "m/s"},
            {"symbol": "a", "scope_kind": "segment", "from_phase": "p0",
             "to_phase": "p1", "body": 2, "value": 2, "unit": "m/s^2"},
            {"symbol": "a", "scope_kind": "segment", "from_phase": "p1",
             "to_phase": "p2", "body": 2, "value": 0, "unit": "m/s^2"},
        ],
        "goal": {"symbol": "v", "scope_kind": "state", "phase": "p2", "body": 2},
        "interactions": [
            {"type": "encounter", "phase": "p2", "bodies": [1, 2], "axes": ["x"]},
        ],
    })

    result = ingest_exercise_statement("Ambiguous encounter interval", payload)
    exercise = result.path_preparation.prepared_exercise
    assert exercise is not None
    kinds = {r.kind for r in exercise.relations}
    assert "same_x" in kinds
    assert "same_dt" not in kinds


def test_collision_interaction_ignored():
    """Collision is out of scope — should not produce relations."""
    payload = json.dumps({
        "scenario_id": "kinematics_1d_const_accel",
        "body_count": 2,
        "phase_events": [
            {"phase_id": "p0", "event": "launch"},
            {"phase_id": "p1", "event": "encounter"},
        ],
        "regime_segments": [
            {"from_phase": "p0", "to_phase": "p1", "tags": ["constant_acceleration"]},
        ],
        "givens": [
            {"symbol": "v0", "scope_kind": "state", "phase": "p0", "body": 1,
             "value": 0, "unit": "m/s"},
            {"symbol": "a", "scope_kind": "segment", "from_phase": "p0",
             "to_phase": "p1", "body": 1, "value": 5, "unit": "m/s^2"},
            {"symbol": "dt", "scope_kind": "segment", "from_phase": "p0",
             "to_phase": "p1", "body": 1, "value": 10, "unit": "s"},
            {"symbol": "v0", "scope_kind": "state", "phase": "p0", "body": 2,
             "value": 20, "unit": "m/s"},
            {"symbol": "a", "scope_kind": "segment", "from_phase": "p0",
             "to_phase": "p1", "body": 2, "value": 2, "unit": "m/s^2"},
        ],
        "goal": {"symbol": "v", "scope_kind": "state", "phase": "p1", "body": 2},
        "interactions": [
            {"type": "collision", "phase": "p1", "bodies": [1, 2], "axes": ["x"]},
        ],
    })
    result = ingest_exercise_statement("Collision test", payload)
    exercise = result.path_preparation.prepared_exercise
    assert exercise is not None
    assert exercise.relations == ()


# ── Test 4: encounter rule generation ─────────────────────────────

def test_encounter_rules_generated_correctly():
    relations = (
        RelationSpec(kind="same_x", body_a=1, body_b=2, phase="p1"),
        RelationSpec(kind="same_dt", body_a=1, body_b=2, phase="p0", end_phase="p1"),
    )
    rules = encounter_linking_rules(relations)

    # 2 relations × 2 directions = 4 rules
    assert len(rules) == 4
    families = {r.family for r in rules}
    assert families == {"encounter.same_x", "encounter.same_dt"}

    # Each family has exactly 2 bidirectional rules
    same_x_rules = [r for r in rules if r.family == "encounter.same_x"]
    assert len(same_x_rules) == 2
    assert {r.produces.body for r in same_x_rules} == {1, 2}

    same_dt_rules = [r for r in rules if r.family == "encounter.same_dt"]
    assert len(same_dt_rules) == 2
    assert {r.produces.body for r in same_dt_rules} == {1, 2}


def test_encounter_rules_compute_identity():
    relations = (
        RelationSpec(kind="same_x", body_a=1, body_b=2, phase="p1"),
    )
    rules = encounter_linking_rules(relations)
    for rule in rules:
        assert rule.compute_fn(source_val=42.0) == 42.0


def test_encounter_rules_empty_for_no_relations():
    assert encounter_linking_rules(()) == ()


# ── Test 5: BFS uses encounter relation opportunistically ─────────

def test_bfs_uses_encounter_same_dt():
    """Body 1 has dt given. Body 2 gets dt via same_dt, then computes velocity."""
    registered = resolve_scenario("kinematics_1d_const_accel")
    scenario_2body = replace(registered, body_count=2)

    relations = (
        RelationSpec(kind="same_x", body_a=1, body_b=2, phase="p1"),
        RelationSpec(kind="same_dt", body_a=1, body_b=2, phase="p0", end_phase="p1"),
    )

    exercise = ExerciseDefinition(
        id="test_encounter_bfs",
        title="encounter BFS test",
        scenario_id="kinematics_1d_const_accel",
        givens={
            state("vx", "p0", 1): 0.0,
            segment("ax", "p0", "p1", 1): 5.0,
            segment("dt", "p0", "p1", 1): 10.0,
            state("vx", "p0", 2): 20.0,
            segment("ax", "p0", "p1", 2): 2.0,
            # Body 2 has NO dt — must come from body 1 via same_dt
        },
        goal=state("vx", "p1", 2),
        scenario_override=scenario_2body,
        relations=relations,
    )

    result = generate_teacher_paths(exercise)
    assert result.has_paths
    assert result.path_count > 0

    # vx_p1_b2 = 20 + 2*10 = 40
    for path in result.path_tree.paths:
        goal_steps = [s for s in path.steps if s.produced == state("vx", "p1", 2)]
        if goal_steps:
            assert abs(goal_steps[0].produced_value - 40.0) < 1e-9


def test_bfs_without_encounter_cannot_reach_goal():
    """Same exercise but without relations — body 2 cannot compute velocity."""
    registered = resolve_scenario("kinematics_1d_const_accel")
    scenario_2body = replace(registered, body_count=2)

    exercise = ExerciseDefinition(
        id="test_no_encounter_bfs",
        title="no encounter BFS test",
        scenario_id="kinematics_1d_const_accel",
        givens={
            state("vx", "p0", 1): 0.0,
            segment("ax", "p0", "p1", 1): 5.0,
            segment("dt", "p0", "p1", 1): 10.0,
            state("vx", "p0", 2): 20.0,
            segment("ax", "p0", "p1", 2): 2.0,
            # No dt for body 2, no encounter relations
        },
        goal=state("vx", "p1", 2),
        scenario_override=scenario_2body,
    )

    result = generate_teacher_paths(exercise)
    # Without same_dt, body 2 cannot compute vx at p1
    assert not result.has_paths


# ── Test 6: no interactions = no relations = no encounter rules ───

def test_no_interactions_no_relations_no_encounter_rules():
    registered = resolve_scenario("kinematics_1d_const_accel")
    scenario_2body = replace(registered, body_count=2)

    exercise = ExerciseDefinition(
        id="test_no_encounter",
        title="no encounter test",
        scenario_id="kinematics_1d_const_accel",
        givens={
            state("vx", "p0", 1): 0.0,
            segment("ax", "p0", "p1", 1): 5.0,
            segment("dt", "p0", "p1", 1): 10.0,
            state("vx", "p0", 2): 20.0,
            segment("ax", "p0", "p1", 2): 2.0,
            segment("dt", "p0", "p1", 2): 10.0,
        },
        goal=state("vx", "p1", 1),
        scenario_override=scenario_2body,
    )

    assert exercise.relations == ()
    assert not any(f.startswith("encounter.") for f in exercise.active_rule_families)


# ── Test 7: existing single-body behavior preserved ──────────────

def test_single_body_behavior_preserved():
    result = generate_teacher_paths_from_statement(
        "A body starts from rest with acceleration 5 m/s^2 for 10 s.",
        json.dumps({
            "scenario_id": "kinematics_1d_const_accel",
            "body_count": 1,
            "phase_events": [
                {"phase_id": "p0", "event": "launch"},
                {"phase_id": "p1", "event": "after_given_time"},
            ],
            "regime_segments": [
                {"from_phase": "p0", "to_phase": "p1",
                 "tags": ["constant_acceleration"]},
            ],
            "givens": [
                {"symbol": "v0", "scope_kind": "state", "phase": "p0",
                 "body": 1, "value": 0, "unit": "m/s"},
                {"symbol": "a", "scope_kind": "segment", "from_phase": "p0",
                 "to_phase": "p1", "body": 1, "value": 5, "unit": "m/s^2"},
                {"symbol": "dt", "scope_kind": "segment", "from_phase": "p0",
                 "to_phase": "p1", "body": 1, "value": 10, "unit": "s"},
            ],
            "goal": {"symbol": "v", "scope_kind": "state",
                     "phase": "p1", "body": 1},
        }),
    )

    assert result.is_usable
    assert result.teacher_paths.has_paths
    for path in result.teacher_paths.path_tree.paths:
        goal_steps = [s for s in path.steps if s.produced.name == "vx"
                      and s.produced.phase == "p1" and s.produced.body == 1]
        if goal_steps:
            assert abs(goal_steps[0].produced_value - 50.0) < 1e-9


# ── Test 8: Phase 1A multi-body behavior preserved ───────────────

def test_phase_1a_multi_body_still_works():
    result = generate_teacher_paths_from_statement(
        "Two bodies move with constant acceleration on the same line.",
        json.dumps({
            "scenario_id": "kinematics_1d_const_accel",
            "body_count": 2,
            "phase_events": [
                {"phase_id": "p0", "event": "launch"},
                {"phase_id": "p1", "event": "after_given_time"},
            ],
            "regime_segments": [
                {"from_phase": "p0", "to_phase": "p1",
                 "tags": ["constant_acceleration"]},
            ],
            "givens": [
                {"symbol": "v0", "scope_kind": "state", "phase": "p0",
                 "body": 1, "value": 0, "unit": "m/s"},
                {"symbol": "a", "scope_kind": "segment", "from_phase": "p0",
                 "to_phase": "p1", "body": 1, "value": 5, "unit": "m/s^2"},
                {"symbol": "dt", "scope_kind": "segment", "from_phase": "p0",
                 "to_phase": "p1", "body": 1, "value": 10, "unit": "s"},
                {"symbol": "v0", "scope_kind": "state", "phase": "p0",
                 "body": 2, "value": 10, "unit": "m/s"},
                {"symbol": "a", "scope_kind": "segment", "from_phase": "p0",
                 "to_phase": "p1", "body": 2, "value": 3, "unit": "m/s^2"},
                {"symbol": "dt", "scope_kind": "segment", "from_phase": "p0",
                 "to_phase": "p1", "body": 2, "value": 10, "unit": "s"},
            ],
            "goal": {"symbol": "v", "scope_kind": "state",
                     "phase": "p1", "body": 1},
        }),
    )

    assert result.is_usable
    assert result.teacher_paths.has_paths
    # vx_p1_b1 = 0 + 5*10 = 50
    for path in result.teacher_paths.path_tree.paths:
        goal_steps = [s for s in path.steps if s.produced.name == "vx"
                      and s.produced.phase == "p1" and s.produced.body == 1]
        if goal_steps:
            assert abs(goal_steps[0].produced_value - 50.0) < 1e-9


# ── Test: active_rule_families includes encounter families ────────

def test_active_rule_families_includes_encounter_families():
    registered = resolve_scenario("kinematics_1d_const_accel")
    scenario_2body = replace(registered, body_count=2)

    relations = (
        RelationSpec(kind="same_x", body_a=1, body_b=2, phase="p1"),
        RelationSpec(kind="same_dt", body_a=1, body_b=2, phase="p0", end_phase="p1"),
    )

    exercise = ExerciseDefinition(
        id="test_families",
        title="families test",
        scenario_id="kinematics_1d_const_accel",
        givens={
            state("vx", "p0", 1): 0.0,
            segment("ax", "p0", "p1", 1): 5.0,
            segment("dt", "p0", "p1", 1): 10.0,
            state("vx", "p0", 2): 20.0,
            segment("ax", "p0", "p1", 2): 2.0,
            segment("dt", "p0", "p1", 2): 10.0,
        },
        goal=state("vx", "p1", 1),
        scenario_override=scenario_2body,
        relations=relations,
    )

    families = set(exercise.active_rule_families)
    assert "encounter.same_x" in families
    assert "encounter.same_dt" in families
    # Base scenario families still present
    assert "kinematics.velocity_x" in families


# ── Test: end-to-end encounter via ingestion ──────────────────────

def test_end_to_end_encounter_via_ingestion():
    """Full pipeline: statement → ingestion → teacher paths with encounter."""
    result = generate_teacher_paths_from_statement(_STATEMENT, _ENCOUNTER_PAYLOAD)

    assert result.is_usable
    assert result.path_generation_executed
    assert result.teacher_paths.has_paths

    # vx_p1_b2 = 20 + 2*10 = 40
    for path in result.teacher_paths.path_tree.paths:
        goal_steps = [s for s in path.steps if s.produced.name == "vx"
                      and s.produced.phase == "p1" and s.produced.body == 2]
        if goal_steps:
            assert abs(goal_steps[0].produced_value - 40.0) < 1e-9
