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


def projectile_free_flight_constraints(
    start_phase: str = "p0",
    end_phase: str = "p1",
    body: int = 1,
) -> tuple[RuleVariant, ...]:
    """Generic free-flight segment constraints for one scoped interval."""

    g = gravity()
    fnx = segment("fnx", start_phase, end_phase, body)
    ax = segment("ax", start_phase, end_phase, body)
    ay = segment("ay", start_phase, end_phase, body)
    fny = segment("fny", start_phase, end_phase, body)
    wy = segment("wy", start_phase, end_phase, body)

    return (
        RuleVariant(
            id=f"proj_constraint_fnx_zero_{start_phase}_{end_phase}",
            family="projectile.constraint_horizontal_force_balance",
            needs=(),
            produces=fnx,
            formula_text=f"{fnx.render()} = 0",
            compute_fn=lambda: 0.0,
        ),
        RuleVariant(
            id=f"proj_constraint_ax_free_flight_{start_phase}_{end_phase}",
            family="projectile.constraint_horizontal_free_flight",
            needs=(),
            produces=ax,
            formula_text=f"{ax.render()} = 0",
            compute_fn=lambda: 0.0,
        ),
        RuleVariant(
            id=f"proj_constraint_ay_free_flight_{start_phase}_{end_phase}",
            family="projectile.constraint_vertical_free_flight",
            needs=(g,),
            produces=ay,
            formula_text=f"{ay.render()} = -g",
            compute_fn=lambda *, g: -g,
        ),
        RuleVariant(
            id=f"proj_constraint_fny_is_weight_{start_phase}_{end_phase}",
            family="projectile.constraint_vertical_force_balance",
            needs=(wy,),
            input_names=("wy",),
            produces=fny,
            formula_text=f"{fny.render()} = {wy.render()}",
            compute_fn=lambda *, wy: wy,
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


def horizontal_rough_surface_constraints(
    start_phase: str = "p0",
    end_phase: str = "p1",
    body: int = 1,
) -> tuple[RuleVariant, ...]:
    """Scenario facts for a rough horizontal surface dynamics slice."""

    w = segment("w", start_phase, end_phase, body)
    n = segment("n", start_phase, end_phase, body)
    f = segment("f", start_phase, end_phase, body)
    fx = segment("fx", start_phase, end_phase, body)
    fnx = segment("fnx", start_phase, end_phase, body)

    return (
        RuleVariant(
            id=f"rough_constraint_n_equals_w_{start_phase}_{end_phase}",
            family="rough_surface.constraint_normal_horizontal",
            needs=(w,),
            input_names=("w",),
            produces=n,
            formula_text=f"{n.render()} = {w.render()}",
            compute_fn=lambda *, w: w,
        ),
        RuleVariant(
            id=f"rough_constraint_w_equals_n_{start_phase}_{end_phase}",
            family="rough_surface.constraint_normal_horizontal",
            needs=(n,),
            input_names=("n",),
            produces=w,
            formula_text=f"{w.render()} = {n.render()}",
            compute_fn=lambda *, n: n,
        ),
        RuleVariant(
            id=f"rough_constraint_fnx_from_fx_minus_f_{start_phase}_{end_phase}",
            family="rough_surface.constraint_horizontal_net_force",
            needs=(fx, f),
            input_names=("fx", "f"),
            produces=fnx,
            formula_text=f"{fnx.render()} = {fx.render()} - {f.render()}",
            compute_fn=lambda *, fx, f: fx - f,
        ),
        RuleVariant(
            id=f"rough_constraint_fx_from_fnx_plus_f_{start_phase}_{end_phase}",
            family="rough_surface.constraint_horizontal_net_force",
            needs=(fnx, f),
            input_names=("fnx", "f"),
            produces=fx,
            formula_text=f"{fx.render()} = {fnx.render()} + {f.render()}",
            compute_fn=lambda *, fnx, f: fnx + f,
        ),
        RuleVariant(
            id=f"rough_constraint_f_from_fx_minus_fnx_{start_phase}_{end_phase}",
            family="rough_surface.constraint_horizontal_net_force",
            needs=(fx, fnx),
            input_names=("fx", "fnx"),
            produces=f,
            formula_text=f"{f.render()} = {fx.render()} - {fnx.render()}",
            compute_fn=lambda *, fx, fnx: fx - fnx,
        ),
    )


def collinear_applied_force_sum_constraints(
    start_phase: str = "p0",
    end_phase: str = "p1",
    body: int = 1,
    max_terms: int = 6,
) -> tuple[RuleVariant, ...]:
    """Compose signed collinear force terms f1,f2,... into the applied force fx."""

    fx = segment("fx", start_phase, end_phase, body)
    rules: list[RuleVariant] = []

    for count in range(2, max_terms + 1):
        terms = tuple(segment(f"f{i}", start_phase, end_phase, body) for i in range(1, count + 1))
        term_names = tuple(f"f{i}" for i in range(1, count + 1))

        rules.append(
            RuleVariant(
                id=f"collinear_force_sum_fx_from_{'_'.join(term_names)}_{start_phase}_{end_phase}",
                family="dynamics.collinear_force_sum_x",
                needs=terms,
                input_names=term_names,
                produces=fx,
                formula_text=f"{fx.render()} = " + " + ".join(term.render() for term in terms),
                compute_fn=lambda _term_names=term_names, **kwargs: sum(
                    kwargs[name] for name in _term_names
                ),
            )
        )

    return tuple(rules)


def horizontal_launch_constraints(body: int = 1) -> tuple[RuleVariant, ...]:
    """Scenario facts for a horizontal launch from height."""

    g = gravity()
    ax_p0_p1 = segment("ax", "p0", "p1", body)
    ay_p0_p1 = segment("ay", "p0", "p1", body)
    vx_p0 = state("vx", "p0", body)
    vx_p1 = state("vx", "p1", body)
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
            id="hlaunch_constraint_vx_constant_fwd_p0_p1",
            family="projectile.constraint_horizontal_free_flight",
            needs=(vx_p0,),
            input_names=("vx",),
            produces=vx_p1,
            formula_text="vx_p1 = vx_p0 (ax=0)",
            compute_fn=lambda *, vx: vx,
        ),
        RuleVariant(
            id="hlaunch_constraint_vx_constant_bwd_p0_p1",
            family="projectile.constraint_horizontal_free_flight",
            needs=(vx_p1,),
            input_names=("vx",),
            produces=vx_p0,
            formula_text="vx_p0 = vx_p1 (ax=0)",
            compute_fn=lambda *, vx: vx,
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


def kinematics_1d_no_friction_constraints(
    start_phase: str = "p0",
    end_phase: str = "p1",
    body: int = 1,
) -> tuple[RuleVariant, ...]:
    """No-friction bridge: net force equals applied force (fnx = fx)."""

    fx = segment("fx", start_phase, end_phase, body)
    fnx = segment("fnx", start_phase, end_phase, body)

    return (
        RuleVariant(
            id=f"kin1d_constraint_fnx_eq_fx_{start_phase}_{end_phase}",
            family="kinematics.constraint_net_equals_applied",
            needs=(fx,),
            input_names=("fx",),
            produces=fnx,
            formula_text=f"{fnx.render()} = {fx.render()}",
            compute_fn=lambda *, fx: fx,
        ),
        RuleVariant(
            id=f"kin1d_constraint_fx_eq_fnx_{start_phase}_{end_phase}",
            family="kinematics.constraint_net_equals_applied",
            needs=(fnx,),
            input_names=("fnx",),
            produces=fx,
            formula_text=f"{fx.render()} = {fnx.render()}",
            compute_fn=lambda *, fnx: fnx,
        ),
    )


def kinematics_1d_uniform_constraints(
    start_phase: str = "p0",
    end_phase: str = "p1",
    body: int = 1,
) -> tuple[RuleVariant, ...]:
    """Constraints for uniform motion: ax=0, velocity preserved."""

    ax = segment("ax", start_phase, end_phase, body)
    vx_start = state("vx", start_phase, body)
    vx_end = state("vx", end_phase, body)

    return (
        RuleVariant(
            id=f"uniform_constraint_ax_zero_{start_phase}_{end_phase}",
            family="kinematics.constraint_uniform_zero_accel",
            needs=(),
            produces=ax,
            formula_text=f"{ax.render()} = 0",
            compute_fn=lambda: 0.0,
        ),
        RuleVariant(
            id=f"uniform_constraint_vx_preserved_fwd_{start_phase}_{end_phase}",
            family="kinematics.constraint_uniform_velocity",
            needs=(vx_start,),
            input_names=("vx_start",),
            produces=vx_end,
            formula_text=f"{vx_end.render()} = {vx_start.render()}",
            compute_fn=lambda *, vx_start: vx_start,
        ),
        RuleVariant(
            id=f"uniform_constraint_vx_preserved_bwd_{start_phase}_{end_phase}",
            family="kinematics.constraint_uniform_velocity",
            needs=(vx_end,),
            input_names=("vx_end",),
            produces=vx_start,
            formula_text=f"{vx_start.render()} = {vx_end.render()}",
            compute_fn=lambda *, vx_end: vx_end,
        ),
    )


def free_fall_constraints(body: int = 1) -> tuple[RuleVariant, ...]:
    """Scenario facts for a pure free-fall from height to ground impact."""

    g = gravity()
    ay_p0_p1 = segment("ay", "p0", "p1", body)
    fny_p0_p1 = segment("fny", "p0", "p1", body)
    wy_p0_p1 = segment("wy", "p0", "p1", body)
    vy_p0 = state("vy", "p0", body)
    y_p1 = state("y", "p1", body)

    return (
        RuleVariant(
            id="ffall_constraint_ay_free_flight_p0_p1",
            family="projectile.constraint_vertical_free_flight",
            needs=(g,),
            produces=ay_p0_p1,
            formula_text="ay_p0_p1 = -g",
            compute_fn=lambda *, g: -g,
        ),
        RuleVariant(
            id="ffall_constraint_fny_is_weight_p0_p1",
            family="projectile.constraint_vertical_force_balance",
            needs=(wy_p0_p1,),
            input_names=("wy",),
            produces=fny_p0_p1,
            formula_text=f"{fny_p0_p1.render()} = {wy_p0_p1.render()}",
            compute_fn=lambda *, wy: wy,
        ),
        RuleVariant(
            id="ffall_constraint_vy0_zero_p0",
            family="projectile.constraint_free_fall_drop",
            needs=(),
            produces=vy_p0,
            formula_text="vy_p0 = 0",
            compute_fn=lambda: 0.0,
        ),
        RuleVariant(
            id="ffall_constraint_y_ground_p1",
            family="projectile.constraint_ground_impact_height",
            needs=(),
            produces=y_p1,
            formula_text="y_p1 = 0",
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
