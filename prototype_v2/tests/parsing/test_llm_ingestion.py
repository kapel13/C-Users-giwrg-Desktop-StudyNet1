"""Smoke tests for the slim LLM ingestion scaffold."""

from __future__ import annotations

from prototype_v2.llm_ingestion.application.dto import (
    ExerciseCandidate,
    StatementExtractionSnapshot,
    TeacherStatementIngestionResult,
)
from prototype_v2.llm_ingestion.application.use_cases.ingest_exercise_statement import (
    ingest_exercise_statement,
)
from prototype_v2.llm_ingestion.engine.mappers import to_exercise_context
from prototype_v2.llm_ingestion.engine.prompt_builder import (
    build_statement_ingestion_prompt,
)
from prototype_v2.llm_ingestion.engine.response_parser import (
    parse_statement_extraction_json,
)
from prototype_v2.path_discovery.application.use_cases.generate_teacher_paths import (
    generate_teacher_paths,
)


def test_prompt_builder_includes_statement_and_target_fields():
    prompt = build_statement_ingestion_prompt("A body is launched and lands later.")

    assert "return JSON only" in prompt
    assert '"scenario_id"' in prompt
    assert "body_count" in prompt
    assert "phase_events" in prompt
    assert "regime_segments" in prompt
    assert "scope_kind" in prompt
    assert "Registered scenario ids:" in prompt
    assert "Prefer weak extraction over hallucinated completeness." in prompt
    assert "leave scenario_id empty instead of inventing one" in prompt
    assert "Extract numeric values and units only when explicitly present" in prompt
    assert "prefer the school symbol y0 over free-form labels like height" in prompt
    assert "A body is launched and lands later." in prompt


def test_prompt_builder_can_disable_registered_scenario_limitation():
    prompt = build_statement_ingestion_prompt(
        "A body follows a scenario outside the current registry.",
        restrict_to_registered_scenarios=False,
    )

    assert "Registered scenario ids:" not in prompt
    assert "short descriptive scenario hint" in prompt
    assert "forcing a registered id" in prompt


def test_response_parser_and_mapper_build_exercise_context():
    extraction = parse_statement_extraction_json(
        '{"scenario_id":"projectile_same_level","body_count":1,"phase_count":3,'
        '"givens":["v","theta","g"],"goal":"x"}'
    )

    context = to_exercise_context(extraction)

    assert extraction.givens == ("v", "theta", "g")
    assert extraction.goal == "x"
    assert context.scenario_id == "projectile_same_level"
    assert context.body_count == 1
    assert context.phase_count == 3


def test_response_parser_preserves_value_bearing_given_details_when_present():
    extraction = parse_statement_extraction_json(
        '{"scenario_id":"horizontal_launch","body_count":1,"phase_count":2,'
        '"givens":[{"symbol":"y0","value":20,"unit":"m"},{"symbol":"g","value":10}],"goal":"t"}'
    )

    assert extraction.givens == ("y0", "g")
    assert extraction.given_details[0].symbol == "y0"
    assert extraction.given_details[0].value == 20.0
    assert extraction.given_details[0].unit == "m"
    assert extraction.given_details[1].symbol == "g"
    assert extraction.given_details[1].value == 10.0


def test_mapper_prefers_registered_scenario_shape_over_llm_suggestions():
    extraction = parse_statement_extraction_json(
        '{"scenario_id":"projectile_same_level","body_count":7,"phase_count":99,'
        '"givens":["v","theta","g"],"goal":"x"}'
    )

    context = to_exercise_context(extraction)

    assert context.scenario_id == "projectile_same_level"
    assert context.body_count == 1
    assert context.phase_count == 3


def test_ingest_exercise_statement_returns_usable_candidate_for_strong_registered_scenario():
    result = ingest_exercise_statement(
        "A projectile is launched and later lands at the same level.",
        (
            '{"scenario_id":"projectile_same_level","body_count":1,"phase_count":3,'
            '"givens":["v","theta","g"],"goal":"x"}'
        ),
    )

    assert isinstance(result, TeacherStatementIngestionResult)
    assert result.contract_version == "teacher_statement_ingestion.v1"
    assert result.outcome_code == "usable"
    assert result.is_usable is True
    assert result.requires_review is False
    assert result.path_generation_ready is True
    assert result.exercise_candidate.scenario.resolved_scenario_id == "projectile_same_level"
    assert result.exercise_candidate.goal is not None
    assert result.exercise_candidate.goal.normalized_symbol == "x"
    assert tuple(item.normalized_symbol for item in result.exercise_candidate.givens) == ("v", "theta", "g")
    assert result.path_preparation.outcome_code == "ready"
    assert result.path_preparation.prepared_context is not None
    assert result.path_preparation.prepared_exercise is None
    assert result.path_preparation.prepared_context.scenario_id == "projectile_same_level"
    assert result.issues == tuple()


