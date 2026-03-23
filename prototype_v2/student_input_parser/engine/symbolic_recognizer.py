"""Small symbolic fallback recognizer for algebraic rearrangements."""

from __future__ import annotations

import re

from sympy import expand, simplify, together
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

from prototype_v2.shared_kernel.contracts.exercise_context import ExerciseContext
from prototype_v2.shared_kernel.contracts.student_step import StudentStep
from prototype_v2.student_input_parser.application.dto import RecognizedSurface

_TRANSFORMATIONS = standard_transformations + (
    implicit_multiplication_application,
    convert_xor,
)

_LOCAL_DICT = {
    "vx": parse_expr("vx"),
    "vx0": parse_expr("vx0"),
    "ax": parse_expr("ax"),
    "dy": parse_expr("dy"),
    "vy": parse_expr("vy"),
    "vy0": parse_expr("vy0"),
    "g": parse_expr("g"),
    "t": parse_expr("t"),
}

_TOKEN_RE = re.compile(r"[a-z_][a-z_0-9]*")
_SCALAR_1D_ALIAS_MAP = {
    "u": "vx0",
    "v0": "vx0",
    "v": "vx",
    "a": "ax",
}
_SCALAR_1D_PRODUCT_MAP = {
    "at": "a*t",
    "ta": "t*a",
}
_VERTICAL_GRAVITY_PRODUCT_MAP = {
    "gt": "g*t",
    "tg": "t*g",
}
_SCALAR_VERTICAL_ALIAS_MAP = {
    "v0": "vy0",
    "v": "vy",
}
_SCALAR_VERTICAL_DISPLACEMENT_ALIAS_MAP = {
    "v0": "vy0",
}
_KIN_VEL_CANONICAL_NUMERATOR = expand(
    together(
        simplify(
            parse_expr(
                "vx-(vx0+ax*t)",
                local_dict=_LOCAL_DICT,
                transformations=_TRANSFORMATIONS,
            )
        )
    ).as_numer_denom()[0]
)
_KIN_DISP_X_CANONICAL_NUMERATOR = expand(
    together(
        simplify(
            parse_expr(
                "dx-(vx0*t+ax*t^2/2)",
                local_dict=_LOCAL_DICT,
                transformations=_TRANSFORMATIONS,
            )
        )
    ).as_numer_denom()[0]
)
_KIN_AVG_X_CANONICAL_NUMERATOR = expand(
    together(
        simplify(
            parse_expr(
                "dx-((vx0+vx)*t/2)",
                local_dict=_LOCAL_DICT,
                transformations=_TRANSFORMATIONS,
            )
        )
    ).as_numer_denom()[0]
)
_VERTICAL_G_CANONICAL_NUMERATOR = expand(
    together(
        simplify(
            parse_expr(
                "vy-(vy0-g*t)",
                local_dict=_LOCAL_DICT,
                transformations=_TRANSFORMATIONS,
            )
        )
    ).as_numer_denom()[0]
)
_VERTICAL_DY_G_CANONICAL_NUMERATOR = expand(
    together(
        simplify(
            parse_expr(
                "dy-(vy0*t-g*t^2/2)",
                local_dict=_LOCAL_DICT,
                transformations=_TRANSFORMATIONS,
            )
        )
    ).as_numer_denom()[0]
)
_VERTICAL_GRAVITY_SCENARIOS = {
    "vertical_throw_to_top",
    "horizontal_launch",
    "oblique_at_time",
    "oblique_lower_landing",
}


def _replace_tokens(text: str, alias_map: dict[str, str]) -> str:
    """Replace identifier tokens without touching substrings inside other names."""

    def _replace(match: re.Match[str]) -> str:
        token = match.group(0)
        return alias_map.get(token, token)

    return _TOKEN_RE.sub(_replace, text)


def _canonicalize_scalar_1d_equation(normalized_text: str) -> str:
    """Rewrite school-scalar 1D notation into parser-safe symbolic notation."""

    canonical = normalized_text
    for source, target in _SCALAR_1D_PRODUCT_MAP.items():
        canonical = re.sub(rf"(?<![a-z_0-9]){source}(?![a-z_0-9])", target, canonical)
    return _replace_tokens(canonical, _SCALAR_1D_ALIAS_MAP)


