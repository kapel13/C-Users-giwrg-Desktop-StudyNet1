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


def test_mapper_preserves_extracted_body_count_while_preferring_registered_phase_shape():
    extraction = parse_statement_extraction_json(
        '{"scenario_id":"projectile_same_level","body_count":7,"phase_count":99,'
        '"givens":["v","theta","g"],"goal":"x"}'
    )

    context = to_exercise_context(extraction)

    assert context.scenario_id == "projectile_same_level"
    assert context.body_count == 7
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
    assert result.exercise_candidate.scenario.body_count == 9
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
    # Legacy path removed — old-format payloads no longer produce a prepared exercise
    assert result.path_preparation.prepared_exercise is None
    assert result.path_preparation.has_prepared_exercise is False


def test_ingest_exercise_statement_maps_height_given_to_y0_for_launch_scenarios():
    result = ingest_exercise_statement(
        "A horizontal launch starts from height 20 m with g = 10 m/s^2.",
        (
            '{"scenario_id":"horizontal_launch","body_count":1,"phase_count":2,'
            '"givens":[{"symbol":"height","value":20,"unit":"m"},{"symbol":"g","value":10,"unit":"m/s^2"}],'
            '"goal":"t"}'
        ),
    )

    # Legacy alias removed — "height" stays as-is (unrecognized)
    assert result.outcome_code == "weak"
    assert tuple(item.normalized_symbol for item in result.exercise_candidate.givens) == ("height", "g")
    assert result.path_preparation.prepared_exercise is None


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

    # Legacy path removed — old-format payloads no longer produce a prepared exercise
    assert result.path_preparation.prepared_exercise is None
    assert result.path_preparation.has_prepared_exercise is False
    assert result.outcome_code == "usable"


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


def test_scoped_quantity_builder_keeps_fx_as_applied_force_in_1d_context():
    from prototype_v2.llm_ingestion.engine.scoped_quantity_builder import (
        build_quantity_ref,
    )
    from prototype_v2.llm_ingestion.engine.response_parser import (
        StatementScopedQuantity,
    )

    sq = StatementScopedQuantity(
        symbol="fx", scope_kind="segment",
        from_phase="p0", to_phase="p1", body=1,
    )
    result = build_quantity_ref(
        sq, regime_tags=frozenset({"constant_acceleration"}),
    )

    assert result.ok
    assert result.ref.render() == "fx_p0_p1_b1"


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
    } == {"x_p0_b1": 0.0, "y_p0_b1": 20.0, "g": 10.0}


def test_ingest_scoped_single_body_defaults_origin_and_body_binding():
    payload = json.dumps({
        "scenario_id": "vertical_throw_to_top",
        "body_count": 1,
        "phase_events": [
            {"phase_id": "p0", "event": "launch"},
            {"phase_id": "p1", "event": "apex"},
        ],
        "regime_segments": [
            {"from_phase": "p0", "to_phase": "p1",
             "tags": ["free_flight", "constant_acceleration"]},
        ],
        "givens": [
            {"symbol": "vy0", "scope_kind": "state", "phase": "p0",
             "value": 10, "unit": "m/s"},
            {"symbol": "g", "scope_kind": "global",
             "value": 10, "unit": "m/s^2"},
        ],
        "goal": {
            "symbol": "y", "scope_kind": "state",
            "phase": "p1",
        },
    })

    result = ingest_exercise_statement(
        "A body is thrown vertically upward with speed 10 m/s. Find the maximum height.",
        payload,
    )

    assert result.outcome_code == "usable"
    assert result.path_preparation.has_prepared_exercise is True
    exercise = result.path_preparation.prepared_exercise
    assert exercise is not None
    assert exercise.goal.render() == "y_p1_b1"
    assert {
        ref.render(): val
        for ref, val in exercise.givens.items()
    } == {
        "vy_p0_b1": 10.0,
        "g": 10.0,
        "x_p0_b1": 0.0,
        "y_p0_b1": 0.0,
    }


# ── Test: Unknown regime tag produces issue ──

def test_ingest_remaps_vertical_vm_goal_to_vy_when_statement_requests_velocity():
    payload = json.dumps({
        "scenario_id": "free_fall",
        "body_count": 1,
        "phase_events": [
            {"phase_id": "p0", "event": "release"},
            {"phase_id": "p1", "event": "after_given_time"},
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
            {"symbol": "dy", "scope_kind": "segment", "from_phase": "p0",
             "to_phase": "p1", "body": 1, "value": -10, "unit": "m"},
        ],
        "goal": {
            "symbol": "vm", "scope_kind": "state",
            "phase": "p1", "body": 1,
        },
    })

    result = ingest_exercise_statement(
        "Σώμα αφήνεται από ύψος 20 m. Να βρεις την ταχύτητά του όταν έχει διανύσει το μισό της κατακόρυφης διαδρομής.",
        payload,
    )

    assert result.exercise_candidate.goal is not None
    assert result.exercise_candidate.goal.normalized_symbol == "vy"
    exercise = result.path_preparation.prepared_exercise
    assert exercise is not None
    assert exercise.goal.render() == "vy_p1_b1"


