"""Smart-givens preloading (PR-13e + PR-13e.1).

Per ARCHITECTURE.md §"Smart-givens preloading (post-PR-13e)" + pr-details PR-13e.

When the ingestion layer builds the initial `SolverState` from a `ParsedExercise`,
this module preloads two categories of facts that a high-school student treats
as auxiliary givens (never as derivation steps):

1. **Regime constants** — declared per regime tag in `regime_rule_registry`:
     free_flight       → ax = 0, ay = -g (per segment)
     uniform_velocity  → ax = 0 (per segment)
     no_friction       → mu = 0 (per segment)
     inclined_plane    → gs = g*sin(phi), gn = g*cos(phi) (per segment, PR-13e.1)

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

ConstantSpec mini-DSL (level Β as of PR-13e.1):
- Literal float: "0", "-9.81", "3.14"
- Symbol lookup: "g" → known["g"]; if not global, falls back to segment-scoped
                 render string e.g. "phi|<from>|<to>|b<body>" when a segment
                 context is supplied.
- Symbol negation: "-g" → -known["g"]
- Multiplication: "g*m" → known["g"] * known["m"]
- Trig functions (degrees-at-data-boundary, IBD-3): "sin(phi)", "cos(phi)"
- Combined: "g*sin(phi)", "-g*cos(phi)"
- Anything else (division, addition, tan, asin, …) raises InvariantViolation.
"""

from __future__ import annotations

from dataclasses import dataclass

from prototype_v3.shared_kernel.domain import InvariantViolation, QuantityRef
from prototype_v3.subject_modules.physics.domain._trig import cos_deg, sin_deg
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
    "ground_impact": PhaseEventConstant(
        # Harmonization with apex/same_level: the trivial `y = 0` constraint
        # at the impact phase is preloaded as implied given. The non-trivial
        # signed-vy fallback (`vy = -sqrt(vm² - vx²)`) remains as a BFS rule
        # in `events.py::_ground_impact_rules` (it's a derivation, not a
        # constant). v3 fixtures use y=0 at the floor as the canonical
        # reference frame; this assumption was already encoded in the rule
        # version, just at a different layer.
        quantity_name="y",
        scope="phase",
        expression="0",
    ),
}


# ----------------------------------------------------------------------
# Segment context for symbol resolution
# ----------------------------------------------------------------------
@dataclass(frozen=True)
class _SegmentContext:
    """Context for resolving segment-scoped symbols (e.g. `phi` → `phi|p0|p1|b1`)."""

    from_phase: str
    to_phase: str
    body: int


# ----------------------------------------------------------------------
# Symbol resolution (global with segment-scoped fallback)
# ----------------------------------------------------------------------
def _lookup_symbol(
    name: str,
    known: dict[str, float],
    segment: _SegmentContext | None,
) -> float:
    """Look up a symbol in `known`. Try global first; fall back to
    segment-scoped render `name|<from>|<to>|b<body>` if a segment context
    is supplied."""
    if name in known:
        return known[name]
    if segment is not None:
        scoped = f"{name}|{segment.from_phase}|{segment.to_phase}|b{segment.body}"
        if scoped in known:
            return known[scoped]
    raise InvariantViolation(
        f"ConstantSpec references unknown symbol {name!r} "
        f"(neither global nor segment-scoped in exercise.known)"
    )


# ----------------------------------------------------------------------
# Mini-expression evaluator (level Β — recursive descent)
# ----------------------------------------------------------------------
# Grammar:
#   expr   := term ('*' term)*
#   term   := unary | factor
#   unary  := '-' factor
#   factor := number | call | symbol | '(' expr ')'
#   call   := name '(' expr ')'   where name in {sin, cos}
#   symbol := identifier
#   number := float-literal

_TRIG_FUNCS = {"sin": sin_deg, "cos": cos_deg}


