"""General reusable physics laws for the scoped solver."""

from __future__ import annotations

import math

from prototype_v2.subject_modules.physics.domain.quantities import body_constant, gravity, segment, state
from prototype_v2.subject_modules.physics.domain.rule_models import RuleVariant


def _solve_forward_time(*, disp: float, vel: float, acc: float) -> float:
    """Return the forward-in-time root for constant-acceleration displacement."""

    if abs(acc) < 1e-12:
        return disp / vel

    discriminant = vel * vel + 2.0 * acc * disp
    sqrt_disc = math.sqrt(discriminant)
    candidates = (
        (-vel + sqrt_disc) / acc,
        (-vel - sqrt_disc) / acc,
    )
    non_negative = [candidate for candidate in candidates if candidate >= -1e-12]
    if not non_negative:
        raise ValueError("no forward time root for displacement update")

    positive = [candidate for candidate in non_negative if candidate > 1e-12]
    return max(positive) if positive else max(non_negative)


def _safe_div(numerator: float, denominator: float) -> float:
    """Division helper with a small zero guard for deterministic rules."""

    if abs(denominator) < 1e-12:
        raise ValueError("division by zero")
    return numerator / denominator


def _solve_time_from_velocity(*, vel_end: float, vel_start: float, acc: float) -> float:
    """Solve one constant-acceleration velocity update for forward time."""

    if abs(acc) < 1e-12:
        raise ValueError("cannot solve time from velocity update when acceleration is zero")

    time_value = (vel_end - vel_start) / acc
    if time_value < -1e-12:
        raise ValueError("velocity update produced a negative time")
    return 0.0 if abs(time_value) <= 1e-12 else time_value


def projectile_vertical_motion_laws(
    start_phase: str,
    end_phase: str,
    body: int = 1,
) -> tuple[RuleVariant, ...]:
    """Reusable vertical-motion laws for one projectile phase pair."""

    vy_start = state("vy", start_phase, body)
    vy_end = state("vy", end_phase, body)
    ay = segment("ay", start_phase, end_phase, body)
    dt = segment("dt", start_phase, end_phase, body)
    dy = segment("dy", start_phase, end_phase, body)

    return (
        RuleVariant(
            id=f"proj_vel_update_y_{start_phase}_{end_phase}",
            family="projectile.velocity_update_y",
            needs=(vy_start, ay, dt),
            input_names=("vy", "ay", "dt"),
            produces=vy_end,
            formula_text=f"{vy_end.render()} = {vy_start.render()} + {ay.render()}*{dt.render()}",
            compute_fn=lambda *, vy, ay, dt: vy + ay * dt,
        ),
        RuleVariant(
            id=f"proj_vel_update_y_solve_vy_start_{start_phase}_{end_phase}",
            family="projectile.velocity_update_y",
            needs=(vy_end, ay, dt),
            input_names=("vy_end", "ay", "dt"),
            produces=vy_start,
            formula_text=f"{vy_start.render()} = {vy_end.render()} - {ay.render()}*{dt.render()}",
            compute_fn=lambda *, vy_end, ay, dt: vy_end - ay * dt,
        ),
        RuleVariant(
            id=f"proj_vel_update_y_solve_ay_{start_phase}_{end_phase}",
            family="projectile.velocity_update_y",
            needs=(vy_start, vy_end, dt),
            input_names=("vy_start", "vy_end", "dt"),
            produces=ay,
            formula_text=f"{ay.render()} = ({vy_end.render()} - {vy_start.render()}) / {dt.render()}",
            compute_fn=lambda *, vy_start, vy_end, dt: _safe_div(vy_end - vy_start, dt),
        ),
        RuleVariant(
            id=f"proj_vel_update_y_solve_dt_{start_phase}_{end_phase}",
            family="projectile.velocity_update_y",
            needs=(vy_start, vy_end, ay),
            input_names=("vy_start", "vy_end", "ay"),
            produces=dt,
            formula_text=f"{dt.render()} = ({vy_end.render()} - {vy_start.render()}) / {ay.render()}",
            compute_fn=lambda *, vy_start, vy_end, ay: _solve_time_from_velocity(
                vel_end=vy_end,
                vel_start=vy_start,
                acc=ay,
            ),
        ),
        RuleVariant(
            id=f"proj_disp_update_y_{start_phase}_{end_phase}",
            family="projectile.displacement_update_y",
            needs=(vy_start, ay, dt),
            input_names=("vy", "ay", "dt"),
            produces=dy,
            formula_text=f"{dy.render()} = {vy_start.render()}*{dt.render()} + 0.5*{ay.render()}*{dt.render()}^2",
            compute_fn=lambda *, vy, ay, dt: vy * dt + 0.5 * ay * dt * dt,
        ),
        RuleVariant(
            id=f"proj_disp_update_y_solve_vy_start_{start_phase}_{end_phase}",
            family="projectile.displacement_update_y",
            needs=(dy, ay, dt),
            input_names=("dy", "ay", "dt"),
            produces=vy_start,
            formula_text=f"{vy_start.render()} = ({dy.render()} - 0.5*{ay.render()}*{dt.render()}^2) / {dt.render()}",
            compute_fn=lambda *, dy, ay, dt: _safe_div(dy - 0.5 * ay * dt * dt, dt),
        ),
        RuleVariant(
            id=f"proj_disp_update_y_solve_dt_{start_phase}_{end_phase}",
            family="projectile.displacement_update_y",
            needs=(dy, vy_start, ay),
            input_names=("dy", "vy", "ay"),
            produces=dt,
            formula_text=f"{dt.render()} = solve({dy.render()} = {vy_start.render()}*t + 0.5*{ay.render()}*t^2)",
            compute_fn=lambda *, dy, vy, ay: _solve_forward_time(disp=dy, vel=vy, acc=ay),
        ),
    )