def test_ingest_exercise_statement_returns_weak_candidate_with_warnings_for_unresolved_symbols():
    result = ingest_exercise_statement(
        "A body moves with one unknown teacher-side symbol.",
        (
            '{"scenario_id":"kinematics_1d_const_accel","body_count":1,"phase_count":2,'
            '"givens":["v0","mystery","t"],"goal":"v"}'
        ),
    )

    assert result.outcome_code == "weak"
    assert result.is_usable is True
    assert result.requires_review is True
    assert result.path_generation_ready is True
    assert result.path_preparation.outcome_code == "weak"
    assert result.path_preparation.prepared_exercise is None
    assert "given:mystery" in result.exercise_candidate.unresolved_fields
    assert tuple(issue.code for issue in result.issues) == ("unresolved_given_symbol",)
    assert result.path_preparation.prepared_context is not None
    assert result.path_preparation.prepared_context.scenario_id == "kinematics_1d_const_accel"


def test_ingest_exercise_statement_returns_fallback_candidate_for_unknown_scenario():
    result = ingest_exercise_statement(
        "A statement with an unsupported scenario hint.",
        (
            '{"scenario_id":"mystery_launch","body_count":2,"phase_count":4,'
            '"givens":["v","g"],"goal":"y"}'
        ),
    )

    assert result.outcome_code == "fallback"
    assert result.is_usable is False
    assert result.requires_review is True
    assert result.path_generation_ready is False
    assert result.exercise_candidate.scenario.raw_scenario_id == "mystery_launch"
    assert result.exercise_candidate.scenario.resolved_scenario_id == ""
    assert result.path_preparation.outcome_code == "fallback"
    assert result.path_preparation.prepared_context is None
    assert result.path_preparation.prepared_exercise is None
    assert tuple(issue.code for issue in result.issues) == ("unknown_scenario_id",)


def test_ingest_exercise_statement_returns_guarded_result_for_invalid_payload():
    result = ingest_exercise_statement(
        "Broken extraction payload.",
        "not-json",
    )

    assert result.outcome_code == "guarded"
    assert result.is_usable is False
    assert result.requires_review is True
    assert result.path_generation_ready is False
    assert result.path_preparation.outcome_code == "guarded"
    assert result.path_preparation.prepared_context is None
    assert result.path_preparation.prepared_exercise is None
    assert result.exercise_candidate.missing_fields == ("scenario_id", "givens", "goal")
    assert tuple(issue.code for issue in result.issues) == ("invalid_extraction_payload",)


def test_ingest_exercise_statement_exposes_stable_application_output_shape():
    result = ingest_exercise_statement(
        "A vertical throw statement.",
        (
            '{"scenario_id":"vertical_throw_to_top","body_count":9,"phase_count":9,'
            '"givens":["u","g"],"goal":"dy"}'
        ),
    )

    assert isinstance(result, TeacherStatementIngestionResult)
    assert isinstance(result.extraction_snapshot, StatementExtractionSnapshot)
    assert isinstance(result.exercise_candidate, ExerciseCandidate)
    assert result.extraction_snapshot.scenario.used_registered_shape is True
    assert result.exercise_candidate.scenario.body_count == 1
    assert result.exercise_candidate.scenario.phase_count == 2
    assert tuple(issue.code for issue in result.issues) == ("registered_scenario_shape_applied",)


def test_ingest_exercise_statement_exposes_numeric_given_values_when_present():
    result = ingest_exercise_statement(
        "A horizontal launch starts from height 20 m with g = 10 m/s^2.",
        (
            '{"scenario_id":"horizontal_launch","body_count":1,"phase_count":2,'
            '"givens":[{"symbol":"y0","value":20,"unit":"m"},{"symbol":"g","value":10,"unit":"m/s^2"}],'
            '"goal":"t"}'
        ),
    )

    assert result.outcome_code == "usable"
    assert tuple(item.normalized_symbol for item in result.exercise_candidate.givens) == ("y0", "g")
    assert result.exercise_candidate.givens[0].numeric_value == 20.0
    assert result.exercise_candidate.givens[0].unit == "m"
    assert result.exercise_candidate.givens[1].numeric_value == 10.0
    assert result.exercise_candidate.givens[1].unit == "m/s^2"
    assert result.path_preparation.prepared_exercise is not None
    assert result.path_preparation.has_prepared_exercise is True
    assert result.path_preparation.prepared_exercise.scenario_id == "horizontal_launch"
    assert result.path_preparation.prepared_exercise.goal.render() == "dt_p0_p1_b1"
    assert {
        ref.render(): value
        for ref, value in result.path_preparation.prepared_exercise.givens.items()
    } == {"y_p0_b1": 20.0, "g": 10.0}


def test_ingest_exercise_statement_maps_height_given_to_y0_for_launch_scenarios():
    result = ingest_exercise_statement(
        "A horizontal launch starts from height 20 m with g = 10 m/s^2.",
        (
            '{"scenario_id":"horizontal_launch","body_count":1,"phase_count":2,'
            '"givens":[{"symbol":"height","value":20,"unit":"m"},{"symbol":"g","value":10,"unit":"m/s^2"}],'
            '"goal":"t"}'
        ),
    )

    exercise = result.path_preparation.prepared_exercise

    assert result.outcome_code == "usable"
    assert tuple(item.normalized_symbol for item in result.exercise_candidate.givens) == ("y0", "g")
    assert exercise is not None
    assert {
        ref.render(): value
        for ref, value in exercise.givens.items()
    } == {"y_p0_b1": 20.0, "g": 10.0}


