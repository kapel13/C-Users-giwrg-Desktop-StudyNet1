"""Small projectile fixtures for the prototype_v2 scaffold."""

from __future__ import annotations

import math

from prototype_v2.exercise.domain.exercise import ExerciseDefinition
from prototype_v2.subject_modules.physics.domain.quantities import (
    body_constant,
    gravity,
    segment,
    state,
)


same_level_projectile_find_time = ExerciseDefinition(
    id="same_level_projectile_find_time",
    title="Same-level projectile: find total flight time",
    scenario_id="projectile_same_level",
    givens={
        state("vy", "p0", 1): 10.0,
        gravity(): 10.0,
    },
    goal=segment("dt", "p0", "p2", 1),
    expected_value=2.0,
    allowed_rule_families=(
        "projectile.displacement_update_y",
        "projectile.constraint_vertical_free_flight",
        "projectile.constraint_same_level",
    ),
)


projectile_find_dy_from_launch_and_time = ExerciseDefinition(
    id="projectile_find_dy_from_launch_and_time",
    title="Projectile y motion: find dy from launch angle and time",
    scenario_id="projectile_same_level",
    givens={
        state("vm", "p0", 1): 20.0,
        state("th", "p0", 1): 30.0,
        gravity(): 10.0,
        segment("dt", "p0", "p2", 1): 2.0,
    },
    goal=segment("dy", "p0", "p2", 1),
    expected_value=0.0,
)


same_level_projectile_find_impact_vy = ExerciseDefinition(
    id="same_level_projectile_find_impact_vy",
    title="Same-level projectile: find impact vy",
    scenario_id="projectile_same_level",
    givens={
        state("vm", "p0", 1): 20.0,
        state("th", "p0", 1): 30.0,
        gravity(): 10.0,
    },
    goal=state("vy", "p2", 1),
    expected_value=-10.0,
)


same_level_projectile_find_impact_vmag = ExerciseDefinition(
    id="same_level_projectile_find_impact_vmag",
    title="Same-level projectile: find impact speed magnitude",
    scenario_id="projectile_same_level",
    givens={
        state("vm", "p0", 1): 20.0,
        state("th", "p0", 1): 30.0,
        gravity(): 10.0,
    },
    goal=state("vm", "p2", 1),
    expected_value=20.0,
)


segment_time_composition_find_total = ExerciseDefinition(
    id="segment_time_composition_find_total",
    title="Segment time composition: find total dt",
    scenario_id="projectile_same_level",
    givens={
        segment("dt", "p0", "p1", 1): 1.2,
        segment("dt", "p1", "p2", 1): 0.8,
    },
    goal=segment("dt", "p0", "p2", 1),
    expected_value=2.0,
    allowed_rule_families=("structural.segment_time_composition",),
)


segment_dy_composition_find_total = ExerciseDefinition(
    id="segment_dy_composition_find_total",
    title="Segment dy composition: find total dy",
    scenario_id="projectile_same_level",
    givens={
        segment("dy", "p0", "p1", 1): 5.0,
        segment("dy", "p1", "p2", 1): -5.0,
    },
    goal=segment("dy", "p0", "p2", 1),
    expected_value=0.0,
    allowed_rule_families=("structural.segment_dy_composition",),
)


gravity_energy_find_vm_p1 = ExerciseDefinition(
    id="gravity_energy_find_vm_p1",
    title="Gravity energy: solve speed at later phase",
    scenario_id="projectile_same_level",
    givens={
        body_constant("m", 1): 2.0,
        state("vm", "p0", 1): 20.0,
        gravity(): 10.0,
        state("y", "p0", 1): 0.0,
        state("y", "p1", 1): 15.0,
    },
    goal=state("vm", "p1", 1),
    expected_value=10.0,
    allowed_rule_families=("energy.gravity_conservation",),
)


gravity_energy_find_y_p1 = ExerciseDefinition(
    id="gravity_energy_find_y_p1",
    title="Gravity energy: solve height at later phase",
    scenario_id="projectile_same_level",
    givens={
        body_constant("m", 1): 2.0,
        state("vm", "p0", 1): 20.0,
        state("vm", "p1", 1): 10.0,
        gravity(): 10.0,
        state("y", "p0", 1): 0.0,
    },
    goal=state("y", "p1", 1),
    expected_value=15.0,
    allowed_rule_families=("energy.gravity_conservation",),
)


state_segment_link_x_find_end = ExerciseDefinition(
    id="state_segment_link_x_find_end",
    title="State/segment x-link: solve x end from x start and dx",
    scenario_id="projectile_same_level",
    givens={
        state("x", "p0", 1): 3.0,
        segment("dx", "p0", "p2", 1): 7.0,
    },
    goal=state("x", "p2", 1),
    expected_value=10.0,
    allowed_rule_families=("structural.state_segment_link_x",),
)


state_segment_link_y_find_delta = ExerciseDefinition(
    id="state_segment_link_y_find_delta",
    title="State/segment y-link: solve dy from y start and y end",
    scenario_id="projectile_same_level",
    givens={
        state("y", "p0", 1): 12.0,
        state("y", "p2", 1): 5.0,
    },
    goal=segment("dy", "p0", "p2", 1),
    expected_value=-7.0,
    allowed_rule_families=("structural.state_segment_link_y",),
)


