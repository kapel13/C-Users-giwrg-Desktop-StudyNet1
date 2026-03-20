"""End-to-end bridge from statement extraction to scoped path discovery."""

from __future__ import annotations

from dataclasses import dataclass

from prototype.llm_context.extractor import (
    EXTRACTION_STATUS_OK,
    ExtractionOutcome,
    OpenAIStatementContextExtractor,
)
from prototype.llm_context.models import StatementContext
from prototype.path_discovery.engine import DiscoveryConfig, discover_exercise_paths
from prototype.path_discovery.models import ExerciseCase, Path, PathTree, SkillVariant
from prototype.path_discovery.skill_rules import get_all_skill_variants


def is_canonical_fallback_context(context: StatementContext) -> bool:
    """Return True when the context matches the strict fallback shape."""
    return (
        context.scenario_id == ""
        and context.givens == {}
        and context.goal == ""
        and context.allowed_skill_codes == ()
    )


def statement_context_to_exercise(
    statement: str,
    context: StatementContext,
) -> ExerciseCase:
    """Adapt extracted statement context into the engine's ExerciseCase shape."""
    return ExerciseCase(
        id="statement_context_case",
        title="Extracted statement context",
        description=statement,
        givens=dict(context.givens),
        goal=context.goal,
        notes="Generated from llm_context integration",
        scenario_id=context.scenario_id,
        allowed_skill_codes=context.allowed_skill_codes,
    )


def _should_guard_goal_in_givens_zero_step_success(
    context: StatementContext,
    path_tree: PathTree,
) -> bool:
    """Return True when a weak extraction only "solves" via goal_in_givens."""
    if len(path_tree.paths) != 1:
        return False

    only_path = path_tree.paths[0]
    if only_path.label != "goal_in_givens" or only_path.steps:
        return False

    confidence = context.confidence
    return confidence is not None and confidence < 0.5


@dataclass(frozen=True)
class StatementDiscoveryResult:
    """Combined extraction + scoped discovery result for one statement."""

    statement: str
    context: StatementContext
    exercise: ExerciseCase | None
    path_tree: PathTree | None
    discovery_attempted: bool
    extraction_status: str = EXTRACTION_STATUS_OK
    goal_in_givens_guarded: bool = False

    @property
    def paths(self) -> list[Path]:
        """Return discovered paths, or an empty list when discovery did not run."""
        if self.path_tree is None:
            return []
        return list(self.path_tree.paths)

    @property
    def path_count(self) -> int:
        """Return the number of discovered paths."""
        return len(self.paths)


class StatementDiscoveryIntegrator:
    """Run statement extraction, adapt it to scoping, then discover paths."""

    def __init__(
        self,
        extractor: object | None = None,
        *,
        variants: list[SkillVariant] | None = None,
        config: DiscoveryConfig | None = None,
    ) -> None:
        self._extractor = extractor or OpenAIStatementContextExtractor()
        self._variants = (
            list(variants) if variants is not None else get_all_skill_variants()
        )
        self._config = config

    def run(self, statement: str) -> StatementDiscoveryResult:
        """Run extraction and scoped discovery for one natural-language statement."""
        if hasattr(self._extractor, "extract_outcome"):
            outcome = self._extractor.extract_outcome(statement)
        else:
            outcome = ExtractionOutcome(
                context=self._extractor.extract(statement),
                status=EXTRACTION_STATUS_OK,
            )

        context = outcome.context
        if is_canonical_fallback_context(context):
            return StatementDiscoveryResult(
                statement=statement,
                context=context,
                exercise=None,
                path_tree=None,
                discovery_attempted=False,
                extraction_status=outcome.status,
            )

        exercise = statement_context_to_exercise(statement, context)
        path_tree = discover_exercise_paths(
            exercise,
            self._variants,
            config=self._config,
        )

        goal_in_givens_guarded = False
        if _should_guard_goal_in_givens_zero_step_success(context, path_tree):
            path_tree = PathTree(goal=context.goal, givens=dict(context.givens))
            goal_in_givens_guarded = True

        return StatementDiscoveryResult(
            statement=statement,
            context=context,
            exercise=exercise,
            path_tree=path_tree,
            discovery_attempted=True,
            extraction_status=outcome.status,
            goal_in_givens_guarded=goal_in_givens_guarded,
        )


def discover_paths_from_statement(
    statement: str,
    *,
    extractor: object | None = None,
    variants: list[SkillVariant] | None = None,
    config: DiscoveryConfig | None = None,
) -> StatementDiscoveryResult:
    """Convenience wrapper for one-shot statement discovery."""
    integrator = StatementDiscoveryIntegrator(
        extractor=extractor,
        variants=variants,
        config=config,
    )
    return integrator.run(statement)