def test_ingest_exercise_statement_can_prepare_teacher_exercise_for_oblique_lower_landing():
    result = ingest_exercise_statement(
        "An oblique launch starts from height 15 m with speed 20 m/s at 30 degrees; find impact time.",
        (
            '{"scenario_id":"oblique_lower_landing","body_count":1,"phase_count":2,'
            '"givens":['
            '{"symbol":"v0","value":20,"unit":"m/s"},'
            '{"symbol":"theta","value":30,"unit":"deg"},'
            '{"symbol":"g","value":10,"unit":"m/s^2"},'
            '{"symbol":"y0","value":15,"unit":"m"}],'
            '"goal":"t"}'
        ),
    )

    exercise = result.path_preparation.prepared_exercise

    assert exercise is not None
    assert result.path_preparation.has_prepared_exercise is True
    assert exercise.scenario_id == "oblique_lower_landing"
    assert exercise.goal.render() == "dt_p0_p1_b1"
    assert {
        ref.render(): value
        for ref, value in exercise.givens.items()
    } == {
        "vm_p0_b1": 20.0,
        "th_p0_b1": 30.0,
        "g": 10.0,
        "y_p0_b1": 15.0,
    }

    teacher_paths = generate_teacher_paths(exercise)
    assert teacher_paths.is_usable is True
    assert teacher_paths.has_paths is True


# ══════════════════════════════════════════════════════════════════
# NEW TESTS — Cycle 2 (scoped quantities, regime registry, builder)
# ══════════════════════════════════════════════════════════════════

import json


# ── Test: Parser αναγνωρίζει νέο format ──

def test_response_parser_handles_new_scoped_format():
    extraction = parse_statement_extraction_json(json.dumps({
        "scenario_id": "horizontal_launch",
        "body_count": 1,
        "phase_events": [
            {"phase_id": "p0", "event": "launch"},
            {"phase_id": "p1", "event": "impact"},
        ],
        "regime_segments": [
            {"from_phase": "p0", "to_phase": "p1",
             "tags": ["free_flight", "constant_acceleration"]},
        ],
        "givens": [
            {"symbol": "y0", "scope_kind": "state", "phase": "p0",
             "body": 1, "value": 20, "unit": "m"},
            {"symbol": "g", "scope_kind": "global",
             "value": 10, "unit": "m/s^2"},
        ],
        "goal": {
            "symbol": "dt", "scope_kind": "segment",
            "from_phase": "p0", "to_phase": "p1", "body": 1,
        },
    }))

    assert len(extraction.phase_events) == 2
    assert extraction.phase_events[0].phase_id == "p0"
    assert extraction.phase_events[0].event == "launch"

    assert len(extraction.regime_segments) == 1
    assert extraction.regime_segments[0].tags == (
        "free_flight", "constant_acceleration",
    )

    assert len(extraction.scoped_givens) == 2
    assert extraction.scoped_givens[0].scope_kind == "state"
    assert extraction.scoped_givens[0].phase == "p0"

    assert extraction.scoped_goal is not None
    assert extraction.scoped_goal.scope_kind == "segment"
    assert extraction.scoped_goal.from_phase == "p0"
    assert extraction.scoped_goal.to_phase == "p1"

    # Legacy fields still populated for backward compat
    assert extraction.givens == ("y0", "g")
    assert extraction.goal == "dt"
    assert extraction.phase_count == 2


# ── Test: Parser backward compatible with legacy format ──

def test_response_parser_still_handles_legacy_format():
    extraction = parse_statement_extraction_json(
        '{"scenario_id":"horizontal_launch","body_count":1,"phase_count":2,'
        '"givens":[{"symbol":"y0","value":20,"unit":"m"}],"goal":"t"}'
    )

    assert extraction.phase_events == ()
    assert extraction.regime_segments == ()
    assert extraction.scoped_givens == ()
    assert extraction.scoped_goal is None
    assert extraction.givens == ("y0",)
    assert extraction.goal == "t"


# ── Test: Regime tag resolution ──

def test_regime_segments_resolve_to_allowed_rule_families():
    from prototype_v2.llm_ingestion.engine.regime_rule_registry import (
        resolve_rule_families_from_segments,
    )
    from prototype_v2.llm_ingestion.engine.response_parser import (
        StatementRegimeSegment,
    )

    segments = (
        StatementRegimeSegment("p0", "p1",
            ("free_flight", "constant_acceleration")),
    )
    families = resolve_rule_families_from_segments(segments)

    assert "projectile.constraint_horizontal_free_flight" in families
    assert "kinematics.velocity_x" in families
    assert "dynamics.friction" not in families


# ── Test: Excludes work ──