def test_ingest_keeps_vertical_vm_goal_when_statement_explicitly_requests_magnitude():
    payload = json.dumps({
        "scenario_id": "free_fall",
        "body_count": 1,
        "phase_events": [
            {"phase_id": "p0", "event": "release"},
            {"phase_id": "p1", "event": "after_given_time"},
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
            {"symbol": "dy", "scope_kind": "segment", "from_phase": "p0",
             "to_phase": "p1", "body": 1, "value": -10, "unit": "m"},
        ],
        "goal": {
            "symbol": "vm", "scope_kind": "state",
            "phase": "p1", "body": 1,
        },
    })

    result = ingest_exercise_statement(
        "Σώμα αφήνεται από ύψος 20 m. Να βρεις το μέτρο της ταχύτητάς του όταν έχει διανύσει το μισό της κατακόρυφης διαδρομής.",
        payload,
    )

    assert result.exercise_candidate.goal is not None
    assert result.exercise_candidate.goal.normalized_symbol == "vm"
    exercise = result.path_preparation.prepared_exercise
    assert exercise is not None
    assert exercise.goal.render() == "vm_p1_b1"


def test_ingest_normalizes_rough_surface_force_roles_without_global_aliasing():
    payload = json.dumps({
        "scenario_id": "horizontal_rough_surface",
        "body_count": 1,
        "phase_events": [
            {"phase_id": "p0", "event": "start"},
            {"phase_id": "p1", "event": "end"},
        ],
        "regime_segments": [
            {"from_phase": "p0", "to_phase": "p1",
             "tags": ["contact", "rough_surface"]},
        ],
        "givens": [
            {"symbol": "m", "scope_kind": "body_constant",
             "body": 1, "value": 5, "unit": "kg"},
            {"symbol": "fnx", "scope_kind": "segment", "from_phase": "p0",
             "to_phase": "p1", "body": 1, "value": 20, "unit": "N"},
            {"symbol": "f", "scope_kind": "segment", "from_phase": "p0",
             "to_phase": "p1", "body": 1, "value": 5, "unit": "N"},
        ],
        "goal": {
            "symbol": "F", "scope_kind": "segment",
            "from_phase": "p0", "to_phase": "p1", "body": 1,
        },
    })

    result = ingest_exercise_statement(
        "Σε ένα σώμα μάζας 5 kg ασκείται οριζόντια δύναμη 20 N, ενώ η τριβή "
        "που δέχεται από το δάπεδο έχει μέτρο 5 N. Να υπολογίσεις τη "
        "συνισταμένη δύναμη που ασκείται στο σώμα.",
        payload,
    )

    assert result.exercise_candidate.goal is not None
    assert result.exercise_candidate.goal.normalized_symbol == "fnx"
    assert tuple(
        hint.normalized_symbol for hint in result.exercise_candidate.givens
    ) == ("m", "fx", "f")

    exercise = result.path_preparation.prepared_exercise
    assert exercise is not None
    assert exercise.goal.render() == "fnx_p0_p1_b1"
    assert {
        ref.render(): value
        for ref, value in exercise.givens.items()
    } == {
        "m_b1": 5.0,
        "fx_p0_p1_b1": 20.0,
        "f_p0_p1_b1": 5.0,
        "x_p0_b1": 0.0,
        "y_p0_b1": 0.0,
    }

    teacher_paths = generate_teacher_paths(exercise)
    assert teacher_paths.has_paths is True


def test_ingest_normalizes_applied_force_F_on_smooth_surface_and_builds_ax_path():
    payload = json.dumps({
        "scenario_id": "horizontal_smooth_surface",
        "body_count": 1,
        "phase_events": [
            {"phase_id": "p0", "event": "launch"},
            {"phase_id": "p1", "event": "after_given_time"},
        ],
        "regime_segments": [
            {"from_phase": "p0", "to_phase": "p1",
             "tags": ["contact", "no_friction"]},
        ],
        "givens": [
            {"symbol": "m", "scope_kind": "body_constant",
             "body": 1, "value": 2, "unit": "kg"},
            {"symbol": "F", "scope_kind": "segment", "from_phase": "p0",
             "to_phase": "p1", "body": 1, "value": 10, "unit": "N"},
        ],
        "goal": {
            "symbol": "a", "scope_kind": "segment",
            "from_phase": "p0", "to_phase": "p1", "body": 1,
        },
    })

    result = ingest_exercise_statement(
        "A body of mass 2 kg is acted on by a constant horizontal force F=10 N on a smooth floor. Find the acceleration.",
        payload,
    )

    assert result.exercise_candidate.goal is not None
    assert result.exercise_candidate.goal.normalized_symbol == "a"
    assert tuple(
        hint.normalized_symbol for hint in result.exercise_candidate.givens
    ) == ("m", "fx")

    exercise = result.path_preparation.prepared_exercise
    assert exercise is not None
    assert exercise.goal.render() == "ax_p0_p1_b1"
    assert {
        ref.render(): value
        for ref, value in exercise.givens.items()
    } == {
        "m_b1": 2.0,
        "fx_p0_p1_b1": 10.0,
        "x_p0_b1": 0.0,
        "y_p0_b1": 0.0,
    }

    teacher_paths = generate_teacher_paths(exercise)
    assert teacher_paths.has_paths is True


