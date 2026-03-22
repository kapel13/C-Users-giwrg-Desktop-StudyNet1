from __future__ import annotations

from prototype.recognizer.block_builder import build_formula_blocks
from prototype.recognizer.recognizer import SkillRecognizer
from prototype.recognizer.trace_builder import (
    build_student_linear_trace,
    build_student_linear_trace_from_recognition,
)


def test_single_block_trace_contains_one_step():
    recognizer = SkillRecognizer()
    text = "\n".join((
        "v = v0 + a*t",
        "v = 5 + 3*1",
        "v = 8",
    ))

    result = recognizer.recognize_text(text)
    blocks = build_formula_blocks(result)
    trace = build_student_linear_trace(blocks)

    assert len(trace.steps) == 1
    assert trace.variant_ids == ("kin_vel_solve_vx",)
    assert trace.skill_codes == ("kinematics.velocity",)
    assert trace.steps[0].step_index == 1
    assert trace.steps[0].source_line_nos == (1, 2, 3)
    assert trace.steps[0].produced == "vx"
    assert trace.steps[0].produced_value == 8.0
    assert trace.unknown_line_nos == ()
    assert trace.substantive_unknown_line_nos == ()
    assert trace.notes == ()


def test_trace_uses_effective_variant_when_block_target_was_inferred():
    recognizer = SkillRecognizer()
    text = "\n".join((
        "v = v0 + a*t",
        "5 = v0 + 3*1",
        "2 = v0",
    ))

    trace = build_student_linear_trace_from_recognition(recognizer.recognize_text(text))

    assert trace.variant_ids == ("kin_vel_solve_vx0",)
    assert trace.skill_codes == ("kinematics.velocity",)
    assert trace.steps[0].source_line_nos == (1, 2, 3)
    assert trace.steps[0].produced_value == 2.0
    assert trace.steps[0].notes == ("effective variant inferred from block target 'vx0'",)
    assert trace.notes == ("effective variant inferred from block target 'vx0'",)


def test_multi_block_attempt_builds_ordered_trace():
    recognizer = SkillRecognizer()
    text = "\n".join((
        "t = (v - v0) / a",
        "t = (0 - 20) / (-10)",
        "t = 2",
        "s = ((v0 + v) / 2) * t",
        "s = ((20 + 0) / 2) * 2",
        "s = 20",
    ))

    trace = build_student_linear_trace_from_recognition(recognizer.recognize_text(text))

    assert trace.variant_ids == ("kin_vel_solve_t", "kin_avg_solve_x")
    assert trace.skill_codes == ("kinematics.velocity", "kinematics.avg_velocity")
    assert trace.steps[0].source_line_nos == (1, 2, 3)
    assert trace.steps[1].source_line_nos == (4, 5, 6)
    assert trace.steps[0].produced_value == 2.0
    assert trace.steps[1].produced_value == 20.0
    assert trace.steps[0].step_index == 1
    assert trace.steps[1].step_index == 2


def test_trace_preserves_block_order_and_full_spans_after_same_family_rewrite_merge():
    recognizer = SkillRecognizer()
    text = "\n".join((
        "v = v0 + a*t",
        "a = (v - v0) / t",
        "a = (5 - 2) / 1",
        "a = 3",
    ))

    trace = build_student_linear_trace_from_recognition(recognizer.recognize_text(text))

    assert trace.variant_ids == ("kin_vel_solve_a",)
    assert trace.skill_codes == ("kinematics.velocity",)
    assert trace.steps[0].source_line_nos == (1, 2, 3, 4)
    assert trace.steps[0].produced_value == 3.0


def test_parser_assisted_formula_recognition_still_feeds_trace_builder():
    recognizer = SkillRecognizer()
    text = "\n".join((
        "m*a = Fnet",
        "Fnet = 12",
    ))

    trace = build_student_linear_trace_from_recognition(recognizer.recognize_text(text))

    assert trace.variant_ids == ("dyn_n2_solve_Fnet",)
    assert trace.skill_codes == ("dynamics.newton2",)
    assert trace.steps[0].source_line_nos == (1, 2)
    assert trace.steps[0].produced_value == 12.0


def test_trace_carries_substantive_unknown_line_numbers_from_recognition():
    recognizer = SkillRecognizer()
    text = "\n".join((
        "f = m*a",
        "f = 2*2",
        "f = 4",
        "v = v0 + a*t",
        "v = 20",
    ))

    trace = build_student_linear_trace_from_recognition(recognizer.recognize_text(text))

    assert trace.variant_ids == ("kin_vel_solve_vx",)
    assert trace.unknown_line_nos == (1, 2, 3)
    assert trace.substantive_unknown_line_nos == (1, 2, 3)