def projectile_horizontal_motion_laws(
    start_phase: str,
    end_phase: str,
    body: int = 1,
) -> tuple[RuleVariant, ...]:
    """Reusable horizontal projectile laws for one phase pair."""

    vx_start = state("vx", start_phase, body)
    ax = segment("ax", start_phase, end_phase, body)
    dt = segment("dt", start_phase, end_phase, body)
    dx = segment("dx", start_phase, end_phase, body)
    vx_end = state("vx", end_phase, body)

    return (
        RuleVariant(
            id=f"proj_vel_update_x_{start_phase}_{end_phase}",
            family="projectile.velocity_update_x",
            needs=(vx_start, ax, dt),
            produces=vx_end,
            formula_text=f"{vx_end.render()} = {vx_start.render()} + {ax.render()}*{dt.render()}",
            compute_fn=lambda *, vx, ax, dt: vx + ax * dt,
        ),
        RuleVariant(
            id=f"proj_disp_update_x_{start_phase}_{end_phase}",
            family="projectile.displacement_update_x",
            needs=(vx_start, ax, dt),
            produces=dx,
            formula_text=f"{dx.render()} = {vx_start.render()}*{dt.render()} + 0.5*{ax.render()}*{dt.render()}^2",
            compute_fn=lambda *, vx, ax, dt: vx * dt + 0.5 * ax * dt * dt,
        ),
    )


def projectile_launch_decomposition_rules(
    phase: str = "p0",
    body: int = 1,
) -> tuple[RuleVariant, ...]:
    """Launch decomposition rules for one phase's speed/angle state."""

    vm = state("vm", phase, body)
    th = state("th", phase, body)
    vx = state("vx", phase, body)
    vy = state("vy", phase, body)

    return (
        RuleVariant(
            id=f"proj_decomp_x_{phase}",
            family="projectile.decomposition_horizontal",
            needs=(vm, th),
            produces=vx,
            formula_text=f"{vx.render()} = {vm.render()}*cos({th.render()})",
            compute_fn=lambda *, vm, th: vm * math.cos(math.radians(th)),
        ),
        RuleVariant(
            id=f"proj_decomp_y_{phase}",
            family="projectile.decomposition_vertical_launch",
            needs=(vm, th),
            produces=vy,
            formula_text=f"{vy.render()} = {vm.render()}*sin({th.render()})",
            compute_fn=lambda *, vm, th: vm * math.sin(math.radians(th)),
        ),
    )