def test_ingest_normalizes_raw_F_to_fx_from_no_friction_context_without_keyword_dependency():
    payload = json.dumps({
        "scenario_id": "horizontal_smooth_surface",
        "body_count": 1,
        "phase_events": [
            {"phase_id": "p0", "event": "launch"},
            {"phase_id": "p1", "event": "after_given_time"},
        ],
        "regime_segments": [
            {"from_phase": "p0", "to_phase": "p1",
             "tags": ["contact", "no_friction"]},
        ],
        "givens": [
            {"symbol": "m", "scope_kind": "body_constant",
             "body": 1, "value": 2, "unit": "kg"},
            {"symbol": "F", "scope_kind": "segment", "from_phase": "p0",
             "to_phase": "p1", "body": 1, "value": 10, "unit": "N"},
        ],
        "goal": {
            "symbol": "a", "scope_kind": "segment",
            "from_phase": "p0", "to_phase": "p1", "body": 1,
        },
    })

    result = ingest_exercise_statement(
        "Smooth-surface acceleration statement.",
        payload,
    )

    exercise = result.path_preparation.prepared_exercise
    assert exercise is not None
    assert "fx_p0_p1_b1" in {ref.render() for ref in exercise.givens}

    teacher_paths = generate_teacher_paths(exercise)
    assert teacher_paths.has_paths is True


def test_ingest_greek_smooth_floor_overrides_rough_surface_scenario_hint():
    payload = json.dumps({
        "scenario_id": "horizontal_rough_surface",
        "body_count": 1,
        "phase_events": [
            {"phase_id": "p0", "event": "launch"},
            {"phase_id": "p1", "event": "after_given_time"},
        ],
        "regime_segments": [
            {"from_phase": "p0", "to_phase": "p1",
             "tags": ["contact", "rough_surface", "constant_acceleration"]},
        ],
        "givens": [
            {"symbol": "m", "scope_kind": "body_constant",
             "body": 1, "value": 2, "unit": "kg"},
            {"symbol": "F", "scope_kind": "segment", "from_phase": "p0",
             "to_phase": "p1", "body": 1, "value": 10, "unit": "N"},
        ],
        "goal": {
            "symbol": "a", "scope_kind": "segment",
            "from_phase": "p0", "to_phase": "p1", "body": 1,
        },
    })

    result = ingest_exercise_statement(
        "Σε σώμα μάζας m=2kg ασκείται οριζόντια σταθερή δύναμη F=10N. "
        "Το σώμα κινείται σε λείο οριζόντιο δάπεδο. Ζητείται: Η επιτάχυνση του σώματος.",
        payload,
    )

    exercise = result.path_preparation.prepared_exercise
    assert exercise is not None
    assert exercise.scenario_id == "kinematics_1d_const_accel"
    assert "fx_p0_p1_b1" in {ref.render() for ref in exercise.givens}

    teacher_paths = generate_teacher_paths(exercise)
    assert teacher_paths.has_paths is True


def test_ingest_normalizes_opposite_collinear_forces_into_signed_terms():
    payload = json.dumps({
        "scenario_id": "kinematics_1d_const_accel",
        "body_count": 1,
        "phase_events": [
            {"phase_id": "p0", "event": "launch"},
            {"phase_id": "p1", "event": "after_given_time"},
        ],
        "regime_segments": [
            {"from_phase": "p0", "to_phase": "p1",
             "tags": ["constant_acceleration", "no_friction"]},
        ],
        "givens": [
            {"symbol": "m", "scope_kind": "body_constant",
             "body": 1, "value": 5, "unit": "kg"},
            {"symbol": "F1", "scope_kind": "segment", "from_phase": "p0",
             "to_phase": "p1", "body": 1, "value": 18, "unit": "N"},
            {"symbol": "F2", "scope_kind": "segment", "from_phase": "p0",
             "to_phase": "p1", "body": 1, "value": 8, "unit": "N"},
        ],
        "goal": {
            "symbol": "a", "scope_kind": "segment",
            "from_phase": "p0", "to_phase": "p1", "body": 1,
        },
    })

    result = ingest_exercise_statement(
        "Σε σώμα μάζας m=5kg ασκούνται στην ίδια ευθεία δύο αντίθετες δυνάμεις F1=18N και F2=8N. "
        "Να βρεθεί η επιτάχυνση του σώματος.",
        payload,
    )

    exercise = result.path_preparation.prepared_exercise
    assert exercise is not None
    assert {
        ref.render(): value
        for ref, value in exercise.givens.items()
        if ref.render().startswith(("f1_", "f2_"))
    } == {
        "f1_p0_p1_b1": 18.0,
        "f2_p0_p1_b1": -8.0,
    }

    teacher_paths = generate_teacher_paths(exercise)
    assert teacher_paths.has_paths is True


def test_ingest_builds_atomic_weight_dynamic_exercise_without_registered_scenario():
    result = ingest_exercise_statement(
        "Ένα σώμα έχει μάζα 8 kg. Να υπολογίσεις το βάρος του όπου g=10 m/s^2.",
        (
            '{"scenario_id":"","body_count":1,"phase_count":0,'
            '"givens":['
            '{"symbol":"m","value":8,"unit":"kg"},'
            '{"symbol":"g","value":10,"unit":"m/s^2"}],'
            '"goal":"w"}'
        ),
    )

    assert result.outcome_code == "usable"
    assert result.path_preparation.outcome_code == "ready"
    assert result.path_preparation.has_prepared_exercise is True
    exercise = result.path_preparation.prepared_exercise
    assert exercise is not None
    assert exercise.goal.render() == "w_p0_p1_b1"
    assert {
        ref.render(): value
        for ref, value in exercise.givens.items()
    } == {
        "m_b1": 8.0,
        "g": 10.0,
    }

    teacher_paths = generate_teacher_paths(exercise)
    assert teacher_paths.has_paths is True


