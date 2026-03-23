"""Small deterministic skill recognizer for the current physics parser slices."""

from __future__ import annotations

import re

from prototype_v2.shared_kernel.contracts.exercise_context import ExerciseContext
from prototype_v2.shared_kernel.contracts.student_step import StudentStep
from prototype_v2.shared_kernel.domain.exceptions import InvariantViolation
from prototype_v2.student_input_parser.application.dto import RecognizedSurface
from prototype_v2.subject_modules.physics.domain.scenario import resolve_scenario


_LAUNCH_MAGNITUDE = r"(v|vm|v_mag|v0|u)"
_X_VEL_TERM = r"(vx0\*?t|t\*?vx0)"
_AX_T_TERM = r"(ax\*?t|t\*?ax)"
_SCALAR_A_T_TERM = r"(a\*?t|t\*?a)"
_HALF_AX_T2_TERM = r"(((1/2)|0\.5)\*?(ax\*?t\^2|t\^2\*?ax)|ax\*?t\^2/2|t\^2\*?ax/2)"
_HALF_AY_T2_TERM = r"(((1/2)|0\.5)\*?(ay\*?t\^2|t\^2\*?ay)|ay\*?t\^2/2|t\^2\*?ay/2)"
_GRAVITY_TIME_TERM = r"(g\*?t|t\*?g)"
_HALF_G_T2_TERM = r"(((1/2)|0\.5)\*?(g\*?t\^2|t\^2\*?g)|g\*?t\^2/2|t\^2\*?g/2)"


_SAME_LEVEL_PROJECTILE_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(rf"^(vx|vx0)={_LAUNCH_MAGNITUDE}\*?cos\(theta\)$"), "surface_proj_decomp_x_with_vmag"),
    (re.compile(rf"^(vy|vy0)={_LAUNCH_MAGNITUDE}\*?sin\(theta\)$"), "surface_proj_decomp_y_with_vmag"),
    (re.compile(rf"^vx=vx0\+{_AX_T_TERM}$"), "surface_proj_vel_update_x_with_ax"),
    (re.compile(rf"^(dx|x)=({_X_VEL_TERM})\+{_HALF_AX_T2_TERM}$"), "surface_proj_disp_update_x_with_ax"),
    (re.compile(r"^(v|vm|v_mag)=sqrt\(vx\^2\+vy\^2\)$"), "surface_proj_vmag_comp"),
    (re.compile(r"^(fnx|fnetx|fnet_x)=m\*?ax$"), "surface_newton_x_solve_fn"),
    (re.compile(r"^(fny|fnety|fnet_y)=m\*?ay$"), "surface_newton_y_solve_fn"),
)

_VERTICAL_THROW_TO_TOP_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"^vy=vy0\+ay\*?t$"), "surface_proj_vel_update_y_with_ay"),
    (re.compile(r"^v=v0\+ay\*?t$"), "surface_proj_vel_update_scalar_vertical_with_ay"),
    (re.compile(rf"^vy=vy0-{_GRAVITY_TIME_TERM}$"), "surface_proj_vel_update_y_with_g"),
    (re.compile(rf"^v=v0-{_GRAVITY_TIME_TERM}$"), "surface_proj_vel_update_scalar_vertical_with_g"),
    (re.compile(rf"^dy=((vy0\*?t)|(t\*?vy0))\+{_HALF_AY_T2_TERM}$"), "surface_proj_disp_update_y_with_ay"),
    (re.compile(rf"^dy=((vy0\*?t)|(t\*?vy0))-{_HALF_G_T2_TERM}$"), "surface_proj_disp_update_y_with_g"),
    (re.compile(r"^vy=0$"), "surface_vert_top_vy_zero"),
    (re.compile(r"^(fny|fnety|fnet_y)=m\*?ay$"), "surface_newton_y_solve_fn"),
)

_KINEMATICS_1D_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(rf"^vx=vx0\+{_AX_T_TERM}$"), "surface_kin_vel_update_x"),
    (re.compile(rf"^(dx|x)=({_X_VEL_TERM})\+{_HALF_AX_T2_TERM}$"), "surface_kin_disp_update_x"),
    (re.compile(rf"^v=v0\+{_SCALAR_A_T_TERM}$"), "surface_scalar_kin_vel_update_x"),
)

_ROUGH_SURFACE_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"^(fnx|fnetx|fnet_x)=m\*?ax$"), "surface_newton_x_solve_fn"),
    (re.compile(r"^w=m\*?g$"), "surface_dyn_weight_magnitude"),
    (re.compile(r"^n=w$"), "surface_rough_normal_equals_weight"),
    (re.compile(r"^f=mu\*?n$"), "surface_dyn_friction_solve_f"),
    (re.compile(r"^(fnx|fnetx|fnet_x)=fx-f$"), "surface_rough_net_force_solve_fn"),
)

