"""Checkpoint/segment constraints for scoped physics scenarios."""

from __future__ import annotations

from prototype_v2.subject_modules.physics.domain.quantities import gravity, segment, state
from prototype_v2.subject_modules.physics.domain.rule_models import RuleVariant


def projectile_same_level_constraints(body: int = 1) -> tuple[RuleVariant, ...]:
    """Scenario facts for the first same-level projectile slice."""

    g = gravity()
    fnx_p0_p2 = segment("fnx", "p0", "p2", body)
    ax_p0_p2 = segment("ax", "p0", "p2", body)
    ay_p0_p2 = segment("ay", "p0", "p2", body)
    dy_p0_p2 = segment("dy", "p0", "p2", body)
    fny_p0_p2 = segment("fny", "p0", "p2", body)
    wy_p0_p2 = segment("wy", "p0", "p2", body)

    return (
        RuleVariant(
            id="proj_constraint_fnx_zero_p0_p2",
            family="projectile.constraint_horizontal_force_balance",
            needs=(),
            produces=fnx_p0_p2,
            formula_text="fnx_p0_p2 = 0",
            compute_fn=lambda: 0.0,
        ),
        RuleVariant(
            id="proj_constraint_ax_free_flight_p0_p2",
            family="projectile.constraint_horizontal_free_flight",
            needs=(),
            produces=ax_p0_p2,
            formula_text="ax_p0_p2 = 0",
            compute_fn=lambda: 0.0,
        ),
        RuleVariant(
            id="proj_constraint_ay_free_flight_p0_p2",
            family="projectile.constraint_vertical_free_flight",
            needs=(g,),
            produces=ay_p0_p2,
            formula_text="ay_p0_p2 = -g",
            compute_fn=lambda *, g: -g,
        ),
        RuleVariant(
            id="proj_constraint_fny_is_weight_p0_p2",
            family="projectile.constraint_vertical_force_balance",
            needs=(wy_p0_p2,),
            input_names=("wy",),
            produces=fny_p0_p2,
            formula_text=f"{fny_p0_p2.render()} = {wy_p0_p2.render()}",
            compute_fn=lambda *, wy: wy,
        ),
        RuleVariant(
            id="proj_constraint_same_level_dy_p0_p2",
            family="projectile.constraint_same_level",
            needs=(),
            produces=dy_p0_p2,
            formula_text="dy_p0_p2 = 0",
            compute_fn=lambda: 0.0,
        ),
    )


def vertical_throw_to_top_constraints(body: int = 1) -> tuple[RuleVariant, ...]:
    """Scenario facts for a pure vertical throw from launch to top."""

    g = gravity()
    ay_p0_p1 = segment("ay", "p0", "p1", body)
    fny_p0_p1 = segment("fny", "p0", "p1", body)
    wy_p0_p1 = segment("wy", "p0", "p1", body)
    vy_p1 = state("vy", "p1", body)
    vm_p1 = state("vm", "p1", body)

    return (
        RuleVariant(
            id="vert_constraint_ay_free_flight_p0_p1",
            family="projectile.constraint_vertical_free_flight",
            needs=(g,),
            produces=ay_p0_p1,
            formula_text="ay_p0_p1 = -g",
            compute_fn=lambda *, g: -g,
        ),
        RuleVariant(
            id="vert_constraint_fny_is_weight_p0_p1",
            family="projectile.constraint_vertical_force_balance",
            needs=(wy_p0_p1,),
            input_names=("wy",),
            produces=fny_p0_p1,
            formula_text=f"{fny_p0_p1.render()} = {wy_p0_p1.render()}",
            compute_fn=lambda *, wy: wy,
        ),
        RuleVariant(
            id="vert_constraint_top_vy_zero_p1",
            family="projectile.constraint_top_vertical_velocity",
            needs=(),
            produces=vy_p1,
            formula_text="vy_p1 = 0",
            compute_fn=lambda: 0.0,
        ),
        RuleVariant(
            id="vert_constraint_top_vm_zero_p1",
            family="projectile.constraint_top_speed_zero",
            needs=(),
            produces=vm_p1,
            formula_text="vm_p1 = 0",
            compute_fn=lambda: 0.0,
        ),
    )


