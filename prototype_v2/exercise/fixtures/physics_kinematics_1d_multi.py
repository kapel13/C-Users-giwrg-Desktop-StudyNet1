"""Multi-phase constant acceleration exercise fixtures."""

from __future__ import annotations

from prototype_v2.exercise.domain.exercise import ExerciseDefinition
from prototype_v2.subject_modules.physics.domain.quantities import segment, state

constant_accel_find_v0 = ExerciseDefinition(
    id="constant_accel_find_v0",
    title="Constant acceleration: find initial velocity from two time points",
    scenario_id="kinematics_1d_const_accel_multi",
    givens={
        segment("dt", "p0", "p1", 1): 5.0,
        state("vx", "p1", 1): 15.0,
        segment("dt", "p1", "p2", 1): 5.0,
        state("vx", "p2", 1): 25.0,
    },
    goal=state("vx", "p0", 1),
    expected_value=5.0,
    segment_rule_families={
        "p0:p1": (
            "kinematics.velocity_x",
            "kinematics.displacement_x",
            "kinematics.v_squared_x",
            "kinematics.avg_velocity_x",
            "kinematics.constant_acceleration_link_x",
            "structural.state_segment_link_x",
            "dynamics.newton_x",
            "dynamics.weight_magnitude",
            "kinematics.constraint_net_equals_applied",
        ),
        "p1:p2": (
            "kinematics.velocity_x",
            "kinematics.displacement_x",
            "kinematics.v_squared_x",
            "kinematics.avg_velocity_x",
            "kinematics.constant_acceleration_link_x",
            "structural.state_segment_link_x",
            "dynamics.newton_x",
            "dynamics.weight_magnitude",
            "kinematics.constraint_net_equals_applied",
        ),
    },
)