def _parse_equation(normalized_text: str):
    """Parse one normalized equation line into sympy expressions."""

    if normalized_text.count("=") != 1:
        return None

    left_text, right_text = normalized_text.split("=", 1)
    if not left_text or not right_text:
        return None

    try:
        left_expr = parse_expr(
            left_text,
            local_dict=_LOCAL_DICT,
            transformations=_TRANSFORMATIONS,
        )
        right_expr = parse_expr(
            right_text,
            local_dict=_LOCAL_DICT,
            transformations=_TRANSFORMATIONS,
        )
    except Exception:
        return None

    return left_expr, right_expr


def _matches_canonical_equation(
    canonical_text: str,
    canonical_numerator,
):
    """Return parsed expressions when one equation matches a canonical family."""

    parsed = _parse_equation(canonical_text)
    if parsed is None:
        return None

    left_expr, right_expr = parsed
    numerator = expand(together(simplify(left_expr - right_expr)).as_numer_denom()[0])
    if (
        simplify(numerator - canonical_numerator) != 0
        and simplify(numerator + canonical_numerator) != 0
    ):
        return None
    return left_expr, right_expr


def _isolated_target_symbol(left_expr, right_expr, allowed_symbols: set[str]) -> str | None:
    """Return the isolated symbol when one side is exactly one allowed symbol."""

    for expr in (left_expr, right_expr):
        symbol_name = str(expr)
        if symbol_name in allowed_symbols:
            return symbol_name
    return None


def _surface_for_scalar_1d_target(target_symbol: str | None) -> str | None:
    """Map one isolated symbolic target to a parser surface id."""

    if target_symbol == "vx":
        return "surface_scalar_kin_vel_update_x"
    if target_symbol == "vx0":
        return "surface_scalar_kin_vel_solve_vx0"
    if target_symbol == "ax":
        return "surface_scalar_kin_vel_solve_ax"
    if target_symbol == "t":
        return "surface_scalar_kin_vel_solve_t"
    return None


def _surface_for_scalar_1d_relation(left_expr, right_expr) -> str | None:
    """Return one relation-level 1D surface when no single target is isolated."""

    left_text = str(left_expr)
    right_text = str(right_expr)
    if left_text in {"ax*t", "t*ax"} or right_text in {"ax*t", "t*ax"}:
        return "surface_scalar_kin_vel_relation_x"
    return None


def _recognize_scalar_1d_velocity(step: StudentStep) -> RecognizedSurface | None:
    """Recognize algebraic rearrangements of the 1D velocity law."""

    canonical_text = _canonicalize_scalar_1d_equation(step.normalized_text)
    parsed = _matches_canonical_equation(canonical_text, _KIN_VEL_CANONICAL_NUMERATOR)
    if parsed is None:
        return None

    left_expr, right_expr = parsed
    surface_id = _surface_for_scalar_1d_target(
        _isolated_target_symbol(left_expr, right_expr, {"vx", "vx0", "ax", "t"})
    )
    if surface_id is None:
        surface_id = _surface_for_scalar_1d_relation(left_expr, right_expr)
    if surface_id is None:
        return None

    return RecognizedSurface(
        surface_id=surface_id,
        normalized_text=step.normalized_text,
    )


def _recognize_scalar_1d_displacement_relation(step: StudentStep) -> RecognizedSurface | None:
    """Recognize relation-only algebraic forms of the 1D displacement law."""

    canonical_text = _canonicalize_scalar_1d_equation(step.normalized_text)
    parsed = _matches_canonical_equation(canonical_text, _KIN_DISP_X_CANONICAL_NUMERATOR)
    if parsed is None:
        return None

    left_expr, right_expr = parsed
    if _isolated_target_symbol(left_expr, right_expr, {"dx", "vx0", "ax", "t"}) is not None:
        return None

    return RecognizedSurface(
        surface_id="surface_scalar_kin_disp_relation_x",
        normalized_text=step.normalized_text,
    )


