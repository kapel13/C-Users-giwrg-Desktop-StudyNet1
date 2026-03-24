"""Application use case for submission-to-path-tree matching."""

from __future__ import annotations

from prototype_v2.path_discovery.domain.path_tree import PathTree
from prototype_v2.shared_kernel.contracts.exercise_context import ExerciseContext
from prototype_v2.shared_kernel.contracts.match_result import MatchResult
from prototype_v2.submission_evaluation.engine.matching_engine import (
    match_submission_to_path_tree as engine_match_submission_to_path_tree,
)


def match_submission_to_path_tree(
    submission_text: str,
    context: ExerciseContext,
    path_tree: PathTree,
    *,
    enable_llm_fallback: bool = False,
) -> MatchResult:
    """Run the submission matcher as an application-layer use case."""

    return engine_match_submission_to_path_tree(
        submission_text,
        context,
        path_tree,
        enable_llm_fallback=enable_llm_fallback,
    )
