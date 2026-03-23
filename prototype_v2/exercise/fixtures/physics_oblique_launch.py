"""Controlled fixtures for the first oblique-launch slice."""

from __future__ import annotations

from prototype_v2.exercise.domain.exercise import ExerciseDefinition
from prototype_v2.subject_modules.physics.domain.quantities import gravity, segment, state


oblique_launch_find_dx_at_time = ExerciseDefinition(
    id="oblique_launch_find_dx_at_time",
    title="Oblique launch: find x at given time",
    scenario_id="oblique_launch",
    givens={
        state("vm", "p0", 1): 10.0,
        state("th", "p0", 1): 60.0,
        segment("dt", "p0", "p2", 1): 2.0,
    },
    goal=segment("dx", "p0", "p2", 1),
    expected_value=10.0,
)


oblique_launch_find_peak_y = ExerciseDefinition(
    id="oblique_launch_find_peak_y",
    title="Oblique launch: find peak y",
    scenario_id="oblique_launch",
    givens={
        state("vm", "p0", 1): 20.0,
        state("th", "p0", 1): 30.0,
        gravity(): 10.0,
        state("y", "p0", 1): 0.0,
    },
    goal=state("y", "p1", 1),
    expected_value=5.0,
)


oblique_launch_find_time_to_top = ExerciseDefinition(
    id="oblique_launch_find_time_to_top",
    title="Oblique launch: find time to top",
    scenario_id="oblique_launch",
    givens={
        state("vm", "p0", 1): 20.0,
        state("th", "p0", 1): 30.0,
        gravity(): 10.0,
    },
    goal=segment("dt", "p0", "p1", 1),
    expected_value=1.0,
)


oblique_launch_find_dx_at_top = ExerciseDefinition(
    id="oblique_launch_find_dx_at_top",
    title="Oblique launch: find x at top",
    scenario_id="oblique_launch",
    givens={
        state("vm", "p0", 1): 14.142135623730951,
        state("th", "p0", 1): 45.0,
        gravity(): 10.0,
    },
    goal=segment("dx", "p0", "p1", 1),
    expected_value=10.0,
)


oblique_launch_find_dy_at_time = ExerciseDefinition(
    id="oblique_launch_find_dy_at_time",
    title="Oblique launch: find y-displacement at given time",
    scenario_id="oblique_launch",
    givens={
        state("vm", "p0", 1): 14.142135623730951,
        state("th", "p0", 1): 45.0,
        gravity(): 10.0,
        segment("dt", "p0", "p2", 1): 0.5,
    },
    goal=segment("dy", "p0", "p2", 1),
    expected_value=3.75,
)


oblique_launch_find_vy_at_time = ExerciseDefinition(
    id="oblique_launch_find_vy_at_time",
    title="Oblique launch: find vy at given time",
    scenario_id="oblique_launch",
    givens={
        state("vm", "p0", 1): 14.142135623730951,
        state("th", "p0", 1): 45.0,
        gravity(): 10.0,
        segment("dt", "p0", "p2", 1): 0.5,
    },
    goal=state("vy", "p2", 1),
    expected_value=5.0,
)
