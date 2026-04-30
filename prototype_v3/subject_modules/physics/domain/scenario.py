"""ScenarioDef — organizational data record (NOT in the solve hot path).

Per ARCHITECTURE.md §"`scenario.py` — ScenarioDef (organizational only)"
+ §RQ-14 + plan-deviations PR-06 (Recommendation B: empty SCENARIOS dict).

`ScenarioDef` is a frozen dataclass that the future teacher UI / curriculum
mapper can use to label exercises with a scenario id. v3.0 does NOT consult
this module from any solve-path code:

  - LLM ingestion: outputs `ParsedExercise` with explicit body/phase/regime
    structure; no `scenario_id` field.
  - BFS: receives `(initial_state, goal, rules)` primitives; never sees a
    scenario.
  - Rule activation: per-segment via `regime_rule_registry.TAG_RULE_EFFECTS`.

CI guard `tests/architecture/test_import_graph.py` Guard 3 enforces this:
no teacher hot-path module may import `scenario.py`.

Differences from v2 (per spec):
  - `PhaseIndex` removed → `phases: tuple[str, ...]` (plain strings).
  - `allowed_rule_families` removed (derived at runtime from segment regimes).
  - SCENARIOS dict ships **empty** — teacher tooling populates on demand
    (Recommendation B per plan-deviations PR-06).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from prototype_v3.shared_kernel.domain import InvariantViolation


@dataclass(frozen=True)
class ScenarioDef:
    """Organizational scenario record for teacher UI / curriculum mapping."""

    id: str
    label: str
    phases: tuple[str, ...]
    body_count: int
    phase_events: dict[str, str] = field(default_factory=dict)
    segment_regimes: dict[tuple[str, str], list[str]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.id:
            raise InvariantViolation("ScenarioDef.id must not be empty")
        if not self.phases:
            raise InvariantViolation("ScenarioDef needs at least one phase")
        if self.body_count <= 0:
            raise InvariantViolation("ScenarioDef.body_count must be positive")


# v3.0 ships an EMPTY registry per plan-deviations PR-06 (Recommendation B).
# Teacher tooling adds entries on demand (e.g. via `SCENARIOS[def_.id] = def_`).
SCENARIOS: dict[str, ScenarioDef] = {}


def resolve_scenario(scenario_id: str) -> ScenarioDef:
    """Look up a scenario by id. Raises InvariantViolation if not registered."""
    if not scenario_id:
        raise InvariantViolation("scenario id must not be empty")
    try:
        return SCENARIOS[scenario_id]
    except KeyError as exc:
        raise InvariantViolation(f"Unknown scenario id: {scenario_id!r}") from exc
