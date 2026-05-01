"""Three-tier symbol canonicalization (PR-14).

Per ARCHITECTURE.md §"Canonicalization policy (C5 — RESOLVED)" + pr-details PR-14.

This module is the **single source of truth** for «what counts as a valid
physics symbol» in the v3 ingestion pipeline. It operates on LLM-emitted
JSON keys in `ParsedExercise.known`, in every `GoalSpec.quantity`, and in
every `GoalSpec.extra_known` key — not on the Greek statement text.
The LLM's job in Step 1 (CoT) is to interpret the Greek and pick the
correct canonical; this module's job is to validate and silently rewrite a
small, deliberate set of safe aliases.

Three disjoint sets:

  CANONICAL_SET       — accepted as-is (identity).
  SAFE_ALIASES        — silent 1:1 unambiguous mappings (K → Ek, θ → th, …).
  AMBIGUOUS_FORBIDDEN — hard-rejected; disambiguation requires physics
                        reasoning that lives in the LLM's Step 1 CoT.

Indexed forces (`F<i>`, `fx<i>`, `fy<i>`, `fs<i>`, `fn<i>`, `th_F<i>`,
`W_F<i>`) are matched by regex rather than enumerated.

Module-import-time invariant `_validate_disjoint_sets()` asserts the three
sets are pairwise disjoint AND every value in `SAFE_ALIASES` appears in
`CANONICAL_SET`. Drift surfaces immediately on import, not on first
`canonicalize()` call.

Public API:
  canonicalize(symbol) -> str
      Returns canonical form, or raises AmbiguousSymbol / UnknownSymbol.
  build_scoped_quantity(symbol, scope) -> QuantityRef
      Combines canonicalize() with scope validation. Raises ScopeMismatch
      if the symbol's required scope kind doesn't match the supplied scope.
  ScopeKind
      Tagged-union helper for constructing scope arguments to
      build_scoped_quantity (state / segment / body / global).

What's NOT in this PR (deferred to PR-15a):
  - Pydantic field validators in `parsed_exercise.py` calling canonicalize.
  - Stage 2 retry feedback construction from AmbiguousSymbol exceptions.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from prototype_v3.shared_kernel.domain import (
    AmbiguousSymbol,
    InvariantViolation,
    QuantityRef,
    ScopeMismatch,
    UnknownSymbol,
)

# ----------------------------------------------------------------------
# Three disjoint sets
# ----------------------------------------------------------------------
CANONICAL_SET: frozenset[str] = frozenset(
    {
        # kinematics (state, segment)
        "x",
        "y",
        "vx",
        "vy",
        "vm",
        "vs",
        "ax",
        "ay",
        "as",
        "an_perp",
        "dx",
        "dy",
        "ds",
        "dt",
        # dynamics
        "g",
        "m",
        "mu",
        "n",
        "w",
        "f",
        "phi",
        "th",
        "fx_friction",
        "fs_friction",
        "fnx",
        "fny",
        "fns",
        "fnn",
        "gs",
        "gn",  # PR-13e.1 inclined-plane gravity components
        # energy / work
        "Ek",
        "Ug",
        "Em",
        "W_gravity",
        "W_friction",
        "W_net",
        "W_applied",
    }
)

SAFE_ALIASES: dict[str, str] = {
    # Unicode → ASCII
    "θ": "th",
    "Θ": "th",
    "φ": "phi",
    "Φ": "phi",
    "μ": "mu",
    # Energy textbook short forms
    "K": "Ek",
    "Kc": "Ek",
    "K_c": "Ek",
    "U": "Ug",
    "U_g": "Ug",
    "Up": "Ug",
    "E": "Em",
    "E_μηχ": "Em",
    "E_mech": "Em",
    # Greek work forms
    "W_β": "W_gravity",
    "W_βάρους": "W_gravity",
    "W_w": "W_gravity",
    "W_τ": "W_friction",
    "W_τριβής": "W_friction",
    "W_ολ": "W_net",
    "W_ολικό": "W_net",
    "W_total": "W_net",
    "W_εξ": "W_applied",
    "W_F_total": "W_applied",
    "W_F_ολ": "W_applied",
    "W_applied_total": "W_applied",
    "W_F_sum": "W_applied",
}

AMBIGUOUS_FORBIDDEN: frozenset[str] = frozenset(
    {
        "v",
        "v0",
        "v_0",
        "u",
        "a",
        "a0",
        "fx",
        "fy",
        "F",
        "W_F",
    }
)


# ----------------------------------------------------------------------
# Indexed-force regex
# ----------------------------------------------------------------------
_INDEXED_FORCE_RE = re.compile(
    r"^(?:"
    r"F\d+"  # F1, F2, ...
    r"|f[xysn]\d+"  # fx1, fy1, fs1, fn1
    r"|th_F\d+"  # th_F1
    r"|W_F\d+"  # W_F1
    r")$"
)


def _matches_indexed_force(symbol: str) -> bool:
    return bool(_INDEXED_FORCE_RE.match(symbol))


# ----------------------------------------------------------------------
# Disjoint-set invariant — runs at import time
# ----------------------------------------------------------------------
def _validate_disjoint_sets() -> None:
    """Module-import-time invariant: the three sets are pairwise disjoint
    and every SAFE_ALIASES value is in CANONICAL_SET.

    Catches accidental drift if a contributor adds a key in two places.
    Failure raises InvariantViolation immediately on import.
    """
    overlap_canon_alias = CANONICAL_SET & SAFE_ALIASES.keys()
    if overlap_canon_alias:
        raise InvariantViolation(
            f"CANONICAL_SET overlaps with SAFE_ALIASES keys: {sorted(overlap_canon_alias)}"
        )
    overlap_canon_forbidden = CANONICAL_SET & AMBIGUOUS_FORBIDDEN
    if overlap_canon_forbidden:
        raise InvariantViolation(
            f"CANONICAL_SET overlaps with AMBIGUOUS_FORBIDDEN: {sorted(overlap_canon_forbidden)}"
        )
    overlap_alias_forbidden = SAFE_ALIASES.keys() & AMBIGUOUS_FORBIDDEN
    if overlap_alias_forbidden:
        raise InvariantViolation(
            f"SAFE_ALIASES keys overlap with AMBIGUOUS_FORBIDDEN: {sorted(overlap_alias_forbidden)}"
        )
    non_canonical_targets = set(SAFE_ALIASES.values()) - CANONICAL_SET
    if non_canonical_targets:
        raise InvariantViolation(
            f"SAFE_ALIASES targets not in CANONICAL_SET: {sorted(non_canonical_targets)}"
        )


_validate_disjoint_sets()


# ----------------------------------------------------------------------
# Helpful suggestions for AMBIGUOUS_FORBIDDEN
# ----------------------------------------------------------------------
_AMBIGUOUS_SUGGESTIONS: dict[str, list[str]] = {
    "v": ["vx", "vy", "vm", "vs"],
    "v0": ["vx", "vy", "vm"],
    "v_0": ["vx", "vy", "vm"],
    "u": ["vx", "vy", "vm"],
    "a": ["ax", "ay", "as"],
    "a0": ["ax", "ay", "as"],
    "fx": ["fx1, fx2, ... (applied)", "fnx (net)"],
    "fy": ["fy1, fy2, ... (applied)", "fny (net)"],
    "F": ["F1, F2, ... (indexed external force)"],
    "W_F": ["W_F1, W_F2, ... (single-force work)", "W_applied (sum of all)"],
}


def _ambiguous_message(symbol: str) -> str:
    suggestions = _AMBIGUOUS_SUGGESTIONS.get(symbol, [])
    suggested_str = ", ".join(suggestions) if suggestions else "<none documented>"
    return (
        f"{symbol!r} is context-dependent — the LLM must disambiguate in Step 1 (CoT) "
        f"and emit one of the canonical forms (e.g. {suggested_str}). "
        f"The canonicalizer does not infer physics meaning from regime tags."
    )


def _unknown_message(symbol: str) -> str:
    return (
        f"{symbol!r} is not in CANONICAL_SET, SAFE_ALIASES, or AMBIGUOUS_FORBIDDEN, "
        f"and does not match any indexed-force pattern. If this is a legitimate "
        f"physics quantity, add it to CANONICAL_SET in scoped_quantity_builder.py; "
        f"otherwise this is an LLM extraction bug."
    )


# ----------------------------------------------------------------------
# canonicalize — three-tier policy
# ----------------------------------------------------------------------
def canonicalize(symbol: str) -> str:
    """Map an LLM-emitted symbol to its canonical form.

    Returns:
        The symbol itself if in CANONICAL_SET (identity).
        The mapped symbol if in SAFE_ALIASES (silent).
        The symbol itself if it matches an indexed-force pattern.

    Raises:
        AmbiguousSymbol: symbol is in AMBIGUOUS_FORBIDDEN. Message includes
            concrete canonical alternatives (`v` → suggest `vx`, `vy`, `vm`).
        UnknownSymbol: symbol is not in any tier and doesn't match a regex.
    """
    if symbol in CANONICAL_SET:
        return symbol
    if symbol in SAFE_ALIASES:
        return SAFE_ALIASES[symbol]
    if symbol in AMBIGUOUS_FORBIDDEN:
        raise AmbiguousSymbol(_ambiguous_message(symbol))
    if _matches_indexed_force(symbol):
        return symbol
    raise UnknownSymbol(_unknown_message(symbol))


# ----------------------------------------------------------------------
# Scope binding
# ----------------------------------------------------------------------
# Symbol → required scope kind. Indexed forms (handled separately because
# they don't appear in CANONICAL_SET) all require segment scope.
_STATE_SCOPED: frozenset[str] = frozenset({"x", "y", "vx", "vy", "vm", "vs", "Ek", "Ug", "Em", "th"})
_SEGMENT_SCOPED: frozenset[str] = frozenset(
    {
        "dx",
        "dy",
        "ds",
        "dt",
        "ax",
        "ay",
        "as",
        "an_perp",
        "fnx",
        "fny",
        "fns",
        "fnn",
        "fx_friction",
        "fs_friction",
        "gs",
        "gn",
        "phi",
        "n",
        "w",
        "f",
        "W_gravity",
        "W_friction",
        "W_net",
        "W_applied",
    }
)
_BODY_SCOPED: frozenset[str] = frozenset({"m", "mu"})
_GLOBAL_SCOPED: frozenset[str] = frozenset({"g"})


@dataclass(frozen=True)
class ScopeKind:
    """Tagged scope descriptor for build_scoped_quantity.

    Construct via the four classmethods:
      ScopeKind.state(phase, body)
      ScopeKind.segment(from_phase, to_phase, body)
      ScopeKind.body(body)
      ScopeKind.global_()
    """

    kind: str  # "state" | "segment" | "body" | "global"
    phase: str | None = None
    end_phase: str | None = None
    body: int | None = None

    @classmethod
    def state(cls, *, phase: str, body: int) -> ScopeKind:
        return cls(kind="state", phase=phase, body=body)

    @classmethod
    def segment(cls, *, from_phase: str, to_phase: str, body: int) -> ScopeKind:
        return cls(kind="segment", phase=from_phase, end_phase=to_phase, body=body)

    @classmethod
    def body_constant(cls, *, body: int) -> ScopeKind:
        return cls(kind="body", body=body)

    @classmethod
    def global_(cls) -> ScopeKind:
        return cls(kind="global")


def _required_scope_kind(canonical: str) -> str:
    """Return the required scope kind ('state', 'segment', 'body', 'global')
    for a canonical symbol. Indexed forms always require 'segment'."""
    if canonical in _STATE_SCOPED:
        return "state"
    if canonical in _SEGMENT_SCOPED:
        return "segment"
    if canonical in _BODY_SCOPED:
        return "body"
    if canonical in _GLOBAL_SCOPED:
        return "global"
    if _matches_indexed_force(canonical):
        return "segment"
    # Should never reach here if canonicalize() returned successfully.
    raise InvariantViolation(
        f"No scope binding declared for canonical symbol {canonical!r} "
        f"(scope-binding tables in scoped_quantity_builder.py are out of sync "
        f"with CANONICAL_SET; this is a codebase bug)"
    )


def build_scoped_quantity(symbol: str, scope: ScopeKind) -> QuantityRef:
    """Canonicalize `symbol` then build a scope-validated QuantityRef.

    Raises:
        AmbiguousSymbol / UnknownSymbol: from canonicalize().
        ScopeMismatch: symbol's required scope kind doesn't match `scope.kind`.
    """
    canonical = canonicalize(symbol)
    required = _required_scope_kind(canonical)
    if required != scope.kind:
        raise ScopeMismatch(f"symbol {canonical!r} must be {required}-scoped, got {scope.kind}-scoped")
    if required == "state":
        assert scope.phase is not None and scope.body is not None
        return QuantityRef(name=canonical, phase=scope.phase, body=scope.body)
    if required == "segment":
        assert scope.phase is not None and scope.end_phase is not None and scope.body is not None
        return QuantityRef(
            name=canonical,
            phase=scope.phase,
            end_phase=scope.end_phase,
            body=scope.body,
        )
    if required == "body":
        assert scope.body is not None
        return QuantityRef(name=canonical, body=scope.body)
    # required == "global"
    return QuantityRef(name=canonical)


__all__ = [
    "AMBIGUOUS_FORBIDDEN",
    "CANONICAL_SET",
    "SAFE_ALIASES",
    "ScopeKind",
    "build_scoped_quantity",
    "canonicalize",
]