def _recognize_scalar_1d_average_velocity_relation(step: StudentStep) -> RecognizedSurface | None:
    """Recognize relation-only algebraic forms of the 1D average-velocity law."""

    canonical_text = _canonicalize_scalar_1d_equation(step.normalized_text)
    parsed = _matches_canonical_equation(canonical_text, _KIN_AVG_X_CANONICAL_NUMERATOR)
    if parsed is None:
        return None

    left_expr, right_expr = parsed
    if _isolated_target_symbol(left_expr, right_expr, {"dx", "vx0", "vx", "t"}) is not None:
        return None

    return RecognizedSurface(
        surface_id="surface_scalar_kin_avg_relation_x",
        normalized_text=step.normalized_text,
    )


def _canonicalize_vertical_gravity_equation(
    normalized_text: str,
    *,
    allow_scalar_aliases: bool,
) -> str:
    """Rewrite gravity-vertical notation into one symbolic canonical surface family."""

    canonical = normalized_text
    for source, target in _VERTICAL_GRAVITY_PRODUCT_MAP.items():
        canonical = re.sub(rf"(?<![a-z_0-9]){source}(?![a-z_0-9])", target, canonical)
    if allow_scalar_aliases:
        canonical = _replace_tokens(canonical, _SCALAR_VERTICAL_ALIAS_MAP)
    return canonical


def _canonicalize_vertical_displacement_equation(
    normalized_text: str,
    *,
    allow_scalar_aliases: bool,
) -> str:
    """Rewrite gravity-displacement notation into one symbolic canonical surface family."""

    canonical = normalized_text
    for source, target in _VERTICAL_GRAVITY_PRODUCT_MAP.items():
        canonical = re.sub(rf"(?<![a-z_0-9]){source}(?![a-z_0-9])", target, canonical)
    if allow_scalar_aliases:
        canonical = _replace_tokens(canonical, _SCALAR_VERTICAL_DISPLACEMENT_ALIAS_MAP)
    return canonical


def _surface_for_vertical_g_target(target_symbol: str | None) -> str | None:
    """Map one explicit vertical-gravity target to a parser surface id."""

    if target_symbol == "vy":
        return "surface_proj_vel_update_y_with_g"
    if target_symbol == "vy0":
        return "surface_proj_vel_solve_vy0_with_g"
    if target_symbol == "t":
        return "surface_proj_vel_solve_t_with_g"
    return None


def _surface_for_vertical_g_relation(left_expr, right_expr) -> str | None:
    """Return one explicit vertical relation surface when no target is isolated."""

    left_text = str(left_expr)
    right_text = str(right_expr)
    if left_text in {"g*t", "t*g"} or right_text in {"g*t", "t*g"}:
        return "surface_proj_vel_relation_y_with_g"
    return None


def _surface_for_scalar_vertical_g_target(target_symbol: str | None) -> str | None:
    """Map one scalar vertical-gravity target to a parser surface id."""

    if target_symbol == "vy":
        return "surface_proj_vel_update_scalar_vertical_with_g"
    if target_symbol == "vy0":
        return "surface_proj_vel_solve_scalar_v0_with_g"
    if target_symbol == "t":
        return "surface_proj_vel_solve_scalar_t_with_g"
    return None


def _surface_for_scalar_vertical_g_relation(left_expr, right_expr) -> str | None:
    """Return one scalar vertical relation surface when no target is isolated."""

    left_text = str(left_expr)
    right_text = str(right_expr)
    if left_text in {"g*t", "t*g"} or right_text in {"g*t", "t*g"}:
        return "surface_proj_vel_relation_scalar_vertical_with_g"
    return None


def _surface_for_vertical_dy_g_target(target_symbol: str | None) -> str | None:
    """Map one explicit vertical-displacement target to a parser surface id."""

    if target_symbol == "dy":
        return "surface_proj_disp_update_y_with_g"
    if target_symbol == "vy0":
        return "surface_proj_disp_solve_vy0_with_g"
    return None


def _surface_for_scalar_vertical_dy_g_target(target_symbol: str | None) -> str | None:
    """Map one scalar vertical-displacement target to a parser surface id."""

    if target_symbol == "dy":
        return "surface_proj_disp_update_scalar_vertical_with_g"
    if target_symbol == "vy0":
        return "surface_proj_disp_solve_scalar_v0_with_g"
    return None


