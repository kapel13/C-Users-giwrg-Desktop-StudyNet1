"""End-to-end application contract tests for the teacher-side statement flow."""

from __future__ import annotations

from prototype_v2.llm_ingestion.application.dto import TeacherStatementPathFlowResult
from prototype_v2.llm_ingestion.application.use_cases.generate_teacher_paths_from_statement import (
    generate_teacher_paths_from_statement,
)
from prototype_v2.path_discovery.application.dto import TeacherPathGenerationOutcomeCode


def test_teacher_statement_flow_returns_ready_result_when_paths_are_generated():
    """Old-format payload — no exercise produced, path generation skipped."""
    result = generate_teacher_paths_from_statement(
        "A horizontal launch starts from height 20 m with g = 10 m/s^2; find the impact time.",
        (
            '{"scenario_id":"horizontal_launch","body_count":1,"phase_count":2,'
            '"givens":['
            '{"symbol":"y0","value":20,"unit":"m"},'
            '{"symbol":"g","value":10,"unit":"m/s^2"}],'
            '"goal":"t"}'
        ),
    )

    assert isinstance(result, TeacherStatementPathFlowResult)
    assert result.contract_version == "teacher_statement_path_flow.v1"
    assert result.outcome_code == "guarded"
    assert result.is_usable is False
    assert result.requires_review is True
    assert result.path_generation_executed is False
    assert result.has_prepared_exercise is False
    assert result.ingestion.outcome_code == "usable"
    assert result.teacher_paths.outcome_code is TeacherPathGenerationOutcomeCode.GUARDED


def test_teacher_statement_flow_accepts_height_alias_for_horizontal_launch():
    """Old-format payload with 'height' alias — no longer aliased, no exercise."""
    result = generate_teacher_paths_from_statement(
        "A body is launched horizontally from a height of 20 m with g = 10 m/s^2; find the impact time.",
        (
            '{"scenario_id":"horizontal_launch","body_count":1,"phase_count":2,'
            '"givens":['
            '{"symbol":"height","value":20,"unit":"m"},'
            '{"symbol":"g","value":10,"unit":"m/s^2"}],'
            '"goal":"t"}'
        ),
    )

    assert result.outcome_code == "guarded"
    assert result.path_generation_executed is False
    assert result.has_prepared_exercise is False
    assert result.ingestion.exercise_candidate.givens[0].normalized_symbol == "height"
    assert result.teacher_paths.outcome_code is TeacherPathGenerationOutcomeCode.GUARDED


def test_teacher_statement_flow_returns_ready_result_with_phase_and_regime_payload():
    result = generate_teacher_paths_from_statement(
        "A body is launched horizontally from a height of 20 m with g = 10 m/s^2; find the impact time.",
        (
            '{"scenario_id":"horizontal_launch","body_count":1,'
            '"phase_events":['
            '{"phase_id":"p0","event":"launch"},'
            '{"phase_id":"p1","event":"impact"}],'
            '"regime_segments":['
            '{"from_phase":"p0","to_phase":"p1","tags":["free_flight","constant_acceleration"]}],'
            '"givens":['
            '{"symbol":"y0","scope_kind":"state","phase":"p0","from_phase":"","to_phase":"","body":1,"value":20,"unit":"m"},'
            '{"symbol":"g","scope_kind":"global","phase":"","from_phase":"","to_phase":"","body":null,"value":10,"unit":"m/s^2"}],'
            '"goal":{"symbol":"dt","scope_kind":"segment","phase":"","from_phase":"p0","to_phase":"p1","body":1,"value":null,"unit":""}}'
        ),
    )

    assert result.outcome_code in {"ready", "weak"}
    assert result.path_generation_executed is True
    assert result.has_prepared_exercise is True
    assert result.ingestion.outcome_code == "usable"
    assert result.teacher_paths.outcome_code in {
        TeacherPathGenerationOutcomeCode.READY,
        TeacherPathGenerationOutcomeCode.WEAK,
    }
    assert result.teacher_paths.has_paths is True


def test_teacher_statement_flow_can_generate_paths_for_horizontal_launch_theta_goal():
    result = generate_teacher_paths_from_statement(
        "A body is launched horizontally from a height of 20 m with speed 15 m/s; find the impact angle.",
        (
            '{"scenario_id":"horizontal_launch","body_count":1,'
            '"phase_events":['
            '{"phase_id":"p0","event":"launch"},'
            '{"phase_id":"p1","event":"impact"}],'
            '"regime_segments":['
            '{"from_phase":"p0","to_phase":"p1","tags":["free_flight","constant_acceleration"]}],'
            '"givens":['
            '{"symbol":"y0","scope_kind":"state","phase":"p0","from_phase":"","to_phase":"","body":1,"value":20,"unit":"m"},'
            '{"symbol":"vx","scope_kind":"state","phase":"p0","from_phase":"","to_phase":"","body":1,"value":15,"unit":"m/s"},'
            '{"symbol":"g","scope_kind":"global","phase":"","from_phase":"","to_phase":"","body":null,"value":10,"unit":"m/s^2"}],'
            '"goal":{"symbol":"theta","scope_kind":"state","phase":"p1","from_phase":"","to_phase":"","body":1,"value":null,"unit":"deg"}}'
        ),
        max_paths=3000,
    )

    assert result.outcome_code in {"ready", "weak"}
    assert result.path_generation_executed is True
    assert result.has_prepared_exercise is True
    assert result.ingestion.outcome_code == "usable"
    assert result.teacher_paths.outcome_code in {
        TeacherPathGenerationOutcomeCode.READY,
        TeacherPathGenerationOutcomeCode.WEAK,
    }
    assert result.teacher_paths.has_paths is True