def projectile_magnitude_composition_rules(
    phase: str,
    body: int = 1,
) -> tuple[RuleVariant, ...]:
    """Magnitude composition rule for one phase velocity state."""

    vx = state("vx", phase, body)
    vy = state("vy", phase, body)
    vm = state("vm", phase, body)

    return (
        RuleVariant(
            id=f"proj_vmag_comp_{phase}",
            family="projectile.magnitude_composition",
            needs=(vx, vy),
            produces=vm,
            formula_text=f"{vm.render()} = sqrt({vx.render()}^2 + {vy.render()}^2)",
            compute_fn=lambda *, vx, vy: math.sqrt(vx * vx + vy * vy),
        ),
    )


def projectile_inverse_magnitude_vy_rules(
    phase: str,
    body: int = 1,
) -> tuple[RuleVariant, ...]:
    """Solve |vy| from vm and vx: |vy| = sqrt(vm^2 - vx^2)."""

    vm = state("vm", phase, body)
    vx = state("vx", phase, body)
    vy = state("vy", phase, body)

    def _compute(*, vm: float, vx: float) -> float:
        disc = vm * vm - vx * vx
        if disc < -1e-12:
            raise ValueError("vm^2 < vx^2: cannot extract |vy| from magnitude")
        return math.sqrt(max(0.0, disc))

    return (
        RuleVariant(
            id=f"proj_inv_mag_vy_{phase}",
            family="projectile.inverse_magnitude_vy",
            needs=(vm, vx),
            produces=vy,
            formula_text=f"|{vy.render()}| = sqrt({vm.render()}^2 - {vx.render()}^2)",
            compute_fn=_compute,
        ),
    )


def projectile_inverse_magnitude_vy_downward_rules(
    phase: str,
    body: int = 1,
) -> tuple[RuleVariant, ...]:
    """Solve descending vy from vm and vx: vy = -sqrt(vm^2 - vx^2)."""

    vm = state("vm", phase, body)
    vx = state("vx", phase, body)
    vy = state("vy", phase, body)

    def _compute(*, vm: float, vx: float) -> float:
        disc = vm * vm - vx * vx
        if disc < -1e-12:
            raise ValueError("vm^2 < vx^2: cannot extract descending vy from magnitude")
        return -math.sqrt(max(0.0, disc))

    return (
        RuleVariant(
            id=f"proj_inv_mag_vy_down_{phase}",
            family="projectile.inverse_magnitude_vy_downward",
            needs=(vm, vx),
            produces=vy,
            formula_text=f"{vy.render()} = -sqrt({vm.render()}^2 - {vx.render()}^2)",
            compute_fn=_compute,
        ),
    )


def projectile_inverse_magnitude_vx_rules(
    phase: str,
    body: int = 1,
) -> tuple[RuleVariant, ...]:
    """Solve |vx| from vm and vy: |vx| = sqrt(vm^2 - vy^2)."""

    vm = state("vm", phase, body)
    vy = state("vy", phase, body)
    vx = state("vx", phase, body)

    def _compute(*, vm: float, vy: float) -> float:
        disc = vm * vm - vy * vy
        if disc < -1e-12:
            raise ValueError("vm^2 < vy^2: cannot extract |vx| from magnitude")
        return math.sqrt(max(0.0, disc))

    return (
        RuleVariant(
            id=f"proj_inv_mag_vx_{phase}",
            family="projectile.inverse_magnitude_vx",
            needs=(vm, vy),
            produces=vx,
            formula_text=f"|{vx.render()}| = sqrt({vm.render()}^2 - {vy.render()}^2)",
            compute_fn=_compute,
        ),
    )


