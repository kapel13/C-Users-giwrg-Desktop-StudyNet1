from __future__ import annotations

from prototype.recognizer.student_models import (
    LINE_TYPE_EQUATION,
    LINE_TYPE_UNKNOWN,
    VALID_LINE_TYPES,
    StudentAttempt,
    StudentStep,
)


def test_student_step_defaults():
    step = StudentStep(
        line_index=1,
        raw_line="v = v0 + a*t",
        normalized_line="v = v0 + a*t",
    )

    assert step.line_index == 1
    assert step.line_type == LINE_TYPE_UNKNOWN
    assert step.parsed_ok is False
    assert step.parsed_equation is None
    assert step.canonical_equation is None
    assert step.symbols_found == ()
    assert step.canonical_symbols == ()
    assert step.matched_rule_id is None
    assert step.matched_rule_family is None
    assert step.confidence is None
    assert step.notes == ()


def test_student_step_accepts_pipeline_enrichment_fields():
    step = StudentStep(
        line_index=2,
        raw_line="v-v0=a*t",
        normalized_line="v-v0=a*t",
        line_type=LINE_TYPE_EQUATION,
        parsed_ok=True,
        parsed_equation="Eq(v - v0, a*t)",
        canonical_equation="vx - vx0 - a*t",
        symbols_found=("v", "v0", "a", "t"),
        canonical_symbols=("vx", "vx0", "a", "t"),
        matched_rule_id="kin_vel_solve_vx",
        matched_rule_family="kinematics.velocity",
        confidence=0.95,
        notes=("exact symbolic match",),
    )

    assert step.line_type == LINE_TYPE_EQUATION
    assert step.parsed_ok is True
    assert step.matched_rule_id == "kin_vel_solve_vx"
    assert step.matched_rule_family == "kinematics.velocity"
    assert step.notes == ("exact symbolic match",)


def test_student_attempt_holds_steps_and_linear_trace():
    step = StudentStep(
        line_index=1,
        raw_line="t = (v - v0) / a",
        normalized_line="t = (v - v0) / a",
    )
    attempt = StudentAttempt(
        exercise_id="ex_001",
        raw_text="t = (v - v0) / a",
        raw_lines=("t = (v - v0) / a",),
        normalized_lines=("t = (v - v0) / a",),
        steps=(step,),
        linear_path_rule_ids=("kin_vel_solve_t",),
        linear_path_families=("kinematics.velocity",),
        confidence=0.9,
    )

    assert attempt.exercise_id == "ex_001"
    assert attempt.steps == (step,)
    assert attempt.linear_path_rule_ids == ("kin_vel_solve_t",)
    assert attempt.linear_path_families == ("kinematics.velocity",)
    assert attempt.confidence == 0.9


def test_valid_line_types_include_expected_v1_kinds():
    assert LINE_TYPE_UNKNOWN in VALID_LINE_TYPES
    assert LINE_TYPE_EQUATION in VALID_LINE_TYPES
    assert "substitution" in VALID_LINE_TYPES
    assert "final_result" in VALID_LINE_TYPES
    assert "text" in VALID_LINE_TYPES