def test_teacher_statement_flow_can_generate_paths_for_horizontal_launch_x_goal_when_x0_is_given():
    result = generate_teacher_paths_from_statement(
        "A body is launched horizontally from height 20 m with speed 15 m/s. Find x when the height is 5 m, given x0 = 2 m.",
        (
            '{"scenario_id":"horizontal_launch","body_count":1,'
            '"phase_events":['
            '{"phase_id":"p0","event":"launch"},'
            '{"phase_id":"p1","event":"impact"}],'
            '"regime_segments":['
            '{"from_phase":"p0","to_phase":"p1","tags":["free_flight","constant_acceleration"]}],'
            '"givens":['
            '{"symbol":"x0","scope_kind":"state","phase":"p0","from_phase":"","to_phase":"","body":1,"value":2,"unit":"m"},'
            '{"symbol":"y0","scope_kind":"state","phase":"p0","from_phase":"","to_phase":"","body":1,"value":20,"unit":"m"},'
            '{"symbol":"vx","scope_kind":"state","phase":"p0","from_phase":"","to_phase":"","body":1,"value":15,"unit":"m/s"},'
            '{"symbol":"y","scope_kind":"state","phase":"p1","from_phase":"","to_phase":"","body":1,"value":5,"unit":"m"},'
            '{"symbol":"g","scope_kind":"global","phase":"","from_phase":"","to_phase":"","body":null,"value":10,"unit":"m/s^2"}],'
            '"goal":{"symbol":"x","scope_kind":"state","phase":"p1","from_phase":"","to_phase":"","body":1,"value":null,"unit":"m"}}'
        ),
        max_paths=3000,
    )

    assert result.outcome_code in {"ready", "weak"}
    assert result.path_generation_executed is True
    assert result.has_prepared_exercise is True
    assert result.ingestion.outcome_code == "usable"
    assert result.teacher_paths.outcome_code in {
        TeacherPathGenerationOutcomeCode.READY,
        TeacherPathGenerationOutcomeCode.WEAK,
    }
    assert result.teacher_paths.has_paths is True


def test_teacher_statement_flow_defaults_origin_for_vertical_throw_peak_height():
    result = generate_teacher_paths_from_statement(
        "A body is thrown vertically upward with speed 10 m/s. g = 10 m/s^2. Find the maximum height.",
        (
            '{"scenario_id":"vertical_throw_to_top","body_count":1,'
            '"phase_events":['
            '{"phase_id":"p0","event":"launch"},'
            '{"phase_id":"p1","event":"apex"}],'
            '"regime_segments":['
            '{"from_phase":"p0","to_phase":"p1","tags":["free_flight","constant_acceleration"]}],'
            '"givens":['
            '{"symbol":"vy0","scope_kind":"state","phase":"p0","value":10,"unit":"m/s"},'
            '{"symbol":"g","scope_kind":"global","value":10,"unit":"m/s^2"}],'
            '"goal":{"symbol":"y","scope_kind":"state","phase":"p1"}}'
        ),
        max_paths=3000,
    )

    assert result.outcome_code in {"ready", "weak"}
    assert result.path_generation_executed is True
    assert result.has_prepared_exercise is True
    assert result.ingestion.outcome_code == "usable"
    assert result.teacher_paths.outcome_code in {
        TeacherPathGenerationOutcomeCode.READY,
        TeacherPathGenerationOutcomeCode.WEAK,
    }
    assert result.teacher_paths.has_paths is True
    assert {
        ref.render(): val
        for ref, val in result.ingestion.path_preparation.prepared_exercise.givens.items()
    } == {
        "vy_p0_b1": 10.0,
        "g": 10.0,
        "x_p0_b1": 0.0,
        "y_p0_b1": 0.0,
    }