def projectile_angle_from_components_rules(
    phase: str,
    body: int = 1,
) -> tuple[RuleVariant, ...]:
    """Recover the acute angle between the velocity vector and the ground."""

    vx = state("vx", phase, body)
    vy = state("vy", phase, body)
    th = state("th", phase, body)

    def _compute_angle(*, vx: float, vy: float) -> float:
        if abs(vx) < 1e-12 and abs(vy) < 1e-12:
            raise ValueError("angle is undefined for zero velocity")
        return math.degrees(math.atan2(abs(vy), abs(vx)))

    return (
        RuleVariant(
            id=f"proj_angle_from_components_{phase}",
            family="projectile.angle_from_components",
            needs=(vx, vy),
            produces=th,
            formula_text=f"{th.render()} = atan2(abs({vy.render()}), abs({vx.render()}))",
            compute_fn=_compute_angle,
        ),
    )


def projectile_same_level_core_laws(body: int = 1) -> tuple[RuleVariant, ...]:
    """Core reusable laws for the first projectile slice."""
    return projectile_launch_pair_laws("p2", body) + projectile_vertical_motion_laws("p0", "p2", body)


def projectile_launch_pair_laws(end_phase: str, body: int = 1) -> tuple[RuleVariant, ...]:
    """Reusable launch decomposition and x/vmag laws for one projectile end phase."""

    return (
        projectile_launch_decomposition_rules("p0", body)
        + projectile_horizontal_motion_laws("p0", end_phase, body)
        + projectile_magnitude_composition_rules(end_phase, body)
        + projectile_angle_from_components_rules(end_phase, body)
        + projectile_inverse_magnitude_vy_rules(end_phase, body)
        + projectile_inverse_magnitude_vy_downward_rules(end_phase, body)
        + projectile_inverse_magnitude_vx_rules(end_phase, body)
    )


def projectile_launch_core_laws(body: int = 1) -> tuple[RuleVariant, ...]:
    """Backward-compatible launch decomposition and x/vmag laws for p0->p2 slices."""

    return projectile_launch_pair_laws("p2", body)


def vertical_throw_to_top_core_laws(body: int = 1) -> tuple[RuleVariant, ...]:
    """Core laws for the vertical-throw-to-top slice."""

    return projectile_vertical_motion_laws("p0", "p1", body)