def horizontal_rough_surface_constraints(body: int = 1) -> tuple[RuleVariant, ...]:
    """Scenario facts for a rough horizontal surface dynamics slice."""

    w_p0_p1 = segment("w", "p0", "p1", body)
    n_p0_p1 = segment("n", "p0", "p1", body)
    f_p0_p1 = segment("f", "p0", "p1", body)
    fx_p0_p1 = segment("fx", "p0", "p1", body)
    fnx_p0_p1 = segment("fnx", "p0", "p1", body)

    return (
        RuleVariant(
            id="rough_constraint_n_equals_w_p0_p1",
            family="rough_surface.constraint_normal_horizontal",
            needs=(w_p0_p1,),
            input_names=("w",),
            produces=n_p0_p1,
            formula_text=f"{n_p0_p1.render()} = {w_p0_p1.render()}",
            compute_fn=lambda *, w: w,
        ),
        RuleVariant(
            id="rough_constraint_w_equals_n_p0_p1",
            family="rough_surface.constraint_normal_horizontal",
            needs=(n_p0_p1,),
            input_names=("n",),
            produces=w_p0_p1,
            formula_text=f"{w_p0_p1.render()} = {n_p0_p1.render()}",
            compute_fn=lambda *, n: n,
        ),
        RuleVariant(
            id="rough_constraint_fnx_from_fx_minus_f_p0_p1",
            family="rough_surface.constraint_horizontal_net_force",
            needs=(fx_p0_p1, f_p0_p1),
            input_names=("fx", "f"),
            produces=fnx_p0_p1,
            formula_text=f"{fnx_p0_p1.render()} = {fx_p0_p1.render()} - {f_p0_p1.render()}",
            compute_fn=lambda *, fx, f: fx - f,
        ),
        RuleVariant(
            id="rough_constraint_fx_from_fnx_plus_f_p0_p1",
            family="rough_surface.constraint_horizontal_net_force",
            needs=(fnx_p0_p1, f_p0_p1),
            input_names=("fnx", "f"),
            produces=fx_p0_p1,
            formula_text=f"{fx_p0_p1.render()} = {fnx_p0_p1.render()} + {f_p0_p1.render()}",
            compute_fn=lambda *, fnx, f: fnx + f,
        ),
        RuleVariant(
            id="rough_constraint_f_from_fx_minus_fnx_p0_p1",
            family="rough_surface.constraint_horizontal_net_force",
            needs=(fx_p0_p1, fnx_p0_p1),
            input_names=("fx", "fnx"),
            produces=f_p0_p1,
            formula_text=f"{f_p0_p1.render()} = {fx_p0_p1.render()} - {fnx_p0_p1.render()}",
            compute_fn=lambda *, fx, fnx: fx - fnx,
        ),
    )


def horizontal_launch_constraints(body: int = 1) -> tuple[RuleVariant, ...]:
    """Scenario facts for a horizontal launch from height."""

    g = gravity()
    ax_p0_p1 = segment("ax", "p0", "p1", body)
    ay_p0_p1 = segment("ay", "p0", "p1", body)
    vx_p0 = state("vx", "p0", body)
    vy_p0 = state("vy", "p0", body)
    y_p1 = state("y", "p1", body)

    return (
        RuleVariant(
            id="hlaunch_constraint_ax_zero_p0_p1",
            family="projectile.constraint_horizontal_free_flight",
            needs=(),
            produces=ax_p0_p1,
            formula_text="ax_p0_p1 = 0",
            compute_fn=lambda: 0.0,
        ),
        RuleVariant(
            id="hlaunch_constraint_ay_free_flight_p0_p1",
            family="projectile.constraint_vertical_free_flight",
            needs=(g,),
            produces=ay_p0_p1,
            formula_text="ay_p0_p1 = -g",
            compute_fn=lambda *, g: -g,
        ),
        RuleVariant(
            id="hlaunch_constraint_vy0_zero_p0",
            family="projectile.constraint_horizontal_launch",
            needs=(),
            produces=vy_p0,
            formula_text="vy_p0 = 0",
            compute_fn=lambda: 0.0,
        ),
        RuleVariant(
            id="hlaunch_constraint_y_ground_p1",
            family="projectile.constraint_ground_impact_height",
            needs=(),
            produces=y_p1,
            formula_text="y_p1 = 0",
            compute_fn=lambda: 0.0,
        ),
    )


def oblique_at_time_constraints(body: int = 1) -> tuple[RuleVariant, ...]:
    """Scenario facts for oblique motion evaluated at a given time."""

    g = gravity()
    fnx_p0_p1 = segment("fnx", "p0", "p1", body)
    ax_p0_p1 = segment("ax", "p0", "p1", body)
    ay_p0_p1 = segment("ay", "p0", "p1", body)
    fny_p0_p1 = segment("fny", "p0", "p1", body)
    wy_p0_p1 = segment("wy", "p0", "p1", body)

    return (
        RuleVariant(
            id="oblique_time_constraint_fnx_zero_p0_p1",
            family="projectile.constraint_horizontal_force_balance",
            needs=(),
            produces=fnx_p0_p1,
            formula_text="fnx_p0_p1 = 0",
            compute_fn=lambda: 0.0,
        ),
        RuleVariant(
            id="oblique_time_constraint_ax_zero_p0_p1",
            family="projectile.constraint_horizontal_free_flight",
            needs=(),
            produces=ax_p0_p1,
            formula_text="ax_p0_p1 = 0",
            compute_fn=lambda: 0.0,
        ),
        RuleVariant(
            id="oblique_time_constraint_ay_free_flight_p0_p1",
            family="projectile.constraint_vertical_free_flight",
            needs=(g,),
            produces=ay_p0_p1,
            formula_text="ay_p0_p1 = -g",
            compute_fn=lambda *, g: -g,
        ),
        RuleVariant(
            id="oblique_time_constraint_fny_is_weight_p0_p1",
            family="projectile.constraint_vertical_force_balance",
            needs=(wy_p0_p1,),
            input_names=("wy",),
            produces=fny_p0_p1,
            formula_text=f"{fny_p0_p1.render()} = {wy_p0_p1.render()}",
            compute_fn=lambda *, wy: wy,
        ),
    )