def test_teacher_statement_flow_can_generate_paths_for_horizontal_launch_theta_goal_from_vm():
    result = generate_teacher_paths_from_statement(
        "A body is launched horizontally with speed 15 m/s. At impact its speed is 25 m/s. Find the impact angle.",
        (
            '{"scenario_id":"horizontal_launch","body_count":1,'
            '"phase_events":['
            '{"phase_id":"p0","event":"launch"},'
            '{"phase_id":"p1","event":"impact"}],'
            '"regime_segments":['
            '{"from_phase":"p0","to_phase":"p1","tags":["free_flight","constant_acceleration"]}],'
            '"givens":['
            '{"symbol":"vx","scope_kind":"state","phase":"p0","from_phase":"","to_phase":"","body":1,"value":15,"unit":"m/s"},'
            '{"symbol":"vm","scope_kind":"state","phase":"p1","from_phase":"","to_phase":"","body":1,"value":25,"unit":"m/s"},'
            '{"symbol":"g","scope_kind":"global","phase":"","from_phase":"","to_phase":"","body":null,"value":10,"unit":"m/s^2"}],'
            '"goal":{"symbol":"theta","scope_kind":"state","phase":"p1","from_phase":"","to_phase":"","body":1,"value":null,"unit":"deg"}}'
        ),
        max_paths=3000,
    )

    assert result.outcome_code in {"ready", "weak"}
    assert result.path_generation_executed is True
    assert result.has_prepared_exercise is True
    assert result.ingestion.outcome_code == "usable"
    assert result.teacher_paths.outcome_code in {
        TeacherPathGenerationOutcomeCode.READY,
        TeacherPathGenerationOutcomeCode.WEAK,
    }
    assert result.teacher_paths.has_paths is True


def test_teacher_statement_flow_can_generate_paths_for_horizontal_launch_after_given_time_dt_from_vm():
    result = generate_teacher_paths_from_statement(
        "A body is launched horizontally with speed 30 m/s from height 125 m. g = 10 m/s^2. Find when its speed becomes 45 m/s.",
        (
            '{"scenario_id":"horizontal_launch","body_count":1,'
            '"phase_events":['
            '{"phase_id":"p0","event":"launch"},'
            '{"phase_id":"p1","event":"after_given_time"}],'
            '"regime_segments":['
            '{"from_phase":"p0","to_phase":"p1","tags":["free_flight","constant_acceleration"]}],'
            '"givens":['
            '{"symbol":"vx","scope_kind":"state","phase":"p0","from_phase":"","to_phase":"","body":1,"value":30,"unit":"m/s"},'
            '{"symbol":"y0","scope_kind":"state","phase":"p0","from_phase":"","to_phase":"","body":1,"value":125,"unit":"m"},'
            '{"symbol":"g","scope_kind":"global","phase":"","from_phase":"","to_phase":"","body":null,"value":10,"unit":"m/s^2"},'
            '{"symbol":"vm","scope_kind":"state","phase":"p1","from_phase":"","to_phase":"","body":1,"value":45,"unit":"m/s"}],'
            '"goal":{"symbol":"dt","scope_kind":"segment","phase":"","from_phase":"p0","to_phase":"p1","body":1,"value":null,"unit":"s"}}'
        ),
        max_paths=3000,
    )

    assert result.outcome_code in {"ready", "weak"}
    assert result.path_generation_executed is True
    assert result.has_prepared_exercise is True
    assert result.ingestion.outcome_code == "usable"
    assert result.teacher_paths.outcome_code in {
        TeacherPathGenerationOutcomeCode.READY,
        TeacherPathGenerationOutcomeCode.WEAK,
    }
    assert result.teacher_paths.has_paths is True
    if result.outcome_code == "weak":
        assert any(issue.code == "path_limit_hit" for issue in result.teacher_paths.issues)


def test_teacher_statement_flow_negates_positive_vy_in_horizontal_launch_after_given_time():
    """vy given as +10 (magnitude) must be negated to -10 for a descending body."""
    result = generate_teacher_paths_from_statement(
        "A body is launched horizontally at 10 m/s from height 20 m. g=10. Find when vy = vx.",
        (
            '{"scenario_id":"horizontal_launch","body_count":1,'
            '"phase_events":['
            '{"phase_id":"p0","event":"launch"},'
            '{"phase_id":"p1","event":"after_given_time"}],'
            '"regime_segments":['
            '{"from_phase":"p0","to_phase":"p1","tags":["free_flight","constant_acceleration"]}],'
            '"givens":['
            '{"symbol":"vx","scope_kind":"state","phase":"p0","from_phase":"","to_phase":"","body":1,"value":10,"unit":"m/s"},'
            '{"symbol":"y0","scope_kind":"state","phase":"p0","from_phase":"","to_phase":"","body":1,"value":20,"unit":"m"},'
            '{"symbol":"g","scope_kind":"global","phase":"","from_phase":"","to_phase":"","body":null,"value":10,"unit":"m/s^2"},'
            '{"symbol":"vy","scope_kind":"state","phase":"p1","from_phase":"","to_phase":"","body":1,"value":10,"unit":"m/s"}],'
            '"goal":{"symbol":"dt","scope_kind":"segment","phase":"","from_phase":"p0","to_phase":"p1","body":1,"value":null,"unit":"s"}}'
        ),
        max_paths=3000,
    )

    assert result.outcome_code in {"ready", "weak"}
    assert result.path_generation_executed is True
    assert result.has_prepared_exercise is True
    assert result.teacher_paths.has_paths is True

    # Verify the sign was corrected: vy_p1 should be -10
    exercise = result.ingestion.path_preparation.prepared_exercise
    vy_p1_refs = [ref for ref in exercise.givens if ref.name == "vy" and ref.phase == "p1"]
    assert len(vy_p1_refs) == 1
    assert exercise.givens[vy_p1_refs[0]] == -10.0

    # Verify the computed dt ≈ 1.0 s
    assert result.teacher_paths.path_tree is not None
    first_path = result.teacher_paths.path_tree.paths[0]
    dt_step = [s for s in first_path.steps if s.produced.name == "dt"]
    assert len(dt_step) == 1
    assert abs(dt_step[0].produced_value - 1.0) < 1e-9