def test_regime_excludes_override_includes():
    from prototype_v2.llm_ingestion.engine.regime_rule_registry import (
        resolve_rule_families_from_segments,
    )
    from prototype_v2.llm_ingestion.engine.response_parser import (
        StatementRegimeSegment,
    )

    segments = (
        StatementRegimeSegment("p0", "p1",
            ("rough_surface", "no_friction")),
    )
    families = resolve_rule_families_from_segments(segments)

    # no_friction excludes dynamics.friction
    assert "dynamics.friction" not in families
    # rough_surface includes dynamics.newton_x
    assert "dynamics.newton_x" in families


# ── Test: Scoped quantity builder — state ──

def test_scoped_quantity_builder_state():
    from prototype_v2.llm_ingestion.engine.scoped_quantity_builder import (
        build_quantity_ref,
    )
    from prototype_v2.llm_ingestion.engine.response_parser import (
        StatementScopedQuantity,
    )

    sq = StatementScopedQuantity(
        symbol="vy", scope_kind="state",
        phase="p1", body=1,
    )
    result = build_quantity_ref(sq)

    assert result.ok
    assert result.ref is not None
    assert result.ref.render() == "vy_p1_b1"


def test_scoped_quantity_builder_segment():
    from prototype_v2.llm_ingestion.engine.scoped_quantity_builder import (
        build_quantity_ref,
    )
    from prototype_v2.llm_ingestion.engine.response_parser import (
        StatementScopedQuantity,
    )

    sq = StatementScopedQuantity(
        symbol="dt", scope_kind="segment",
        from_phase="p0", to_phase="p1", body=1,
    )
    result = build_quantity_ref(sq)

    assert result.ok
    assert result.ref.render() == "dt_p0_p1_b1"


def test_scoped_quantity_builder_global_gravity():
    from prototype_v2.llm_ingestion.engine.scoped_quantity_builder import (
        build_quantity_ref,
    )
    from prototype_v2.llm_ingestion.engine.response_parser import (
        StatementScopedQuantity,
    )

    sq = StatementScopedQuantity(symbol="g", scope_kind="global")
    result = build_quantity_ref(sq)

    assert result.ok
    assert result.ref.render() == "g"


# ── Test: Structured issues on malformed scope ──

def test_scoped_quantity_builder_missing_phase_returns_issue():
    from prototype_v2.llm_ingestion.engine.scoped_quantity_builder import (
        build_quantity_ref,
    )
    from prototype_v2.llm_ingestion.engine.response_parser import (
        StatementScopedQuantity,
    )

    sq = StatementScopedQuantity(
        symbol="vy", scope_kind="state",
        # phase is missing!
        body=1,
    )
    result = build_quantity_ref(sq)

    assert not result.ok
    assert result.issue is not None
    assert result.issue.code == "missing_phase_binding"


def test_scoped_quantity_builder_unknown_scope_kind_returns_issue():
    from prototype_v2.llm_ingestion.engine.scoped_quantity_builder import (
        build_quantity_ref,
    )
    from prototype_v2.llm_ingestion.engine.response_parser import (
        StatementScopedQuantity,
    )

    sq = StatementScopedQuantity(
        symbol="x", scope_kind="invented",
        phase="p0", body=1,
    )
    result = build_quantity_ref(sq)

    assert not result.ok
    assert result.issue.code == "invalid_scope_shape"


# ── Test: Two-tier canonicalization ──

def test_scoped_quantity_builder_canonicalizes_v0_to_vm_in_2d_context():
    from prototype_v2.llm_ingestion.engine.scoped_quantity_builder import (
        build_quantity_ref,
    )
    from prototype_v2.llm_ingestion.engine.response_parser import (
        StatementScopedQuantity,
    )

    sq = StatementScopedQuantity(
        symbol="v0", scope_kind="state",
        phase="p0", body=1,
    )
    result = build_quantity_ref(
        sq, regime_tags=frozenset({"free_flight"}),
    )

    assert result.ok
    assert result.ref.render() == "vm_p0_b1"


def test_scoped_quantity_builder_canonicalizes_v0_to_vx_in_1d_context():
    from prototype_v2.llm_ingestion.engine.scoped_quantity_builder import (
        build_quantity_ref,
    )
    from prototype_v2.llm_ingestion.engine.response_parser import (
        StatementScopedQuantity,
    )

    sq = StatementScopedQuantity(
        symbol="v0", scope_kind="state",
        phase="p0", body=1,
    )
    result = build_quantity_ref(
        sq, regime_tags=frozenset({"constant_acceleration"}),
    )

    assert result.ok
    assert result.ref.render() == "vx_p0_b1"


# ── Test: Full ingest with new format ──

