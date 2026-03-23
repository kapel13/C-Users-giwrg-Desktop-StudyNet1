"""Controlled fixtures for the first horizontal-launch slice."""

from __future__ import annotations

from prototype_v2.exercise.domain.exercise import ExerciseDefinition
from prototype_v2.subject_modules.physics.domain.quantities import gravity, segment, state


horizontal_launch_find_dx = ExerciseDefinition(
    id="horizontal_launch_find_dx",
    title="Horizontal launch: find horizontal displacement",
    scenario_id="horizontal_launch",
    givens={
        state("vx", "p0", 1): 15.0,
        state("y", "p0", 1): 20.0,
        gravity(): 10.0,
    },
    goal=segment("dx", "p0", "p1", 1),
    expected_value=30.0,
)


horizontal_launch_find_vx = ExerciseDefinition(
    id="horizontal_launch_find_vx",
    title="Horizontal launch: find launch horizontal velocity",
    scenario_id="horizontal_launch",
    givens={
        segment("dx", "p0", "p1", 1): 30.0,
        state("y", "p0", 1): 20.0,
        gravity(): 10.0,
    },
    goal=state("vx", "p0", 1),
    expected_value=15.0,
)


horizontal_launch_find_dt = ExerciseDefinition(
    id="horizontal_launch_find_dt",
    title="Horizontal launch: find flight time",
    scenario_id="horizontal_launch",
    givens={
        state("y", "p0", 1): 20.0,
        gravity(): 10.0,
    },
    goal=segment("dt", "p0", "p1", 1),
    expected_value=2.0,
)
