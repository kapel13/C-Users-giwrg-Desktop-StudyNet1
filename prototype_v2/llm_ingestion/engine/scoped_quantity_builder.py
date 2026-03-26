"""Two-tier builder: scoped quantity → QuantityRef.

Tier 1: LLM gives raw symbol + scope_kind + phase/segment hints.
Tier 2: Deterministic canonicalization + QuantityRef construction.

Returns either a QuantityRef or a structured IngestionIssue.
"""

from __future__ import annotations

from dataclasses import dataclass

from prototype_v2.llm_ingestion.application.dto import IngestionIssue
from prototype_v2.llm_ingestion.engine.response_parser import StatementScopedQuantity
from prototype_v2.subject_modules.physics.domain.quantities import (
    body_constant,
    gravity,
    segment,
    state,
)
from prototype_v2.subject_modules.physics.domain.quantity_ref import QuantityRef


# ── Result type ──────────────────────────────────────────────────

@dataclass(frozen=True)
class ScopedBuildResult:
    """Result of attempting to build a QuantityRef from a scoped quantity."""
    ref: QuantityRef | None = None
    issue: IngestionIssue | None = None

    @property
    def ok(self) -> bool:
        return self.ref is not None


# ── Tier 2: Symbol canonicalization ──────────────────────────────

_SYMBOL_CANON: dict[str, str] = {
    # Direct mappings (teacher symbol → core name)
    "g": "g",
    "m": "m",
    "theta": "th",
    "th": "th",
    "mu": "mu",
    "dt": "dt",
    "dx": "dx",
    "dy": "dy",
    "x": "x",
    "x0": "x",
    "y": "y",
    "y0": "y",
    "vx": "vx",
    "vx0": "vx",
    "vy": "vy",
    "vy0": "vy",
    "ax": "ax",
    "ay": "ay",
    "vm": "vm",
    "vm0": "vm",
    "vavgx": "vavgx",
    "vmeanx": "vavgx",
    "vx_avg": "vavgx",
    "vxavg": "vavgx",
    "vx_mean": "vavgx",
    "vxmean": "vavgx",
    "mean_velocity_x": "vavgx",
    "meanvelocityx": "vavgx",
    "average_velocity_x": "vavgx",
    "averagevelocityx": "vavgx",
    "n": "n",
    "f": "f",
    "fx": "fnx",
    "fnx": "fnx",
    "fny": "fny",
    "w": "w",
    "t": "dt",            # teacher "t" almost always means segment dt
    "height": "y",
    "initialheight": "y",
    "launchheight": "y",
}

# Symbols that are AMBIGUOUS without regime context.
# These are NOT silently defaulted — they produce an IngestionIssue
# when the regime context cannot disambiguate them.
_AMBIGUOUS_SYMBOLS: frozenset[str] = frozenset({
    "a",    # could be ax (1D) or acceleration magnitude
    "v",    # could be vx (1D) or vm (2D magnitude)
    "u",    # same as v
    "v0",   # could be vx (1D horizontal) or vm (2D projectile)
    "v_avg",
    "vavg",
    "v_mean",
    "vmean",
    "mean_velocity",
    "meanvelocity",
    "average_velocity",
    "averagevelocity",
})

# Symbols that need regime-dependent resolution:
# If any segment has tag "free_flight" AND body has decomposition
# (i.e. it's a 2D projectile), then v0/u → vm, v → vm.
_2D_PROJECTILE_OVERRIDES: dict[str, str] = {
    "v0": "vm",
    "u": "vm",
    "v": "vm",
    "a": "ay",   # in free_flight, the only acceleration is g (vertical)
}

# In 1D or horizontal-only contexts (constant_acceleration without
# free_flight), these resolve unambiguously.
_1D_OVERRIDES: dict[str, str] = {
    "v0": "vx",
    "u": "vx",
    "v": "vx",
    "a": "ax",
    "v_avg": "vavgx",
    "vavg": "vavgx",
    "v_mean": "vavgx",
    "vmean": "vavgx",
    "mean_velocity": "vavgx",
    "meanvelocity": "vavgx",
    "average_velocity": "vavgx",
    "averagevelocity": "vavgx",
}


def _has_decomposition_context(regime_tags: frozenset[str]) -> bool:
    """Detect if the regime context involves 2D projectile decomposition."""
    return "free_flight" in regime_tags


def _has_1d_context(regime_tags: frozenset[str]) -> bool:
    """Detect if the regime context is unambiguously 1D."""
    return bool(regime_tags) and "free_flight" not in regime_tags


def _canonicalize_symbol(
    raw_symbol: str,
    regime_tags: frozenset[str],
) -> str | None:
    """Tier 2: resolve teacher symbol to core quantity name.

    Returns None for ambiguous symbols that cannot be resolved
    from the available regime context.  The caller should emit
    an ``ambiguous_symbol`` IngestionIssue in that case.
    """
    normalized = raw_symbol.strip().lower()

    # Unicode normalization
    for source, target in (
        ("\\theta", "theta"),
        ("θ", "theta"),
        ("μ", "mu"),
        ("µ", "mu"),
        ("₀", "0"),
        ("²", "^2"),
        ("δx", "dx"),
        ("δy", "dy"),
        ("δt", "dt"),
        (" ", ""),
    ):
        normalized = normalized.replace(source, target)

    # Check regime-dependent overrides first for ambiguous symbols
    if normalized in _AMBIGUOUS_SYMBOLS:
        if _has_decomposition_context(regime_tags):
            return _2D_PROJECTILE_OVERRIDES.get(normalized)
        if _has_1d_context(regime_tags):
            return _1D_OVERRIDES.get(normalized)
        # No regime context → genuinely ambiguous, signal to caller
        return None

    return _SYMBOL_CANON.get(normalized, normalized)


