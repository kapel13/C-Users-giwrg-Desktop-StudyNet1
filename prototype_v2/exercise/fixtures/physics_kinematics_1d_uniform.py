"""Controlled fixtures for the 1D uniform motion scenario (a=0)."""

from __future__ import annotations

from prototype_v2.exercise.domain.exercise import ExerciseDefinition
from prototype_v2.subject_modules.physics.domain.quantities import segment, state


uniform_find_dx = ExerciseDefinition(
    id="uniform_find_dx",
    title="Uniform motion: find displacement from velocity and time",
    scenario_id="kinematics_1d_uniform",
    givens={
        state("vx", "p0", 1): 5.0,
        segment("dt", "p0", "p1", 1): 8.0,
    },
    goal=segment("dx", "p0", "p1", 1),
    expected_value=40.0,
)


uniform_find_dt = ExerciseDefinition(
    id="uniform_find_dt",
    title="Uniform motion: find time from velocity and displacement",
    scenario_id="kinematics_1d_uniform",
    givens={
        state("vx", "p0", 1): 12.0,
        segment("dx", "p0", "p1", 1): 60.0,
    },
    goal=segment("dt", "p0", "p1", 1),
    expected_value=5.0,
)


uniform_find_x1_via_link = ExerciseDefinition(
    id="uniform_find_x1_via_link",
    title="Uniform motion: find final position via displacement + link",
    scenario_id="kinematics_1d_uniform",
    givens={
        state("x", "p0", 1): 3.0,
        state("vx", "p0", 1): 4.0,
        segment("dt", "p0", "p1", 1): 10.0,
    },
    goal=state("x", "p1", 1),
    expected_value=43.0,
)
