"""Controlled fixtures for the first horizontal-launch slice."""

from __future__ import annotations

import math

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


horizontal_launch_find_theta = ExerciseDefinition(
    id="horizontal_launch_find_theta",
    title="Horizontal launch: find impact angle with the ground",
    scenario_id="horizontal_launch",
    givens={
        state("vx", "p0", 1): 15.0,
        state("y", "p0", 1): 20.0,
        gravity(): 10.0,
    },
    goal=state("th", "p1", 1),
    expected_value=math.degrees(math.atan2(20.0, 15.0)),
)


horizontal_launch_find_x = ExerciseDefinition(
    id="horizontal_launch_find_x",
    title="Horizontal launch: find x at a given height when x0 is known",
    scenario_id="horizontal_launch",
    givens={
        state("x", "p0", 1): 2.0,
        state("vx", "p0", 1): 15.0,
        state("y", "p0", 1): 20.0,
        state("y", "p1", 1): 5.0,
        gravity(): 10.0,
    },
    goal=state("x", "p1", 1),
    expected_value=2.0 + 15.0 * math.sqrt(3.0),
)


horizontal_launch_find_dt_from_vm = ExerciseDefinition(
    id="horizontal_launch_find_dt_from_vm",
    title="Horizontal launch: find flight time when impact speed is known",
    scenario_id="horizontal_launch",
    givens={
        state("vx", "p0", 1): 15.0,
        state("vm", "p1", 1): 25.0,
        state("y", "p0", 1): 20.0,
        gravity(): 10.0,
    },
    goal=segment("dt", "p0", "p1", 1),
    expected_value=2.0,
)
