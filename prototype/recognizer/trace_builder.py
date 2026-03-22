"""
Student linear-trace builder from conceptual formula blocks.

This is intentionally a narrow V1 layer:
- formula blocks -> ordered student trace steps

It does NOT yet perform:
- teacher-vs-student path alignment
- DAG construction
- scoring / feedback synthesis
"""

from __future__ import annotations

from dataclasses import dataclass

from prototype.recognizer.block_builder import FormulaBlock, build_formula_blocks
from prototype.recognizer.models import RecognitionResult, STATUS_UNKNOWN
from prototype.recognizer.parser import is_equation_line


@dataclass(frozen=True)
class StudentTraceStep:
    step_index: int
    variant_id: str | None
    skill_code: str | None
    produced: str | None
    produced_value: float | None
    source_line_nos: tuple[int, ...]
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class StudentLinearTrace:
    steps: tuple[StudentTraceStep, ...]
    variant_ids: tuple[str, ...]
    skill_codes: tuple[str, ...]
    unknown_line_nos: tuple[int, ...] = ()
    substantive_unknown_line_nos: tuple[int, ...] = ()
    notes: tuple[str, ...] = ()


def build_student_linear_trace(
    blocks: tuple[FormulaBlock, ...],
    *,
    recognition_result: RecognitionResult | None = None,
) -> StudentLinearTrace:
    """Build a simple ordered student trace from formula blocks."""

    steps = tuple(
        StudentTraceStep(
            step_index=index,
            variant_id=block.effective_variant_id or None,
            skill_code=block.skill_code or None,
            produced=block.effective_produced,
            produced_value=block.result_value,
            source_line_nos=block.line_nos,
            notes=block.notes,
        )
        for index, block in enumerate(blocks, start=1)
    )

    notes = tuple(note for step in steps for note in step.notes)
    variant_ids = tuple(step.variant_id for step in steps if step.variant_id is not None)
    skill_codes = tuple(step.skill_code for step in steps if step.skill_code is not None)
    unknown_line_nos = ()
    substantive_unknown_line_nos = ()
    if recognition_result is not None:
        unknown_line_nos = tuple(
            step.line_no for step in recognition_result.steps if step.status == STATUS_UNKNOWN
        )
        substantive_unknown_line_nos = tuple(
            step.line_no
            for step in recognition_result.steps
            if _is_substantive_unknown_step(step.normalized_text, step.status)
        )

    return StudentLinearTrace(
        steps=steps,
        variant_ids=variant_ids,
        skill_codes=skill_codes,
        unknown_line_nos=unknown_line_nos,
        substantive_unknown_line_nos=substantive_unknown_line_nos,
        notes=notes,
    )


def build_student_linear_trace_from_recognition(result: RecognitionResult) -> StudentLinearTrace:
    """Convenience wrapper for the current regex-recognizer pipeline."""

    return build_student_linear_trace(
        build_formula_blocks(result),
        recognition_result=result,
    )


def _is_substantive_unknown_step(normalized_text: str, status: str) -> bool:
    if status != STATUS_UNKNOWN:
        return False

    text = normalized_text.strip()
    if not text:
        return False

    if is_equation_line(text):
        return True

    has_digit = any(char.isdigit() for char in text)
    has_math_operator = any(op in text for op in "+-*/^()")
    return has_digit and has_math_operator