def test_ingest_exercise_statement_with_new_scoped_format():
    payload = json.dumps({
        "scenario_id": "horizontal_launch",
        "body_count": 1,
        "phase_events": [
            {"phase_id": "p0", "event": "launch"},
            {"phase_id": "p1", "event": "impact"},
        ],
        "regime_segments": [
            {"from_phase": "p0", "to_phase": "p1",
             "tags": ["free_flight", "constant_acceleration"]},
        ],
        "givens": [
            {"symbol": "y0", "scope_kind": "state", "phase": "p0",
             "body": 1, "value": 20, "unit": "m"},
            {"symbol": "g", "scope_kind": "global",
             "value": 10, "unit": "m/s^2"},
        ],
        "goal": {
            "symbol": "dt", "scope_kind": "segment",
            "from_phase": "p0", "to_phase": "p1", "body": 1,
        },
    })

    result = ingest_exercise_statement(
        "A body is launched horizontally from 20 m. g = 10. Find t.",
        payload,
    )

    assert result.outcome_code == "usable"
    assert result.path_preparation.has_prepared_exercise is True
    exercise = result.path_preparation.prepared_exercise
    assert exercise.goal.render() == "dt_p0_p1_b1"
    assert {
        ref.render(): val
        for ref, val in exercise.givens.items()
    } == {"y_p0_b1": 20.0, "g": 10.0}


# ── Test: Unknown regime tag produces issue ──

def test_ingest_reports_unknown_regime_tag():
    payload = json.dumps({
        "scenario_id": "horizontal_launch",
        "body_count": 1,
        "phase_events": [
            {"phase_id": "p0", "event": "launch"},
            {"phase_id": "p1", "event": "impact"},
        ],
        "regime_segments": [
            {"from_phase": "p0", "to_phase": "p1",
             "tags": ["free_flight", "invented_tag"]},
        ],
        "givens": [
            {"symbol": "y0", "scope_kind": "state", "phase": "p0",
             "body": 1, "value": 20, "unit": "m"},
            {"symbol": "g", "scope_kind": "global",
             "value": 10, "unit": "m/s^2"},
        ],
        "goal": {
            "symbol": "dt", "scope_kind": "segment",
            "from_phase": "p0", "to_phase": "p1", "body": 1,
        },
    })

    result = ingest_exercise_statement(
        "Horizontal launch with unknown tag.",
        payload,
    )

    issue_codes = tuple(i.code for i in result.issues)
    assert "unknown_regime_tag" in issue_codes


# ── Test: Legacy ingest still works ──

def test_legacy_ingest_still_works_with_old_format():
    """Existing tests keep passing with the old payload format."""
    result = ingest_exercise_statement(
        "A horizontal launch starts from height 20 m with g = 10 m/s^2.",
        (
            '{"scenario_id":"horizontal_launch","body_count":1,"phase_count":2,'
            '"givens":[{"symbol":"y0","value":20,"unit":"m"},'
            '{"symbol":"g","value":10,"unit":"m/s^2"}],"goal":"t"}'
        ),
    )

    assert result.outcome_code == "usable"
    assert result.path_preparation.has_prepared_exercise is True
    exercise = result.path_preparation.prepared_exercise
    assert exercise.goal.render() == "dt_p0_p1_b1"


# ── Test: Ambiguous symbol without regime context ──

def test_scoped_quantity_builder_ambiguous_symbol_without_context():
    from prototype_v2.llm_ingestion.engine.scoped_quantity_builder import (
        build_quantity_ref,
    )
    from prototype_v2.llm_ingestion.engine.response_parser import (
        StatementScopedQuantity,
    )

    sq = StatementScopedQuantity(
        symbol="v0", scope_kind="state",
        phase="p0", body=1,
    )
    # No regime tags → ambiguous
    result = build_quantity_ref(sq, regime_tags=frozenset())

    assert not result.ok
    assert result.issue is not None
    assert result.issue.code == "ambiguous_symbol"


# ── Test: Unrecognized global quantity ──

def test_scoped_quantity_builder_rejects_unknown_global():
    from prototype_v2.llm_ingestion.engine.scoped_quantity_builder import (
        build_quantity_ref,
    )
    from prototype_v2.llm_ingestion.engine.response_parser import (
        StatementScopedQuantity,
    )

    sq = StatementScopedQuantity(
        symbol="k", scope_kind="global",
    )
    result = build_quantity_ref(sq)

    assert not result.ok
    assert result.issue is not None
    assert result.issue.code == "unrecognized_global_quantity"


# ── Test: Local regime context — multi-segment exercise ──

def test_ingest_multi_segment_uses_local_regime_tags():
    """In a free_flight→rough_surface exercise, vx in the second
    segment should NOT be canonicalized as vm (which would happen
    if global tags leaked across segments)."""
    payload = json.dumps({
        "scenario_id": "horizontal_launch",
        "body_count": 1,
        "phase_events": [
            {"phase_id": "p0", "event": "launch"},
            {"phase_id": "p1", "event": "impact"},
            {"phase_id": "p2", "event": "contact_end"},
        ],
        "regime_segments": [
            {"from_phase": "p0", "to_phase": "p1",
             "tags": ["free_flight", "constant_acceleration"]},
            {"from_phase": "p1", "to_phase": "p2",
             "tags": ["contact", "rough_surface"]},
        ],
        "givens": [
            {"symbol": "y0", "scope_kind": "state", "phase": "p0",
             "body": 1, "value": 20, "unit": "m"},
            {"symbol": "g", "scope_kind": "global",
             "value": 10, "unit": "m/s^2"},
            {"symbol": "vx", "scope_kind": "state", "phase": "p1",
             "body": 1, "value": 5, "unit": "m/s"},
        ],
        "goal": {
            "symbol": "dx", "scope_kind": "segment",
            "from_phase": "p1", "to_phase": "p2", "body": 1,
        },
    })

    result = ingest_exercise_statement(
        "A body launched from 20m lands on rough surface.",
        payload,
    )

    # vx at p1 should remain vx (not be overridden to vm by
    # the free_flight tag of the first segment)
    if result.path_preparation.has_prepared_exercise:
        exercise = result.path_preparation.prepared_exercise
        rendered = {ref.render() for ref in exercise.givens}
        assert "vx_p1_b1" in rendered
        assert "vm_p1_b1" not in rendered


