# Phase/Segment Teacher Ingestion Plan

Status: draft design note for the next `prototype_v2` teacher-ingestion evolution.

## Goal

Move the teacher-side LLM extraction contract from a flat:

- `scenario_id`
- `body_count`
- `phase_count`
- `givens`
- `goal`

shape to a more physical structure where the model extracts:

- global scenario template
- checkpoint events
- regime tags for the segments between checkpoints
- scoped givens / goal hints

The engine should continue to own:

- deterministic scenario resolution
- deterministic phase/segment interpretation
- allowed-rule-family locking and unlocking

The LLM should only provide physical evidence, not equations or solver policy.

## 1. New target JSON

```json
{
  "scenario_id": "oblique_launch",
  "body_count": 1,
  "phase_events": [
    { "phase_id": "p0", "event": "launch" },
    { "phase_id": "p1", "event": "apex" },
    { "phase_id": "p2", "event": "impact" }
  ],
  "regime_segments": [
    {
      "from_phase": "p0",
      "to_phase": "p1",
      "tags": ["free_flight", "constant_acceleration"]
    },
    {
      "from_phase": "p1",
      "to_phase": "p2",
      "tags": ["free_flight", "constant_acceleration"]
    }
  ],
  "givens": [
    { "symbol": "v0", "value": 20, "unit": "m/s", "phase_hint": "p0", "segment_hint": "" },
    { "symbol": "g", "value": 10, "unit": "m/s^2", "phase_hint": "", "segment_hint": "p0_p2" }
  ],
  "goal": {
    "symbol": "t",
    "phase_hint": "",
    "segment_hint": "p0_p2"
  }
}
```

## 2. What each field means

### `phase_events`

These are checkpoints only.

Examples:

- `launch`
- `after_given_time`
- `apex`
- `impact`
- `same_level_return`
- `lower_landing`
- `contact_start`
- `contact_end`

### `regime_segments`

These describe the physical regime between two checkpoints.

Examples:

- `free_flight`
- `constant_acceleration`
- `no_contact`
- `rough_surface`
- `no_friction`
- `tension_active`
- `projectile_motion`

This is the correct place for downstream decisions such as:

- allowed rule families
- which physical relations are permitted
- local narrowing of the teacher path model

### `phase_hint`

Use this for quantities scoped to a checkpoint.

Examples:

- `vy` at the apex
- `y` at impact
- `v` at `t = 2 s`

### `segment_hint`

Use this for quantities scoped to an interval.

Examples:

- `dt`
- `dx`
- `dy`
- `Î”v`
- time from launch to impact

## 3. New plan by file

### A. `prototype_v2/llm_ingestion/engine/openai_statement_extraction_adapter.py`

First patch here.

Update the schema so it requests:

- `phase_events`
- `regime_segments`
- `goal.phase_hint`
- `goal.segment_hint`
- `givens[].phase_hint`
- `givens[].segment_hint`

`phase_count` can remain temporarily as a derived field for compatibility, but it should no longer be the important signal.

### B. `prototype_v2/llm_ingestion/engine/prompt_builder.py`

Rewrite the prompt so that it means:

- you are not solving the exercise
- you are not selecting equations
- you are identifying checkpoints
- you are identifying regimes between checkpoints
- you are extracting givens/goal with point-scope or segment-scope

Core instructions to keep explicit:

- Create a new phase event only when the physical state changes.
- Use regime segments to describe the physical regime between two consecutive checkpoints.
- Do not output equations.
- Do not output useful formulas.
- Output only physical structure.

### C. `prototype_v2/llm_ingestion/engine/response_parser.py`

Add new models:

```python
@dataclass(frozen=True)
class StatementPhaseEvent:
    phase_id: str
    event: str


@dataclass(frozen=True)
class StatementRegimeSegment:
    from_phase: str
    to_phase: str
    tags: tuple[str, ...]


@dataclass(frozen=True)
class StatementGoal:
    symbol: str
    phase_hint: str = ""
    segment_hint: str = ""
```

and extend `StatementGiven`:

```python
@dataclass(frozen=True)
class StatementGiven:
    symbol: str
    value: float | None = None
    unit: str = ""
    phase_hint: str = ""
    segment_hint: str = ""
```

### D. `prototype_v2/llm_ingestion/application/use_cases/ingest_exercise_statement.py`

This is where the main deterministic resolution should happen.

The key question is no longer:

- "which phase has which hint?"

but:

- "which segment has which physical regime?"

From that, the use case should derive:

- allowed rule families
- local narrowing on the prepared exercise definition

Expected helper shape:

```python
def _resolve_allowed_rule_families_from_segments(
    scenario_id: str,
    regime_segments: tuple[StatementRegimeSegment, ...],
) -> tuple[str, ...] | None:
    ...
```

## 4. New logical rule

### Global level

`scenario_id` is the overall motion template.

Examples:

- `horizontal_launch`
- `oblique_launch`
- `free_fall`

### Local level

`regime_segments` describe the local physical regime.

Examples:

- `p0 -> p1` free flight
- `p1 -> p2` free flight
- `p2 -> p3` rough surface

This is stronger than having one scenario hint for the whole problem.

## 5. What we should stop doing

We should stop saying:

- "phase 2 has scenario hint X"

because a phase/checkpoint is not the same thing as a physical regime.

The correct statement is:

- "segment `p1 -> p2` has regime tags X"

## 6. Implementation order

### Commit 1

- `openai_statement_extraction_adapter.py`
- `prompt_builder.py`

Change the contract first.

### Commit 2

- `response_parser.py`

Parse the new objects.

### Commit 3

- `ingest_exercise_statement.py`

Connect `regime_segments` to allowed rule families.

### Commit 4

- tests

Verify that:

- the LLM returns checkpoints
- it returns regime segments
- the engine no longer expects a "phase 2 hint"
- locking becomes segment-based

## 7. Smallest first version

To keep scope under control, start with:

- `phase_events`
- `regime_segments`
- `goal.phase_hint`
- `goal.segment_hint`
- `givens.phase_hint`
- `givens.segment_hint`

And keep `regime_segments.tags` small at first:

- `free_flight`
- `constant_acceleration`
- `contact`
- `rough_surface`
- `no_friction`

More tags can be added later.

## 8. Naming choice

Instead of "scenario hints per phase", prefer:

- `regime_segments`

This makes it explicit that the field carries:

- physically allowed regime information
- not just geometry
- not just labels on checkpoints

## Summary

The new plan is:

- `scenario_id` = global template
- `phase_events` = checkpoints
- `regime_segments` = allowed-physics carrier

This is closer to the intended architecture and better aligned with physical locking and unlocking than any "scenario hint for phase 2" approach.