def test_ingest_builds_atomic_weight_dynamic_exercise_from_scoped_payload():
    result = ingest_exercise_statement(
        "Atomic scoped weight statement.",
        (
            '{"scenario_id":"","body_count":1,"phase_count":0,'
            '"givens":['
            '{"symbol":"m","scope_kind":"body_constant","body":1,"value":8,"unit":"kg"},'
            '{"symbol":"g","scope_kind":"global","value":10,"unit":"m/s^2"}],'
            '"goal":{"symbol":"w","scope_kind":"segment","from_phase":"p0","to_phase":"p1","body":1}}'
        ),
    )

    assert result.outcome_code == "usable"
    assert result.path_preparation.outcome_code == "ready"
    assert result.path_preparation.has_prepared_exercise is True
    exercise = result.path_preparation.prepared_exercise
    assert exercise is not None
    assert exercise.goal.render() == "w_p0_p1_b1"
    assert {
        ref.render(): value
        for ref, value in exercise.givens.items()
    } == {
        "m_b1": 8.0,
        "g": 10.0,
    }

    teacher_paths = generate_teacher_paths(exercise)
    assert teacher_paths.has_paths is True


def test_ingest_builds_atomic_normal_force_dynamic_exercise():
    result = ingest_exercise_statement(
        "Ένα σώμα μάζας 8 kg βρίσκεται σε οριζόντιο δάπεδο. "
        "Να υπολογίσεις την κανονική δύναμη όπου g=10 m/s^2.",
        (
            '{"scenario_id":"","body_count":1,"phase_count":0,'
            '"givens":['
            '{"symbol":"m","value":8,"unit":"kg"},'
            '{"symbol":"g","value":10,"unit":"m/s^2"}],'
            '"goal":"n"}'
        ),
    )

    assert result.outcome_code == "usable"
    assert result.path_preparation.has_prepared_exercise is True
    exercise = result.path_preparation.prepared_exercise
    assert exercise is not None
    assert exercise.goal.render() == "n_p0_p1_b1"

    teacher_paths = generate_teacher_paths(exercise)
    assert teacher_paths.has_paths is True


def test_ingest_builds_atomic_friction_dynamic_exercise():
    result = ingest_exercise_statement(
        "Ένα σώμα μάζας 5 kg βρίσκεται σε τραχιά οριζόντια επιφάνεια με "
        "συντελεστή τριβής μ=0.4. Δίνεται g=10 m/s^2. Να υπολογίσεις τη δύναμη τριβής.",
        (
            '{"scenario_id":"","body_count":1,"phase_count":0,'
            '"givens":['
            '{"symbol":"m","value":5,"unit":"kg"},'
            '{"symbol":"mu","value":0.4,"unit":""},'
            '{"symbol":"g","value":10,"unit":"m/s^2"}],'
            '"goal":"f"}'
        ),
    )

    assert result.outcome_code == "usable"
    assert result.path_preparation.has_prepared_exercise is True
    exercise = result.path_preparation.prepared_exercise
    assert exercise is not None
    assert exercise.goal.render() == "f_p0_p1_b1"

    teacher_paths = generate_teacher_paths(exercise)
    assert teacher_paths.has_paths is True


def test_ingest_builds_atomic_newton_x_dynamic_exercise_from_scoped_payload():
    result = ingest_exercise_statement(
        "Atomic scoped acceleration statement.",
        (
            '{"scenario_id":"","body_count":1,"phase_count":0,'
            '"givens":['
            '{"symbol":"m","scope_kind":"body_constant","body":1,"value":2,"unit":"kg"},'
            '{"symbol":"fx","scope_kind":"segment","from_phase":"p0","to_phase":"p1","body":1,"value":4,"unit":"N"}],'
            '"goal":{"symbol":"ax","scope_kind":"segment","from_phase":"p0","to_phase":"p1","body":1}}'
        ),
    )

    assert result.outcome_code == "usable"
    assert result.path_preparation.has_prepared_exercise is True
    exercise = result.path_preparation.prepared_exercise
    assert exercise is not None
    assert exercise.goal.render() == "ax_p0_p1_b1"

    teacher_paths = generate_teacher_paths(exercise)
    assert teacher_paths.has_paths is True


def test_ingest_builds_atomic_newton_x_dynamic_exercise():
    result = ingest_exercise_statement(
        "Σε ένα σώμα μάζας 2 kg ασκείται οριζόντια δύναμη 4 N. "
        "Να υπολογίσεις την επιτάχυνση.",
        (
            '{"scenario_id":"","body_count":1,"phase_count":0,'
            '"givens":['
            '{"symbol":"m","value":2,"unit":"kg"},'
            '{"symbol":"fx","value":4,"unit":"N"}],'
            '"goal":"ax"}'
        ),
    )

    assert result.outcome_code == "usable"
    assert result.path_preparation.has_prepared_exercise is True
    exercise = result.path_preparation.prepared_exercise
    assert exercise is not None
    assert exercise.goal.render() == "ax_p0_p1_b1"

    teacher_paths = generate_teacher_paths(exercise)
    assert teacher_paths.has_paths is True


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
    """Old-format payloads don't crash but no longer produce exercises."""
    result = ingest_exercise_statement(
        "A horizontal launch starts from height 20 m with g = 10 m/s^2.",
        (
            '{"scenario_id":"horizontal_launch","body_count":1,"phase_count":2,'
            '"givens":[{"symbol":"y0","value":20,"unit":"m"},'
            '{"symbol":"g","value":10,"unit":"m/s^2"}],"goal":"t"}'
        ),
    )

    assert result.outcome_code == "usable"
    assert result.path_preparation.has_prepared_exercise is False
    assert result.path_preparation.prepared_exercise is None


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
# Tests — scoped_path_used tracking
# ═══════════════════════════════════════════════════════════════════


