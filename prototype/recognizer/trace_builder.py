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
from prototype.recognizer.models import RecognitionResult


@dataclass(frozen=True)
class StudentTraceStep:
    step_index: int
    variant_id: str | None
    skill_code: str | None
    produced: str | None
    source_line_nos: tuple[int, ...]
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class StudentLinearTrace:
    steps: tuple[StudentTraceStep, ...]
    variant_ids: tuple[str, ...]
    skill_codes: tuple[str, ...]
    notes: tuple[str, ...] = ()


def build_student_linear_trace(blocks: tuple[FormulaBlock, ...]) -> StudentLinearTrace:
    """Build a simple ordered student trace from formula blocks."""

    steps = tuple(
        StudentTraceStep(
            step_index=index,
            variant_id=block.effective_variant_id or None,
            skill_code=block.skill_code or None,
            produced=block.effective_produced,
            source_line_nos=block.line_nos,
            notes=block.notes,
        )
        for index, block in enumerate(blocks, start=1)
    )

    notes = tuple(note for step in steps for note in step.notes)
    variant_ids = tuple(step.variant_id for step in steps if step.variant_id is not None)
    skill_codes = tuple(step.skill_code for step in steps if step.skill_code is not None)

    return StudentLinearTrace(
        steps=steps,
        variant_ids=variant_ids,
        skill_codes=skill_codes,
        notes=notes,
    )


def build_student_linear_trace_from_recognition(result: RecognitionResult) -> StudentLinearTrace:
    """Convenience wrapper for the current regex-recognizer pipeline."""

    return build_student_linear_trace(build_formula_blocks(result))
