"""
Minimal SymPy-based parser for student formula lines.

This is the first parser pass for the student-side recognizer pipeline.
It intentionally does NOT perform:
- line-to-rule matching
- checkpoint/state remapping
- substitution/result parsing
- DAG logic

V1 scope is limited to normalized equation lines of the form:
    lhs = rhs

and to the current StudyNet prototype's known quantity symbols.
"""

from __future__ import annotations

from dataclasses import dataclass
import re

from sympy import Eq, Symbol, expand, simplify, sqrt, together
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)
from prototype.physics_quantities import get_supported_quantity_symbols
from prototype.recognizer.pattern_registry import canonicalize_quantity_symbol


ALLOWED_SYMBOL_NAMES: tuple[str, ...] = get_supported_quantity_symbols()

ALLOWED_FUNCTION_NAMES: tuple[str, ...] = ("sqrt",)

_VERTICAL_FINAL_VELOCITY_ALIASES = frozenset(("v", "v_f", "v_Ï„ÎµÎ»"))
_VERTICAL_INITIAL_VELOCITY_ALIASES = frozenset(("v0", "v_0", "vâ‚€", "v_i", "v_Î±ÏÏ‡", "u"))
_VERTICAL_DISPLACEMENT_ALIASES = frozenset(("s", "d", "Î”s"))
_EXPLICIT_VERTICAL_TOKENS = frozenset(("vy", "vy0", "h", "g"))

_IDENTIFIER_RE = re.compile(r"[A-Za-z_][A-Za-z_0-9]*")
_ALIAS_TOKEN_RE = re.compile(r"μ|[A-Za-z_][A-Za-z_0-9]*")
_TRANSFORMATIONS = standard_transformations + (
    implicit_multiplication_application,
    convert_xor,
)
_LOCAL_DICT = {
    **{name: Symbol(name) for name in ALLOWED_SYMBOL_NAMES},
    "sqrt": sqrt,
}


@dataclass(frozen=True)
class ParsedEquationResult:
    parsed_ok: bool
    lhs_text: str | None = None
    rhs_text: str | None = None
    parsed_equation: str | None = None
    canonical_equation: str | None = None
    symbols_found: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()


def is_equation_line(line: str) -> bool:
    """Return True when a line is a simple equation candidate for V1 parsing."""

    if line.count("=") != 1:
        return False
    lhs, rhs = line.split("=", 1)
    return bool(lhs.strip()) and bool(rhs.strip())


def parse_equation_line(line: str) -> ParsedEquationResult:
    """Parse a normalized equation line into a canonical symbolic form.

    The returned canonical_equation is a normalized numerator form of:
        simplify(lhs - rhs)

    with sign normalization so algebraically equivalent rearrangements like:
    - Fnet = m*a
    - a = Fnet/m
    can collapse to the same canonical string.
    """

    if not is_equation_line(line):
        return ParsedEquationResult(
            parsed_ok=False,
            notes=("line is not a simple equation candidate",),
        )

    lhs_text, rhs_text = (part.strip() for part in line.split("=", 1))
    context = _infer_symbol_context(line)
    lhs_text = _canonicalize_alias_tokens(lhs_text, context)
    rhs_text = _canonicalize_alias_tokens(rhs_text, context)

    disallowed = _find_disallowed_identifiers(lhs_text, rhs_text)
    if disallowed:
        return ParsedEquationResult(
            parsed_ok=False,
            lhs_text=lhs_text,
            rhs_text=rhs_text,
            notes=(f"disallowed symbol/function(s): {', '.join(disallowed)}",),
        )

    try:
        lhs_expr = parse_expr(lhs_text, local_dict=_LOCAL_DICT, transformations=_TRANSFORMATIONS)
        rhs_expr = parse_expr(rhs_text, local_dict=_LOCAL_DICT, transformations=_TRANSFORMATIONS)
    except Exception as exc:
        return ParsedEquationResult(
            parsed_ok=False,
            lhs_text=lhs_text,
            rhs_text=rhs_text,
            notes=(f"parse failure: {exc.__class__.__name__}",),
        )

    parsed_equation = str(Eq(lhs_expr, rhs_expr, evaluate=False))
    canonical_equation = _canonicalize_equation(lhs_expr, rhs_expr)
    symbols_found = tuple(sorted(str(sym) for sym in (lhs_expr.free_symbols | rhs_expr.free_symbols)))

    return ParsedEquationResult(
        parsed_ok=True,
        lhs_text=lhs_text,
        rhs_text=rhs_text,
        parsed_equation=parsed_equation,
        canonical_equation=canonical_equation,
        symbols_found=symbols_found,
    )