# ═══════════════════════════════════════════════════════════════════
# Νέα tests — Cycle 2: Scoped quantities, regime segments, review fixes
# ═══════════════════════════════════════════════════════════════════

import json


# ── Test: Parser αναγνωρίζει νέο format ──

def test_response_parser_handles_new_scoped_format():
    extraction = parse_statement_extraction_json(json.dumps({
        "scenario_id": "horizontal_launch",
        "body_count": 1,
        "phase_events": [
            {"phase_id": "p0", "event": "launch"},
            {"phase_id": "p1", "event": "impact"},
        ],
        "regime_segments": [
            {"from_phase": "p0", "to_phase": "p1",
             "tags": ["free_flight", "constant_acceleration"]},
        ],
        "givens": [
            {"symbol": "y0", "scope_kind": "state", "phase": "p0",
             "body": 1, "value": 20, "unit": "m"},
            {"symbol": "g", "scope_kind": "global",
             "value": 10, "unit": "m/s^2"},
        ],
        "goal": {
            "symbol": "dt", "scope_kind": "segment",
            "from_phase": "p0", "to_phase": "p1", "body": 1,
        },
    }))

    assert len(extraction.phase_events) == 2
    assert extraction.phase_events[0].phase_id == "p0"
    assert extraction.phase_events[0].event == "launch"

    assert len(extraction.regime_segments) == 1
    assert extraction.regime_segments[0].tags == (
        "free_flight", "constant_acceleration",
    )

    assert len(extraction.scoped_givens) == 2
    assert extraction.scoped_givens[0].scope_kind == "state"
    assert extraction.scoped_givens[0].phase == "p0"

    assert extraction.scoped_goal is not None
    assert extraction.scoped_goal.scope_kind == "segment"
    assert extraction.scoped_goal.from_phase == "p0"
    assert extraction.scoped_goal.to_phase == "p1"

    # Legacy fields still populated for backward compat
    assert extraction.givens == ("y0", "g")
    assert extraction.goal == "dt"
    assert extraction.phase_count == 2


# ── Test: Parser backward compatible with legacy format ──

def test_response_parser_still_handles_legacy_format():
    extraction = parse_statement_extraction_json(
        '{"scenario_id":"horizontal_launch","body_count":1,"phase_count":2,'
        '"givens":[{"symbol":"y0","value":20,"unit":"m"}],"goal":"t"}'
    )

    assert extraction.phase_events == ()
    assert extraction.regime_segments == ()
    assert extraction.scoped_givens == ()
    assert extraction.scoped_goal is None
    assert extraction.givens == ("y0",)
    assert extraction.goal == "t"


# ── Test: Regime tag resolution ──

def test_regime_segments_resolve_to_allowed_rule_families():
    from prototype_v2.llm_ingestion.engine.regime_rule_registry import (
        resolve_rule_families_from_segments,
    )
    from prototype_v2.llm_ingestion.engine.response_parser import (
        StatementRegimeSegment,
    )

    segments = (
        StatementRegimeSegment("p0", "p1",
            ("free_flight", "constant_acceleration")),
    )
    families = resolve_rule_families_from_segments(segments)

    assert "projectile.constraint_horizontal_free_flight" in families
    assert "kinematics.velocity_x" in families
    assert "dynamics.friction" not in families


# ── Test: Excludes work ──

def test_regime_excludes_override_includes():
    from prototype_v2.llm_ingestion.engine.regime_rule_registry import (
        resolve_rule_families_from_segments,
    )
    from prototype_v2.llm_ingestion.engine.response_parser import (
        StatementRegimeSegment,
    )

    segments = (
        StatementRegimeSegment("p0", "p1",
            ("rough_surface", "no_friction")),
    )
    families = resolve_rule_families_from_segments(segments)

    # no_friction excludes dynamics.friction
    assert "dynamics.friction" not in families
    # rough_surface includes dynamics.newton_x
    assert "dynamics.newton_x" in families


# ── Test: Scoped quantity builder — state ──

def test_scoped_quantity_builder_state():
    from prototype_v2.llm_ingestion.engine.scoped_quantity_builder import (
        build_quantity_ref,
    )
    from prototype_v2.llm_ingestion.engine.response_parser import (
        StatementScopedQuantity,
    )

    sq = StatementScopedQuantity(
        symbol="vy", scope_kind="state",
        phase="p1", body=1,
    )
    result = build_quantity_ref(sq)

    assert result.ok
    assert result.ref is not None
    assert result.ref.render() == "vy_p1_b1"


