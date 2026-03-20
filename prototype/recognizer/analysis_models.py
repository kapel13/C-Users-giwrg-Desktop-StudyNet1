"""
Top-level analysis models for the current prototype.

These models are intended to package the full teacher/student pipeline state
for later UI and debugging use, without hiding intermediate layers.
"""

from __future__ import annotations

from dataclasses import dataclass

from prototype.path_discovery.models import PathTree
from prototype.recognizer.alignment_models import AlignmentResult
from prototype.recognizer.block_builder import FormulaBlock
from prototype.recognizer.evaluation_models import EvaluationSummary
from prototype.recognizer.models import RecognitionResult
from prototype.recognizer.trace_builder import StudentLinearTrace


@dataclass(frozen=True)
class AttemptAnalysisResult:
    exercise_id: str
    exercise_title: str
    student_text: str

    teacher_path_tree: PathTree
    teacher_variant_paths: tuple[tuple[str, ...], ...]

    recognition_result: RecognitionResult
    formula_blocks: tuple[FormulaBlock, ...]
    student_trace: StudentLinearTrace

    alignment_result: AlignmentResult
    evaluation_summary: EvaluationSummary