def _surface_for_vertical_dy_g_relation() -> str:
    """Return the explicit vertical-displacement relation surface id."""

    return "surface_proj_disp_relation_y_with_g"


def _surface_for_scalar_vertical_dy_g_relation() -> str:
    """Return the scalar vertical-displacement relation surface id."""

    return "surface_proj_disp_relation_scalar_vertical_with_g"


def _recognize_vertical_gravity_velocity(
    step: StudentStep,
    *,
    allow_scalar_aliases: bool,
) -> RecognizedSurface | None:
    """Recognize safe vertical-gravity rearrangements in explicit or scalar form."""

    canonical_text = _canonicalize_vertical_gravity_equation(
        step.normalized_text,
        allow_scalar_aliases=allow_scalar_aliases,
    )
    parsed = _matches_canonical_equation(canonical_text, _VERTICAL_G_CANONICAL_NUMERATOR)
    if parsed is None:
        return None

    left_expr, right_expr = parsed
    target_symbol = _isolated_target_symbol(left_expr, right_expr, {"vy", "vy0", "t"})
    surface_id = (
        _surface_for_scalar_vertical_g_target(target_symbol)
        if allow_scalar_aliases
        else _surface_for_vertical_g_target(target_symbol)
    )
    if surface_id is None:
        surface_id = (
            _surface_for_scalar_vertical_g_relation(left_expr, right_expr)
            if allow_scalar_aliases
            else _surface_for_vertical_g_relation(left_expr, right_expr)
        )
    if surface_id is None:
        return None

    return RecognizedSurface(
        surface_id=surface_id,
        normalized_text=step.normalized_text,
    )


def _recognize_vertical_displacement(
    step: StudentStep,
    *,
    allow_scalar_aliases: bool,
) -> RecognizedSurface | None:
    """Recognize safe vertical-displacement rearrangements in explicit or scalar form."""

    canonical_text = _canonicalize_vertical_displacement_equation(
        step.normalized_text,
        allow_scalar_aliases=allow_scalar_aliases,
    )
    parsed = _matches_canonical_equation(canonical_text, _VERTICAL_DY_G_CANONICAL_NUMERATOR)
    if parsed is None:
        return None

    left_expr, right_expr = parsed
    target_symbol = _isolated_target_symbol(left_expr, right_expr, {"dy", "vy0", "t"})
    if target_symbol == "t":
        return None
    surface_id = (
        _surface_for_scalar_vertical_dy_g_target(target_symbol)
        if allow_scalar_aliases
        else _surface_for_vertical_dy_g_target(target_symbol)
    )
    if surface_id is None:
        surface_id = (
            _surface_for_scalar_vertical_dy_g_relation()
            if allow_scalar_aliases
            else _surface_for_vertical_dy_g_relation()
        )

    return RecognizedSurface(
        surface_id=surface_id,
        normalized_text=step.normalized_text,
    )


def recognize_symbolic_skill(
    step: StudentStep,
    context: ExerciseContext,
    *,
    allow_scalar_vertical_aliases: bool = False,
) -> RecognizedSurface | None:
    """Recognize a small safe subset of algebraic rearrangements symbolically."""

    if context.scenario_id == "kinematics_1d_const_accel":
        recognized = _recognize_scalar_1d_velocity(step)
        if recognized is not None:
            return recognized
        recognized = _recognize_scalar_1d_displacement_relation(step)
        if recognized is not None:
            return recognized
        return _recognize_scalar_1d_average_velocity_relation(step)
    if context.scenario_id in _VERTICAL_GRAVITY_SCENARIOS:
        recognized = _recognize_vertical_gravity_velocity(
            step,
            allow_scalar_aliases=False,
        )
        if recognized is not None:
            return recognized
        recognized = _recognize_vertical_displacement(
            step,
            allow_scalar_aliases=False,
        )
        if recognized is not None:
            return recognized
        if allow_scalar_vertical_aliases:
            recognized = _recognize_vertical_gravity_velocity(
                step,
                allow_scalar_aliases=True,
            )
            if recognized is not None:
                return recognized
            return _recognize_vertical_displacement(
                step,
                allow_scalar_aliases=True,
            )
    return None