def test_scoped_quantity_builder_segment():
    from prototype_v2.llm_ingestion.engine.scoped_quantity_builder import (
        build_quantity_ref,
    )
    from prototype_v2.llm_ingestion.engine.response_parser import (
        StatementScopedQuantity,
    )

    sq = StatementScopedQuantity(
        symbol="dt", scope_kind="segment",
        from_phase="p0", to_phase="p1", body=1,
    )
    result = build_quantity_ref(sq)

    assert result.ok
    assert result.ref.render() == "dt_p0_p1_b1"


def test_scoped_quantity_builder_global_gravity():
    from prototype_v2.llm_ingestion.engine.scoped_quantity_builder import (
        build_quantity_ref,
    )
    from prototype_v2.llm_ingestion.engine.response_parser import (
        StatementScopedQuantity,
    )

    sq = StatementScopedQuantity(symbol="g", scope_kind="global")
    result = build_quantity_ref(sq)

    assert result.ok
    assert result.ref.render() == "g"


# ── Test: Structured issues on malformed scope ──

def test_scoped_quantity_builder_missing_phase_returns_issue():
    from prototype_v2.llm_ingestion.engine.scoped_quantity_builder import (
        build_quantity_ref,
    )
    from prototype_v2.llm_ingestion.engine.response_parser import (
        StatementScopedQuantity,
    )

    sq = StatementScopedQuantity(
        symbol="vy", scope_kind="state",
        # phase is missing!
        body=1,
    )
    result = build_quantity_ref(sq)

    assert not result.ok
    assert result.issue is not None
    assert result.issue.code == "missing_phase_binding"


def test_scoped_quantity_builder_unknown_scope_kind_returns_issue():
    from prototype_v2.llm_ingestion.engine.scoped_quantity_builder import (
        build_quantity_ref,
    )
    from prototype_v2.llm_ingestion.engine.response_parser import (
        StatementScopedQuantity,
    )

    sq = StatementScopedQuantity(
        symbol="x", scope_kind="invented",
        phase="p0", body=1,
    )
    result = build_quantity_ref(sq)

    assert not result.ok
    assert result.issue.code == "invalid_scope_shape"


# ── Test: Two-tier canonicalization ──

def test_scoped_quantity_builder_canonicalizes_v0_to_vm_in_2d_context():
    from prototype_v2.llm_ingestion.engine.scoped_quantity_builder import (
        build_quantity_ref,
    )
    from prototype_v2.llm_ingestion.engine.response_parser import (
        StatementScopedQuantity,
    )

    sq = StatementScopedQuantity(
        symbol="v0", scope_kind="state",
        phase="p0", body=1,
    )
    result = build_quantity_ref(
        sq, regime_tags=frozenset({"free_flight"}),
    )

    assert result.ok
    assert result.ref.render() == "vm_p0_b1"


def test_scoped_quantity_builder_canonicalizes_v0_to_vx_in_1d_context():
    from prototype_v2.llm_ingestion.engine.scoped_quantity_builder import (
        build_quantity_ref,
    )
    from prototype_v2.llm_ingestion.engine.response_parser import (
        StatementScopedQuantity,
    )

    sq = StatementScopedQuantity(
        symbol="v0", scope_kind="state",
        phase="p0", body=1,
    )
    result = build_quantity_ref(
        sq, regime_tags=frozenset({"constant_acceleration"}),
    )

    assert result.ok
    assert result.ref.render() == "vx_p0_b1"


# ── Test: Full ingest with new format ──

def test_ingest_exercise_statement_with_new_scoped_format():
    payload = json.dumps({
        "scenario_id": "horizontal_launch",
        "body_count": 1,
        "phase_events": [
            {"phase_id": "p0", "event": "launch"},
            {"phase_id": "p1", "event": "impact"},
        ],
        "regime_segments": [
            {"from_phase": "p0", "to_phase": "p1",
             "tags": ["free_flight", "constant_acceleration"]},
        ],
        "givens": [
            {"symbol": "y0", "scope_kind": "state", "phase": "p0",
             "body": 1, "value": 20, "unit": "m"},
            {"symbol": "g", "scope_kind": "global",
             "value": 10, "unit": "m/s^2"},
        ],
        "goal": {
            "symbol": "dt", "scope_kind": "segment",
            "from_phase": "p0", "to_phase": "p1", "body": 1,
        },
    })

    result = ingest_exercise_statement(
        "A body is launched horizontally from 20 m. g = 10. Find t.",
        payload,
    )

    assert result.outcome_code == "usable"
    assert result.path_preparation.has_prepared_exercise is True
    exercise = result.path_preparation.prepared_exercise
    assert exercise.goal.render() == "dt_p0_p1_b1"
    assert {
        ref.render(): val
        for ref, val in exercise.givens.items()
    } == {"y_p0_b1": 20.0, "g": 10.0}