def kinematics_1d_const_accel_core_laws(
    start_phase: str = "p0",
    end_phase: str = "p1",
    body: int = 1,
) -> tuple[RuleVariant, ...]:
    """General 1D constant-acceleration x-axis laws for one segment."""

    vx_start = state("vx", start_phase, body)
    vx_end = state("vx", end_phase, body)
    ax = segment("ax", start_phase, end_phase, body)
    dt = segment("dt", start_phase, end_phase, body)
    dx = segment("dx", start_phase, end_phase, body)

    return (
        RuleVariant(
            id=f"kin_vel_x_solve_vx_{end_phase}_{start_phase}_{end_phase}",
            family="kinematics.velocity_x",
            needs=(vx_start, ax, dt),
            input_names=("vx_start", "ax", "dt"),
            produces=vx_end,
            formula_text=f"{vx_end.render()} = {vx_start.render()} + {ax.render()}*{dt.render()}",
            compute_fn=lambda *, vx_start, ax, dt: vx_start + ax * dt,
        ),
        RuleVariant(
            id=f"kin_vel_x_solve_vx_{start_phase}_{start_phase}_{end_phase}",
            family="kinematics.velocity_x",
            needs=(vx_end, ax, dt),
            input_names=("vx_end", "ax", "dt"),
            produces=vx_start,
            formula_text=f"{vx_start.render()} = {vx_end.render()} - {ax.render()}*{dt.render()}",
            compute_fn=lambda *, vx_end, ax, dt: vx_end - ax * dt,
        ),
        RuleVariant(
            id=f"kin_vel_x_solve_ax_{start_phase}_{end_phase}",
            family="kinematics.velocity_x",
            needs=(vx_start, vx_end, dt),
            input_names=("vx_start", "vx_end", "dt"),
            produces=ax,
            formula_text=f"{ax.render()} = ({vx_end.render()} - {vx_start.render()}) / {dt.render()}",
            compute_fn=lambda *, vx_start, vx_end, dt: _safe_div(vx_end - vx_start, dt),
        ),
        RuleVariant(
            id=f"kin_vel_x_solve_dt_{start_phase}_{end_phase}",
            family="kinematics.velocity_x",
            needs=(vx_start, vx_end, ax),
            input_names=("vx_start", "vx_end", "ax"),
            produces=dt,
            formula_text=f"{dt.render()} = ({vx_end.render()} - {vx_start.render()}) / {ax.render()}",
            compute_fn=lambda *, vx_start, vx_end, ax: _safe_div(vx_end - vx_start, ax),
        ),
        RuleVariant(
            id=f"kin_disp_x_solve_dx_{start_phase}_{end_phase}",
            family="kinematics.displacement_x",
            needs=(vx_start, ax, dt),
            input_names=("vx_start", "ax", "dt"),
            produces=dx,
            formula_text=f"{dx.render()} = {vx_start.render()}*{dt.render()} + 0.5*{ax.render()}*{dt.render()}^2",
            compute_fn=lambda *, vx_start, ax, dt: vx_start * dt + 0.5 * ax * dt * dt,
        ),
        RuleVariant(
            id=f"kin_disp_x_solve_vx_{start_phase}_{start_phase}_{end_phase}",
            family="kinematics.displacement_x",
            needs=(dx, ax, dt),
            input_names=("dx", "ax", "dt"),
            produces=vx_start,
            formula_text=f"{vx_start.render()} = ({dx.render()} - 0.5*{ax.render()}*{dt.render()}^2) / {dt.render()}",
            compute_fn=lambda *, dx, ax, dt: _safe_div(dx - 0.5 * ax * dt * dt, dt),
        ),
        RuleVariant(
            id=f"kin_disp_x_solve_ax_{start_phase}_{end_phase}",
            family="kinematics.displacement_x",
            needs=(dx, vx_start, dt),
            input_names=("dx", "vx_start", "dt"),
            produces=ax,
            formula_text=f"{ax.render()} = 2*({dx.render()} - {vx_start.render()}*{dt.render()}) / {dt.render()}^2",
            compute_fn=lambda *, dx, vx_start, dt: _safe_div(2.0 * (dx - vx_start * dt), dt * dt),
        ),
        RuleVariant(
            id=f"kin_disp_x_solve_dt_{start_phase}_{end_phase}",
            family="kinematics.displacement_x",
            needs=(dx, vx_start, ax),
            input_names=("dx", "vx_start", "ax"),
            produces=dt,
            formula_text=f"{dt.render()} = solve({dx.render()} = {vx_start.render()}*t + 0.5*{ax.render()}*t^2)",
            compute_fn=lambda *, dx, vx_start, ax: _solve_forward_time(
                disp=dx,
                vel=vx_start,
                acc=ax,
            ),
        ),
        RuleVariant(
            id=f"kin_vsq_x_solve_ax_{start_phase}_{end_phase}",
            family="kinematics.v_squared_x",
            needs=(vx_start, vx_end, dx),
            input_names=("vx_start", "vx_end", "dx"),
            produces=ax,
            formula_text=f"{ax.render()} = ({vx_end.render()}^2 - {vx_start.render()}^2) / (2*{dx.render()})",
            compute_fn=lambda *, vx_start, vx_end, dx: _safe_div(
                vx_end * vx_end - vx_start * vx_start,
                2.0 * dx,
            ),
        ),
        RuleVariant(
            id=f"kin_vsq_x_solve_dx_{start_phase}_{end_phase}",
            family="kinematics.v_squared_x",
            needs=(vx_start, vx_end, ax),
            input_names=("vx_start", "vx_end", "ax"),
            produces=dx,
            formula_text=f"{dx.render()} = ({vx_end.render()}^2 - {vx_start.render()}^2) / (2*{ax.render()})",
            compute_fn=lambda *, vx_start, vx_end, ax: _safe_div(
                vx_end * vx_end - vx_start * vx_start,
                2.0 * ax,
            ),
        ),
        RuleVariant(
            id=f"kin_avg_x_solve_dx_{start_phase}_{end_phase}",
            family="kinematics.avg_velocity_x",
            needs=(vx_start, vx_end, dt),
            input_names=("vx_start", "vx_end", "dt"),
            produces=dx,
            formula_text=f"{dx.render()} = (({vx_start.render()} + {vx_end.render()}) / 2) * {dt.render()}",
            compute_fn=lambda *, vx_start, vx_end, dt: ((vx_start + vx_end) / 2.0) * dt,
        ),
        RuleVariant(
            id=f"kin_avg_x_solve_vx_{start_phase}_{start_phase}_{end_phase}",
            family="kinematics.avg_velocity_x",
            needs=(dx, vx_end, dt),
            input_names=("dx", "vx_end", "dt"),
            produces=vx_start,
            formula_text=f"{vx_start.render()} = 2*{dx.render()}/{dt.render()} - {vx_end.render()}",
            compute_fn=lambda *, dx, vx_end, dt: _safe_div(2.0 * dx, dt) - vx_end,
        ),
        RuleVariant(
            id=f"kin_avg_x_solve_vx_{end_phase}_{start_phase}_{end_phase}",
            family="kinematics.avg_velocity_x",
            needs=(dx, vx_start, dt),
            input_names=("dx", "vx_start", "dt"),
            produces=vx_end,
            formula_text=f"{vx_end.render()} = 2*{dx.render()}/{dt.render()} - {vx_start.render()}",
            compute_fn=lambda *, dx, vx_start, dt: _safe_div(2.0 * dx, dt) - vx_start,
        ),
        RuleVariant(
            id=f"kin_avg_x_solve_dt_{start_phase}_{end_phase}",
            family="kinematics.avg_velocity_x",
            needs=(dx, vx_start, vx_end),
            input_names=("dx", "vx_start", "vx_end"),
            produces=dt,
            formula_text=f"{dt.render()} = 2*{dx.render()} / ({vx_start.render()} + {vx_end.render()})",
            compute_fn=lambda *, dx, vx_start, vx_end: _safe_div(2.0 * dx, vx_start + vx_end),
        ),
    )


