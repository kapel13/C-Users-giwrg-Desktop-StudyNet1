"""Shared exceptions for prototype_v3.

Per ARCHITECTURE.md §"Stage 2 — Cross-reference validation" + §"scoped_quantity_builder.py" + §"interaction_rules.py".

What's CARRIED OVER from v2:
  - PrototypeV3Error   (renamed from PrototypeV2Error; base class)
  - InvariantViolation (raised by ValueObject contract checks,
                        QuantityRef.from_render on malformed input,
                        SolverState invariant breaks)

What's NEW in v3 (defined here for shared visibility — implementations
attach in PR-14 / PR-11 respectively):
  - AmbiguousSymbol      raised by scoped_quantity_builder.canonicalize()
                         when LLM emits a symbol in AMBIGUOUS_FORBIDDEN.
  - UnknownSymbol        raised when an LLM-emitted symbol is not in any
                         of CANONICAL_SET / SAFE_ALIASES / AMBIGUOUS_FORBIDDEN.
  - ScopeMismatch        raised by scoped_quantity_builder.build_scoped_quantity()
                         when a canonical symbol is paired with the wrong
                         scope kind (e.g. `Ek` with a segment scope, or
                         `W_gravity` with a state scope).
  - ConfigurationError   raised by interaction_rules generators when a
                         configuration is out-of-scope for v3.0 (e.g.
                         cross-frame N3 pair).
  - RuleSkipped          raised by `compute_fn` callbacks (or helpers like
                         `safe_div`) to signal that a rule cannot fire
                         under the current state. The BFS engine catches
                         this exception specifically and skips the rule.
                         Inherits from `ValueError` for backward compat
                         with pre-PR-A4 tests using `pytest.raises(ValueError)`
                         against safe_div / domain raises.
"""

from __future__ import annotations


class PrototypeV3Error(Exception):
    """Base exception for prototype_v3."""


class InvariantViolation(PrototypeV3Error):
    """Raised when a value object or entity invariant is broken."""


class AmbiguousSymbol(PrototypeV3Error):
    """LLM emitted a symbol that requires physics reasoning to disambiguate.

    Surfaced by `scoped_quantity_builder.canonicalize()` for entries in
    AMBIGUOUS_FORBIDDEN (`v`, `v0`, `u`, `a`, `fx`/`fy`/`F` without index,
    `W_F` without index). Triggers a Stage 2 retry with `validation_feedback`
    that lists the concrete canonical alternatives.
    """


class UnknownSymbol(PrototypeV3Error):
    """LLM emitted a symbol that is not in any canonical set.

    Indicates either an LLM hallucination (extraction bug — fix in retry)
    or a missing canonical entry (codebase bug — fix in `quantities.py`).
    """


class ScopeMismatch(PrototypeV3Error):
    """A canonical symbol was paired with the wrong scope kind.

    Surfaced by `scoped_quantity_builder.build_scoped_quantity()` when the
    caller-provided scope contradicts the symbol's documented scope binding.
    Examples:
      - `Ek` (state-scoped) given a segment scope → ScopeMismatch.
      - `W_gravity` (segment-scoped) given a state scope → ScopeMismatch.
      - `phi` (segment-scoped, per-incline-segment) given a state scope.
      - `g` (global) given a body scope.
    The error message names the symbol and the expected vs supplied scope.
    """


class ConfigurationError(PrototypeV3Error):
    """A configuration is structurally valid but out-of-scope for v3.0.

    Used by `interaction_rules.newton_third_law_linking_rules` when a pair
    crosses physics frames (one body flat, the other inclined) — v3.0 does
    not model the trig mediation needed; the operator is asked to model
    the interaction differently or wait for a v3.x curriculum extension.
    """


class RuleSkipped(PrototypeV3Error, ValueError):
    """Raised by `compute_fn` callbacks (or numeric helpers) to signal that
    a rule cannot fire under the current state.

    Caught by the BFS engine (`path_discovery.engines.numerical_bfs.discovery_engine`)
    so that a guard like «cos(φ) ≈ 0; cannot solve» becomes a silent rule
    skip rather than an error propagation.

    Inherits from `ValueError` for backward compatibility — pre-PR-A4 test
    suites and `safe_div` raised plain `ValueError`, and external callers
    using `pytest.raises(ValueError, ...)` against rule compute_fn callbacks
    or `safe_div` continue to pass.

    The BFS engine catches `RuleSkipped` (not `ValueError`) directly, so a
    buggy `compute_fn` that accidentally raises `ValueError` via a typo
    (e.g. `int("abc")`) propagates instead of being silently absorbed —
    closes finding 3.2 of post-implementation review 2026-05-04.
    """