class _Tokenizer:
    """Minimal tokenizer for the level-Β DSL."""

    def __init__(self, expr: str):
        self.expr = expr.replace(" ", "")
        self.pos = 0

    def peek(self) -> str:
        return self.expr[self.pos] if self.pos < len(self.expr) else ""

    def consume(self, expected: str | None = None) -> str:
        if self.pos >= len(self.expr):
            return ""
        c = self.expr[self.pos]
        if expected is not None and c != expected:
            raise InvariantViolation(
                f"Expected {expected!r} at position {self.pos} of {self.expr!r}, got {c!r}"
            )
        self.pos += 1
        return c

    def consume_identifier(self) -> str:
        start = self.pos
        while self.pos < len(self.expr) and (self.expr[self.pos].isalnum() or self.expr[self.pos] == "_"):
            self.pos += 1
        return self.expr[start : self.pos]

    def consume_number(self) -> float:
        start = self.pos
        while self.pos < len(self.expr) and (self.expr[self.pos].isdigit() or self.expr[self.pos] == "."):
            self.pos += 1
        try:
            return float(self.expr[start : self.pos])
        except ValueError as exc:
            raise InvariantViolation(
                f"Invalid number literal in ConstantSpec expression {self.expr!r}"
            ) from exc

    def at_end(self) -> bool:
        return self.pos >= len(self.expr)


def _parse_expr(tok: _Tokenizer, known: dict[str, float], seg: _SegmentContext | None) -> float:
    """expr := term ('*' term)*"""
    value = _parse_term(tok, known, seg)
    while tok.peek() == "*":
        tok.consume("*")
        rhs = _parse_term(tok, known, seg)
        value *= rhs
    return value


def _parse_term(tok: _Tokenizer, known: dict[str, float], seg: _SegmentContext | None) -> float:
    """term := unary | factor"""
    if tok.peek() == "-":
        tok.consume("-")
        return -_parse_factor(tok, known, seg)
    return _parse_factor(tok, known, seg)


def _parse_factor(tok: _Tokenizer, known: dict[str, float], seg: _SegmentContext | None) -> float:
    """factor := number | call | symbol | '(' expr ')'"""
    c = tok.peek()
    if c == "":
        raise InvariantViolation("Unexpected end of ConstantSpec expression")
    if c == "(":
        tok.consume("(")
        value = _parse_expr(tok, known, seg)
        tok.consume(")")
        return value
    if c.isdigit() or c == ".":
        return tok.consume_number()
    if c.isalpha() or c == "_":
        ident = tok.consume_identifier()
        # Function call?
        if tok.peek() == "(":
            if ident not in _TRIG_FUNCS:
                raise InvariantViolation(
                    f"Unsupported function {ident!r} in ConstantSpec (supported: {sorted(_TRIG_FUNCS)})"
                )
            tok.consume("(")
            arg = _parse_expr(tok, known, seg)
            tok.consume(")")
            return _TRIG_FUNCS[ident](arg)
        # Plain symbol lookup
        return _lookup_symbol(ident, known, seg)
    raise InvariantViolation(
        f"Unexpected character {c!r} at position {tok.pos} of {tok.expr!r} "
        f"(supported operators: '*', '(', ')', '-' prefix, sin(), cos())"
    )


def _resolve_constant_value(
    spec: ConstantSpec,
    known: dict[str, float],
    *,
    segment: _SegmentContext | None = None,
) -> float:
    """Resolve a ConstantSpec expression against `exercise.known`.

    Level-Β grammar (PR-13e.1):
      - Literal: "0", "-9.81"
      - Symbol: "g" (global) or "phi" (segment-scoped if segment context given)
      - Negation: "-g"
      - Multiplication: "g*m"
      - Trig: "sin(phi)", "cos(phi)"
      - Combined: "g*sin(phi)", "-g*cos(phi)"

    Raises InvariantViolation on any unsupported syntax (division, addition,
    other functions, unknown symbols).
    """
    expr = spec.expression.strip()
    if not expr:
        raise InvariantViolation("empty ConstantSpec expression")

    tok = _Tokenizer(expr)
    value = _parse_expr(tok, known, segment)
    if not tok.at_end():
        raise InvariantViolation(
            f"Trailing input in ConstantSpec expression {expr!r} after position {tok.pos}"
        )
    return value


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
            seg_ctx = _SegmentContext(
                from_phase=segment_regime.from_phase,
                to_phase=segment_regime.to_phase,
                body=body,
            )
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
                    value = _resolve_constant_value(spec, exercise.known, segment=seg_ctx)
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
                continue
            ref = _build_phase_event_ref(constraint, phase_id, first_phase, body)
            if ref is None:
                continue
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
            return None
        return QuantityRef(
            name=constraint.quantity_name,
            phase=first_phase,
            end_phase=phase_id,
            body=body,
        )
    return None
