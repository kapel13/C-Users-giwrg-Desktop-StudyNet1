"""Controlled fixtures for the first vertical-throw-to-top migration slice."""

from __future__ import annotations

from prototype_v2.exercise.domain.exercise import ExerciseDefinition
from prototype_v2.subject_modules.physics.domain.quantities import (
    body_constant,
    gravity,
    segment,
    state,
)


vertical_throw_to_top_find_dt = ExerciseDefinition(
    id="vertical_throw_to_top_find_dt",
    title="Vertical throw to top: find time to peak",
    scenario_id="vertical_throw_to_top",
    givens={
        state("vy", "p0", 1): 20.0,
        gravity(): 10.0,
    },
    goal=segment("dt", "p0", "p1", 1),
    expected_value=2.0,
)


vertical_throw_to_top_find_dy = ExerciseDefinition(
    id="vertical_throw_to_top_find_dy",
    title="Vertical throw to top: find peak rise",
    scenario_id="vertical_throw_to_top",
    givens={
        state("vy", "p0", 1): 20.0,
        gravity(): 10.0,
    },
    goal=segment("dy", "p0", "p1", 1),
    expected_value=20.0,
)


vertical_throw_to_top_find_y_peak = ExerciseDefinition(
    id="vertical_throw_to_top_find_y_peak",
    title="Vertical throw to top: find top y from launch y",
    scenario_id="vertical_throw_to_top",
    givens={
        state("vy", "p0", 1): 20.0,
        gravity(): 10.0,
        state("y", "p0", 1): 0.0,
    },
    goal=state("y", "p1", 1),
    expected_value=20.0,
)


vertical_throw_energy_find_y_peak = ExerciseDefinition(
    id="vertical_throw_energy_find_y_peak",
    title="Vertical throw to top: find peak y via full energy law",
    scenario_id="vertical_throw_to_top",
    givens={
        body_constant("m", 1): 2.0,
        state("vm", "p0", 1): 20.0,
        gravity(): 10.0,
        state("y", "p0", 1): 0.0,
    },
    goal=state("y", "p1", 1),
    expected_value=20.0,
)


# ── Harder exercises ──


vertical_throw_find_vy0_from_dt = ExerciseDefinition(
    id="vertical_throw_find_vy0_from_dt",
    title="Vertical throw to top: find initial velocity from time to peak",
    scenario_id="vertical_throw_to_top",
    givens={
        gravity(): 10.0,
        segment("dt", "p0", "p1", 1): 2.0,
    },
    goal=state("vy", "p0", 1),
    # vy_p1=0 (constraint), ay=-g=-10, vy0 = vy1 - ay*dt = 0 - (-10)*2 = 20
    expected_value=20.0,
)
