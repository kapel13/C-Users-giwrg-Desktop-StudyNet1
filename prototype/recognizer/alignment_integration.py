"""
Minimal end-to-end wrapper around teacher valid paths and student linear trace.

Phase 2 scope:
- consume teacher PathTree outputs
- consume student recognition/trace outputs
- delegate exact path comparison to the Phase 1 aligner

This module does NOT yet implement:
- statement extraction orchestration
- DAG alignment
- checkpoint/state semantics
- feedback text generation
"""

from __future__ import annotations

from dataclasses import dataclass

from prototype.path_discovery.engine import DiscoveryConfig, discover_exercise_paths
from prototype.path_discovery.models import ExerciseCase, PathTree, SkillVariant
from prototype.path_discovery.skill_rules import get_all_skill_variants
from prototype.recognizer.aligner import align_student_trace_to_teacher_paths
from prototype.recognizer.alignment_models import AlignmentResult
from prototype.recognizer.models import RecognitionResult
from prototype.recognizer.recognizer import SkillRecognizer
from prototype.recognizer.trace_builder import (
    StudentLinearTrace,
    build_student_linear_trace_from_recognition,
)


@dataclass(frozen=True)
class TraceAlignmentBundle:
    teacher_path_tree: PathTree
    teacher_variant_paths: tuple[tuple[str, ...], ...]
    student_trace: StudentLinearTrace
    alignment: AlignmentResult


def extract_teacher_variant_paths(path_tree: PathTree) -> tuple[tuple[str, ...], ...]:
    """Extract ordered variant-id paths from a teacher PathTree."""

    return tuple(tuple(path.variant_chain) for path in path_tree.paths)


def align_student_trace_to_path_tree(
    student_trace: StudentLinearTrace,
    path_tree: PathTree,
) -> TraceAlignmentBundle:
    """Align an already-built student trace against a teacher PathTree."""

    teacher_variant_paths = extract_teacher_variant_paths(path_tree)
    alignment = align_student_trace_to_teacher_paths(
        student_trace.variant_ids,
        teacher_variant_paths,
    )
    return TraceAlignmentBundle(
        teacher_path_tree=path_tree,
        teacher_variant_paths=teacher_variant_paths,
        student_trace=student_trace,
        alignment=alignment,
    )


def align_recognition_result_to_path_tree(
    result: RecognitionResult,
    path_tree: PathTree,
) -> TraceAlignmentBundle:
    """Build the student trace from recognition output, then align it."""

    return align_student_trace_to_path_tree(
        build_student_linear_trace_from_recognition(result),
        path_tree,
    )


def align_student_text_to_path_tree(
    student_text: str,
    path_tree: PathTree,
    *,
    recognizer: SkillRecognizer | None = None,
) -> TraceAlignmentBundle:
    """Recognize one student attempt, build its trace, then align it."""

    active_recognizer = recognizer or SkillRecognizer()
    recognition = active_recognizer.recognize_text(student_text)
    return align_recognition_result_to_path_tree(recognition, path_tree)


def align_student_text_to_exercise(
    student_text: str,
    exercise: ExerciseCase,
    *,
    recognizer: SkillRecognizer | None = None,
    variants: list[SkillVariant] | None = None,
    config: DiscoveryConfig | None = None,
) -> TraceAlignmentBundle:
    """End-to-end helper: discover teacher paths for an exercise, then align."""

    active_variants = list(variants) if variants is not None else get_all_skill_variants()
    path_tree = discover_exercise_paths(exercise, active_variants, config=config)
    return align_student_text_to_path_tree(
        student_text,
        path_tree,
        recognizer=recognizer,
    )