def test_teacher_statement_flow_is_guarded_when_candidate_is_not_fully_prepared():
    result = generate_teacher_paths_from_statement(
        "A projectile is launched and later lands at the same level.",
        (
            '{"scenario_id":"projectile_same_level","body_count":1,"phase_count":3,'
            '"givens":["v","theta","g"],"goal":"x"}'
        ),
    )

    assert result.outcome_code == "guarded"
    assert result.is_usable is False
    assert result.requires_review is True
    assert result.path_generation_executed is False
    assert result.has_prepared_exercise is False
    assert result.ingestion.outcome_code == "usable"
    assert result.teacher_paths.outcome_code is TeacherPathGenerationOutcomeCode.GUARDED
    assert any(issue.code == "missing_exercise" for issue in result.teacher_paths.issues)


def test_teacher_statement_flow_preserves_fallback_when_scenario_is_unknown():
    result = generate_teacher_paths_from_statement(
        "A statement with an unsupported scenario hint.",
        (
            '{"scenario_id":"mystery_launch","body_count":2,"phase_count":4,'
            '"givens":["v","g"],"goal":"y"}'
        ),
    )

    assert result.outcome_code == "fallback"
    assert result.is_usable is False
    assert result.requires_review is True
    assert result.path_generation_executed is False
    assert result.has_prepared_exercise is False
    assert result.ingestion.outcome_code == "fallback"
    assert result.teacher_paths.outcome_code is TeacherPathGenerationOutcomeCode.GUARDED


# ══════════════════════════════════════════════════════════════════
# Extra harder exercises — teacher statement flow coverage
# ══════════════════════════════════════════════════════════════════


def test_teacher_flow_free_fall_find_dt():
    result = generate_teacher_paths_from_statement(
        "Ένα σώμα αφήνεται ελεύθερο από ύψος 45 m. g = 10 m/s². Βρείτε τον χρόνο πτώσης.",
        (
            '{"scenario_id":"free_fall","body_count":1,'
            '"phase_events":['
            '{"phase_id":"p0","event":"release"},'
            '{"phase_id":"p1","event":"impact"}],'
            '"regime_segments":['
            '{"from_phase":"p0","to_phase":"p1","tags":["free_flight","constant_acceleration"]}],'
            '"givens":['
            '{"symbol":"y0","scope_kind":"state","phase":"p0","body":1,"value":45,"unit":"m"},'
            '{"symbol":"g","scope_kind":"global","value":10,"unit":"m/s^2"}],'
            '"goal":{"symbol":"dt","scope_kind":"segment","from_phase":"p0","to_phase":"p1","body":1}}'
        ),
        max_paths=3000,
    )

    assert result.outcome_code in {"ready", "weak"}
    assert result.path_generation_executed is True
    assert result.has_prepared_exercise is True
    assert result.teacher_paths.has_paths is True


def test_teacher_flow_free_fall_find_vy_impact():
    result = generate_teacher_paths_from_statement(
        "Ένα σώμα πέφτει ελεύθερα από ύψος 45 m. g = 10 m/s². Βρείτε την ταχύτητα πρόσκρουσης.",
        (
            '{"scenario_id":"free_fall","body_count":1,'
            '"phase_events":['
            '{"phase_id":"p0","event":"release"},'
            '{"phase_id":"p1","event":"impact"}],'
            '"regime_segments":['
            '{"from_phase":"p0","to_phase":"p1","tags":["free_flight","constant_acceleration"]}],'
            '"givens":['
            '{"symbol":"y0","scope_kind":"state","phase":"p0","body":1,"value":45,"unit":"m"},'
            '{"symbol":"g","scope_kind":"global","value":10,"unit":"m/s^2"}],'
            '"goal":{"symbol":"vy","scope_kind":"state","phase":"p1","body":1}}'
        ),
        max_paths=3000,
    )

    assert result.outcome_code in {"ready", "weak"}
    assert result.path_generation_executed is True
    assert result.has_prepared_exercise is True
    assert result.teacher_paths.has_paths is True


