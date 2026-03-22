from __future__ import annotations

from prototype.recognizer.block_builder import build_formula_blocks
from prototype.recognizer.recognizer import SkillRecognizer


def test_single_formula_block_defaults_to_base_variant_when_target_stays_same():
    recognizer = SkillRecognizer()
    text = "\n".join((
        "v = v0 + a*t",
        "v = 5 + 3*1",
        "v = 8",
    ))

    result = recognizer.recognize_text(text)
    blocks = build_formula_blocks(result)

    assert len(blocks) == 1
    block = blocks[0]
    assert block.line_nos == (1, 2, 3)
    assert block.base_variant_id == "kin_vel_solve_vx"
    assert block.effective_variant_id == "kin_vel_solve_vx"
    assert block.effective_produced == "vx"
    assert block.result_value == 8.0
    assert block.notes == ()


def test_formula_block_can_infer_effective_variant_from_later_target_symbol():
    recognizer = SkillRecognizer()
    text = "\n".join((
        "v = v0 + a*t",
        "5 = v0 + 3*1",
        "2 = v0",
    ))

    result = recognizer.recognize_text(text)
    blocks = build_formula_blocks(result)

    assert len(blocks) == 1
    block = blocks[0]
    assert block.line_nos == (1, 2, 3)
    assert block.base_variant_id == "kin_vel_solve_vx"
    assert block.effective_variant_id == "kin_vel_solve_vx0"
    assert block.effective_produced == "vx0"
    assert block.result_value == 2.0
    assert block.notes == ("effective variant inferred from block target 'vx0'",)


def test_restated_given_does_not_hijack_block_target():
    recognizer = SkillRecognizer()
    text = "\n".join((
        "v = v0 + a*t",
        "t = 1",
    ))

    result = recognizer.recognize_text(text)
    blocks = build_formula_blocks(result)

    assert len(blocks) == 1
    block = blocks[0]
    assert block.line_nos == (1, 2)
    assert block.base_variant_id == "kin_vel_solve_vx"
    assert block.effective_variant_id == "kin_vel_solve_vx"
    assert block.effective_produced == "vx"
    assert block.notes == ()


def test_same_family_rewrite_collapses_into_one_conceptual_block():
    recognizer = SkillRecognizer()
    text = "\n".join((
        "v = v0 + a*t",
        "a = (v - v0) / t",
        "a = (5 - 2) / 1",
        "a = 3",
    ))

    result = recognizer.recognize_text(text)
    blocks = build_formula_blocks(result)

    assert len(blocks) == 1
    block = blocks[0]
    assert block.line_nos == (1, 2, 3, 4)
    assert block.effective_variant_id == "kin_vel_solve_a"
    assert block.effective_produced == "a"
    assert block.result_value == 3.0


def test_multiple_formula_blocks_split_on_next_formula_line():
    recognizer = SkillRecognizer()
    text = "\n".join((
        "v = v0 + a*t",
        "5 = v0 + 3*1",
        "2 = v0",
        "s = ((v0 + v) / 2) * t",
        "s = ((2 + 5) / 2) * 1",
        "s = 3.5",
    ))

    result = recognizer.recognize_text(text)
    blocks = build_formula_blocks(result)

    assert len(blocks) == 2

    first, second = blocks
    assert first.line_nos == (1, 2, 3)
    assert first.effective_variant_id == "kin_vel_solve_vx0"
    assert first.result_value == 2.0

    assert second.line_nos == (4, 5, 6)
    assert second.base_variant_id == "kin_avg_solve_x"
    assert second.effective_variant_id == "kin_avg_solve_x"
    assert second.effective_produced == "x"
    assert second.result_value == 3.5


def test_completed_same_family_step_still_starts_new_block_after_completion():
    recognizer = SkillRecognizer()
    text = "\n".join((
        "v = v0 + a*t",
        "v = 8",
        "a = (v - v0) / t",
        "a = 3",
    ))

    result = recognizer.recognize_text(text)
    blocks = build_formula_blocks(result)

    assert len(blocks) == 2
    first, second = blocks
    assert first.line_nos == (1, 2)
    assert first.effective_variant_id == "kin_vel_solve_vx"
    assert first.result_value == 8.0
    assert second.line_nos == (3, 4)
    assert second.effective_variant_id == "kin_vel_solve_a"
    assert second.result_value == 3.0


def test_unknown_comment_line_stays_inside_current_formula_block():
    recognizer = SkillRecognizer()
    text = "\n".join((
        "t = (v - v0) / a",
        "βρίσκω πρώτα τον χρόνο",
        "t = (0 - 20) / (-10)",
        "t = 2",
    ))

    result = recognizer.recognize_text(text)
    blocks = build_formula_blocks(result)

    assert len(blocks) == 1
    assert blocks[0].line_nos == (1, 2, 3, 4)
    assert blocks[0].effective_variant_id == "kin_vel_solve_t"
    assert blocks[0].result_value == 2.0


def test_non_formula_attempt_produces_no_blocks():
    recognizer = SkillRecognizer()
    result = recognizer.recognize_text("random text\nmore random text")

    assert build_formula_blocks(result) == ()
