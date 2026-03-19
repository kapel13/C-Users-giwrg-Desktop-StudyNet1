"""Schema for LLM statement context extraction.

These dataclasses define the contract between the LLM extraction layer
and the deterministic path discovery engine.  The schema is intentionally
shaped so that later additions (checkpoint hints, symbol alignment,
richer state modeling) can be added without breaking downstream code.

Current status: V1 flat schema — givens are a plain numeric map,
goal is a single canonical quantity key, states and checkpoint_hints
exist as future-facing fields but are not populated by the stub extractor.
"""

from __future__ import annotations

from dataclasses import dataclass, field


# ---------------------------------------------------------------------------
# Future-facing support types
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ScenarioState:
    """A labeled state/checkpoint within a scenario.

    Future use: multi-phase problems where quantities belong to specific
    checkpoints (e.g. state "launch", state "top", state "landing").
    """

    id: str
    label: str


@dataclass(frozen=True)
class CheckpointHint:
    """A hint linking a quantity to a specific state and surface symbol.

    Future use: the LLM can suggest that "v₀" in the problem text
    corresponds to quantity "v" at state "launch", helping later
    symbol alignment without changing the engine's flat state model.
    """

    quantity: str        # canonical quantity key, e.g. "v"
    state_id: str        # which ScenarioState this belongs to, e.g. "launch"
    surface_symbol: str  # how it appears in the problem text, e.g. "v₀"


# ---------------------------------------------------------------------------
# Main extraction result
# ---------------------------------------------------------------------------

@dataclass
class StatementContext:
    """Structured metadata extracted from a physics problem statement.

    This is the primary output of the extraction layer.  The deterministic
    engine uses scenario_id, givens, goal, and allowed_skill_codes to
    configure a scoped discovery run.

    Fields:
    - scenario_id: must be a valid id from path_discovery.scenarios catalog
    - givens: flat map of canonical quantity keys to numeric values
    - goal: single canonical quantity key (e.g. "v", "a", "s")
    - allowed_skill_codes: extra skill families to enable beyond the scenario
      baseline (used for composition, e.g. dynamics + kinematics)
    - notes: free-form extraction notes for debugging / inspection
    - confidence: extraction confidence (0.0–1.0); None means not assessed
    - states: future-facing scenario states / checkpoints
    - checkpoint_hints: future-facing quantity–state–symbol links
    """

    scenario_id: str
    givens: dict[str, float] = field(default_factory=dict)
    goal: str = ""
    allowed_skill_codes: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()
    confidence: float | None = None
    states: tuple[ScenarioState, ...] = ()
    checkpoint_hints: tuple[CheckpointHint, ...] = ()