def test_teacher_flow_free_fall_plain_velocity_goal_remaps_vm_to_vy():
    result = generate_teacher_paths_from_statement(
        "Σώμα μάζας 2 kg αφήνεται από ύψος 20 m. Θεωρούμε g = 10 m/s^2. Να βρεις την ταχύτητά του όταν έχει διανύσει το μισό της κατακόρυφης διαδρομής.",
        (
            '{"scenario_id":"free_fall","body_count":1,'
            '"phase_events":['
            '{"phase_id":"p0","event":"release"},'
            '{"phase_id":"p1","event":"after_given_time"}],'
            '"regime_segments":['
            '{"from_phase":"p0","to_phase":"p1","tags":["free_flight","constant_acceleration"]}],'
            '"givens":['
            '{"symbol":"m","scope_kind":"body_constant","body":1,"value":2,"unit":"kg"},'
            '{"symbol":"y0","scope_kind":"state","phase":"p0","body":1,"value":20,"unit":"m"},'
            '{"symbol":"g","scope_kind":"global","value":10,"unit":"m/s^2"},'
            '{"symbol":"dy","scope_kind":"segment","from_phase":"p0","to_phase":"p1","body":1,"value":-10,"unit":"m"}],'
            '"goal":{"symbol":"vm","scope_kind":"state","phase":"p1","body":1}}'
        ),
        max_paths=3000,
    )

    assert result.outcome_code in {"ready", "weak"}
    assert result.path_generation_executed is True
    assert result.has_prepared_exercise is True
    assert result.ingestion.path_preparation.prepared_exercise.goal.render() == "vy_p1_b1"
    assert result.teacher_paths.has_paths is True


def test_teacher_flow_uniform_motion_find_dx():
    result = generate_teacher_paths_from_statement(
        "Ένα σώμα κινείται ευθύγραμμα ομαλά με ταχύτητα 5 m/s για 8 s. Βρείτε τη μετατόπιση.",
        (
            '{"scenario_id":"kinematics_1d_uniform","body_count":1,'
            '"phase_events":['
            '{"phase_id":"p0","event":"start"},'
            '{"phase_id":"p1","event":"end"}],'
            '"regime_segments":['
            '{"from_phase":"p0","to_phase":"p1","tags":["constant_velocity"]}],'
            '"givens":['
            '{"symbol":"vx","scope_kind":"state","phase":"p0","body":1,"value":5,"unit":"m/s"},'
            '{"symbol":"dt","scope_kind":"segment","from_phase":"p0","to_phase":"p1","body":1,"value":8,"unit":"s"}],'
            '"goal":{"symbol":"dx","scope_kind":"segment","from_phase":"p0","to_phase":"p1","body":1}}'
        ),
        max_paths=3000,
    )

    assert result.outcome_code in {"ready", "weak"}
    assert result.path_generation_executed is True
    assert result.has_prepared_exercise is True
    assert result.teacher_paths.has_paths is True


def test_teacher_flow_kinematics_1d_find_x1():
    result = generate_teacher_paths_from_statement(
        "Ένα σώμα ξεκινά από x=5 m με ταχύτητα 10 m/s και επιτάχυνση 2 m/s². Βρείτε τη θέση μετά από 4 s.",
        (
            '{"scenario_id":"kinematics_1d_const_accel","body_count":1,'
            '"phase_events":['
            '{"phase_id":"p0","event":"start"},'
            '{"phase_id":"p1","event":"after_given_time"}],'
            '"regime_segments":['
            '{"from_phase":"p0","to_phase":"p1","tags":["constant_acceleration"]}],'
            '"givens":['
            '{"symbol":"x0","scope_kind":"state","phase":"p0","body":1,"value":5,"unit":"m"},'
            '{"symbol":"vx","scope_kind":"state","phase":"p0","body":1,"value":10,"unit":"m/s"},'
            '{"symbol":"ax","scope_kind":"segment","from_phase":"p0","to_phase":"p1","body":1,"value":2,"unit":"m/s^2"},'
            '{"symbol":"dt","scope_kind":"segment","from_phase":"p0","to_phase":"p1","body":1,"value":4,"unit":"s"}],'
            '"goal":{"symbol":"x","scope_kind":"state","phase":"p1","body":1}}'
        ),
        max_paths=3000,
    )

    assert result.outcome_code in {"ready", "weak"}
    assert result.path_generation_executed is True
    assert result.has_prepared_exercise is True
    assert result.teacher_paths.has_paths is True


def test_teacher_flow_projectile_find_range():
    result = generate_teacher_paths_from_statement(
        "Ένα βλήμα εκτοξεύεται με ταχύτητα 20 m/s υπό γωνία 30° ως προς το οριζόντιο. g=10. Βρείτε το βεληνεκές.",
        (
            '{"scenario_id":"projectile_same_level","body_count":1,'
            '"phase_events":['
            '{"phase_id":"p0","event":"launch"},'
            '{"phase_id":"p1","event":"apex"},'
            '{"phase_id":"p2","event":"impact"}],'
            '"regime_segments":['
            '{"from_phase":"p0","to_phase":"p2","tags":["free_flight","constant_acceleration"]}],'
            '"givens":['
            '{"symbol":"v0","scope_kind":"state","phase":"p0","body":1,"value":20,"unit":"m/s"},'
            '{"symbol":"theta","scope_kind":"state","phase":"p0","body":1,"value":30,"unit":"deg"},'
            '{"symbol":"g","scope_kind":"global","value":10,"unit":"m/s^2"}],'
            '"goal":{"symbol":"dx","scope_kind":"segment","from_phase":"p0","to_phase":"p2","body":1}}'
        ),
        max_paths=3000,
    )

    assert result.outcome_code in {"ready", "weak"}
    assert result.path_generation_executed is True
    assert result.has_prepared_exercise is True
    assert result.teacher_paths.has_paths is True