def oblique_launch_constraints(body: int = 1) -> tuple[RuleVariant, ...]:
    """Scenario facts for the first oblique-launch slice."""

    g = gravity()
    ax_p0_p1 = segment("ax", "p0", "p1", body)
    ax_p0_p2 = segment("ax", "p0", "p2", body)
    ay_p0_p1 = segment("ay", "p0", "p1", body)
    ay_p0_p2 = segment("ay", "p0", "p2", body)
    vy_p1 = state("vy", "p1", body)

    return (
        RuleVariant(
            id="oblique_constraint_ax_zero_p0_p1",
            family="projectile.constraint_horizontal_free_flight",
            needs=(),
            produces=ax_p0_p1,
            formula_text="ax_p0_p1 = 0",
            compute_fn=lambda: 0.0,
        ),
        RuleVariant(
            id="oblique_constraint_ax_zero_p0_p2",
            family="projectile.constraint_horizontal_free_flight",
            needs=(),
            produces=ax_p0_p2,
            formula_text="ax_p0_p2 = 0",
            compute_fn=lambda: 0.0,
        ),
        RuleVariant(
            id="oblique_constraint_ay_free_flight_p0_p1",
            family="projectile.constraint_vertical_free_flight",
            needs=(g,),
            produces=ay_p0_p1,
            formula_text="ay_p0_p1 = -g",
            compute_fn=lambda *, g: -g,
        ),
        RuleVariant(
            id="oblique_constraint_ay_free_flight_p0_p2",
            family="projectile.constraint_vertical_free_flight",
            needs=(g,),
            produces=ay_p0_p2,
            formula_text="ay_p0_p2 = -g",
            compute_fn=lambda *, g: -g,
        ),
        RuleVariant(
            id="oblique_constraint_top_vy_zero_p1",
            family="projectile.constraint_top_vertical_velocity",
            needs=(),
            produces=vy_p1,
            formula_text="vy_p1 = 0",
            compute_fn=lambda: 0.0,
        ),
    )


def oblique_lower_landing_constraints(body: int = 1) -> tuple[RuleVariant, ...]:
    """Scenario facts for the first lower-landing oblique slice."""

    g = gravity()
    fnx_p0_p1 = segment("fnx", "p0", "p1", body)
    ax_p0_p1 = segment("ax", "p0", "p1", body)
    ay_p0_p1 = segment("ay", "p0", "p1", body)
    fny_p0_p1 = segment("fny", "p0", "p1", body)
    wy_p0_p1 = segment("wy", "p0", "p1", body)
    y_p1 = state("y", "p1", body)

    return (
        RuleVariant(
            id="lower_constraint_fnx_zero_p0_p1",
            family="projectile.constraint_horizontal_force_balance",
            needs=(),
            produces=fnx_p0_p1,
            formula_text="fnx_p0_p1 = 0",
            compute_fn=lambda: 0.0,
        ),
        RuleVariant(
            id="lower_constraint_ax_zero_p0_p1",
            family="projectile.constraint_horizontal_free_flight",
            needs=(),
            produces=ax_p0_p1,
            formula_text="ax_p0_p1 = 0",
            compute_fn=lambda: 0.0,
        ),
        RuleVariant(
            id="lower_constraint_ay_free_flight_p0_p1",
            family="projectile.constraint_vertical_free_flight",
            needs=(g,),
            produces=ay_p0_p1,
            formula_text="ay_p0_p1 = -g",
            compute_fn=lambda *, g: -g,
        ),
        RuleVariant(
            id="lower_constraint_fny_is_weight_p0_p1",
            family="projectile.constraint_vertical_force_balance",
            needs=(wy_p0_p1,),
            input_names=("wy",),
            produces=fny_p0_p1,
            formula_text=f"{fny_p0_p1.render()} = {wy_p0_p1.render()}",
            compute_fn=lambda *, wy: wy,
        ),
        RuleVariant(
            id="lower_constraint_y_ground_p1",
            family="projectile.constraint_ground_impact_height",
            needs=(),
            produces=y_p1,
            formula_text="y_p1 = 0",
            compute_fn=lambda: 0.0,
        ),
    )
