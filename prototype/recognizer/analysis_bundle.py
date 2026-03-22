"""
Top-level orchestration bundle for the current prototype pipeline.

Scope:
- discover teacher valid paths
- recognize and trace one student attempt
- align student trace to teacher paths
- summarize evaluation

This layer does not add new solving logic. It packages existing outputs.
"""

from __future__ import annotations

from prototype.path_discovery.engine import DiscoveryConfig, discover_exercise_paths
from prototype.path_discovery.models import ExerciseCase, SkillVariant
from prototype.path_discovery.skill_rules import get_all_skill_variants
from prototype.recognizer.alignment_integration import (
    align_student_trace_to_path_tree,
    extract_teacher_variant_paths,
)
from prototype.recognizer.analysis_models import AttemptAnalysisResult, DiscoveryConfigUsed
from prototype.recognizer.block_builder import build_formula_blocks
from prototype.recognizer.evaluator import summarize_alignment_bundle
from prototype.recognizer.recognizer import SkillRecognizer
from prototype.recognizer.trace_builder import build_student_linear_trace


def analyze_attempt(
    exercise: ExerciseCase,
    student_text: str,
    *,
    recognizer: SkillRecognizer | None = None,
    variants: list[SkillVariant] | None = None,
    config: DiscoveryConfig | None = None,
) -> AttemptAnalysisResult:
    """Run the full current prototype flow for one exercise + student attempt."""

    active_recognizer = recognizer or SkillRecognizer()
    active_variants = list(variants) if variants is not None else get_all_skill_variants()
    active_config = config or DiscoveryConfig()

    teacher_path_tree = discover_exercise_paths(
        exercise,
        active_variants,
        config=active_config,
    )
    teacher_variant_paths = extract_teacher_variant_paths(teacher_path_tree)

    recognition_result = active_recognizer.recognize_text(student_text)
    formula_blocks = build_formula_blocks(recognition_result)
    student_trace = build_student_linear_trace(
        formula_blocks,
        recognition_result=recognition_result,
    )

    alignment_bundle = align_student_trace_to_path_tree(student_trace, teacher_path_tree)
    evaluation_summary = summarize_alignment_bundle(alignment_bundle)

    return AttemptAnalysisResult(
        exercise_id=exercise.id,
        exercise_title=exercise.title,
        student_text=student_text,
        expected_value=exercise.expected_value,
        teacher_path_tree=teacher_path_tree,
        teacher_variant_paths=teacher_variant_paths,
        discovery_config_used=DiscoveryConfigUsed(
            max_depth=active_config.max_depth,
            max_paths=active_config.max_paths,
        ),
        recognition_result=recognition_result,
        formula_blocks=formula_blocks,
        student_trace=student_trace,
        alignment_result=alignment_bundle.alignment,
        evaluation_summary=evaluation_summary,
    )