def kinematics_1d_uniform_core_laws(
    start_phase: str = "p0",
    end_phase: str = "p1",
    body: int = 1,
) -> tuple[RuleVariant, ...]:
    """Uniform-motion law: dx = v * t (a=0 special case)."""

    vx_start = state("vx", start_phase, body)
    dt = segment("dt", start_phase, end_phase, body)
    dx = segment("dx", start_phase, end_phase, body)

    return (
        RuleVariant(
            id=f"kin_uniform_solve_dx_{start_phase}_{end_phase}",
            family="kinematics.uniform_dx",
            needs=(vx_start, dt),
            input_names=("vx", "dt"),
            produces=dx,
            formula_text=f"{dx.render()} = {vx_start.render()} * {dt.render()}",
            compute_fn=lambda *, vx, dt: vx * dt,
        ),
        RuleVariant(
            id=f"kin_uniform_solve_vx_{start_phase}_{end_phase}",
            family="kinematics.uniform_dx",
            needs=(dx, dt),
            input_names=("dx", "dt"),
            produces=vx_start,
            formula_text=f"{vx_start.render()} = {dx.render()} / {dt.render()}",
            compute_fn=lambda *, dx, dt: _safe_div(dx, dt),
        ),
        RuleVariant(
            id=f"kin_uniform_solve_dt_{start_phase}_{end_phase}",
            family="kinematics.uniform_dx",
            needs=(dx, vx_start),
            input_names=("dx", "vx"),
            produces=dt,
            formula_text=f"{dt.render()} = {dx.render()} / {vx_start.render()}",
            compute_fn=lambda *, dx, vx: _safe_div(dx, vx),
        ),
    )