def test_teacher_flow_vertical_throw_find_initial_velocity():
    result = generate_teacher_paths_from_statement(
        "Ένα σώμα εκτοξεύεται κατακόρυφα και φτάνει στο μέγιστο ύψος σε 2 s. g=10. Βρείτε την αρχική ταχύτητα.",
        (
            '{"scenario_id":"vertical_throw_to_top","body_count":1,'
            '"phase_events":['
            '{"phase_id":"p0","event":"launch"},'
            '{"phase_id":"p1","event":"apex"}],'
            '"regime_segments":['
            '{"from_phase":"p0","to_phase":"p1","tags":["free_flight","constant_acceleration"]}],'
            '"givens":['
            '{"symbol":"g","scope_kind":"global","value":10,"unit":"m/s^2"},'
            '{"symbol":"dt","scope_kind":"segment","from_phase":"p0","to_phase":"p1","body":1,"value":2,"unit":"s"}],'
            '"goal":{"symbol":"vy0","scope_kind":"state","phase":"p0","body":1}}'
        ),
        max_paths=3000,
    )

    assert result.outcome_code in {"ready", "weak"}
    assert result.path_generation_executed is True
    assert result.has_prepared_exercise is True
    assert result.teacher_paths.has_paths is True


def test_teacher_flow_oblique_lower_landing_find_range():
    result = generate_teacher_paths_from_statement(
        "Ένα βλήμα εκτοξεύεται με 20 m/s υπό 30° από ύψος 15 m. g=10. Βρείτε το οριζόντιο βεληνεκές.",
        (
            '{"scenario_id":"oblique_lower_landing","body_count":1,'
            '"phase_events":['
            '{"phase_id":"p0","event":"launch"},'
            '{"phase_id":"p1","event":"impact"}],'
            '"regime_segments":['
            '{"from_phase":"p0","to_phase":"p1","tags":["free_flight","constant_acceleration"]}],'
            '"givens":['
            '{"symbol":"v0","scope_kind":"state","phase":"p0","body":1,"value":20,"unit":"m/s"},'
            '{"symbol":"theta","scope_kind":"state","phase":"p0","body":1,"value":30,"unit":"deg"},'
            '{"symbol":"g","scope_kind":"global","value":10,"unit":"m/s^2"},'
            '{"symbol":"y0","scope_kind":"state","phase":"p0","body":1,"value":15,"unit":"m"}],'
            '"goal":{"symbol":"dx","scope_kind":"segment","from_phase":"p0","to_phase":"p1","body":1}}'
        ),
        max_paths=3000,
    )

    assert result.outcome_code in {"ready", "weak"}
    assert result.path_generation_executed is True
    assert result.has_prepared_exercise is True
    assert result.teacher_paths.has_paths is True


def test_teacher_flow_rough_surface_find_friction_force():
    result = generate_teacher_paths_from_statement(
        "Ένα σώμα μάζας 8 kg κινείται σε τραχεία επιφάνεια με μ=0.4. g=10. Βρείτε τη δύναμη τριβής.",
        (
            '{"scenario_id":"horizontal_rough_surface","body_count":1,'
            '"phase_events":['
            '{"phase_id":"p0","event":"start"},'
            '{"phase_id":"p1","event":"end"}],'
            '"regime_segments":['
            '{"from_phase":"p0","to_phase":"p1","tags":["contact","rough_surface"]}],'
            '"givens":['
            '{"symbol":"m","scope_kind":"body_constant","body":1,"value":8,"unit":"kg"},'
            '{"symbol":"g","scope_kind":"global","value":10,"unit":"m/s^2"},'
            '{"symbol":"mu","scope_kind":"body_constant","body":1,"value":0.4,"unit":""}],'
            '"goal":{"symbol":"f","scope_kind":"segment","from_phase":"p0","to_phase":"p1","body":1}}'
        ),
        max_paths=3000,
    )

    assert result.outcome_code in {"ready", "weak"}
    assert result.path_generation_executed is True
    assert result.has_prepared_exercise is True
    assert result.teacher_paths.has_paths is True


def test_teacher_flow_rough_surface_resultant_force_normalizes_goal_and_given_roles():
    result = generate_teacher_paths_from_statement(
        "Σε ένα σώμα μάζας 5 kg ασκείται οριζόντια δύναμη 20 N, ενώ η τριβή "
        "που δέχεται από το δάπεδο έχει μέτρο 5 N. Να υπολογίσεις τη "
        "συνισταμένη δύναμη που ασκείται στο σώμα.",
        (
            '{"scenario_id":"horizontal_rough_surface","body_count":1,'
            '"phase_events":['
            '{"phase_id":"p0","event":"start"},'
            '{"phase_id":"p1","event":"end"}],'
            '"regime_segments":['
            '{"from_phase":"p0","to_phase":"p1","tags":["contact","rough_surface"]}],'
            '"givens":['
            '{"symbol":"m","scope_kind":"body_constant","body":1,"value":5,"unit":"kg"},'
            '{"symbol":"fnx","scope_kind":"segment","from_phase":"p0","to_phase":"p1","body":1,"value":20,"unit":"N"},'
            '{"symbol":"f","scope_kind":"segment","from_phase":"p0","to_phase":"p1","body":1,"value":5,"unit":"N"}],'
            '"goal":{"symbol":"F","scope_kind":"segment","from_phase":"p0","to_phase":"p1","body":1}}'
        ),
        max_paths=3000,
    )

    assert result.outcome_code in {"ready", "weak"}
    assert result.path_generation_executed is True
    assert result.has_prepared_exercise is True
    assert result.teacher_paths.has_paths is True


