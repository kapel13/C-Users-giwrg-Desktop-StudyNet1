"""Subject-side rule selection and binding for recognized parser surfaces."""

from __future__ import annotations

from dataclasses import dataclass

from prototype_v2.shared_kernel.contracts.exercise_context import ExerciseContext
from prototype_v2.shared_kernel.domain.exceptions import InvariantViolation
from prototype_v2.subject_modules.physics.domain.quantity_ref import QuantityRef
from prototype_v2.subject_modules.physics.domain.quantities import (
    body_constant,
    gravity,
    segment,
    state,
)
from prototype_v2.subject_modules.physics.domain.scenario import resolve_scenario


@dataclass(frozen=True)
class BoundStep:
    """Scoped-quantity binding for one recognized student skill surface."""

    surface_id: str
    variant_id: str
    family: str
    needs: tuple[QuantityRef, ...]
    produces: QuantityRef | None
    canonical_variant_ids: tuple[str, ...] = ()
    match_variant_ids: tuple[str, ...] = ()


def _bound_step(
    surface_id: str,
    variant_id: str,
    family: str,
    needs: tuple[QuantityRef, ...],
    produces: QuantityRef | None,
    canonical_variant_ids: tuple[str, ...],
    match_variant_ids: tuple[str, ...] = (),
) -> BoundStep:
    """Construct one declarative bound-step mapping entry."""

    return BoundStep(
        surface_id=surface_id,
        variant_id=variant_id,
        family=family,
        needs=needs,
        produces=produces,
        canonical_variant_ids=canonical_variant_ids,
        match_variant_ids=match_variant_ids,
    )


def same_level_projectile_bindings(body: int = 1) -> dict[str, object]:
    """Return a small named binding table for the pilot scenario."""

    return {
        "g": gravity(),
        "m": body_constant("m", body),
        "vm_p0": state("vm", "p0", body),
        "th_p0": state("th", "p0", body),
        "vx_p0": state("vx", "p0", body),
        "vy_p0": state("vy", "p0", body),
        "ax_p0_p2": segment("ax", "p0", "p2", body),
        "ay_p0_p2": segment("ay", "p0", "p2", body),
        "dt_p0_p2": segment("dt", "p0", "p2", body),
        "dx_p0_p2": segment("dx", "p0", "p2", body),
        "dy_p0_p2": segment("dy", "p0", "p2", body),
        "fnx_p0_p2": segment("fnx", "p0", "p2", body),
        "fny_p0_p2": segment("fny", "p0", "p2", body),
        "vx_p2": state("vx", "p2", body),
        "vy_p2": state("vy", "p2", body),
        "vm_p2": state("vm", "p2", body),
    }


def vertical_throw_to_top_bindings(body: int = 1) -> dict[str, object]:
    """Return a small named binding table for the vertical-throw slice."""

    return {
        "g": gravity(),
        "m": body_constant("m", body),
        "vm_p0": state("vm", "p0", body),
        "vm_p1": state("vm", "p1", body),
        "vy_p0": state("vy", "p0", body),
        "vy_p1": state("vy", "p1", body),
        "y_p0": state("y", "p0", body),
        "y_p1": state("y", "p1", body),
        "ay_p0_p1": segment("ay", "p0", "p1", body),
        "dt_p0_p1": segment("dt", "p0", "p1", body),
        "dy_p0_p1": segment("dy", "p0", "p1", body),
        "fny_p0_p1": segment("fny", "p0", "p1", body),
    }


def kinematics_1d_const_accel_bindings(body: int = 1) -> dict[str, object]:
    """Return a small named binding table for the 1D kinematics slice."""

    return {
        "vx_p0": state("vx", "p0", body),
        "vx_p1": state("vx", "p1", body),
        "ax_p0_p1": segment("ax", "p0", "p1", body),
        "dt_p0_p1": segment("dt", "p0", "p1", body),
        "dx_p0_p1": segment("dx", "p0", "p1", body),
    }


def horizontal_rough_surface_bindings(body: int = 1) -> dict[str, object]:
    """Return a small named binding table for the rough-surface slice."""

    return {
        "m": body_constant("m", body),
        "mu": body_constant("mu", body),
        "g": gravity(),
        "ax_p0_p1": segment("ax", "p0", "p1", body),
        "fnx_p0_p1": segment("fnx", "p0", "p1", body),
        "fx_p0_p1": segment("fx", "p0", "p1", body),
        "w_p0_p1": segment("w", "p0", "p1", body),
        "n_p0_p1": segment("n", "p0", "p1", body),
        "f_p0_p1": segment("f", "p0", "p1", body),
    }


def horizontal_launch_bindings(body: int = 1) -> dict[str, object]:
    """Return a small named binding table for the horizontal-launch slice."""

    return {
        "g": gravity(),
        "vx_p0": state("vx", "p0", body),
        "vy_p0": state("vy", "p0", body),
        "ax_p0_p1": segment("ax", "p0", "p1", body),
        "ay_p0_p1": segment("ay", "p0", "p1", body),
        "dt_p0_p1": segment("dt", "p0", "p1", body),
        "dx_p0_p1": segment("dx", "p0", "p1", body),
        "dy_p0_p1": segment("dy", "p0", "p1", body),
        "vx_p1": state("vx", "p1", body),
        "vy_p1": state("vy", "p1", body),
    }


def oblique_at_time_bindings(body: int = 1) -> dict[str, object]:
    """Return a small named binding table for the oblique-at-time slice."""

    return {
        "g": gravity(),
        "vm_p0": state("vm", "p0", body),
        "th_p0": state("th", "p0", body),
        "vx_p0": state("vx", "p0", body),
        "vy_p0": state("vy", "p0", body),
        "ax_p0_p1": segment("ax", "p0", "p1", body),
        "ay_p0_p1": segment("ay", "p0", "p1", body),
        "dt_p0_p1": segment("dt", "p0", "p1", body),
        "dx_p0_p1": segment("dx", "p0", "p1", body),
        "dy_p0_p1": segment("dy", "p0", "p1", body),
        "vx_p1": state("vx", "p1", body),
        "vy_p1": state("vy", "p1", body),
        "vm_p1": state("vm", "p1", body),
    }


def oblique_lower_landing_bindings(body: int = 1) -> dict[str, object]:
    """Return a small named binding table for the lower-landing oblique slice."""

    return {
        "g": gravity(),
        "vm_p0": state("vm", "p0", body),
        "th_p0": state("th", "p0", body),
        "vx_p0": state("vx", "p0", body),
        "vy_p0": state("vy", "p0", body),
        "ax_p0_p1": segment("ax", "p0", "p1", body),
        "ay_p0_p1": segment("ay", "p0", "p1", body),
        "dt_p0_p1": segment("dt", "p0", "p1", body),
        "dx_p0_p1": segment("dx", "p0", "p1", body),
        "dy_p0_p1": segment("dy", "p0", "p1", body),
        "vx_p1": state("vx", "p1", body),
        "vy_p1": state("vy", "p1", body),
        "vm_p1": state("vm", "p1", body),
    }