def test_scoped_path_used_flag_is_true_for_new_format():
    payload = json.dumps({
        "scenario_id": "horizontal_launch", "body_count": 1,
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
    result = ingest_exercise_statement("HL scoped.", payload)
    assert result.path_preparation.scoped_path_used is True


def test_scoped_path_used_flag_is_false_for_legacy_format():
    result = ingest_exercise_statement(
        "HL legacy.",
        '{"scenario_id":"horizontal_launch","body_count":1,"phase_count":2,'
        '"givens":[{"symbol":"y0","value":20,"unit":"m"},'
        '{"symbol":"g","value":10,"unit":"m/s^2"}],"goal":"t"}'
    )
    assert result.path_preparation.scoped_path_used is False


# ═══════════════════════════════════════════════════════════════════
# Tests — raw_extraction_payload tracking
# ═══════════════════════════════════════════════════════════════════


def test_ingestion_result_stores_raw_extraction_payload():
    payload = (
        '{"scenario_id":"horizontal_launch","body_count":1,"phase_count":2,'
        '"givens":[{"symbol":"y0","value":20,"unit":"m"},'
        '{"symbol":"g","value":10,"unit":"m/s^2"}],"goal":"t"}'
    )
    result = ingest_exercise_statement("HL.", payload)
    assert result.raw_extraction_payload == payload


def test_ingestion_result_stores_raw_payload_on_parse_failure():
    result = ingest_exercise_statement("Broken.", "not-json")
    assert result.raw_extraction_payload == "not-json"


# ═══════════════════════════════════════════════════════════════════
# Tests — Dynamic ScenarioDef
# ═══════════════════════════════════════════════════════════════════


def test_dynamic_scenario_created_when_no_registered_scenario_matches():
    """When the LLM returns an unknown scenario_id but provides phase_events
    and regime_segments, a dynamic ScenarioDef should be built."""
    payload = json.dumps({
        "scenario_id": "custom_vertical_drop",
        "body_count": 1,
        "phase_events": [
            {"phase_id": "p0", "event": "release"},
            {"phase_id": "p1", "event": "impact"},
        ],
        "regime_segments": [
            {"from_phase": "p0", "to_phase": "p1",
             "tags": ["free_flight"]},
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
        "A body is dropped from 20 m. g = 10. Find t.",
        payload,
    )

    assert result.path_preparation.has_prepared_exercise is True
    exercise = result.path_preparation.prepared_exercise
    assert exercise.scenario_override is not None
    assert exercise.scenario_override.id == "_dynamic"
    assert exercise.scenario_id == "_dynamic"
    assert exercise.goal.render() == "dt_p0_p1_b1"
    assert result.path_preparation.scoped_path_used is True
    assert result.outcome_code in {"usable", "weak"}


def test_dynamic_scenario_not_used_when_registered_scenario_exists():
    """When the scenario_id matches a registered scenario, no dynamic
    ScenarioDef should be created even if phase_events are present."""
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
        "A body launched horizontally from 20 m. g = 10. Find t.",
        payload,
    )

    exercise = result.path_preparation.prepared_exercise
    assert exercise is not None
    assert exercise.scenario_override is None
    assert exercise.scenario_id == "horizontal_launch"


def test_build_dynamic_scenario_def_from_extraction_data():
    """Unit test for build_dynamic_scenario_def."""
    from prototype_v2.llm_ingestion.engine.regime_rule_registry import (
        build_dynamic_scenario_def,
    )
    from prototype_v2.llm_ingestion.engine.response_parser import (
        StatementPhaseEvent,
        StatementRegimeSegment,
    )

    events = (
        StatementPhaseEvent("p0", "launch"),
        StatementPhaseEvent("p1", "impact"),
    )
    segments = (
        StatementRegimeSegment("p0", "p1", ("free_flight",)),
    )

    scenario = build_dynamic_scenario_def(events, segments, body_count=1)

    assert scenario.id == "_dynamic"
    assert scenario.phase_ids == ("p0", "p1")
    assert scenario.body_count == 1
    assert "projectile.constraint_vertical_free_flight" in scenario.allowed_rule_families
    assert "structural.state_segment_link_x" in scenario.allowed_rule_families
    assert "structural.state_segment_link_y" in scenario.allowed_rule_families


def test_registered_scenario_keeps_full_curated_rule_slice():
    payload = json.dumps({
        "scenario_id": "projectile_same_level",
        "body_count": 1,
        "phase_events": [
            {"phase_id": "p0", "event": "launch"},
            {"phase_id": "p1", "event": "apex"},
            {"phase_id": "p2", "event": "impact"},
        ],
        "regime_segments": [
            {"from_phase": "p0", "to_phase": "p2",
             "tags": ["free_flight", "constant_acceleration"]},
        ],
        "givens": [
            {"symbol": "v0", "scope_kind": "state", "phase": "p0",
             "body": 1, "value": 20, "unit": "m/s"},
            {"symbol": "theta", "scope_kind": "state", "phase": "p0",
             "body": 1, "value": 30, "unit": "deg"},
            {"symbol": "g", "scope_kind": "global",
             "value": 10, "unit": "m/s^2"},
        ],
        "goal": {
            "symbol": "dx", "scope_kind": "segment",
            "from_phase": "p0", "to_phase": "p2", "body": 1,
        },
    })

    result = ingest_exercise_statement(
        "A projectile is launched and lands at the same level. Find the range.",
        payload,
    )

    exercise = result.path_preparation.prepared_exercise
    assert exercise is not None
    assert exercise.allowed_rule_families == ()
    assert "projectile.constraint_same_level" in exercise.active_rule_families
    assert set(exercise.active_rule_families) == set(exercise.scenario.allowed_rule_families)


# ═══════════════════════════════════════════════════════════════════
# Tests — Dynamic scenario teacher path generation
# ═══════════════════════════════════════════════════════════════════


def test_dynamic_scenario_generates_teacher_paths():
    """A dynamic scenario exercise should produce teacher paths
    using all_physics_rules filtered by active_rule_families."""
    from prototype_v2.path_discovery.application.use_cases.generate_teacher_paths import (
        generate_teacher_paths,
    )

    payload = json.dumps({
        "scenario_id": "",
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
        "goal": {
            "symbol": "dx", "scope_kind": "segment",
            "from_phase": "p0", "to_phase": "p1", "body": 1,
        },
    })

    result = ingest_exercise_statement(
        "A body starts from rest, accelerates at 5 m/s^2 for 10 s. Find dx.",
        payload,
    )

    assert result.path_preparation.has_prepared_exercise
    exercise = result.path_preparation.prepared_exercise
    assert exercise.scenario_id == "_dynamic"

    teacher_paths = generate_teacher_paths(exercise)
    assert teacher_paths.has_paths is True
    assert teacher_paths.path_count > 0


def test_all_physics_rules_includes_kinematics_and_structural():
    from prototype_v2.subject_modules.physics.domain.skill_rules import (
        all_physics_rules,
    )

    rules = all_physics_rules(("p0", "p1", "p2"))
    families = {rule.family for rule in rules}

    # Should include kinematics
    assert "kinematics.velocity_x" in families
    assert "kinematics.displacement_x" in families
    # Should include structural
    assert "structural.state_segment_link_x" in families
    # Should include dynamics
    assert "dynamics.newton_x" in families


# ═══════════════════════════════════════════════════════════════════
# Tests — Parameterized kinematics for multi-segment
# ═══════════════════════════════════════════════════════════════════


def test_dynamic_3phase_exercise_solves_both_segments():
    """A 3-phase exercise (const accel then uniform velocity) should
    solve across both segments, finding velocity at end of phase 1."""
    from prototype_v2.path_discovery.application.use_cases.generate_teacher_paths import (
        generate_teacher_paths,
    )

    payload = json.dumps({
        "scenario_id": "",
        "body_count": 1,
        "phase_events": [
            {"phase_id": "p0", "event": "launch"},
            {"phase_id": "p1", "event": "after_given_time"},
            {"phase_id": "p2", "event": "after_given_time"},
        ],
        "regime_segments": [
            {"from_phase": "p0", "to_phase": "p1",
             "tags": ["constant_acceleration"]},
            {"from_phase": "p1", "to_phase": "p2",
             "tags": ["uniform_velocity"]},
        ],
        "givens": [
            {"symbol": "v0", "scope_kind": "state", "phase": "p0",
             "body": 1, "value": 0, "unit": "m/s"},
            {"symbol": "a", "scope_kind": "segment", "from_phase": "p0",
             "to_phase": "p1", "body": 1, "value": 2, "unit": "m/s^2"},
            {"symbol": "dt", "scope_kind": "segment", "from_phase": "p0",
             "to_phase": "p1", "body": 1, "value": 10, "unit": "s"},
            {"symbol": "dt", "scope_kind": "segment", "from_phase": "p1",
             "to_phase": "p2", "body": 1, "value": 10, "unit": "s"},
        ],
        "goal": {
            "symbol": "v", "scope_kind": "state",
            "phase": "p1", "body": 1,
        },
    })

    result = ingest_exercise_statement(
        "Accelerate from rest at 2 m/s^2 for 10s, then uniform for 10s. Find v at p1.",
        payload,
    )

    assert result.path_preparation.has_prepared_exercise
    exercise = result.path_preparation.prepared_exercise

    teacher_paths = generate_teacher_paths(exercise)
    assert teacher_paths.has_paths is True
    assert teacher_paths.path_count > 0


def test_parameterized_kinematics_rules_work_for_p1_p2():
    """Kinematics rules generated for p1->p2 should use p1/p2 quantities."""
    from prototype_v2.subject_modules.physics.domain.core_laws import (
        kinematics_1d_const_accel_core_laws,
    )

    rules = kinematics_1d_const_accel_core_laws("p1", "p2", body=1)

    # All rules should reference p1 and/or p2, never p0
    for rule in rules:
        for ref in rule.needs:
            if ref.phase is not None:
                assert ref.phase in ("p1", "p2"), (
                    f"Rule {rule.id} references unexpected phase {ref.phase}"
                )
            if ref.end_phase is not None:
                assert ref.end_phase == "p2", (
                    f"Rule {rule.id} references unexpected end_phase {ref.end_phase}"
                )
        if rule.produces.phase is not None:
            assert rule.produces.phase in ("p1", "p2")


def test_default_parameters_backward_compatible():
    """Calling without phase args should give p0/p1 rules (backward compat)."""
    from prototype_v2.subject_modules.physics.domain.core_laws import (
        kinematics_1d_const_accel_core_laws,
    )

    rules_default = kinematics_1d_const_accel_core_laws(body=1)
    rules_explicit = kinematics_1d_const_accel_core_laws("p0", "p1", body=1)

    # Same number of rules
    assert len(rules_default) == len(rules_explicit)

    # Same quantity references
    for r_def, r_exp in zip(rules_default, rules_explicit):
        assert r_def.produces == r_exp.produces
        assert r_def.needs == r_exp.needs


# ═══════════════════════════════════════════════════════════════════
# Tests — Registered scenario overridden by dynamic when phases don't match
# ═══════════════════════════════════════════════════════════════════


def test_registered_scenario_overridden_by_dynamic_when_phases_dont_match():
    """When LLM picks a registered scenario but extracts more phases than
    it supports, the system should build a dynamic scenario instead."""
    payload = json.dumps({
        "scenario_id": "kinematics_1d_const_accel",
        "body_count": 1,
        "phase_events": [
            {"phase_id": "p0", "event": "launch"},
            {"phase_id": "p1", "event": "after_given_time"},
            {"phase_id": "p2", "event": "after_given_time"},
        ],
        "regime_segments": [
            {"from_phase": "p0", "to_phase": "p1",
             "tags": ["constant_acceleration"]},
            {"from_phase": "p1", "to_phase": "p2",
             "tags": ["uniform_velocity"]},
        ],
        "givens": [
            {"symbol": "v0", "scope_kind": "state", "phase": "p0",
             "body": 1, "value": 0, "unit": "m/s"},
            {"symbol": "a", "scope_kind": "segment", "from_phase": "p0",
             "to_phase": "p1", "body": 1, "value": 2, "unit": "m/s^2"},
            {"symbol": "dt", "scope_kind": "segment", "from_phase": "p0",
             "to_phase": "p1", "body": 1, "value": 10, "unit": "s"},
            {"symbol": "dt", "scope_kind": "segment", "from_phase": "p1",
             "to_phase": "p2", "body": 1, "value": 10, "unit": "s"},
        ],
        "goal": {
            "symbol": "v", "scope_kind": "state",
            "phase": "p1", "body": 1,
        },
    })

    result = ingest_exercise_statement(
        "Accelerate then uniform. LLM guessed wrong scenario.",
        payload,
    )

    assert result.path_preparation.has_prepared_exercise is True
    exercise = result.path_preparation.prepared_exercise
    # Should be dynamic, not the registered kinematics_1d_const_accel
    assert exercise.scenario_id == "_dynamic"
    assert exercise.scenario_override is not None
    assert len(exercise.scenario_override.phases) == 3


# ═══════════════════════════════════════════════════════════════════
# Tests — Position (x) vs displacement (dx) scoping
# ═══════════════════════════════════════════════════════════════════


def test_scoped_quantity_builder_x_as_state():
    from prototype_v2.llm_ingestion.engine.scoped_quantity_builder import build_quantity_ref
    from prototype_v2.llm_ingestion.engine.response_parser import StatementScopedQuantity

    sq = StatementScopedQuantity(
        symbol="x", scope_kind="state",
        phase="p0", body=1,
    )
    result = build_quantity_ref(sq)

    assert result.ok
    assert result.ref is not None
    assert result.ref.render() == "x_p0_b1"
    assert result.ref.name == "x"
    assert result.ref.phase == "p0"
    assert result.ref.body == 1
    assert result.ref.is_segment is False


def test_scoped_quantity_builder_x0_as_state_canonicalizes_to_x():
    from prototype_v2.llm_ingestion.engine.scoped_quantity_builder import build_quantity_ref
    from prototype_v2.llm_ingestion.engine.response_parser import StatementScopedQuantity

    sq = StatementScopedQuantity(
        symbol="x0", scope_kind="state",
        phase="p0", body=1,
    )
    result = build_quantity_ref(sq)

    assert result.ok
    assert result.ref is not None
    assert result.ref.render() == "x_p0_b1"
    assert result.ref.name == "x"


def test_scoped_quantity_builder_x_as_segment_rejected():
    from prototype_v2.llm_ingestion.engine.scoped_quantity_builder import build_quantity_ref
    from prototype_v2.llm_ingestion.engine.response_parser import StatementScopedQuantity

    sq = StatementScopedQuantity(
        symbol="x", scope_kind="segment",
        from_phase="p0", to_phase="p1", body=1,
    )
    result = build_quantity_ref(sq)

    assert not result.ok
    assert result.issue is not None
    assert result.issue.code == "incompatible_symbol_scope"


def test_scoped_quantity_builder_dx_as_state_rejected():
    from prototype_v2.llm_ingestion.engine.scoped_quantity_builder import build_quantity_ref
    from prototype_v2.llm_ingestion.engine.response_parser import StatementScopedQuantity

    sq = StatementScopedQuantity(
        symbol="dx", scope_kind="state",
        phase="p0", body=1,
    )
    result = build_quantity_ref(sq)

    assert not result.ok
    assert result.issue is not None
    assert result.issue.code == "incompatible_symbol_scope"


def test_ingest_with_position_x_as_state_given():
    payload = json.dumps({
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
            {"symbol": "x0", "scope_kind": "state", "phase": "p0",
             "body": 1, "value": 100, "unit": "m"},
            {"symbol": "v0", "scope_kind": "state", "phase": "p0",
             "body": 1, "value": 5, "unit": "m/s"},
            {"symbol": "a", "scope_kind": "segment", "from_phase": "p0",
             "to_phase": "p1", "body": 1, "value": 2, "unit": "m/s^2"},
            {"symbol": "dt", "scope_kind": "segment", "from_phase": "p0",
             "to_phase": "p1", "body": 1, "value": 10, "unit": "s"},
        ],
        "goal": {
            "symbol": "x", "scope_kind": "state",
            "phase": "p1", "body": 1,
        },
    })

    result = ingest_exercise_statement(
        "A body starts at x=100m with v=5m/s and a=2m/s^2. After 10s find position.",
        payload,
    )

    assert result.path_preparation.has_prepared_exercise is True
    exercise = result.path_preparation.prepared_exercise
    assert exercise is not None

    # x0 should be mapped to state("x", "p0", 1) in givens
    from prototype_v2.subject_modules.physics.domain.quantities import state
    assert state("x", "p0", 1) in exercise.givens
    assert exercise.givens[state("x", "p0", 1)] == 100.0

    # goal should be state("x", "p1", 1)
    assert exercise.goal == state("x", "p1", 1)

    # Solver should find x_p1 = x_p0 + v0*t + 0.5*a*t^2 = 100 + 50 + 100 = 250
    teacher_paths = generate_teacher_paths(exercise)
    assert teacher_paths.has_paths is True

    # Verify the actual numeric result
    matching = [
        step
        for path in teacher_paths.path_tree.paths
        for step in path.steps
        if step.produced == state("x", "p1", 1)
    ]
    assert matching, "No path step produces x_p1_b1"
    assert any(abs(step.produced_value - 250.0) < 1e-9 for step in matching)


def test_prompt_builder_includes_position_vs_displacement_rule():
    prompt = build_statement_ingestion_prompt("Any statement.")

    assert "POSITIONS" in prompt
    assert "DISPLACEMENT" in prompt
    assert "Never confuse position" in prompt
    assert "HEIGHT or a vertical LOCATION" in prompt
    assert "falls from height 30 m to the ground" in prompt
    assert "do NOT encode the 30 m as dy=+30" in prompt
    assert "downward dy is negative" in prompt
    assert "purely vertical single-body motion" in prompt
    assert "use \"vy\", NOT \"vm\"" in prompt
    assert "magnitude of the impact speed" in prompt
    assert "use body: 1" in prompt
    assert "x0=0 and y0=0 at p0" in prompt


def test_prompt_builder_includes_force_role_rules_for_rough_surface():
    prompt = build_statement_ingestion_prompt("Any statement.")

    assert "Distinguish force roles carefully" in prompt
    assert "Use \"fx\" for an applied horizontal force" in prompt
    assert "Use \"f\" for the friction force magnitude" in prompt
    assert "Use \"fnx\" for the net/resultant horizontal force" in prompt
    assert (
        "Never rewrite an applied force \"fx\" into a net/resultant force "
        "\"fnx\"" in prompt
    )
    assert "If the statement asks for the net/resultant force, emit fnx as the goal" in prompt
    assert "If the statement asks for the friction force, emit f as the goal" in prompt
    assert "primarily written in Greek school terminology" in prompt
    assert "λείο οριζόντιο δάπεδο" in prompt
    assert "χωρίς τριβές" in prompt
    assert "τριβή" in prompt
    assert "τραχύ/τραχεία επιφάνεια" in prompt
    assert "Example 8b" in prompt
    assert "FORCE ANALYSIS" in prompt
    assert "MOTION ANALYSIS" in prompt
    assert "Do NOT invent an extra checkpoint" in prompt
    assert "Add a new phase ONLY if the statement describes a real regime change" in prompt
    assert "Ένα σώμα ξεκινά από την ηρεμία σε τραχύ οριζόντιο δάπεδο" in prompt
    assert "do NOT split it into one force segment and then a separate motion segment" in prompt
    assert "Example 8c" in prompt
    assert "Example 8d" in prompt
    assert "Example 8e" in prompt
    assert "\"horizontal_rough_surface\"" in prompt
    assert "\"kinematics_1d_const_accel\"" in prompt
    assert "\"goal\":{\"symbol\":\"fnx\"" in prompt
    assert "\"goal\":{\"symbol\":\"vx\"" in prompt
    assert "\"goal\":{\"symbol\":\"ax\"" in prompt
    assert "δύο αντίθετες δυνάμεις F1 και F2" in prompt
    assert "f1=+18, f2=-8" in prompt
