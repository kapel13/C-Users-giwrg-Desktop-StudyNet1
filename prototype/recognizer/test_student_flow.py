from __future__ import annotations

from prototype.recognizer.block_builder import build_formula_blocks
from prototype.recognizer.recognizer import SkillRecognizer
from prototype.recognizer.trace_builder import build_student_linear_trace_from_recognition


def test_parser_assisted_opening_formula_survives_restated_given_and_keeps_solve_vx():
    recognizer = SkillRecognizer()
    text = "\n".join((
        "v0 + a*t = v",
        "t = 1",
        "v = 8",
    ))

    result = recognizer.recognize_text(text)
    blocks = build_formula_blocks(result)
    trace = build_student_linear_trace_from_recognition(result)

    assert result.variant_chain == ["kin_vel_solve_vx"]
    assert len(blocks) == 1
    assert blocks[0].effective_variant_id == "kin_vel_solve_vx"
    assert trace.variant_ids == ("kin_vel_solve_vx",)
    assert trace.steps[0].source_line_nos == (1, 2, 3)


def test_parser_assisted_general_relation_plus_same_family_rewrite_becomes_one_trace_step():
    recognizer = SkillRecognizer()
    text = "\n".join((
        "v0 + a*t = v",
        "a = (v - v0) / t",
        "a = (8 - 5) / 1",
        "a = 3",
    ))

    result = recognizer.recognize_text(text)
    blocks = build_formula_blocks(result)
    trace = build_student_linear_trace_from_recognition(result)

    assert result.variant_chain == ["kin_vel_solve_vx", "kin_vel_solve_a"]
    assert len(blocks) == 1
    assert blocks[0].line_nos == (1, 2, 3, 4)
    assert blocks[0].effective_variant_id == "kin_vel_solve_a"
    assert trace.variant_ids == ("kin_vel_solve_a",)


def test_mixed_parser_and_regex_formula_families_produce_ordered_trace():
    recognizer = SkillRecognizer()
    text = "\n".join((
        "m*a = Fnet",
        "s = ((v0 + v) / 2) * t",
        "s = ((2 + 8) / 2) * 1",
        "s = 5",
    ))

    result = recognizer.recognize_text(text)
    blocks = build_formula_blocks(result)
    trace = build_student_linear_trace_from_recognition(result)

    assert result.variant_chain == ["dyn_n2_solve_Fnet", "kin_avg_solve_x"]
    assert len(blocks) == 2
    assert trace.variant_ids == ("dyn_n2_solve_Fnet", "kin_avg_solve_x")
    assert trace.skill_codes == ("dynamics.newton2", "kinematics.avg_velocity")
    assert trace.steps[0].source_line_nos == (1,)
    assert trace.steps[1].source_line_nos == (2, 3, 4)


def test_regex_only_family_still_recognizes_after_parser_integration():
    recognizer = SkillRecognizer()
    text = "\n".join((
        "s = (v^2 - v0^2) / (2*a)",
        "s = 20",
    ))

    result = recognizer.recognize_text(text)
    trace = build_student_linear_trace_from_recognition(result)

    assert result.variant_chain == ["kin_vsq_solve_x"]
    assert trace.variant_ids == ("kin_vsq_solve_x",)
    assert trace.skill_codes == ("kinematics.v_squared",)


def test_synonym_based_regex_fallback_still_works_after_parser_integration():
    recognizer = SkillRecognizer()
    text = "\n".join((
        "v = u + a*t",
        "v = 8",
    ))

    result = recognizer.recognize_text(text)
    trace = build_student_linear_trace_from_recognition(result)

    assert result.variant_chain == ["kin_vel_solve_vx"]
    assert result.steps[1].kind == "result"
    assert result.steps[1].linked_to_line == 1
    assert trace.variant_ids == ("kin_vel_solve_vx",)


def test_parser_assisted_displacement_rewrite_collapses_to_one_trace_step():
    recognizer = SkillRecognizer()
    text = "\n".join((
        "v0*t + 0.5*a*t^2 = s",
        "a = 2*(s - v0*t) / t^2",
        "a = 2*(20 - 5*2) / 2^2",
        "a = 5",
    ))

    result = recognizer.recognize_text(text)
    blocks = build_formula_blocks(result)
    trace = build_student_linear_trace_from_recognition(result)

    assert result.variant_chain == ["kin_disp_solve_x", "kin_disp_solve_a"]
    assert len(blocks) == 1
    assert blocks[0].line_nos == (1, 2, 3, 4)
    assert blocks[0].effective_variant_id == "kin_disp_solve_a"
    assert trace.variant_ids == ("kin_disp_solve_a",)
    assert trace.skill_codes == ("kinematics.displacement",)


def test_completed_same_family_step_stays_separate_from_later_same_family_step():
    recognizer = SkillRecognizer()
    text = "\n".join((
        "v0 + a*t = v",
        "a = (v - v0) / t",
        "a = (8 - 5) / 1",
        "a = 3",
        "t = (v - v0) / a",
        "t = (8 - 5) / 3",
        "t = 1",
    ))

    result = recognizer.recognize_text(text)
    blocks = build_formula_blocks(result)
    trace = build_student_linear_trace_from_recognition(result)

    assert result.variant_chain == [
        "kin_vel_solve_vx",
        "kin_vel_solve_a",
        "kin_vel_solve_t",
    ]
    assert len(blocks) == 2
    assert blocks[0].effective_variant_id == "kin_vel_solve_a"
    assert blocks[1].effective_variant_id == "kin_vel_solve_t"
    assert trace.variant_ids == ("kin_vel_solve_a", "kin_vel_solve_t")
    assert trace.steps[0].source_line_nos == (1, 2, 3, 4)
    assert trace.steps[1].source_line_nos == (5, 6, 7)


def test_three_block_mixed_student_flow_keeps_parser_and_regex_order():
    recognizer = SkillRecognizer()
    text = "\n".join((
        "m*a = Fnet",
        "t = (v - v0) / a",
        "t = (0 - 20) / (-10)",
        "t = 2",
        "s = ((v0 + v) / 2) * t",
        "s = ((20 + 0) / 2) * 2",
        "s = 20",
    ))

    result = recognizer.recognize_text(text)
    blocks = build_formula_blocks(result)
    trace = build_student_linear_trace_from_recognition(result)

    assert result.variant_chain == [
        "dyn_n2_solve_Fnet",
        "kin_vel_solve_t",
        "kin_avg_solve_x",
    ]
    assert len(blocks) == 3
    assert trace.variant_ids == (
        "dyn_n2_solve_Fnet",
        "kin_vel_solve_t",
        "kin_avg_solve_x",
    )
    assert trace.skill_codes == (
        "dynamics.newton2",
        "kinematics.velocity",
        "kinematics.avg_velocity",
    )
    assert trace.steps[0].source_line_nos == (1,)
    assert trace.steps[1].source_line_nos == (2, 3, 4)
    assert trace.steps[2].source_line_nos == (5, 6, 7)
