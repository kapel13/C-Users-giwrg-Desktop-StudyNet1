"""Smart-givens preloading (PR-13e).

Per ARCHITECTURE.md §"Smart-givens preloading (post-PR-13e)" + pr-details PR-13e.

When the ingestion layer builds the initial `SolverState` from a `ParsedExercise`,
this module preloads two categories of facts that a high-school student treats
as auxiliary givens (never as derivation steps):

1. **Regime constants** — declared per regime tag in `regime_rule_registry`:
     free_flight       → ax = 0, ay = -g (per segment)
     uniform_velocity  → ax = 0 (per segment)
     no_friction       → mu = 0 (per segment)

2. **Phase-event constants** — declared in `PHASE_EVENT_CONSTANTS` below:
     apex              → vy = 0 at the phase carrying this event
     same_level        → Δy = 0 across the span (first phase → same_level phase)

The output is a dict[QuantityRef, float] consumed by the ingestion use case
that builds `SolverState`. Quantities preloaded by this module are also
annotated in `SolverState.implied_keys` so `Path.from_steps` can later split
`PathDAG.initial_inputs` into `explicit_inputs` and `implied_inputs`.

Subject-agnostic invariant: this module is in Layer 3 (physics ingestion),
not Layer 1 (path_discovery BFS). The output is generic
`dict[QuantityRef, float]` — the BFS engine sees no physics knowledge.
"""

from __future__ import annotations

from dataclasses import dataclass

from prototype_v3.shared_kernel.domain import InvariantViolation, QuantityRef
from prototype_v3.subject_modules.physics.domain.parsed_exercise import ParsedExercise
from prototype_v3.subject_modules.physics.ingestion.engine.regime_rule_registry import (
    TAG_RULE_EFFECTS,
    ConstantSpec,
)


# ----------------------------------------------------------------------
# Phase-event constants
# ----------------------------------------------------------------------
@dataclass(frozen=True)
class PhaseEventConstant:
    """A constraint emitted by a phase event.

    `quantity_name` is the name of the QuantityRef to preload.
    `scope` indicates whether the constant is phase-scoped (the phase
    carrying the event) or span-scoped (from the body's first phase to the
    event-carrying phase).
    `expression` follows the same DSL as ConstantSpec.
    """

    quantity_name: str
    scope: str  # "phase" or "span_from_first"
    expression: str


PHASE_EVENT_CONSTANTS: dict[str, PhaseEventConstant] = {
    "apex": PhaseEventConstant(
        quantity_name="vy",
        scope="phase",
        expression="0",
    ),
    "same_level": PhaseEventConstant(
        quantity_name="dy",
        scope="span_from_first",
        expression="0",
    ),
}


# ----------------------------------------------------------------------
# Expression evaluator (minimal DSL — level Α per design decision D5)
# ----------------------------------------------------------------------
def _resolve_constant_value(spec: ConstantSpec, known: dict[str, float]) -> float:
    """Resolve a ConstantSpec expression against `exercise.known`.

    Supported patterns (anything else raises InvariantViolation):
      - Literal float: "0", "-9.81", "3.14"
      - Symbol lookup: "g" → known["g"]
      - Symbol negation: "-g" → -known["g"]
    """
    expr = spec.expression.strip()
    if not expr:
        raise InvariantViolation("empty ConstantSpec expression")

    # Try literal first.
    try:
        return float(expr)
    except ValueError:
        pass

    # Symbol negation (single `-` prefix followed by an identifier).
    if expr.startswith("-"):
        symbol = expr[1:].strip()
        if symbol and _is_simple_identifier(symbol):
            if symbol not in known:
                raise InvariantViolation(
                    f"ConstantSpec expression {expr!r} references unknown symbol {symbol!r}"
                )
            return -known[symbol]
        raise InvariantViolation(
            f"ConstantSpec expression {expr!r} not supported "
            f"(level Α evaluator: literal | symbol | -symbol only)"
        )

    # Symbol lookup.
    if _is_simple_identifier(expr):
        if expr not in known:
            raise InvariantViolation(f"ConstantSpec expression {expr!r} references unknown symbol")
        return known[expr]

    raise InvariantViolation(
        f"ConstantSpec expression {expr!r} not supported (level Α evaluator: literal | symbol | -symbol only)"
    )


def _is_simple_identifier(s: str) -> bool:
    """True if s is a simple Python-like identifier (no operators)."""
    return s.isidentifier()


# ----------------------------------------------------------------------
# Main preloader
# ----------------------------------------------------------------------
def preload_constants(exercise: ParsedExercise) -> dict[QuantityRef, float]:
    """Compute regime + phase-event constants to inject into the initial state.

    Returns a dict[QuantityRef, float] that the use case merges into the
    SolverState's `quantities` (with explicit `exercise.known` values winning
    on collision). The preloaded keys also become `SolverState.implied_keys`.
    """
    preloaded: dict[QuantityRef, float] = {}

    # Regime constants — per body × per segment × per regime tag.
    for body_timeline in exercise.body_timelines:
        body = body_timeline.body
        for segment_regime in body_timeline.segment_regimes:
            for tag in segment_regime.tags:
                effect = TAG_RULE_EFFECTS.get(tag)
                if effect is None or not effect.preloaded_constants:
                    continue
                for const_name, spec in effect.preloaded_constants:
                    ref = QuantityRef(
                        name=const_name,
                        phase=segment_regime.from_phase,
                        end_phase=segment_regime.to_phase,
                        body=body,
                    )
                    value = _resolve_constant_value(spec, exercise.known)
                    # Defensive: don't overwrite a value from a previous tag
                    # in the same segment — they should agree, but if they
                    # don't, raise so the test catches the inconsistency.
                    if ref in preloaded and preloaded[ref] != value:
                        raise InvariantViolation(
                            f"Conflicting preloaded constants for {ref.render()}: "
                            f"{preloaded[ref]} vs {value} (multi-tag segment "
                            f"with inconsistent regime constants)"
                        )
                    preloaded[ref] = value

    # Phase-event constants — per body × per phase event.
    for body_timeline in exercise.body_timelines:
        body = body_timeline.body
        first_phase = body_timeline.phases[0] if body_timeline.phases else None
        for phase_id, event_name in body_timeline.phase_events.items():
            constraint = PHASE_EVENT_CONSTANTS.get(event_name)
            if constraint is None:
                continue  # unknown event names are silently skipped
            ref = _build_phase_event_ref(constraint, phase_id, first_phase, body)
            if ref is None:
                continue  # event scope cannot be resolved (defensive)
            spec = ConstantSpec(expression=constraint.expression)
            value = _resolve_constant_value(spec, exercise.known)
            preloaded[ref] = value

    return preloaded


def _build_phase_event_ref(
    constraint: PhaseEventConstant,
    phase_id: str,
    first_phase: str | None,
    body: int,
) -> QuantityRef | None:
    """Build the QuantityRef for a phase-event constraint based on its scope."""
    if constraint.scope == "phase":
        return QuantityRef(name=constraint.quantity_name, phase=phase_id, body=body)
    if constraint.scope == "span_from_first":
        if first_phase is None or first_phase == phase_id:
            return None  # need a non-trivial span
        return QuantityRef(
            name=constraint.quantity_name,
            phase=first_phase,
            end_phase=phase_id,
            body=body,
        )
    return None  # unknown scope (defensive)
