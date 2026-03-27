"""Controlled fixtures for the first rough-surface dynamics slice."""

from __future__ import annotations

from prototype_v2.exercise.domain.exercise import ExerciseDefinition
from prototype_v2.subject_modules.physics.domain.quantities import body_constant, gravity, segment


rough_surface_find_ax = ExerciseDefinition(
    id="rough_surface_find_ax",
    title="Rough surface: find horizontal acceleration",
    scenario_id="horizontal_rough_surface",
    givens={
        body_constant("m", 1): 10.0,
        gravity(): 10.0,
        body_constant("mu", 1): 0.3,
        segment("fx", "p0", "p1", 1): 50.0,
    },
    goal=segment("ax", "p0", "p1", 1),
    expected_value=2.0,
)


rough_surface_find_fx = ExerciseDefinition(
    id="rough_surface_find_fx",
    title="Rough surface: find applied force",
    scenario_id="horizontal_rough_surface",
    givens={
        body_constant("m", 1): 5.0,
        segment("ax", "p0", "p1", 1): 4.0,
        gravity(): 10.0,
        body_constant("mu", 1): 0.2,
    },
    goal=segment("fx", "p0", "p1", 1),
    expected_value=30.0,
)


rough_surface_find_mu = ExerciseDefinition(
    id="rough_surface_find_mu",
    title="Rough surface: find friction coefficient",
    scenario_id="horizontal_rough_surface",
    givens={
        body_constant("m", 1): 10.0,
        gravity(): 10.0,
        segment("fx", "p0", "p1", 1): 50.0,
        segment("ax", "p0", "p1", 1): 2.0,
    },
    goal=body_constant("mu", 1),
    expected_value=0.3,
)


# ── Harder exercises ──


rough_surface_find_friction_force = ExerciseDefinition(
    id="rough_surface_find_friction_force",
    title="Rough surface: find friction force from mass and coefficient",
    scenario_id="horizontal_rough_surface",
    givens={
        body_constant("m", 1): 8.0,
        gravity(): 10.0,
        body_constant("mu", 1): 0.4,
    },
    goal=segment("f", "p0", "p1", 1),
    # W=80, N=80, f=μN=0.4*80=32
    expected_value=32.0,
)
