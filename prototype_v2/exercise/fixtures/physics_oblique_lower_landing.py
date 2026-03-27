"""Controlled fixtures for the first oblique lower-landing slice."""

from __future__ import annotations

import math

from prototype_v2.exercise.domain.exercise import ExerciseDefinition
from prototype_v2.subject_modules.physics.domain.quantities import gravity, segment, state


oblique_lower_landing_find_dt = ExerciseDefinition(
    id="oblique_lower_landing_find_dt",
    title="Oblique lower landing: find impact time",
    scenario_id="oblique_lower_landing",
    givens={
        state("vm", "p0", 1): 20.0,
        state("th", "p0", 1): 30.0,
        gravity(): 10.0,
        state("y", "p0", 1): 15.0,
    },
    goal=segment("dt", "p0", "p1", 1),
    expected_value=3.0,
)


oblique_lower_landing_find_vy = ExerciseDefinition(
    id="oblique_lower_landing_find_vy",
    title="Oblique lower landing: find impact vy",
    scenario_id="oblique_lower_landing",
    givens={
        state("vm", "p0", 1): 20.0,
        state("th", "p0", 1): 30.0,
        gravity(): 10.0,
        state("y", "p0", 1): 15.0,
    },
    goal=state("vy", "p1", 1),
    expected_value=-20.0,
)


oblique_lower_landing_find_vmag = ExerciseDefinition(
    id="oblique_lower_landing_find_vmag",
    title="Oblique lower landing: find impact speed",
    scenario_id="oblique_lower_landing",
    givens={
        state("vm", "p0", 1): 20.0,
        state("th", "p0", 1): 30.0,
        gravity(): 10.0,
        state("y", "p0", 1): 15.0,
    },
    goal=state("vm", "p1", 1),
    expected_value=26.457513110645905,
)


# ── Harder exercises ──


oblique_lower_landing_find_dx = ExerciseDefinition(
    id="oblique_lower_landing_find_dx",
    title="Oblique lower landing: find horizontal range",
    scenario_id="oblique_lower_landing",
    givens={
        state("vm", "p0", 1): 20.0,
        state("th", "p0", 1): 30.0,
        gravity(): 10.0,
        state("y", "p0", 1): 15.0,
    },
    goal=segment("dx", "p0", "p1", 1),
    # vx=20cos30=10√3, vy0=10, ay=-10, dy=-15 → dt=3 → dx=10√3*3=30√3
    expected_value=30.0 * math.sqrt(3.0),
)
