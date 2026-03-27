"""Controlled fixtures for the free-fall scenario (drop from height)."""

from __future__ import annotations

import math

from prototype_v2.exercise.domain.exercise import ExerciseDefinition
from prototype_v2.subject_modules.physics.domain.quantities import (
    body_constant,
    gravity,
    segment,
    state,
)


free_fall_find_dt = ExerciseDefinition(
    id="free_fall_find_dt",
    title="Free fall: find fall time from height",
    scenario_id="free_fall",
    givens={
        state("y", "p0", 1): 45.0,
        gravity(): 10.0,
    },
    goal=segment("dt", "p0", "p1", 1),
    expected_value=3.0,
)


free_fall_find_vy_impact = ExerciseDefinition(
    id="free_fall_find_vy_impact",
    title="Free fall: find impact velocity from height",
    scenario_id="free_fall",
    givens={
        state("y", "p0", 1): 45.0,
        gravity(): 10.0,
    },
    goal=state("vy", "p1", 1),
    expected_value=-30.0,
)


free_fall_find_y0_from_dt = ExerciseDefinition(
    id="free_fall_find_y0_from_dt",
    title="Free fall: find launch height from fall time",
    scenario_id="free_fall",
    givens={
        segment("dt", "p0", "p1", 1): 4.0,
        gravity(): 10.0,
    },
    goal=state("y", "p0", 1),
    expected_value=80.0,
)


free_fall_find_vm_impact_via_energy = ExerciseDefinition(
    id="free_fall_find_vm_impact_via_energy",
    title="Free fall: find impact speed via energy conservation",
    scenario_id="free_fall",
    givens={
        body_constant("m", 1): 2.0,
        state("vm", "p0", 1): 0.0,
        state("y", "p0", 1): 20.0,
        gravity(): 10.0,
    },
    goal=state("vm", "p1", 1),
    expected_value=20.0,
    allowed_rule_families=(
        "energy.gravity_conservation",
        "projectile.constraint_ground_impact_height",
    ),
)
