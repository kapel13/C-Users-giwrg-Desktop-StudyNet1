"""Application use case for deterministic path-tree generation."""

from __future__ import annotations

from prototype_v2.exercise.domain.exercise import ExerciseDefinition
from prototype_v2.path_discovery.domain.path_tree import PathTree
from prototype_v2.path_discovery.engine.discovery_engine import discover_paths
from prototype_v2.subject_modules.physics.domain.skill_rules import rules_for_scenario


def generate_path_tree(exercise: ExerciseDefinition) -> PathTree:
    """Generate one teacher path tree for the given exercise definition."""

    rules = rules_for_scenario(exercise.scenario_id)
    return discover_paths(exercise, rules)
