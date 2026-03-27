"""Controlled fixtures for the first 1D constant-acceleration slice."""

from __future__ import annotations

from prototype_v2.exercise.domain.exercise import ExerciseDefinition
from prototype_v2.subject_modules.physics.domain.quantities import segment, state


simple_velocity_find_vx = ExerciseDefinition(
    id="simple_velocity_find_vx",
    title="1D constant acceleration: find final vx",
    scenario_id="kinematics_1d_const_accel",
    givens={
        state("vx", "p0", 1): 0.0,
        segment("ax", "p0", "p1", 1): 2.0,
        segment("dt", "p0", "p1", 1): 10.0,
    },
    goal=state("vx", "p1", 1),
    expected_value=20.0,
)


stopping_time_find_dt = ExerciseDefinition(
    id="stopping_time_find_dt",
    title="1D constant acceleration: find stopping time",
    scenario_id="kinematics_1d_const_accel",
    givens={
        state("vx", "p0", 1): 10.0,
        segment("ax", "p0", "p1", 1): -2.0,
        state("vx", "p1", 1): 0.0,
    },
    goal=segment("dt", "p0", "p1", 1),
    expected_value=5.0,
)


find_acceleration_from_velocity_change = ExerciseDefinition(
    id="find_acceleration_from_velocity_change",
    title="1D constant acceleration: find ax",
    scenario_id="kinematics_1d_const_accel",
    givens={
        state("vx", "p0", 1): 10.0,
        state("vx", "p1", 1): 30.0,
        segment("dt", "p0", "p1", 1): 5.0,
    },
    goal=segment("ax", "p0", "p1", 1),
    expected_value=4.0,
)


find_dx_via_average_velocity = ExerciseDefinition(
    id="find_dx_via_average_velocity",
    title="1D constant acceleration: find dx via average velocity",
    scenario_id="kinematics_1d_const_accel",
    givens={
        state("vx", "p0", 1): 10.0,
        state("vx", "p1", 1): 30.0,
        segment("dt", "p0", "p1", 1): 5.0,
    },
    goal=segment("dx", "p0", "p1", 1),
    expected_value=100.0,
)


find_dx_via_v_squared = ExerciseDefinition(
    id="find_dx_via_v_squared",
    title="1D constant acceleration: find dx via v-squared law",
    scenario_id="kinematics_1d_const_accel",
    givens={
        state("vx", "p0", 1): 10.0,
        state("vx", "p1", 1): 30.0,
        segment("ax", "p0", "p1", 1): 4.0,
    },
    goal=segment("dx", "p0", "p1", 1),
    expected_value=100.0,
)


find_dx_via_direct_displacement = ExerciseDefinition(
    id="find_dx_via_direct_displacement",
    title="1D constant acceleration: find dx via direct displacement law",
    scenario_id="kinematics_1d_const_accel",
    givens={
        state("vx", "p0", 1): 10.0,
        segment("ax", "p0", "p1", 1): 4.0,
        segment("dt", "p0", "p1", 1): 5.0,
    },
    goal=segment("dx", "p0", "p1", 1),
    expected_value=100.0,
)


# ── Harder exercises ──


find_x1_from_initial_conditions = ExerciseDefinition(
    id="find_x1_from_initial_conditions",
    title="1D constant acceleration: find final position via displacement + link",
    scenario_id="kinematics_1d_const_accel",
    givens={
        state("x", "p0", 1): 5.0,
        state("vx", "p0", 1): 10.0,
        segment("ax", "p0", "p1", 1): 2.0,
        segment("dt", "p0", "p1", 1): 4.0,
    },
    goal=state("x", "p1", 1),
    # dx = 10*4 + 0.5*2*16 = 56, x1 = 5 + 56 = 61
    expected_value=61.0,
)


find_vf_from_dx_and_dt = ExerciseDefinition(
    id="find_vf_from_dx_and_dt",
    title="1D constant acceleration: find final velocity via average velocity",
    scenario_id="kinematics_1d_const_accel",
    givens={
        state("vx", "p0", 1): 5.0,
        segment("dx", "p0", "p1", 1): 75.0,
        segment("dt", "p0", "p1", 1): 10.0,
    },
    goal=state("vx", "p1", 1),
    # dx = (v0 + vf)/2 * dt → 75 = (5 + vf)/2 * 10 → vf = 10
    expected_value=10.0,
)
