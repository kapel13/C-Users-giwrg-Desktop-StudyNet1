"""Minimal BFS-style discovery engine for prototype_v2."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from prototype_v2.exercise.domain.exercise import ExerciseDefinition
from prototype_v2.path_discovery.domain.path import Path
from prototype_v2.path_discovery.domain.path_step import PathStep
from prototype_v2.path_discovery.domain.path_tree import PathTree
from prototype_v2.path_discovery.engine.goal_reaching import goal_reached
from prototype_v2.path_discovery.engine.path_tree_builder import build_path_tree
from prototype_v2.subject_modules.physics.domain.skill_rules import RuleVariant
from prototype_v2.subject_modules.physics.engine.validators import is_finite_number


@dataclass(frozen=True)
class DiscoveryConfig:
    """Small config object for the scaffolded solver."""

    max_depth: int = 10
    max_paths: int = 20


def discover_paths(
    exercise: ExerciseDefinition,
    rules: tuple[RuleVariant, ...],
    config: DiscoveryConfig | None = None,
) -> PathTree:
    """Discover teacher paths using a tiny breadth-first search."""

    active_config = config or DiscoveryConfig()
    initial_state = exercise.initial_state()
    active_rule_families = set(exercise.active_rule_families)
    queue = deque([(initial_state, tuple())])
    discovered: list[Path] = []

    while queue and len(discovered) < active_config.max_paths:
        state, steps = queue.popleft()

        if goal_reached(state, exercise.goal):
            discovered.append(Path(steps=steps))
            continue

        if len(steps) >= active_config.max_depth:
            continue

        for rule in rules:
            if active_rule_families and rule.family not in active_rule_families:
                continue
            if state.has(rule.produces) or not state.has_all(rule.needs):
                continue

            input_names = rule.input_names or tuple(ref.name for ref in rule.needs)
            inputs = {
                input_name: state.get(ref)
                for input_name, ref in zip(input_names, rule.needs, strict=True)
            }
            try:
                produced_value = rule.compute_fn(**inputs)
            except (ArithmeticError, ValueError):
                continue
            if not is_finite_number(produced_value):
                continue

            next_state = state.with_quantity(rule.produces, produced_value)
            next_step = PathStep(
                variant_id=rule.id,
                family=rule.family,
                produced=rule.produces,
                produced_value=produced_value,
                formula_text=rule.formula_text,
            )
            queue.append((next_state, steps + (next_step,)))

    return build_path_tree(discovered)