_HORIZONTAL_LAUNCH_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(rf"^vx=vx0\+{_AX_T_TERM}$"), "surface_kin_vel_update_x"),
    (re.compile(rf"^(dx|x)=({_X_VEL_TERM})\+{_HALF_AX_T2_TERM}$"), "surface_kin_disp_update_x"),
    (re.compile(r"^vy0=0$"), "surface_hlaunch_vy0_zero"),
    (re.compile(rf"^vy=vy0-{_GRAVITY_TIME_TERM}$"), "surface_proj_vel_update_y_with_g"),
    (re.compile(rf"^v=v0-{_GRAVITY_TIME_TERM}$"), "surface_proj_vel_update_scalar_vertical_with_g"),
    (re.compile(rf"^dy=((vy0\*?t)|(t\*?vy0))-{_HALF_G_T2_TERM}$"), "surface_proj_disp_update_y_with_g"),
)

_OBLIQUE_AT_TIME_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(rf"^(vx|vx0)={_LAUNCH_MAGNITUDE}\*?cos\(theta\)$"), "surface_proj_decomp_x_with_vmag"),
    (re.compile(rf"^(vy|vy0)={_LAUNCH_MAGNITUDE}\*?sin\(theta\)$"), "surface_proj_decomp_y_with_vmag"),
    (re.compile(rf"^vy=vy0-{_GRAVITY_TIME_TERM}$"), "surface_proj_vel_update_y_with_g"),
    (re.compile(rf"^v=v0-{_GRAVITY_TIME_TERM}$"), "surface_proj_vel_update_scalar_vertical_with_g"),
    (re.compile(rf"^dy=((vy0\*?t)|(t\*?vy0))-{_HALF_G_T2_TERM}$"), "surface_proj_disp_update_y_with_g"),
    (re.compile(r"^(v|vm|v_mag)=sqrt\(vx\^2\+vy\^2\)$"), "surface_proj_vmag_comp"),
)

_OBLIQUE_LAUNCH_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(rf"^(vx|vx0)={_LAUNCH_MAGNITUDE}\*?cos\(theta\)$"), "surface_proj_decomp_x_with_vmag"),
    (re.compile(rf"^(vy|vy0)={_LAUNCH_MAGNITUDE}\*?sin\(theta\)$"), "surface_proj_decomp_y_with_vmag"),
    (re.compile(r"^vy=0$"), "surface_oblique_top_vy_zero"),
)

_OBLIQUE_LOWER_LANDING_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(rf"^(vx|vx0)={_LAUNCH_MAGNITUDE}\*?cos\(theta\)$"), "surface_proj_decomp_x_with_vmag"),
    (re.compile(rf"^(vy|vy0)={_LAUNCH_MAGNITUDE}\*?sin\(theta\)$"), "surface_proj_decomp_y_with_vmag"),
    (re.compile(rf"^vy=vy0-{_GRAVITY_TIME_TERM}$"), "surface_proj_vel_update_y_with_g"),
    (re.compile(rf"^v=v0-{_GRAVITY_TIME_TERM}$"), "surface_proj_vel_update_scalar_vertical_with_g"),
    (re.compile(rf"^dy=((vy0\*?t)|(t\*?vy0))-{_HALF_G_T2_TERM}$"), "surface_proj_disp_update_y_with_g"),
    (re.compile(r"^(v|vm|v_mag)=sqrt\(vx\^2\+vy\^2\)$"), "surface_proj_vmag_comp"),
)


def recognize_skill(
    step: StudentStep,
    context: ExerciseContext,
    *,
    allow_scalar_vertical_aliases: bool = False,
) -> RecognizedSurface | None:
    """Recognize only parser-local skill surfaces, without canonical binding."""

    try:
        scenario = resolve_scenario(context.scenario_id)
    except InvariantViolation:
        return None
    if context.body_count != scenario.body_count:
        return None
    if context.phase_count and context.phase_count != scenario.phase_count:
        return None

    if scenario.id == "projectile_same_level":
        patterns = _SAME_LEVEL_PROJECTILE_PATTERNS
    elif scenario.id == "vertical_throw_to_top":
        patterns = _VERTICAL_THROW_TO_TOP_PATTERNS
    elif scenario.id == "kinematics_1d_const_accel":
        patterns = _KINEMATICS_1D_PATTERNS
    elif scenario.id == "horizontal_rough_surface":
        patterns = _ROUGH_SURFACE_PATTERNS
    elif scenario.id == "horizontal_launch":
        patterns = _HORIZONTAL_LAUNCH_PATTERNS
    elif scenario.id == "oblique_at_time":
        patterns = _OBLIQUE_AT_TIME_PATTERNS
    elif scenario.id == "oblique_lower_landing":
        patterns = _OBLIQUE_LOWER_LANDING_PATTERNS
    elif scenario.id == "oblique_launch":
        patterns = _OBLIQUE_LAUNCH_PATTERNS
    else:
        return None

    for pattern, surface_id in patterns:
        if (
            surface_id in {
                "surface_proj_vel_update_scalar_vertical_with_ay",
                "surface_proj_vel_update_scalar_vertical_with_g",
            }
            and not allow_scalar_vertical_aliases
        ):
            continue
        if pattern.fullmatch(step.normalized_text):
            return RecognizedSurface(
                surface_id=surface_id,
                normalized_text=step.normalized_text,
            )

    return None