def oblique_launch_bindings(body: int = 1) -> dict[str, object]:
    """Return a small named binding table for the first oblique-launch slice."""

    return {
        "vm_p0": state("vm", "p0", body),
        "th_p0": state("th", "p0", body),
        "vx_p0": state("vx", "p0", body),
        "vy_p0": state("vy", "p0", body),
        "vy_p1": state("vy", "p1", body),
    }


def select_bound_step(
    surface_id: str,
    context: ExerciseContext,
) -> BoundStep:
    """Select the scoped canonical binding for one recognized surface id."""

    try:
        scenario = resolve_scenario(context.scenario_id)
    except InvariantViolation as exc:
        raise ValueError(f"Unsupported scenario for rule selector: {context.scenario_id}") from exc

    if context.body_count != scenario.body_count:
        raise ValueError("The initial parser/rule-selector slice currently supports only one body")
    if context.phase_count and context.phase_count != scenario.phase_count:
        raise ValueError(
            f"Context phase_count={context.phase_count} does not match scenario {scenario.id}"
        )

    if scenario.id == "projectile_same_level":
        bindings = same_level_projectile_bindings(body=1)
        mapping = {
            "surface_proj_decomp_x_with_vmag": _bound_step(
                "surface_proj_decomp_x_with_vmag",
                variant_id="proj_decomp_x_p0",
                family="projectile.decomposition_horizontal",
                needs=(bindings["vm_p0"], bindings["th_p0"]),
                produces=bindings["vx_p0"],
                canonical_variant_ids=("proj_decomp_x_p0",),
            ),
            "surface_proj_decomp_y_with_vmag": _bound_step(
                "surface_proj_decomp_y_with_vmag",
                variant_id="proj_decomp_y_p0",
                family="projectile.decomposition_vertical_launch",
                needs=(bindings["vm_p0"], bindings["th_p0"]),
                produces=bindings["vy_p0"],
                canonical_variant_ids=("proj_decomp_y_p0",),
            ),
            "surface_proj_vel_update_x_with_ax": _bound_step(
                "surface_proj_vel_update_x_with_ax",
                variant_id="proj_vel_update_x_p0_p2",
                family="projectile.velocity_update_x",
                needs=(bindings["vx_p0"], bindings["ax_p0_p2"], bindings["dt_p0_p2"]),
                produces=bindings["vx_p2"],
                canonical_variant_ids=("proj_vel_update_x_p0_p2",),
            ),
            "surface_proj_disp_update_x_with_ax": _bound_step(
                "surface_proj_disp_update_x_with_ax",
                variant_id="proj_disp_update_x_p0_p2",
                family="projectile.displacement_update_x",
                needs=(bindings["vx_p0"], bindings["ax_p0_p2"], bindings["dt_p0_p2"]),
                produces=bindings["dx_p0_p2"],
                canonical_variant_ids=("proj_disp_update_x_p0_p2",),
            ),
            "surface_proj_vmag_comp": _bound_step(
                "surface_proj_vmag_comp",
                variant_id="proj_vmag_comp_p2",
                family="projectile.magnitude_composition",
                needs=(bindings["vx_p2"], bindings["vy_p2"]),
                produces=bindings["vm_p2"],
                canonical_variant_ids=("proj_vmag_comp_p2",),
            ),
            "surface_newton_x_solve_fn": _bound_step(
                "surface_newton_x_solve_fn",
                variant_id="newton_x_solve_fn_p0_p2",
                family="dynamics.newton_x",
                needs=(bindings["m"], bindings["ax_p0_p2"]),
                produces=bindings["fnx_p0_p2"],
                canonical_variant_ids=("newton_x_solve_fn_p0_p2",),
            ),
            "surface_newton_y_solve_fn": _bound_step(
                "surface_newton_y_solve_fn",
                variant_id="newton_y_solve_fn_p0_p2",
                family="dynamics.newton_y",
                needs=(bindings["m"], bindings["ay_p0_p2"]),
                produces=bindings["fny_p0_p2"],
                canonical_variant_ids=("newton_y_solve_fn_p0_p2",),
            ),
        }
    elif scenario.id == "vertical_throw_to_top":
        bindings = vertical_throw_to_top_bindings(body=1)
        mapping = {
            "surface_proj_vel_update_y_with_ay": _bound_step(
                "surface_proj_vel_update_y_with_ay",
                variant_id="proj_vel_update_y_p0_p1",
                family="projectile.velocity_update_y",
                needs=(bindings["vy_p0"], bindings["ay_p0_p1"], bindings["dt_p0_p1"]),
                produces=bindings["vy_p1"],
                canonical_variant_ids=("proj_vel_update_y_p0_p1",),
            ),
            "surface_proj_vel_update_scalar_vertical_with_ay": _bound_step(
                "surface_proj_vel_update_scalar_vertical_with_ay",
                variant_id="proj_vel_update_y_p0_p1",
                family="projectile.velocity_update_y",
                needs=(bindings["vy_p0"], bindings["ay_p0_p1"], bindings["dt_p0_p1"]),
                produces=bindings["vy_p1"],
                canonical_variant_ids=("proj_vel_update_y_p0_p1",),
            ),
            "surface_proj_vel_update_y_with_g": _bound_step(
                "surface_proj_vel_update_y_with_g",
                variant_id="proj_vel_update_y_p0_p1",
                family="projectile.velocity_update_y",
                needs=(bindings["vy_p0"], bindings["g"], bindings["dt_p0_p1"]),
                produces=bindings["vy_p1"],
                canonical_variant_ids=(
                    "vert_constraint_ay_free_flight_p0_p1",
                    "proj_vel_update_y_p0_p1",
                ),
            ),
            "surface_proj_vel_update_scalar_vertical_with_g": _bound_step(
                "surface_proj_vel_update_scalar_vertical_with_g",
                variant_id="proj_vel_update_y_p0_p1",
                family="projectile.velocity_update_y",
                needs=(bindings["vy_p0"], bindings["g"], bindings["dt_p0_p1"]),
                produces=bindings["vy_p1"],
                canonical_variant_ids=(
                    "vert_constraint_ay_free_flight_p0_p1",
                    "proj_vel_update_y_p0_p1",
                ),
            ),
            "surface_proj_vel_solve_vy0_with_g": _bound_step(
                "surface_proj_vel_solve_vy0_with_g",
                variant_id="proj_vel_update_y_solve_vy_start_p0_p1",
                family="projectile.velocity_update_y",
                needs=(bindings["vy_p1"], bindings["g"], bindings["dt_p0_p1"]),
                produces=bindings["vy_p0"],
                canonical_variant_ids=(
                    "vert_constraint_ay_free_flight_p0_p1",
                    "proj_vel_update_y_solve_vy_start_p0_p1",
                ),
            ),
            "surface_proj_vel_solve_t_with_g": _bound_step(
                "surface_proj_vel_solve_t_with_g",
                variant_id="proj_vel_update_y_solve_dt_p0_p1",
                family="projectile.velocity_update_y",
                needs=(bindings["vy_p0"], bindings["vy_p1"], bindings["g"]),
                produces=bindings["dt_p0_p1"],
                canonical_variant_ids=(
                    "vert_constraint_ay_free_flight_p0_p1",
                    "proj_vel_update_y_solve_dt_p0_p1",
                ),
            ),
            "surface_proj_vel_relation_y_with_g": _bound_step(
                "surface_proj_vel_relation_y_with_g",
                variant_id="proj_vel_relation_y_with_g_p0_p1",
                family="projectile.velocity_update_y",
                needs=(),
                produces=None,
                canonical_variant_ids=("vert_constraint_ay_free_flight_p0_p1",),
                match_variant_ids=(
                    "proj_vel_update_y_p0_p1",
                    "proj_vel_update_y_solve_vy_start_p0_p1",
                    "proj_vel_update_y_solve_dt_p0_p1",
                ),
            ),
            "surface_proj_vel_solve_scalar_v0_with_g": _bound_step(
                "surface_proj_vel_solve_scalar_v0_with_g",
                variant_id="proj_vel_update_y_solve_vy_start_p0_p1",
                family="projectile.velocity_update_y",
                needs=(bindings["vy_p1"], bindings["g"], bindings["dt_p0_p1"]),
                produces=bindings["vy_p0"],
                canonical_variant_ids=(
                    "vert_constraint_ay_free_flight_p0_p1",
                    "proj_vel_update_y_solve_vy_start_p0_p1",
                ),
            ),
            "surface_proj_vel_solve_scalar_t_with_g": _bound_step(
                "surface_proj_vel_solve_scalar_t_with_g",
                variant_id="proj_vel_update_y_solve_dt_p0_p1",
                family="projectile.velocity_update_y",
                needs=(bindings["vy_p0"], bindings["vy_p1"], bindings["g"]),
                produces=bindings["dt_p0_p1"],
                canonical_variant_ids=(
                    "vert_constraint_ay_free_flight_p0_p1",
                    "proj_vel_update_y_solve_dt_p0_p1",
                ),
            ),
            "surface_proj_vel_relation_scalar_vertical_with_g": _bound_step(
                "surface_proj_vel_relation_scalar_vertical_with_g",
                variant_id="proj_vel_relation_scalar_vertical_with_g_p0_p1",
                family="projectile.velocity_update_y",
                needs=(),
                produces=None,
                canonical_variant_ids=("vert_constraint_ay_free_flight_p0_p1",),
                match_variant_ids=(
                    "proj_vel_update_y_p0_p1",
                    "proj_vel_update_y_solve_vy_start_p0_p1",
                    "proj_vel_update_y_solve_dt_p0_p1",
                ),
            ),
            "surface_proj_disp_update_y_with_ay": _bound_step(
                "surface_proj_disp_update_y_with_ay",
                variant_id="proj_disp_update_y_p0_p1",
                family="projectile.displacement_update_y",
                needs=(bindings["vy_p0"], bindings["ay_p0_p1"], bindings["dt_p0_p1"]),
                produces=bindings["dy_p0_p1"],
                canonical_variant_ids=("proj_disp_update_y_p0_p1",),
            ),
            "surface_proj_disp_update_y_with_g": _bound_step(
                "surface_proj_disp_update_y_with_g",
                variant_id="proj_disp_update_y_p0_p1",
                family="projectile.displacement_update_y",
                needs=(bindings["vy_p0"], bindings["g"], bindings["dt_p0_p1"]),
                produces=bindings["dy_p0_p1"],
                canonical_variant_ids=(
                    "vert_constraint_ay_free_flight_p0_p1",
                    "proj_disp_update_y_p0_p1",
                ),
            ),
            "surface_proj_disp_solve_vy0_with_g": _bound_step(
                "surface_proj_disp_solve_vy0_with_g",
                variant_id="proj_disp_update_y_solve_vy_start_p0_p1",
                family="projectile.displacement_update_y",
                needs=(bindings["dy_p0_p1"], bindings["g"], bindings["dt_p0_p1"]),
                produces=bindings["vy_p0"],
                canonical_variant_ids=(
                    "vert_constraint_ay_free_flight_p0_p1",
                    "proj_disp_update_y_solve_vy_start_p0_p1",
                ),
            ),
            "surface_proj_disp_relation_y_with_g": _bound_step(
                "surface_proj_disp_relation_y_with_g",
                variant_id="proj_disp_relation_y_with_g_p0_p1",
                family="projectile.displacement_update_y",
                needs=(),
                produces=None,
                canonical_variant_ids=("vert_constraint_ay_free_flight_p0_p1",),
                match_variant_ids=(
                    "proj_disp_update_y_p0_p1",
                    "proj_disp_update_y_solve_vy_start_p0_p1",
                ),
            ),
            "surface_proj_disp_update_scalar_vertical_with_g": _bound_step(
                "surface_proj_disp_update_scalar_vertical_with_g",
                variant_id="proj_disp_update_y_p0_p1",
                family="projectile.displacement_update_y",
                needs=(bindings["vy_p0"], bindings["g"], bindings["dt_p0_p1"]),
                produces=bindings["dy_p0_p1"],
                canonical_variant_ids=(
                    "vert_constraint_ay_free_flight_p0_p1",
                    "proj_disp_update_y_p0_p1",
                ),
            ),
            "surface_proj_disp_solve_scalar_v0_with_g": _bound_step(
                "surface_proj_disp_solve_scalar_v0_with_g",
                variant_id="proj_disp_update_y_solve_vy_start_p0_p1",
                family="projectile.displacement_update_y",
                needs=(bindings["dy_p0_p1"], bindings["g"], bindings["dt_p0_p1"]),
                produces=bindings["vy_p0"],
                canonical_variant_ids=(
                    "vert_constraint_ay_free_flight_p0_p1",
                    "proj_disp_update_y_solve_vy_start_p0_p1",
                ),
            ),
            "surface_proj_disp_relation_scalar_vertical_with_g": _bound_step(
                "surface_proj_disp_relation_scalar_vertical_with_g",
                variant_id="proj_disp_relation_scalar_vertical_with_g_p0_p1",
                family="projectile.displacement_update_y",
                needs=(),
                produces=None,
                canonical_variant_ids=("vert_constraint_ay_free_flight_p0_p1",),
                match_variant_ids=(
                    "proj_disp_update_y_p0_p1",
                    "proj_disp_update_y_solve_vy_start_p0_p1",
                ),
            ),
            "surface_vert_top_vy_zero": _bound_step(
                "surface_vert_top_vy_zero",
                variant_id="vert_constraint_top_vy_zero_p1",
                family="projectile.constraint_top_vertical_velocity",
                needs=(),
                produces=bindings["vy_p1"],
                canonical_variant_ids=("vert_constraint_top_vy_zero_p1",),
            ),
            "surface_newton_y_solve_fn": _bound_step(
                "surface_newton_y_solve_fn",
                variant_id="newton_y_solve_fn_p0_p1",
                family="dynamics.newton_y",
                needs=(bindings["m"], bindings["ay_p0_p1"]),
                produces=bindings["fny_p0_p1"],
                canonical_variant_ids=("newton_y_solve_fn_p0_p1",),
            ),
        }
    elif scenario.id == "kinematics_1d_const_accel":
        bindings = kinematics_1d_const_accel_bindings(body=1)
        mapping = {
            "surface_kin_vel_update_x": _bound_step(
                "surface_kin_vel_update_x",
                variant_id="kin_vel_x_solve_vx_p1",
                family="kinematics.velocity_x",
                needs=(bindings["vx_p0"], bindings["ax_p0_p1"], bindings["dt_p0_p1"]),
                produces=bindings["vx_p1"],
                canonical_variant_ids=("kin_vel_x_solve_vx_p1",),
            ),
            "surface_scalar_kin_vel_update_x": _bound_step(
                "surface_scalar_kin_vel_update_x",
                variant_id="kin_vel_x_solve_vx_p1",
                family="kinematics.velocity_x",
                needs=(bindings["vx_p0"], bindings["ax_p0_p1"], bindings["dt_p0_p1"]),
                produces=bindings["vx_p1"],
                canonical_variant_ids=("kin_vel_x_solve_vx_p1",),
            ),
            "surface_scalar_kin_vel_solve_vx0": _bound_step(
                "surface_scalar_kin_vel_solve_vx0",
                variant_id="kin_vel_x_solve_vx_p0",
                family="kinematics.velocity_x",
                needs=(bindings["vx_p1"], bindings["ax_p0_p1"], bindings["dt_p0_p1"]),
                produces=bindings["vx_p0"],
                canonical_variant_ids=("kin_vel_x_solve_vx_p0",),
            ),
            "surface_scalar_kin_vel_solve_ax": _bound_step(
                "surface_scalar_kin_vel_solve_ax",
                variant_id="kin_vel_x_solve_ax_p0_p1",
                family="kinematics.velocity_x",
                needs=(bindings["vx_p0"], bindings["vx_p1"], bindings["dt_p0_p1"]),
                produces=bindings["ax_p0_p1"],
                canonical_variant_ids=("kin_vel_x_solve_ax_p0_p1",),
            ),
            "surface_scalar_kin_vel_solve_t": _bound_step(
                "surface_scalar_kin_vel_solve_t",
                variant_id="kin_vel_x_solve_dt_p0_p1",
                family="kinematics.velocity_x",
                needs=(bindings["vx_p0"], bindings["vx_p1"], bindings["ax_p0_p1"]),
                produces=bindings["dt_p0_p1"],
                canonical_variant_ids=("kin_vel_x_solve_dt_p0_p1",),
            ),
            "surface_scalar_kin_vel_relation_x": _bound_step(
                "surface_scalar_kin_vel_relation_x",
                variant_id="kin_vel_x_relation",
                family="kinematics.velocity_x",
                needs=(),
                produces=None,
                canonical_variant_ids=(),
                match_variant_ids=(
                    "kin_vel_x_solve_vx_p1",
                    "kin_vel_x_solve_vx_p0",
                    "kin_vel_x_solve_ax_p0_p1",
                    "kin_vel_x_solve_dt_p0_p1",
                ),
            ),
            "surface_kin_disp_update_x": _bound_step(
                "surface_kin_disp_update_x",
                variant_id="kin_disp_x_solve_dx_p0_p1",
                family="kinematics.displacement_x",
                needs=(bindings["vx_p0"], bindings["ax_p0_p1"], bindings["dt_p0_p1"]),
                produces=bindings["dx_p0_p1"],
                canonical_variant_ids=("kin_disp_x_solve_dx_p0_p1",),
            ),
            "surface_scalar_kin_disp_relation_x": _bound_step(
                "surface_scalar_kin_disp_relation_x",
                variant_id="kin_disp_x_relation",
                family="kinematics.displacement_x",
                needs=(),
                produces=None,
                canonical_variant_ids=(),
                match_variant_ids=(
                    "kin_disp_x_solve_dx_p0_p1",
                    "kin_disp_x_solve_vx_p0",
                    "kin_disp_x_solve_ax_p0_p1",
                    "kin_disp_x_solve_dt_p0_p1",
                ),
            ),
            "surface_scalar_kin_avg_relation_x": _bound_step(
                "surface_scalar_kin_avg_relation_x",
                variant_id="kin_avg_x_relation",
                family="kinematics.avg_velocity_x",
                needs=(),
                produces=None,
                canonical_variant_ids=(),
                match_variant_ids=(
                    "kin_avg_x_solve_dx_p0_p1",
                    "kin_avg_x_solve_vx_p0",
                    "kin_avg_x_solve_vx_p1",
                    "kin_avg_x_solve_dt_p0_p1",
                ),
            ),
        }
    elif scenario.id == "horizontal_rough_surface":
        bindings = horizontal_rough_surface_bindings(body=1)
        mapping = {
            "surface_newton_x_solve_fn": _bound_step(
                "surface_newton_x_solve_fn",
                variant_id="newton_x_solve_fn_p0_p1",
                family="dynamics.newton_x",
                needs=(bindings["m"], bindings["ax_p0_p1"]),
                produces=bindings["fnx_p0_p1"],
                canonical_variant_ids=("newton_x_solve_fn_p0_p1",),
            ),
            "surface_dyn_weight_magnitude": _bound_step(
                "surface_dyn_weight_magnitude",
                variant_id="weight_mag_solve_w_p0_p1",
                family="dynamics.weight_magnitude",
                needs=(bindings["m"], bindings["g"]),
                produces=bindings["w_p0_p1"],
                canonical_variant_ids=("weight_mag_solve_w_p0_p1",),
            ),
            "surface_rough_normal_equals_weight": _bound_step(
                "surface_rough_normal_equals_weight",
                variant_id="rough_constraint_n_equals_w_p0_p1",
                family="rough_surface.constraint_normal_horizontal",
                needs=(bindings["w_p0_p1"],),
                produces=bindings["n_p0_p1"],
                canonical_variant_ids=("rough_constraint_n_equals_w_p0_p1",),
            ),
            "surface_dyn_friction_solve_f": _bound_step(
                "surface_dyn_friction_solve_f",
                variant_id="friction_solve_f_p0_p1",
                family="dynamics.friction",
                needs=(bindings["mu"], bindings["n_p0_p1"]),
                produces=bindings["f_p0_p1"],
                canonical_variant_ids=("friction_solve_f_p0_p1",),
            ),
            "surface_rough_net_force_solve_fn": _bound_step(
                "surface_rough_net_force_solve_fn",
                variant_id="rough_constraint_fnx_from_fx_minus_f_p0_p1",
                family="rough_surface.constraint_horizontal_net_force",
                needs=(bindings["fx_p0_p1"], bindings["f_p0_p1"]),
                produces=bindings["fnx_p0_p1"],
                canonical_variant_ids=("rough_constraint_fnx_from_fx_minus_f_p0_p1",),
            ),
        }
    elif scenario.id == "horizontal_launch":
        bindings = horizontal_launch_bindings(body=1)
        mapping = {
            "surface_kin_vel_update_x": _bound_step(
                "surface_kin_vel_update_x",
                variant_id="kin_vel_x_solve_vx_p1",
                family="kinematics.velocity_x",
                needs=(bindings["vx_p0"], bindings["ax_p0_p1"], bindings["dt_p0_p1"]),
                produces=bindings["vx_p1"],
                canonical_variant_ids=("kin_vel_x_solve_vx_p1",),
            ),
            "surface_kin_disp_update_x": _bound_step(
                "surface_kin_disp_update_x",
                variant_id="kin_disp_x_solve_dx_p0_p1",
                family="kinematics.displacement_x",
                needs=(bindings["vx_p0"], bindings["ax_p0_p1"], bindings["dt_p0_p1"]),
                produces=bindings["dx_p0_p1"],
                canonical_variant_ids=("kin_disp_x_solve_dx_p0_p1",),
            ),
            "surface_hlaunch_vy0_zero": _bound_step(
                "surface_hlaunch_vy0_zero",
                variant_id="hlaunch_constraint_vy0_zero_p0",
                family="projectile.constraint_horizontal_launch",
                needs=(),
                produces=bindings["vy_p0"],
                canonical_variant_ids=("hlaunch_constraint_vy0_zero_p0",),
            ),
            "surface_proj_vel_update_y_with_g": _bound_step(
                "surface_proj_vel_update_y_with_g",
                variant_id="proj_vel_update_y_p0_p1",
                family="projectile.velocity_update_y",
                needs=(bindings["vy_p0"], bindings["g"], bindings["dt_p0_p1"]),
                produces=bindings["vy_p1"],
                canonical_variant_ids=(
                    "hlaunch_constraint_ay_free_flight_p0_p1",
                    "proj_vel_update_y_p0_p1",
                ),
            ),
            "surface_proj_vel_update_scalar_vertical_with_g": _bound_step(
                "surface_proj_vel_update_scalar_vertical_with_g",
                variant_id="proj_vel_update_y_p0_p1",
                family="projectile.velocity_update_y",
                needs=(bindings["vy_p0"], bindings["g"], bindings["dt_p0_p1"]),
                produces=bindings["vy_p1"],
                canonical_variant_ids=(
                    "hlaunch_constraint_ay_free_flight_p0_p1",
                    "proj_vel_update_y_p0_p1",
                ),
            ),
            "surface_proj_vel_solve_vy0_with_g": _bound_step(
                "surface_proj_vel_solve_vy0_with_g",
                variant_id="proj_vel_update_y_solve_vy_start_p0_p1",
                family="projectile.velocity_update_y",
                needs=(bindings["vy_p1"], bindings["g"], bindings["dt_p0_p1"]),
                produces=bindings["vy_p0"],
                canonical_variant_ids=(
                    "hlaunch_constraint_ay_free_flight_p0_p1",
                    "proj_vel_update_y_solve_vy_start_p0_p1",
                ),
            ),
            "surface_proj_vel_solve_t_with_g": _bound_step(
                "surface_proj_vel_solve_t_with_g",
                variant_id="proj_vel_update_y_solve_dt_p0_p1",
                family="projectile.velocity_update_y",
                needs=(bindings["vy_p0"], bindings["vy_p1"], bindings["g"]),
                produces=bindings["dt_p0_p1"],
                canonical_variant_ids=(
                    "hlaunch_constraint_ay_free_flight_p0_p1",
                    "proj_vel_update_y_solve_dt_p0_p1",
                ),
            ),
            "surface_proj_vel_relation_y_with_g": _bound_step(
                "surface_proj_vel_relation_y_with_g",
                variant_id="proj_vel_relation_y_with_g_p0_p1",
                family="projectile.velocity_update_y",
                needs=(),
                produces=None,
                canonical_variant_ids=("hlaunch_constraint_ay_free_flight_p0_p1",),
                match_variant_ids=(
                    "proj_vel_update_y_p0_p1",
                    "proj_vel_update_y_solve_vy_start_p0_p1",
                    "proj_vel_update_y_solve_dt_p0_p1",
                ),
            ),
            "surface_proj_vel_solve_scalar_v0_with_g": _bound_step(
                "surface_proj_vel_solve_scalar_v0_with_g",
                variant_id="proj_vel_update_y_solve_vy_start_p0_p1",
                family="projectile.velocity_update_y",
                needs=(bindings["vy_p1"], bindings["g"], bindings["dt_p0_p1"]),
                produces=bindings["vy_p0"],
                canonical_variant_ids=(
                    "hlaunch_constraint_ay_free_flight_p0_p1",
                    "proj_vel_update_y_solve_vy_start_p0_p1",
                ),
            ),
            "surface_proj_vel_solve_scalar_t_with_g": _bound_step(
                "surface_proj_vel_solve_scalar_t_with_g",
                variant_id="proj_vel_update_y_solve_dt_p0_p1",
                family="projectile.velocity_update_y",
                needs=(bindings["vy_p0"], bindings["vy_p1"], bindings["g"]),
                produces=bindings["dt_p0_p1"],
                canonical_variant_ids=(
                    "hlaunch_constraint_ay_free_flight_p0_p1",
                    "proj_vel_update_y_solve_dt_p0_p1",
                ),
            ),
            "surface_proj_vel_relation_scalar_vertical_with_g": _bound_step(
                "surface_proj_vel_relation_scalar_vertical_with_g",
                variant_id="proj_vel_relation_scalar_vertical_with_g_p0_p1",
                family="projectile.velocity_update_y",
                needs=(),
                produces=None,
                canonical_variant_ids=("hlaunch_constraint_ay_free_flight_p0_p1",),
                match_variant_ids=(
                    "proj_vel_update_y_p0_p1",
                    "proj_vel_update_y_solve_vy_start_p0_p1",
                    "proj_vel_update_y_solve_dt_p0_p1",
                ),
            ),
            "surface_proj_disp_update_y_with_g": _bound_step(
                "surface_proj_disp_update_y_with_g",
                variant_id="proj_disp_update_y_p0_p1",
                family="projectile.displacement_update_y",
                needs=(bindings["vy_p0"], bindings["g"], bindings["dt_p0_p1"]),
                produces=bindings["dy_p0_p1"],
                canonical_variant_ids=(
                    "hlaunch_constraint_ay_free_flight_p0_p1",
                    "proj_disp_update_y_p0_p1",
                ),
            ),
            "surface_proj_disp_solve_vy0_with_g": _bound_step(
                "surface_proj_disp_solve_vy0_with_g",
                variant_id="proj_disp_update_y_solve_vy_start_p0_p1",
                family="projectile.displacement_update_y",
                needs=(bindings["dy_p0_p1"], bindings["g"], bindings["dt_p0_p1"]),
                produces=bindings["vy_p0"],
                canonical_variant_ids=(
                    "hlaunch_constraint_ay_free_flight_p0_p1",
                    "proj_disp_update_y_solve_vy_start_p0_p1",
                ),
            ),
            "surface_proj_disp_relation_y_with_g": _bound_step(
                "surface_proj_disp_relation_y_with_g",
                variant_id="proj_disp_relation_y_with_g_p0_p1",
                family="projectile.displacement_update_y",
                needs=(),
                produces=None,
                canonical_variant_ids=("hlaunch_constraint_ay_free_flight_p0_p1",),
                match_variant_ids=(
                    "proj_disp_update_y_p0_p1",
                    "proj_disp_update_y_solve_vy_start_p0_p1",
                ),
            ),
            "surface_proj_disp_update_scalar_vertical_with_g": _bound_step(
                "surface_proj_disp_update_scalar_vertical_with_g",
                variant_id="proj_disp_update_y_p0_p1",
                family="projectile.displacement_update_y",
                needs=(bindings["vy_p0"], bindings["g"], bindings["dt_p0_p1"]),
                produces=bindings["dy_p0_p1"],
                canonical_variant_ids=(
                    "hlaunch_constraint_ay_free_flight_p0_p1",
                    "proj_disp_update_y_p0_p1",
                ),
            ),
            "surface_proj_disp_solve_scalar_v0_with_g": _bound_step(
                "surface_proj_disp_solve_scalar_v0_with_g",
                variant_id="proj_disp_update_y_solve_vy_start_p0_p1",
                family="projectile.displacement_update_y",
                needs=(bindings["dy_p0_p1"], bindings["g"], bindings["dt_p0_p1"]),
                produces=bindings["vy_p0"],
                canonical_variant_ids=(
                    "hlaunch_constraint_ay_free_flight_p0_p1",
                    "proj_disp_update_y_solve_vy_start_p0_p1",
                ),
            ),
            "surface_proj_disp_relation_scalar_vertical_with_g": _bound_step(
                "surface_proj_disp_relation_scalar_vertical_with_g",
                variant_id="proj_disp_relation_scalar_vertical_with_g_p0_p1",
                family="projectile.displacement_update_y",
                needs=(),
                produces=None,
                canonical_variant_ids=("hlaunch_constraint_ay_free_flight_p0_p1",),
                match_variant_ids=(
                    "proj_disp_update_y_p0_p1",
                    "proj_disp_update_y_solve_vy_start_p0_p1",
                ),
            ),
        }
    elif scenario.id == "oblique_at_time":
        bindings = oblique_at_time_bindings(body=1)
        mapping = {
            "surface_proj_decomp_x_with_vmag": _bound_step(
                "surface_proj_decomp_x_with_vmag",
                variant_id="proj_decomp_x_p0",
                family="projectile.decomposition_horizontal",
                needs=(bindings["vm_p0"], bindings["th_p0"]),
                produces=bindings["vx_p0"],
                canonical_variant_ids=("proj_decomp_x_p0",),
            ),
            "surface_proj_decomp_y_with_vmag": _bound_step(
                "surface_proj_decomp_y_with_vmag",
                variant_id="proj_decomp_y_p0",
                family="projectile.decomposition_vertical_launch",
                needs=(bindings["vm_p0"], bindings["th_p0"]),
                produces=bindings["vy_p0"],
                canonical_variant_ids=("proj_decomp_y_p0",),
            ),
            "surface_proj_vel_update_y_with_g": _bound_step(
                "surface_proj_vel_update_y_with_g",
                variant_id="proj_vel_update_y_p0_p1",
                family="projectile.velocity_update_y",
                needs=(bindings["vy_p0"], bindings["g"], bindings["dt_p0_p1"]),
                produces=bindings["vy_p1"],
                canonical_variant_ids=(
                    "oblique_time_constraint_ay_free_flight_p0_p1",
                    "proj_vel_update_y_p0_p1",
                ),
            ),
            "surface_proj_vel_update_scalar_vertical_with_g": _bound_step(
                "surface_proj_vel_update_scalar_vertical_with_g",
                variant_id="proj_vel_update_y_p0_p1",
                family="projectile.velocity_update_y",
                needs=(bindings["vy_p0"], bindings["g"], bindings["dt_p0_p1"]),
                produces=bindings["vy_p1"],
                canonical_variant_ids=(
                    "oblique_time_constraint_ay_free_flight_p0_p1",
                    "proj_vel_update_y_p0_p1",
                ),
            ),
            "surface_proj_vel_solve_vy0_with_g": _bound_step(
                "surface_proj_vel_solve_vy0_with_g",
                variant_id="proj_vel_update_y_solve_vy_start_p0_p1",
                family="projectile.velocity_update_y",
                needs=(bindings["vy_p1"], bindings["g"], bindings["dt_p0_p1"]),
                produces=bindings["vy_p0"],
                canonical_variant_ids=(
                    "oblique_time_constraint_ay_free_flight_p0_p1",
                    "proj_vel_update_y_solve_vy_start_p0_p1",
                ),
            ),
            "surface_proj_vel_solve_t_with_g": _bound_step(
                "surface_proj_vel_solve_t_with_g",
                variant_id="proj_vel_update_y_solve_dt_p0_p1",
                family="projectile.velocity_update_y",
                needs=(bindings["vy_p0"], bindings["vy_p1"], bindings["g"]),
                produces=bindings["dt_p0_p1"],
                canonical_variant_ids=(
                    "oblique_time_constraint_ay_free_flight_p0_p1",
                    "proj_vel_update_y_solve_dt_p0_p1",
                ),
            ),
            "surface_proj_vel_relation_y_with_g": _bound_step(
                "surface_proj_vel_relation_y_with_g",
                variant_id="proj_vel_relation_y_with_g_p0_p1",
                family="projectile.velocity_update_y",
                needs=(),
                produces=None,
                canonical_variant_ids=("oblique_time_constraint_ay_free_flight_p0_p1",),
                match_variant_ids=(
                    "proj_vel_update_y_p0_p1",
                    "proj_vel_update_y_solve_vy_start_p0_p1",
                    "proj_vel_update_y_solve_dt_p0_p1",
                ),
            ),
            "surface_proj_vel_solve_scalar_v0_with_g": _bound_step(
                "surface_proj_vel_solve_scalar_v0_with_g",
                variant_id="proj_vel_update_y_solve_vy_start_p0_p1",
                family="projectile.velocity_update_y",
                needs=(bindings["vy_p1"], bindings["g"], bindings["dt_p0_p1"]),
                produces=bindings["vy_p0"],
                canonical_variant_ids=(
                    "oblique_time_constraint_ay_free_flight_p0_p1",
                    "proj_vel_update_y_solve_vy_start_p0_p1",
                ),
            ),
            "surface_proj_vel_solve_scalar_t_with_g": _bound_step(
                "surface_proj_vel_solve_scalar_t_with_g",
                variant_id="proj_vel_update_y_solve_dt_p0_p1",
                family="projectile.velocity_update_y",
                needs=(bindings["vy_p0"], bindings["vy_p1"], bindings["g"]),
                produces=bindings["dt_p0_p1"],
                canonical_variant_ids=(
                    "oblique_time_constraint_ay_free_flight_p0_p1",
                    "proj_vel_update_y_solve_dt_p0_p1",
                ),
            ),
            "surface_proj_vel_relation_scalar_vertical_with_g": _bound_step(
                "surface_proj_vel_relation_scalar_vertical_with_g",
                variant_id="proj_vel_relation_scalar_vertical_with_g_p0_p1",
                family="projectile.velocity_update_y",
                needs=(),
                produces=None,
                canonical_variant_ids=("oblique_time_constraint_ay_free_flight_p0_p1",),
                match_variant_ids=(
                    "proj_vel_update_y_p0_p1",
                    "proj_vel_update_y_solve_vy_start_p0_p1",
                    "proj_vel_update_y_solve_dt_p0_p1",
                ),
            ),
            "surface_proj_disp_update_y_with_g": _bound_step(
                "surface_proj_disp_update_y_with_g",
                variant_id="proj_disp_update_y_p0_p1",
                family="projectile.displacement_update_y",
                needs=(bindings["vy_p0"], bindings["g"], bindings["dt_p0_p1"]),
                produces=bindings["dy_p0_p1"],
                canonical_variant_ids=(
                    "oblique_time_constraint_ay_free_flight_p0_p1",
                    "proj_disp_update_y_p0_p1",
                ),
            ),
            "surface_proj_disp_solve_vy0_with_g": _bound_step(
                "surface_proj_disp_solve_vy0_with_g",
                variant_id="proj_disp_update_y_solve_vy_start_p0_p1",
                family="projectile.displacement_update_y",
                needs=(bindings["dy_p0_p1"], bindings["g"], bindings["dt_p0_p1"]),
                produces=bindings["vy_p0"],
                canonical_variant_ids=(
                    "oblique_time_constraint_ay_free_flight_p0_p1",
                    "proj_disp_update_y_solve_vy_start_p0_p1",
                ),
            ),
            "surface_proj_disp_relation_y_with_g": _bound_step(
                "surface_proj_disp_relation_y_with_g",
                variant_id="proj_disp_relation_y_with_g_p0_p1",
                family="projectile.displacement_update_y",
                needs=(),
                produces=None,
                canonical_variant_ids=("oblique_time_constraint_ay_free_flight_p0_p1",),
                match_variant_ids=(
                    "proj_disp_update_y_p0_p1",
                    "proj_disp_update_y_solve_vy_start_p0_p1",
                ),
            ),
            "surface_proj_disp_update_scalar_vertical_with_g": _bound_step(
                "surface_proj_disp_update_scalar_vertical_with_g",
                variant_id="proj_disp_update_y_p0_p1",
                family="projectile.displacement_update_y",
                needs=(bindings["vy_p0"], bindings["g"], bindings["dt_p0_p1"]),
                produces=bindings["dy_p0_p1"],
                canonical_variant_ids=(
                    "oblique_time_constraint_ay_free_flight_p0_p1",
                    "proj_disp_update_y_p0_p1",
                ),
            ),
            "surface_proj_disp_solve_scalar_v0_with_g": _bound_step(
                "surface_proj_disp_solve_scalar_v0_with_g",
                variant_id="proj_disp_update_y_solve_vy_start_p0_p1",
                family="projectile.displacement_update_y",
                needs=(bindings["dy_p0_p1"], bindings["g"], bindings["dt_p0_p1"]),
                produces=bindings["vy_p0"],
                canonical_variant_ids=(
                    "oblique_time_constraint_ay_free_flight_p0_p1",
                    "proj_disp_update_y_solve_vy_start_p0_p1",
                ),
            ),
            "surface_proj_disp_relation_scalar_vertical_with_g": _bound_step(
                "surface_proj_disp_relation_scalar_vertical_with_g",
                variant_id="proj_disp_relation_scalar_vertical_with_g_p0_p1",
                family="projectile.displacement_update_y",
                needs=(),
                produces=None,
                canonical_variant_ids=("oblique_time_constraint_ay_free_flight_p0_p1",),
                match_variant_ids=(
                    "proj_disp_update_y_p0_p1",
                    "proj_disp_update_y_solve_vy_start_p0_p1",
                ),
            ),
            "surface_proj_vmag_comp": _bound_step(
                "surface_proj_vmag_comp",
                variant_id="proj_vmag_comp_p1",
                family="projectile.magnitude_composition",
                needs=(bindings["vx_p1"], bindings["vy_p1"]),
                produces=bindings["vm_p1"],
                canonical_variant_ids=("proj_vmag_comp_p1",),
            ),
        }
    elif scenario.id == "oblique_lower_landing":
        bindings = oblique_lower_landing_bindings(body=1)
        mapping = {
            "surface_proj_decomp_x_with_vmag": _bound_step(
                "surface_proj_decomp_x_with_vmag",
                variant_id="proj_decomp_x_p0",
                family="projectile.decomposition_horizontal",
                needs=(bindings["vm_p0"], bindings["th_p0"]),
                produces=bindings["vx_p0"],
                canonical_variant_ids=("proj_decomp_x_p0",),
            ),
            "surface_proj_decomp_y_with_vmag": _bound_step(
                "surface_proj_decomp_y_with_vmag",
                variant_id="proj_decomp_y_p0",
                family="projectile.decomposition_vertical_launch",
                needs=(bindings["vm_p0"], bindings["th_p0"]),
                produces=bindings["vy_p0"],
                canonical_variant_ids=("proj_decomp_y_p0",),
            ),
            "surface_proj_vel_update_y_with_g": _bound_step(
                "surface_proj_vel_update_y_with_g",
                variant_id="proj_vel_update_y_p0_p1",
                family="projectile.velocity_update_y",
                needs=(bindings["vy_p0"], bindings["g"], bindings["dt_p0_p1"]),
                produces=bindings["vy_p1"],
                canonical_variant_ids=(
                    "lower_constraint_ay_free_flight_p0_p1",
                    "proj_vel_update_y_p0_p1",
                ),
            ),
            "surface_proj_vel_update_scalar_vertical_with_g": _bound_step(
                "surface_proj_vel_update_scalar_vertical_with_g",
                variant_id="proj_vel_update_y_p0_p1",
                family="projectile.velocity_update_y",
                needs=(bindings["vy_p0"], bindings["g"], bindings["dt_p0_p1"]),
                produces=bindings["vy_p1"],
                canonical_variant_ids=(
                    "lower_constraint_ay_free_flight_p0_p1",
                    "proj_vel_update_y_p0_p1",
                ),
            ),
            "surface_proj_vel_solve_vy0_with_g": _bound_step(
                "surface_proj_vel_solve_vy0_with_g",
                variant_id="proj_vel_update_y_solve_vy_start_p0_p1",
                family="projectile.velocity_update_y",
                needs=(bindings["vy_p1"], bindings["g"], bindings["dt_p0_p1"]),
                produces=bindings["vy_p0"],
                canonical_variant_ids=(
                    "lower_constraint_ay_free_flight_p0_p1",
                    "proj_vel_update_y_solve_vy_start_p0_p1",
                ),
            ),
            "surface_proj_vel_solve_t_with_g": _bound_step(
                "surface_proj_vel_solve_t_with_g",
                variant_id="proj_vel_update_y_solve_dt_p0_p1",
                family="projectile.velocity_update_y",
                needs=(bindings["vy_p0"], bindings["vy_p1"], bindings["g"]),
                produces=bindings["dt_p0_p1"],
                canonical_variant_ids=(
                    "lower_constraint_ay_free_flight_p0_p1",
                    "proj_vel_update_y_solve_dt_p0_p1",
                ),
            ),
            "surface_proj_vel_relation_y_with_g": _bound_step(
                "surface_proj_vel_relation_y_with_g",
                variant_id="proj_vel_relation_y_with_g_p0_p1",
                family="projectile.velocity_update_y",
                needs=(),
                produces=None,
                canonical_variant_ids=("lower_constraint_ay_free_flight_p0_p1",),
                match_variant_ids=(
                    "proj_vel_update_y_p0_p1",
                    "proj_vel_update_y_solve_vy_start_p0_p1",
                    "proj_vel_update_y_solve_dt_p0_p1",
                ),
            ),
            "surface_proj_vel_solve_scalar_v0_with_g": _bound_step(
                "surface_proj_vel_solve_scalar_v0_with_g",
                variant_id="proj_vel_update_y_solve_vy_start_p0_p1",
                family="projectile.velocity_update_y",
                needs=(bindings["vy_p1"], bindings["g"], bindings["dt_p0_p1"]),
                produces=bindings["vy_p0"],
                canonical_variant_ids=(
                    "lower_constraint_ay_free_flight_p0_p1",
                    "proj_vel_update_y_solve_vy_start_p0_p1",
                ),
            ),
            "surface_proj_vel_solve_scalar_t_with_g": _bound_step(
                "surface_proj_vel_solve_scalar_t_with_g",
                variant_id="proj_vel_update_y_solve_dt_p0_p1",
                family="projectile.velocity_update_y",
                needs=(bindings["vy_p0"], bindings["vy_p1"], bindings["g"]),
                produces=bindings["dt_p0_p1"],
                canonical_variant_ids=(
                    "lower_constraint_ay_free_flight_p0_p1",
                    "proj_vel_update_y_solve_dt_p0_p1",
                ),
            ),
            "surface_proj_vel_relation_scalar_vertical_with_g": _bound_step(
                "surface_proj_vel_relation_scalar_vertical_with_g",
                variant_id="proj_vel_relation_scalar_vertical_with_g_p0_p1",
                family="projectile.velocity_update_y",
                needs=(),
                produces=None,
                canonical_variant_ids=("lower_constraint_ay_free_flight_p0_p1",),
                match_variant_ids=(
                    "proj_vel_update_y_p0_p1",
                    "proj_vel_update_y_solve_vy_start_p0_p1",
                    "proj_vel_update_y_solve_dt_p0_p1",
                ),
            ),
            "surface_proj_disp_update_y_with_g": _bound_step(
                "surface_proj_disp_update_y_with_g",
                variant_id="proj_disp_update_y_p0_p1",
                family="projectile.displacement_update_y",
                needs=(bindings["vy_p0"], bindings["g"], bindings["dt_p0_p1"]),
                produces=bindings["dy_p0_p1"],
                canonical_variant_ids=(
                    "lower_constraint_ay_free_flight_p0_p1",
                    "proj_disp_update_y_p0_p1",
                ),
            ),
            "surface_proj_disp_solve_vy0_with_g": _bound_step(
                "surface_proj_disp_solve_vy0_with_g",
                variant_id="proj_disp_update_y_solve_vy_start_p0_p1",
                family="projectile.displacement_update_y",
                needs=(bindings["dy_p0_p1"], bindings["g"], bindings["dt_p0_p1"]),
                produces=bindings["vy_p0"],
                canonical_variant_ids=(
                    "lower_constraint_ay_free_flight_p0_p1",
                    "proj_disp_update_y_solve_vy_start_p0_p1",
                ),
            ),
            "surface_proj_disp_relation_y_with_g": _bound_step(
                "surface_proj_disp_relation_y_with_g",
                variant_id="proj_disp_relation_y_with_g_p0_p1",
                family="projectile.displacement_update_y",
                needs=(),
                produces=None,
                canonical_variant_ids=("lower_constraint_ay_free_flight_p0_p1",),
                match_variant_ids=(
                    "proj_disp_update_y_p0_p1",
                    "proj_disp_update_y_solve_vy_start_p0_p1",
                ),
            ),
            "surface_proj_disp_update_scalar_vertical_with_g": _bound_step(
                "surface_proj_disp_update_scalar_vertical_with_g",
                variant_id="proj_disp_update_y_p0_p1",
                family="projectile.displacement_update_y",
                needs=(bindings["vy_p0"], bindings["g"], bindings["dt_p0_p1"]),
                produces=bindings["dy_p0_p1"],
                canonical_variant_ids=(
                    "lower_constraint_ay_free_flight_p0_p1",
                    "proj_disp_update_y_p0_p1",
                ),
            ),
            "surface_proj_disp_solve_scalar_v0_with_g": _bound_step(
                "surface_proj_disp_solve_scalar_v0_with_g",
                variant_id="proj_disp_update_y_solve_vy_start_p0_p1",
                family="projectile.displacement_update_y",
                needs=(bindings["dy_p0_p1"], bindings["g"], bindings["dt_p0_p1"]),
                produces=bindings["vy_p0"],
                canonical_variant_ids=(
                    "lower_constraint_ay_free_flight_p0_p1",
                    "proj_disp_update_y_solve_vy_start_p0_p1",
                ),
            ),
            "surface_proj_disp_relation_scalar_vertical_with_g": _bound_step(
                "surface_proj_disp_relation_scalar_vertical_with_g",
                variant_id="proj_disp_relation_scalar_vertical_with_g_p0_p1",
                family="projectile.displacement_update_y",
                needs=(),
                produces=None,
                canonical_variant_ids=("lower_constraint_ay_free_flight_p0_p1",),
                match_variant_ids=(
                    "proj_disp_update_y_p0_p1",
                    "proj_disp_update_y_solve_vy_start_p0_p1",
                ),
            ),
            "surface_proj_vmag_comp": _bound_step(
                "surface_proj_vmag_comp",
                variant_id="proj_vmag_comp_p1",
                family="projectile.magnitude_composition",
                needs=(bindings["vx_p1"], bindings["vy_p1"]),
                produces=bindings["vm_p1"],
                canonical_variant_ids=("proj_vmag_comp_p1",),
            ),
        }
    elif scenario.id == "oblique_launch":
        bindings = oblique_launch_bindings(body=1)
        mapping = {
            "surface_proj_decomp_x_with_vmag": _bound_step(
                "surface_proj_decomp_x_with_vmag",
                variant_id="proj_decomp_x_p0",
                family="projectile.decomposition_horizontal",
                needs=(bindings["vm_p0"], bindings["th_p0"]),
                produces=bindings["vx_p0"],
                canonical_variant_ids=("proj_decomp_x_p0",),
            ),
            "surface_proj_decomp_y_with_vmag": _bound_step(
                "surface_proj_decomp_y_with_vmag",
                variant_id="proj_decomp_y_p0",
                family="projectile.decomposition_vertical_launch",
                needs=(bindings["vm_p0"], bindings["th_p0"]),
                produces=bindings["vy_p0"],
                canonical_variant_ids=("proj_decomp_y_p0",),
            ),
            "surface_oblique_top_vy_zero": _bound_step(
                "surface_oblique_top_vy_zero",
                variant_id="oblique_constraint_top_vy_zero_p1",
                family="projectile.constraint_top_vertical_velocity",
                needs=(),
                produces=bindings["vy_p1"],
                canonical_variant_ids=("oblique_constraint_top_vy_zero_p1",),
            ),
        }
    else:
        raise ValueError(f"Unsupported scenario for rule selector: {context.scenario_id}")

    try:
        return mapping[surface_id]
    except KeyError as exc:
        raise ValueError(f"Unsupported recognized surface: {surface_id}") from exc