def canonical_equations_equivalent(
    left_canonical: str | None,
    right_canonical: str | None,
) -> bool:
    """Return True when two canonical relation numerators are equivalent.

    Relation forms are treated as equivalent when one is either:
    - symbolically identical to the other, or
    - a non-zero scalar multiple of the other

    This is important because algebraically equivalent solved forms can yield
    different canonical numerators after denominator clearing, e.g.:
    - s = v0*t + 0.5*a*t^2
    - a = 2*(s - v0*t)/t^2
    """

    if not left_canonical or not right_canonical:
        return False

    try:
        left_expr = _parse_expression(left_canonical)
        right_expr = _parse_expression(right_canonical)
    except Exception:
        return False

    if simplify(left_expr - right_expr) == 0:
        return True

    if left_expr == 0 or right_expr == 0:
        return False

    try:
        ratio = simplify(left_expr / right_expr)
    except Exception:
        return False

    return bool(getattr(ratio, "is_number", False) and ratio != 0)


def _find_disallowed_identifiers(lhs_text: str, rhs_text: str) -> tuple[str, ...]:
    identifiers = tuple(dict.fromkeys(_IDENTIFIER_RE.findall(f"{lhs_text} {rhs_text}")))
    disallowed = [
        name for name in identifiers
        if name not in ALLOWED_SYMBOL_NAMES and name not in ALLOWED_FUNCTION_NAMES
    ]
    return tuple(disallowed)


def _canonicalize_equation(lhs_expr: object, rhs_expr: object) -> str:
    diff = simplify(lhs_expr - rhs_expr)
    numerator, _denominator = together(diff).as_numer_denom()
    expanded = expand(numerator)
    negated = expand(-expanded)
    return str(expanded) if str(expanded) <= str(negated) else str(negated)


def _parse_expression(text: str):
    return parse_expr(text, local_dict=_LOCAL_DICT, transformations=_TRANSFORMATIONS)


def _canonicalize_alias_tokens(text: str, context: str = "default") -> str:
    """Rewrite recognized surface tokens to parser-safe canonical symbols."""

    def _replace(match: re.Match[str]) -> str:
        token = match.group(0)
        if token in ALLOWED_FUNCTION_NAMES:
            return token
        if context == "vertical":
            lowered = token.lower()
            if lowered in _VERTICAL_FINAL_VELOCITY_ALIASES:
                return "vy"
            if lowered in _VERTICAL_INITIAL_VELOCITY_ALIASES:
                return "vy0"
            if lowered in _VERTICAL_DISPLACEMENT_ALIASES:
                return "h"
        canonical = canonicalize_quantity_symbol(token)
        return canonical if canonical is not None else token

    return _ALIAS_TOKEN_RE.sub(_replace, text)


def _infer_symbol_context(text: str) -> str:
    """Infer whether one equation line should prefer vertical alias mapping."""

    tokens = {match.group(0).lower() for match in _ALIAS_TOKEN_RE.finditer(text)}
    if not tokens:
        return "default"

    has_explicit_vertical = bool(tokens & _EXPLICIT_VERTICAL_TOKENS)
    has_legacy_vertical_velocity = bool(
        tokens & (_VERTICAL_FINAL_VELOCITY_ALIASES | _VERTICAL_INITIAL_VELOCITY_ALIASES)
    )
    has_legacy_vertical_displacement = bool(tokens & _VERTICAL_DISPLACEMENT_ALIASES)

    if has_explicit_vertical:
        return "vertical"
    if "g" in tokens and (has_legacy_vertical_velocity or has_legacy_vertical_displacement):
        return "vertical"
    return "default"
