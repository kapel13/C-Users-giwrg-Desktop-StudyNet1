"""Explicit quantity registry and alias policy for the StudyNet prototype.

This module is intentionally small and policy-focused. It defines:
- the long-term canonical quantity direction for upcoming migrations
- legacy surface/input aliases that remain accepted for compatibility
- the current engine-safe default output symbols used by teacher-facing flows
- conservative boundary canonicalization helpers for horizontal simple-1D use

Important:
- Legacy aliases remain valid input/validation symbols in this step.
- Horizontal simple-1D kinematics now migrates internally toward
  ``vx`` / ``vx0`` / ``x``.
- That migration is interpretation-layer only; this module still exposes the
  accepted registry without auto-rewriting caller input by itself.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class QuantityPolicy:
    """One registered quantity symbol plus its policy classification."""

    symbol: str
    classification: str
    description: str
    preferred_canonical: str | None = None
    engine_default_safe: bool = False
    notes: str = ""


CANONICAL_QUANTITY_ORDER: tuple[str, ...] = (
    "vx",
    "vx0",
    "vy",
    "vy0",
    "v_mag",
    "x",
    "h",
    "a",
    "t",
    "g",
    "m",
    "mu",
    "Fapp",
    "Fnet_x",
    "f",
    "N",
    "w",
    "theta",
)

LEGACY_ALIAS_ORDER: tuple[str, ...] = ("v", "v0", "s", "Fnet")

SUPPORTED_QUANTITY_ORDER: tuple[str, ...] = (
    CANONICAL_QUANTITY_ORDER + LEGACY_ALIAS_ORDER
)

ENGINE_SAFE_DEFAULT_QUANTITY_ORDER: tuple[str, ...] = (
    "v0",
    "v",
    "a",
    "t",
    "s",
    "h",
    "m",
    "g",
    "mu",
    "Fapp",
    "f",
    "w",
    "N",
    "Fnet",
)

CANONICAL_QUANTITY_KEYS: frozenset[str] = frozenset(CANONICAL_QUANTITY_ORDER)
LEGACY_ALIAS_KEYS: frozenset[str] = frozenset(LEGACY_ALIAS_ORDER)
SUPPORTED_QUANTITY_KEYS: frozenset[str] = frozenset(SUPPORTED_QUANTITY_ORDER)
ENGINE_SAFE_DEFAULT_QUANTITY_KEYS: frozenset[str] = frozenset(
    ENGINE_SAFE_DEFAULT_QUANTITY_ORDER
)

HORIZONTAL_CANONICAL_BY_LEGACY_ALIAS: dict[str, str] = {
    "v": "vx",
    "v0": "vx0",
    "s": "x",
}

LEGACY_ALIAS_BY_HORIZONTAL_CANONICAL: dict[str, str] = {
    canonical: legacy for legacy, canonical in HORIZONTAL_CANONICAL_BY_LEGACY_ALIAS.items()
}

HORIZONTAL_FORCE_CANONICAL_BY_LEGACY_ALIAS: dict[str, str] = {
    "Fnet": "Fnet_x",
}

LEGACY_ALIAS_BY_HORIZONTAL_FORCE_CANONICAL: dict[str, str] = {
    canonical: legacy for legacy, canonical in HORIZONTAL_FORCE_CANONICAL_BY_LEGACY_ALIAS.items()
}

VERTICAL_CANONICAL_BY_LEGACY_ALIAS: dict[str, str] = {
    "v": "vy",
    "v0": "vy0",
    "s": "h",
}

LEGACY_ALIAS_BY_VERTICAL_CANONICAL: dict[str, str] = {
    canonical: legacy for legacy, canonical in VERTICAL_CANONICAL_BY_LEGACY_ALIAS.items()
}


_QUANTITY_POLICIES: tuple[QuantityPolicy, ...] = (
    QuantityPolicy("vx", "canonical", "horizontal velocity component"),
    QuantityPolicy("vx0", "canonical", "initial horizontal velocity component"),
    QuantityPolicy("vy", "canonical", "vertical velocity component"),
    QuantityPolicy("vy0", "canonical", "initial vertical velocity component"),
    QuantityPolicy("v_mag", "canonical", "velocity or speed magnitude"),
    QuantityPolicy("x", "canonical", "horizontal displacement"),
    QuantityPolicy("h", "canonical", "vertical displacement or height", engine_default_safe=True),
    QuantityPolicy("a", "canonical", "scalar acceleration used by the current prototype", engine_default_safe=True),
    QuantityPolicy("t", "canonical", "time", engine_default_safe=True),
    QuantityPolicy("g", "canonical", "gravitational acceleration parameter", engine_default_safe=True),
    QuantityPolicy("m", "canonical", "mass", engine_default_safe=True),
    QuantityPolicy("mu", "canonical", "coefficient of friction", engine_default_safe=True),
    QuantityPolicy("Fapp", "canonical", "applied force", engine_default_safe=True),
    QuantityPolicy("Fnet_x", "canonical", "horizontal net force", notes="Transitional horizontal net-force canon for current rough-surface/simple-horizontal dynamics."),
    QuantityPolicy("f", "canonical", "friction force", engine_default_safe=True),
    QuantityPolicy("N", "canonical", "normal force", engine_default_safe=True),
    QuantityPolicy("w", "canonical", "weight", engine_default_safe=True),
    QuantityPolicy("theta", "canonical", "angle parameter"),
    QuantityPolicy(
        "v",
        "legacy_alias",
        "legacy scalar velocity or speed surface symbol",
        engine_default_safe=True,
        notes=(
            "Context-dependent compatibility alias. Do not silently rewrite to "
            "vx, vy, or v_mag in this step."
        ),
    ),
    QuantityPolicy(
        "v0",
        "legacy_alias",
        "legacy initial scalar velocity or speed surface symbol",
        engine_default_safe=True,
        notes=(
            "Context-dependent compatibility alias. Do not silently rewrite to "
            "vx0, vy0, or an initial magnitude quantity in this step."
        ),
    ),
    QuantityPolicy(
        "s",
        "legacy_alias",
        "legacy scalar displacement or distance surface symbol",
        engine_default_safe=True,
        notes=(
            "Context-dependent compatibility alias. Do not silently rewrite to "
            "x or h in this step."
        ),
    ),
    QuantityPolicy(
        "Fnet",
        "legacy_alias",
        "legacy scalar net-force surface symbol",
        engine_default_safe=True,
        notes=(
            "Boundary-compatible alias for the transitional horizontal canonical "
            "quantity Fnet_x. Do not silently treat it as interchangeable inside BFS."
        ),
    ),
)

_POLICY_BY_SYMBOL: dict[str, QuantityPolicy] = {
    policy.symbol: policy for policy in _QUANTITY_POLICIES
}


def get_quantity_registry() -> tuple[QuantityPolicy, ...]:
    """Return the full explicit quantity policy registry."""

    return _QUANTITY_POLICIES


def get_quantity_policy(symbol: str) -> QuantityPolicy | None:
    """Return the registered policy for one quantity symbol, if any."""

    return _POLICY_BY_SYMBOL.get(symbol)


def get_supported_quantity_symbols() -> tuple[str, ...]:
    """Return quantity symbols accepted by validation, in stable order."""

    return SUPPORTED_QUANTITY_ORDER


def get_engine_safe_default_quantity_symbols() -> tuple[str, ...]:
    """Return the symbols safest for the current default engine-compatible flow."""

    return ENGINE_SAFE_DEFAULT_QUANTITY_ORDER


def get_horizontal_canonical_symbol(symbol: str) -> str:
    """Return the horizontal canonical symbol for a legacy scalar alias.

    Non-legacy symbols are returned unchanged.
    """

    return HORIZONTAL_CANONICAL_BY_LEGACY_ALIAS.get(symbol, symbol)


def get_vertical_canonical_symbol(symbol: str) -> str:
    """Return the vertical canonical symbol for a legacy scalar alias.

    This helper is intentionally boundary-level only. The BFS engine must use
    the exact symbols already present in state.
    """

    return VERTICAL_CANONICAL_BY_LEGACY_ALIAS.get(symbol, symbol)


def canonicalize_horizontal_quantity_mapping(
    quantities: dict[str, float],
) -> dict[str, float]:
    """Return a copy with legacy horizontal aliases normalized to canonical keys.

    This helper is intentionally for *boundary-level* interpretation only.
    The path-discovery engine must not treat legacy and canonical symbols as
    interchangeable during BFS expansion.

    Precedence rule:
    - if both a canonical symbol and its legacy alias are present, keep the
      explicit canonical key and drop the alias
    - otherwise, rewrite the alias to its canonical horizontal key
    """

    canonicalized = dict(quantities)
    for legacy_symbol, canonical_symbol in HORIZONTAL_CANONICAL_BY_LEGACY_ALIAS.items():
        if legacy_symbol not in canonicalized:
            continue
        if canonical_symbol in canonicalized:
            del canonicalized[legacy_symbol]
            continue
        canonicalized[canonical_symbol] = canonicalized.pop(legacy_symbol)
    return canonicalized


def get_horizontal_force_canonical_symbol(symbol: str) -> str:
    """Return the horizontal-force canonical symbol for a legacy alias.

    Non-legacy symbols are returned unchanged.
    """

    return HORIZONTAL_FORCE_CANONICAL_BY_LEGACY_ALIAS.get(symbol, symbol)


def canonicalize_horizontal_force_quantity_mapping(
    quantities: dict[str, float],
) -> dict[str, float]:
    """Return a copy with legacy horizontal-force aliases normalized.

    This helper is boundary-level only. It must not be interpreted as
    engine/BFS quantity equivalence.
    """

    canonicalized = dict(quantities)
    for legacy_symbol, canonical_symbol in HORIZONTAL_FORCE_CANONICAL_BY_LEGACY_ALIAS.items():
        if legacy_symbol not in canonicalized:
            continue
        if canonical_symbol in canonicalized:
            del canonicalized[legacy_symbol]
            continue
        canonicalized[canonical_symbol] = canonicalized.pop(legacy_symbol)
    return canonicalized


def canonicalize_vertical_quantity_mapping(
    quantities: dict[str, float],
) -> dict[str, float]:
    """Return a copy with legacy vertical aliases normalized to canonical keys.

    This helper exists only for interpretation/exercise boundaries. It must not
    be treated as engine-level quantity equivalence during BFS discovery.

    Precedence rule mirrors the horizontal helper:
    - if both a canonical symbol and its legacy alias are present, keep the
      explicit canonical key and drop the alias
    - otherwise, rewrite the alias to its canonical vertical key
    """

    canonicalized = dict(quantities)
    for legacy_symbol, canonical_symbol in VERTICAL_CANONICAL_BY_LEGACY_ALIAS.items():
        if legacy_symbol not in canonicalized:
            continue
        if canonical_symbol in canonicalized:
            del canonicalized[legacy_symbol]
            continue
        canonicalized[canonical_symbol] = canonicalized.pop(legacy_symbol)
    return canonicalized


def is_supported_quantity(symbol: str) -> bool:
    """Return True when the symbol is accepted by the current registry."""

    return symbol in SUPPORTED_QUANTITY_KEYS


def is_canonical_quantity(symbol: str) -> bool:
    """Return True when the symbol is part of the long-term canonical direction."""

    return symbol in CANONICAL_QUANTITY_KEYS


def is_legacy_alias(symbol: str) -> bool:
    """Return True when the symbol is a legacy compatibility alias."""

    return symbol in LEGACY_ALIAS_KEYS