def mean_velocity_x_laws(
    phases: tuple[str, ...],
    body: int = 1,
) -> tuple[RuleVariant, ...]:
    """Average x-velocity over a span: v_mean = dx / dt."""

    rules: list[RuleVariant] = []

    for start_index in range(len(phases) - 1):
        for end_index in range(start_index + 1, len(phases)):
            start_phase = phases[start_index]
            end_phase = phases[end_index]

            dx = segment("dx", start_phase, end_phase, body)
            dt = segment("dt", start_phase, end_phase, body)
            vavgx = segment("vavgx", start_phase, end_phase, body)

            rules.extend(
                (
                    RuleVariant(
                        id=f"mean_vel_x_solve_vavg_{start_phase}_{end_phase}",
                        family="kinematics.mean_velocity_x",
                        needs=(dx, dt),
                        input_names=("dx", "dt"),
                        produces=vavgx,
                        formula_text=f"{vavgx.render()} = {dx.render()} / {dt.render()}",
                        compute_fn=lambda *, dx, dt: _safe_div(dx, dt),
                    ),
                    RuleVariant(
                        id=f"mean_vel_x_solve_dx_{start_phase}_{end_phase}",
                        family="kinematics.mean_velocity_x",
                        needs=(vavgx, dt),
                        input_names=("vavgx", "dt"),
                        produces=dx,
                        formula_text=f"{dx.render()} = {vavgx.render()} * {dt.render()}",
                        compute_fn=lambda *, vavgx, dt: vavgx * dt,
                    ),
                    RuleVariant(
                        id=f"mean_vel_x_solve_dt_{start_phase}_{end_phase}",
                        family="kinematics.mean_velocity_x",
                        needs=(dx, vavgx),
                        input_names=("dx", "vavgx"),
                        produces=dt,
                        formula_text=f"{dt.render()} = {dx.render()} / {vavgx.render()}",
                        compute_fn=lambda *, dx, vavgx: _safe_div(dx, vavgx),
                    ),
                )
            )

    return tuple(rules)


def projectile_gravity_energy_laws(
    phases: tuple[str, ...],
    body: int = 1,
) -> tuple[RuleVariant, ...]:
    """Generate full gravity-energy solve variants between phase pairs."""

    mass = body_constant("m", body)
    g = gravity()
    rules: list[RuleVariant] = []

    for start_index in range(len(phases) - 1):
        for end_index in range(start_index + 1, len(phases)):
            start_phase = phases[start_index]
            end_phase = phases[end_index]

            vm_start = state("vm", start_phase, body)
            vm_end = state("vm", end_phase, body)
            y_start = state("y", start_phase, body)
            y_end = state("y", end_phase, body)

            relation_text = (
                f"0.5*{mass.render()}*{vm_start.render()}^2 + {mass.render()}*g*{y_start.render()}"
                f" = 0.5*{mass.render()}*{vm_end.render()}^2 + {mass.render()}*g*{y_end.render()}"
            )

            rules.append(
                RuleVariant(
                    id=f"energy_gravity_solve_vm_{start_phase}_{end_phase}",
                    family="energy.gravity_conservation",
                    needs=(mass, vm_start, g, y_start, y_end),
                    input_names=("m", "vm_start", "g", "y_start", "y_end"),
                    produces=vm_end,
                    formula_text=relation_text,
                    compute_fn=lambda *, m, vm_start, g, y_start, y_end: math.sqrt(
                        max(0.0, vm_start * vm_start + 2.0 * g * (y_start - y_end))
                    ),
                )
            )
            rules.append(
                RuleVariant(
                    id=f"energy_gravity_solve_y_{start_phase}_{end_phase}",
                    family="energy.gravity_conservation",
                    needs=(mass, vm_start, vm_end, g, y_start),
                    input_names=("m", "vm_start", "vm_end", "g", "y_start"),
                    produces=y_end,
                    formula_text=relation_text,
                    compute_fn=lambda *, m, vm_start, vm_end, g, y_start: (
                        y_start + (vm_start * vm_start - vm_end * vm_end) / (2.0 * g)
                    ),
                )
            )

    return tuple(rules)