def test_teacher_flow_smooth_surface_applied_force_F_can_find_acceleration():
    result = generate_teacher_paths_from_statement(
        "A body of mass 2 kg is acted on by a constant horizontal force F=10 N on a smooth floor. Find the acceleration.",
        (
            '{"scenario_id":"horizontal_smooth_surface","body_count":1,'
            '"phase_events":['
            '{"phase_id":"p0","event":"launch"},'
            '{"phase_id":"p1","event":"after_given_time"}],'
            '"regime_segments":['
            '{"from_phase":"p0","to_phase":"p1","tags":["contact","no_friction"]}],'
            '"givens":['
            '{"symbol":"m","scope_kind":"body_constant","body":1,"value":2,"unit":"kg"},'
            '{"symbol":"F","scope_kind":"segment","from_phase":"p0","to_phase":"p1","body":1,"value":10,"unit":"N"}],'
            '"goal":{"symbol":"a","scope_kind":"segment","from_phase":"p0","to_phase":"p1","body":1}}'
        ),
        max_paths=3000,
    )

    assert result.outcome_code in {"ready", "weak"}
    assert result.path_generation_executed is True
    assert result.has_prepared_exercise is True
    assert result.teacher_paths.has_paths is True


def test_teacher_flow_atomic_weight_statement_uses_symbol_driven_dynamic_fallback():
    result = generate_teacher_paths_from_statement(
        "Ένα σώμα έχει μάζα 8 kg. Να υπολογίσεις το βάρος του όπου g=10 m/s^2.",
        (
            '{"scenario_id":"","body_count":1,"phase_count":0,'
            '"givens":['
            '{"symbol":"m","value":8,"unit":"kg"},'
            '{"symbol":"g","value":10,"unit":"m/s^2"}],'
            '"goal":"w"}'
        ),
        max_paths=3000,
    )

    assert result.outcome_code == "ready"
    assert result.path_generation_executed is True
    assert result.has_prepared_exercise is True
    assert result.teacher_paths.has_paths is True


def test_teacher_flow_atomic_weight_scoped_statement_uses_symbol_driven_dynamic_fallback():
    result = generate_teacher_paths_from_statement(
        "Atomic scoped weight statement.",
        (
            '{"scenario_id":"","body_count":1,"phase_count":0,'
            '"givens":['
            '{"symbol":"m","scope_kind":"body_constant","body":1,"value":8,"unit":"kg"},'
            '{"symbol":"g","scope_kind":"global","value":10,"unit":"m/s^2"}],'
            '"goal":{"symbol":"w","scope_kind":"segment","from_phase":"p0","to_phase":"p1","body":1}}'
        ),
        max_paths=3000,
    )

    assert result.outcome_code == "ready"
    assert result.path_generation_executed is True
    assert result.has_prepared_exercise is True
    assert result.teacher_paths.has_paths is True


def test_teacher_flow_atomic_normal_force_statement_uses_symbol_driven_dynamic_fallback():
    result = generate_teacher_paths_from_statement(
        "Ένα σώμα μάζας 8 kg βρίσκεται σε οριζόντιο δάπεδο. "
        "Να υπολογίσεις την κανονική δύναμη όπου g=10 m/s^2.",
        (
            '{"scenario_id":"","body_count":1,"phase_count":0,'
            '"givens":['
            '{"symbol":"m","value":8,"unit":"kg"},'
            '{"symbol":"g","value":10,"unit":"m/s^2"}],'
            '"goal":"n"}'
        ),
        max_paths=3000,
    )

    assert result.outcome_code == "ready"
    assert result.path_generation_executed is True
    assert result.has_prepared_exercise is True
    assert result.teacher_paths.has_paths is True


def test_teacher_flow_atomic_newton_x_statement_uses_symbol_driven_dynamic_fallback():
    result = generate_teacher_paths_from_statement(
        "Σε ένα σώμα μάζας 2 kg ασκείται οριζόντια δύναμη 4 N. "
        "Να υπολογίσεις την επιτάχυνση.",
        (
            '{"scenario_id":"","body_count":1,"phase_count":0,'
            '"givens":['
            '{"symbol":"m","value":2,"unit":"kg"},'
            '{"symbol":"fx","value":4,"unit":"N"}],'
            '"goal":"ax"}'
        ),
        max_paths=3000,
    )

    assert result.outcome_code == "ready"
    assert result.path_generation_executed is True
    assert result.has_prepared_exercise is True
    assert result.teacher_paths.has_paths is True