# ── Tier 1: Scope validation + QuantityRef build ────────────────

def build_quantity_ref(
    scoped: StatementScopedQuantity,
    *,
    regime_tags: frozenset[str] = frozenset(),
    field_prefix: str = "given",
) -> ScopedBuildResult:
    """Build a QuantityRef from a scoped quantity, with structured error reporting.

    Args:
        scoped: The parsed scoped quantity from LLM output.
        regime_tags: Regime tags LOCAL to the segment(s) this quantity belongs to.
                     For state quantities: tags of adjacent segment(s).
                     For segment quantities: tags of that specific segment.
                     Must NOT be the global union of all segment tags — that
                     risks cross-regime canonicalization errors (see §11 notes).
        field_prefix: 'given' or 'goal', for issue field naming.
    """
    raw = scoped.symbol.strip()
    kind = scoped.scope_kind.strip()
    field_name = f"{field_prefix}:{raw}"

    if not raw:
        return ScopedBuildResult(issue=IngestionIssue(
            code="missing_symbol",
            severity="error",
            field=field_name,
            message="Scoped quantity has empty symbol.",
        ))

    if not kind:
        return ScopedBuildResult(issue=IngestionIssue(
            code="missing_scope_kind",
            severity="error",
            field=field_name,
            message=f"Scoped quantity '{raw}' has no scope_kind.",
        ))

    canonical = _canonicalize_symbol(raw, regime_tags)

    if canonical is None:
        return ScopedBuildResult(issue=IngestionIssue(
            code="ambiguous_symbol",
            severity="warning",
            field=field_name,
            message=(
                f"Symbol '{raw}' is ambiguous without sufficient regime "
                f"context (tags: {sorted(regime_tags) if regime_tags else 'none'}). "
                f"Use an explicit axis-qualified symbol (vx, vy, ax, vm, vavgx) instead."
            ),
        ))

    # ── Global ──
    if kind == "global":
        # Whitelist: only controlled global quantities are accepted.
        # This prevents the LLM from injecting arbitrary names into
        # the physics core's controlled vocabulary.
        _ALLOWED_GLOBALS = frozenset({"g"})
        if canonical == "g":
            return ScopedBuildResult(ref=gravity())
        return ScopedBuildResult(issue=IngestionIssue(
            code="unrecognized_global_quantity",
            severity="warning",
            field=field_name,
            message=(
                f"Global quantity '{raw}' (canonical: '{canonical}') "
                f"is not in the allowed globals whitelist. "
                f"Allowed: {sorted(_ALLOWED_GLOBALS)}."
            ),
        ))

    # ── Incompatible symbol/scope combinations ──
    _STATE_ONLY_SYMBOLS = frozenset({"vx", "vy", "vm", "x", "y", "th", "theta", "y0", "x0", "v0"})
    _SEGMENT_ONLY_SYMBOLS = frozenset({"dt", "dx", "dy", "ax", "ay", "am", "fx", "fnx", "fny", "vavgx", "w"})

    if kind == "state" and canonical in _SEGMENT_ONLY_SYMBOLS:
        return ScopedBuildResult(issue=IngestionIssue(
            code="incompatible_symbol_scope",
            severity="warning",
            field=field_name,
            message=(
                f"Symbol '{raw}' (canonical: '{canonical}') is interval-based "
                f"and is incompatible with scope_kind='state'."
            ),
        ))

    if kind == "segment" and canonical in _STATE_ONLY_SYMBOLS:
        return ScopedBuildResult(issue=IngestionIssue(
            code="incompatible_symbol_scope",
            severity="warning",
            field=field_name,
            message=(
                f"Symbol '{raw}' (canonical: '{canonical}') is point/state-based "
                f"and is incompatible with scope_kind='segment'."
            ),
        ))

    # ── Body constant ──
    if kind == "body_constant":
        if scoped.body is None:
            return ScopedBuildResult(issue=IngestionIssue(
                code="missing_phase_binding",
                severity="error",
                field=field_name,
                message=f"body_constant '{raw}' requires body index.",
            ))
        return ScopedBuildResult(ref=body_constant(canonical, scoped.body))

    # ── State ──
    if kind == "state":
        if not scoped.phase:
            return ScopedBuildResult(issue=IngestionIssue(
                code="missing_phase_binding",
                severity="error",
                field=field_name,
                message=f"State quantity '{raw}' requires phase.",
            ))
        if scoped.body is None:
            return ScopedBuildResult(issue=IngestionIssue(
                code="missing_phase_binding",
                severity="error",
                field=field_name,
                message=f"State quantity '{raw}' requires body index.",
            ))
        return ScopedBuildResult(ref=state(canonical, scoped.phase, scoped.body))

    # ── Segment ──
    if kind == "segment":
        if not scoped.from_phase or not scoped.to_phase:
            return ScopedBuildResult(issue=IngestionIssue(
                code="missing_phase_binding",
                severity="error",
                field=field_name,
                message=f"Segment quantity '{raw}' requires from_phase and to_phase.",
            ))
        if scoped.body is None:
            return ScopedBuildResult(issue=IngestionIssue(
                code="missing_phase_binding",
                severity="error",
                field=field_name,
                message=f"Segment quantity '{raw}' requires body index.",
            ))
        return ScopedBuildResult(
            ref=segment(canonical, scoped.from_phase, scoped.to_phase, scoped.body),
        )

    # ── Unknown scope_kind ──
    return ScopedBuildResult(issue=IngestionIssue(
        code="invalid_scope_shape",
        severity="error",
        field=field_name,
        message=f"Unknown scope_kind '{kind}' for quantity '{raw}'.",
    ))
