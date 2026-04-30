"""Degree-aware trig wrappers — single source of trig in physics/domain/.

Per ARCHITECTURE.md §IBD-3.

Convention: every angle quantity in this codebase is stored and exchanged
in DEGREES. Conversions to radians happen here, inside the wrappers,
never inside callers. The data boundary stays clean: `phi=30.0` always
means 30 degrees, regardless of which call-site reads it.

The module is the SINGLE place in `physics/domain/` allowed to import
`math.{sin,cos,tan,asin,acos,atan,atan2}`. All other modules import
from here. Enforcement: `tests/architecture/test_trig_imports.py`
(CI guard #2, ships in PR-06).

Why not radians-throughout: the LLM and the student both think in
degrees. Storing radians would require a degrees↔radians conversion
at both LLM ingestion (incoming) and PathTree rendering (outgoing),
with two more places where the conversion can be forgotten. Storing
degrees pushes the conversion to the single place that absolutely
must do it (numeric trig), which is also the place that already
imports math anyway.
"""

from __future__ import annotations

from math import acos, asin, atan, atan2, cos, degrees, radians, sin, tan


def sin_deg(x_deg: float) -> float:
    """sin(x) where x is in degrees."""
    return sin(radians(x_deg))


def cos_deg(x_deg: float) -> float:
    """cos(x) where x is in degrees."""
    return cos(radians(x_deg))


def tan_deg(x_deg: float) -> float:
    """tan(x) where x is in degrees."""
    return tan(radians(x_deg))


def asin_deg(x: float) -> float:
    """Arcsine returning degrees."""
    return degrees(asin(x))


def acos_deg(x: float) -> float:
    """Arccosine returning degrees."""
    return degrees(acos(x))


def atan_deg(x: float) -> float:
    """Arctangent returning degrees."""
    return degrees(atan(x))


def atan2_deg(y: float, x: float) -> float:
    """Two-argument arctangent returning degrees.

    Argument order matches `math.atan2(y, x)` — do NOT swap.
    """
    return degrees(atan2(y, x))