newton_x_find_force = ExerciseDefinition(
    id="newton_x_find_force",
    title="Newton x: solve net force from mass and acceleration",
    scenario_id="projectile_same_level",
    givens={
        body_constant("m", 1): 2.0,
        segment("ax", "p0", "p2", 1): 3.0,
    },
    goal=segment("fnx", "p0", "p2", 1),
    expected_value=6.0,
    allowed_rule_families=("dynamics.newton_x",),
)


free_flight_horizontal_force_balance_find_ax = ExerciseDefinition(
    id="free_flight_horizontal_force_balance_find_ax",
    title="Free flight horizontal force balance: derive ax from zero net force",
    scenario_id="projectile_same_level",
    givens={
        body_constant("m", 1): 2.0,
    },
    goal=segment("ax", "p0", "p2", 1),
    expected_value=0.0,
    allowed_rule_families=(
        "projectile.constraint_horizontal_force_balance",
        "dynamics.newton_x",
    ),
)


projectile_find_dx_via_horizontal_forces = ExerciseDefinition(
    id="projectile_find_dx_via_horizontal_forces",
    title="Projectile x motion: derive dx using horizontal force balance",
    scenario_id="projectile_same_level",
    givens={
        state("vm", "p0", 1): 20.0,
        state("th", "p0", 1): 30.0,
        body_constant("m", 1): 2.0,
        segment("dt", "p0", "p2", 1): 2.0,
    },
    goal=segment("dx", "p0", "p2", 1),
    expected_value=40.0 * math.cos(math.radians(30.0)),
    allowed_rule_families=(
        "projectile.decomposition_horizontal",
        "projectile.constraint_horizontal_force_balance",
        "dynamics.newton_x",
        "projectile.displacement_update_x",
    ),
)


newton_y_find_acceleration = ExerciseDefinition(
    id="newton_y_find_acceleration",
    title="Newton y: solve acceleration from net force and mass",
    scenario_id="projectile_same_level",
    givens={
        body_constant("m", 1): 2.0,
        segment("fny", "p0", "p2", 1): -20.0,
    },
    goal=segment("ay", "p0", "p2", 1),
    expected_value=-10.0,
    allowed_rule_families=("dynamics.newton_y",),
)


weight_y_find_force = ExerciseDefinition(
    id="weight_y_find_force",
    title="Weight y: solve weight from mass and gravity",
    scenario_id="projectile_same_level",
    givens={
        body_constant("m", 1): 2.0,
        gravity(): 10.0,
    },
    goal=segment("wy", "p0", "p2", 1),
    expected_value=-20.0,
    allowed_rule_families=("dynamics.weight_y",),
)


free_flight_force_balance_find_ay = ExerciseDefinition(
    id="free_flight_force_balance_find_ay",
    title="Free flight force balance: derive ay from weight and Newton y",
    scenario_id="projectile_same_level",
    givens={
        body_constant("m", 1): 2.0,
        gravity(): 10.0,
    },
    goal=segment("ay", "p0", "p2", 1),
    expected_value=-10.0,
    allowed_rule_families=(
        "dynamics.weight_y",
        "projectile.constraint_vertical_force_balance",
        "dynamics.newton_y",
    ),
)


same_level_projectile_find_impact_vy_via_forces = ExerciseDefinition(
    id="same_level_projectile_find_impact_vy_via_forces",
    title="Same-level projectile: find impact vy via weight and Newton y",
    scenario_id="projectile_same_level",
    givens={
        state("vm", "p0", 1): 20.0,
        state("th", "p0", 1): 30.0,
        body_constant("m", 1): 2.0,
        gravity(): 10.0,
    },
    goal=state("vy", "p2", 1),
    expected_value=-10.0,
    allowed_rule_families=(
        "projectile.decomposition_vertical_launch",
        "projectile.displacement_update_y",
        "projectile.velocity_update_y",
        "projectile.constraint_same_level",
        "dynamics.weight_y",
        "projectile.constraint_vertical_force_balance",
        "dynamics.newton_y",
    ),
)


# ── Harder exercises ──


projectile_find_range = ExerciseDefinition(
    id="projectile_find_range",
    title="Same-level projectile: find horizontal range (multi-step)",
    scenario_id="projectile_same_level",
    givens={
        state("vm", "p0", 1): 20.0,
        state("th", "p0", 1): 30.0,
        gravity(): 10.0,
    },
    goal=segment("dx", "p0", "p2", 1),
    # vx=20cos30=10√3, vy=10, dt=2*10/10=2, dx=10√3*2=20√3
    expected_value=20.0 * math.sqrt(3.0),
)


projectile_find_peak_speed_via_energy = ExerciseDefinition(
    id="projectile_find_peak_speed_via_energy",
    title="Same-level projectile: find speed at peak via energy conservation",
    scenario_id="projectile_same_level",
    givens={
        body_constant("m", 1): 2.0,
        state("vm", "p0", 1): 20.0,
        gravity(): 10.0,
        state("y", "p0", 1): 0.0,
        state("y", "p1", 1): 5.0,
    },
    goal=state("vm", "p1", 1),
    # ½mv0² + mgy0 = ½mv1² + mgy1 → 400 + 0 = v1² + 100 → v1=√300=10√3
    expected_value=10.0 * math.sqrt(3.0),
    allowed_rule_families=("energy.gravity_conservation",),
)
