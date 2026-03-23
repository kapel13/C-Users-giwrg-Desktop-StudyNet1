"""Controlled fixtures for the first oblique-at-time slice."""

from __future__ import annotations

from prototype_v2.exercise.domain.exercise import ExerciseDefinition
from prototype_v2.subject_modules.physics.domain.quantities import gravity, segment, state


oblique_at_time_find_dx = ExerciseDefinition(
    id="oblique_at_time_find_dx",
    title="Oblique at time: find x-displacement",
    scenario_id="oblique_at_time",
    givens={
        state("vm", "p0", 1): 14.142135623730951,
        state("th", "p0", 1): 45.0,
        segment("dt", "p0", "p1", 1): 0.5,
    },
    goal=segment("dx", "p0", "p1", 1),
    expected_value=5.0,
)


oblique_at_time_find_dy = ExerciseDefinition(
    id="oblique_at_time_find_dy",
    title="Oblique at time: find y-displacement",
    scenario_id="oblique_at_time",
    givens={
        state("vm", "p0", 1): 14.142135623730951,
        state("th", "p0", 1): 45.0,
        gravity(): 10.0,
        segment("dt", "p0", "p1", 1): 0.5,
    },
    goal=segment("dy", "p0", "p1", 1),
    expected_value=3.75,
)


oblique_at_time_find_vy = ExerciseDefinition(
    id="oblique_at_time_find_vy",
    title="Oblique at time: find vertical velocity",
    scenario_id="oblique_at_time",
    givens={
        state("vm", "p0", 1): 14.142135623730951,
        state("th", "p0", 1): 45.0,
        gravity(): 10.0,
        segment("dt", "p0", "p1", 1): 0.5,
    },
    goal=state("vy", "p1", 1),
    expected_value=5.0,
)


oblique_at_time_find_vmag = ExerciseDefinition(
    id="oblique_at_time_find_vmag",
    title="Oblique at time: find speed magnitude",
    scenario_id="oblique_at_time",
    givens={
        state("vm", "p0", 1): 14.142135623730951,
        state("th", "p0", 1): 45.0,
        gravity(): 10.0,
        segment("dt", "p0", "p1", 1): 0.5,
    },
    goal=state("vm", "p1", 1),
    expected_value=11.180339887498949,
)