def test_teacher_flow_atomic_newton_x_scoped_statement_uses_symbol_driven_dynamic_fallback():
    result = generate_teacher_paths_from_statement(
        "Atomic scoped acceleration statement.",
        (
            '{"scenario_id":"","body_count":1,"phase_count":0,'
            '"givens":['
            '{"symbol":"m","scope_kind":"body_constant","body":1,"value":2,"unit":"kg"},'
            '{"symbol":"fx","scope_kind":"segment","from_phase":"p0","to_phase":"p1","body":1,"value":4,"unit":"N"}],'
            '"goal":{"symbol":"ax","scope_kind":"segment","from_phase":"p0","to_phase":"p1","body":1}}'
        ),
        max_paths=3000,
    )

    assert result.outcome_code == "ready"
    assert result.path_generation_executed is True
    assert result.has_prepared_exercise is True
    assert result.teacher_paths.has_paths is True


def test_teacher_flow_horizontal_launch_find_vm_impact():
    result = generate_teacher_paths_from_statement(
        "Ένα σώμα εκτοξεύεται οριζόντια με 30 m/s από ύψος 125 m. g=10. Βρείτε το μέτρο ταχύτητας κατά την πρόσκρουση.",
        (
            '{"scenario_id":"horizontal_launch","body_count":1,'
            '"phase_events":['
            '{"phase_id":"p0","event":"launch"},'
            '{"phase_id":"p1","event":"impact"}],'
            '"regime_segments":['
            '{"from_phase":"p0","to_phase":"p1","tags":["free_flight","constant_acceleration"]}],'
            '"givens":['
            '{"symbol":"vx","scope_kind":"state","phase":"p0","body":1,"value":30,"unit":"m/s"},'
            '{"symbol":"y0","scope_kind":"state","phase":"p0","body":1,"value":125,"unit":"m"},'
            '{"symbol":"g","scope_kind":"global","value":10,"unit":"m/s^2"}],'
            '"goal":{"symbol":"vm","scope_kind":"state","phase":"p1","body":1}}'
        ),
        max_paths=3000,
    )

    assert result.outcome_code in {"ready", "weak"}
    assert result.path_generation_executed is True
    assert result.has_prepared_exercise is True
    assert result.teacher_paths.has_paths is True


def test_teacher_flow_greek_smooth_floor_statement_overrides_rough_surface_payload():
    result = generate_teacher_paths_from_statement(
        "Σε σώμα μάζας m=2kg ασκείται οριζόντια σταθερή δύναμη F=10N. "
        "Το σώμα κινείται σε λείο οριζόντιο δάπεδο. Ζητείται: Η επιτάχυνση του σώματος.",
        (
            '{"scenario_id":"horizontal_rough_surface","body_count":1,'
            '"phase_events":['
            '{"phase_id":"p0","event":"launch"},'
            '{"phase_id":"p1","event":"after_given_time"}],'
            '"regime_segments":['
            '{"from_phase":"p0","to_phase":"p1","tags":["contact","rough_surface","constant_acceleration"]}],'
            '"givens":['
            '{"symbol":"m","scope_kind":"body_constant","body":1,"value":2,"unit":"kg"},'
            '{"symbol":"F","scope_kind":"segment","from_phase":"p0","to_phase":"p1","body":1,"value":10,"unit":"N"}],'
            '"goal":{"symbol":"a","scope_kind":"segment","from_phase":"p0","to_phase":"p1","body":1}}'
        ),
        max_paths=3000,
    )

    assert result.outcome_code in {"ready", "weak"}
    assert result.path_generation_executed is True
    assert result.has_prepared_exercise is True
    assert result.teacher_paths.has_paths is True
    assert result.ingestion.path_preparation.prepared_exercise is not None
    assert result.ingestion.path_preparation.prepared_exercise.scenario_id == "kinematics_1d_const_accel"


def test_teacher_flow_opposite_collinear_forces_can_find_acceleration():
    result = generate_teacher_paths_from_statement(
        "Σε σώμα μάζας m=5kg ασκούνται στην ίδια ευθεία δύο αντίθετες δυνάμεις F1=18N και F2=8N. "
        "Ζητείται: Η επιτάχυνση του σώματος.",
        (
            '{"scenario_id":"kinematics_1d_const_accel","body_count":1,'
            '"phase_events":['
            '{"phase_id":"p0","event":"launch"},'
            '{"phase_id":"p1","event":"after_given_time"}],'
            '"regime_segments":['
            '{"from_phase":"p0","to_phase":"p1","tags":["constant_acceleration","no_friction"]}],'
            '"givens":['
            '{"symbol":"m","scope_kind":"body_constant","body":1,"value":5,"unit":"kg"},'
            '{"symbol":"F1","scope_kind":"segment","from_phase":"p0","to_phase":"p1","body":1,"value":18,"unit":"N"},'
            '{"symbol":"F2","scope_kind":"segment","from_phase":"p0","to_phase":"p1","body":1,"value":8,"unit":"N"}],'
            '"goal":{"symbol":"a","scope_kind":"segment","from_phase":"p0","to_phase":"p1","body":1}}'
        ),
        max_paths=3000,
    )

    assert result.outcome_code in {"ready", "weak"}
    assert result.path_generation_executed is True
    assert result.has_prepared_exercise is True
    assert result.teacher_paths.has_paths is True
