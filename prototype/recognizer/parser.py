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


ALLOWED_SYMBOL_NAMES: tuple[str, ...] = (
    "v0",
    "v",
    "a",
    "t",
    "s",
    "m",
    "g",
    "mu",
    "Fapp",
    "f",
    "w",
    "N",
    "Fnet",
)

ALLOWED_FUNCTION_NAMES: tuple[str, ...] = ("sqrt",)

_IDENTIFIER_RE = re.compile(r"[A-Za-z_][A-Za-z_0-9]*")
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