# ── Test: Unknown regime tag produces issue ──

def test_ingest_reports_unknown_regime_tag():
    payload = json.dumps({
        "scenario_id": "horizontal_launch",
        "body_count": 1,
        "phase_events": [
            {"phase_id": "p0", "event": "launch"},
            {"phase_id": "p1", "event": "impact"},
        ],
        "regime_segments": [
            {"from_phase": "p0", "to_phase": "p1",
             "tags": ["free_flight", "invented_tag"]},
        ],
        "givens": [
            {"symbol": "y0", "scope_kind": "state", "phase": "p0",
             "body": 1, "value": 20, "unit": "m"},
            {"symbol": "g", "scope_kind": "global",
             "value": 10, "unit": "m/s^2"},
        ],
        "goal": {
            "symbol": "dt", "scope_kind": "segment",
            "from_phase": "p0", "to_phase": "p1", "body": 1,
        },
    })

    result = ingest_exercise_statement(
        "Horizontal launch with unknown tag.",
        payload,
    )

    issue_codes = tuple(i.code for i in result.issues)
    assert "unknown_regime_tag" in issue_codes


# ── Test: Legacy tests δεν σπάνε ──

def test_legacy_ingest_still_works_with_old_format():
    """Existing tests keep passing with the old payload format."""
    result = ingest_exercise_statement(
        "A horizontal launch starts from height 20 m with g = 10 m/s^2.",
        (
            '{"scenario_id":"horizontal_launch","body_count":1,"phase_count":2,'
            '"givens":[{"symbol":"y0","value":20,"unit":"m"},'
            '{"symbol":"g","value":10,"unit":"m/s^2"}],"goal":"t"}'
        ),
    )

    assert result.outcome_code == "usable"
    assert result.path_preparation.has_prepared_exercise is True
    exercise = result.path_preparation.prepared_exercise
    assert exercise.goal.render() == "dt_p0_p1_b1"


# ── Test: Ambiguous symbol without regime context ──

def test_scoped_quantity_builder_ambiguous_symbol_without_context():
    from prototype_v2.llm_ingestion.engine.scoped_quantity_builder import (
        build_quantity_ref,
    )
    from prototype_v2.llm_ingestion.engine.response_parser import (
        StatementScopedQuantity,
    )

    sq = StatementScopedQuantity(
        symbol="v0", scope_kind="state",
        phase="p0", body=1,
    )
    # No regime tags → ambiguous
    result = build_quantity_ref(sq, regime_tags=frozenset())

    assert not result.ok
    assert result.issue is not None
    assert result.issue.code == "ambiguous_symbol"


# ── Test: Unrecognized global quantity ──

def test_scoped_quantity_builder_rejects_unknown_global():
    from prototype_v2.llm_ingestion.engine.scoped_quantity_builder import (
        build_quantity_ref,
    )
    from prototype_v2.llm_ingestion.engine.response_parser import (
        StatementScopedQuantity,
    )

    sq = StatementScopedQuantity(
        symbol="k", scope_kind="global",
    )
    result = build_quantity_ref(sq)

    assert not result.ok
    assert result.issue is not None
    assert result.issue.code == "unrecognized_global_quantity"


# ── Test: Local regime context — multi-segment exercise ──

def test_ingest_multi_segment_uses_local_regime_tags():
    """In a free_flight→rough_surface exercise, v0 in the second
    segment should NOT be canonicalized as vm (which would happen
    if global tags leaked across segments)."""
    payload = json.dumps({
        "scenario_id": "horizontal_launch",
        "body_count": 1,
        "phase_events": [
            {"phase_id": "p0", "event": "launch"},
            {"phase_id": "p1", "event": "impact"},
            {"phase_id": "p2", "event": "contact_end"},
        ],
        "regime_segments": [
            {"from_phase": "p0", "to_phase": "p1",
             "tags": ["free_flight", "constant_acceleration"]},
            {"from_phase": "p1", "to_phase": "p2",
             "tags": ["contact", "rough_surface"]},
        ],
        "givens": [
            {"symbol": "y0", "scope_kind": "state", "phase": "p0",
             "body": 1, "value": 20, "unit": "m"},
            {"symbol": "g", "scope_kind": "global",
             "value": 10, "unit": "m/s^2"},
            {"symbol": "vx", "scope_kind": "state", "phase": "p1",
             "body": 1, "value": 5, "unit": "m/s"},
        ],
        "goal": {
            "symbol": "dx", "scope_kind": "segment",
            "from_phase": "p1", "to_phase": "p2", "body": 1,
        },
    })

    result = ingest_exercise_statement(
        "A body launched from 20m lands on rough surface.",
        payload,
    )

    # vx at p1 should remain vx (not be overridden to vm by
    # the free_flight tag of the first segment)
    if result.path_preparation.has_prepared_exercise:
        exercise = result.path_preparation.prepared_exercise
        rendered = {ref.render() for ref in exercise.givens}
        assert "vx_p1_b1" in rendered
        assert "vm_p1_b1" not in rendered
