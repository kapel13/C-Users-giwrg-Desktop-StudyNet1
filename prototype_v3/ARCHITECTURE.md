# prototype_v3 — Architecture

## Design Goals

1. **Multi-subject** — the solver and core infrastructure know nothing about physics. Physics (and future math) live in isolated subject modules.
2. **Event-driven constraints** — a scenario is described by *what happens at each phase checkpoint* and *what physics regime applies between phases*, not by a hardcoded list of rule families per scenario id.
3. **Self-contained exercise representation** — the LLM output is a `ParsedExercise` that fully describes the problem. No registry lookup needed at solve time.
4. **Per-segment rule gating** — rule families are activated per segment, not globally across the whole exercise. This eliminates a known correctness bug in v2 where a `no_friction` tag on one segment excluded friction families from all other segments.

---

## Dependency Graph

```
path_discovery/engines/* ───► shared_kernel/domain        (subject-agnostic solver)
llm_core ───────────────────► (nothing)                   (pure LLM infra)
physics/domain ──────────────► shared_kernel/domain        (uses RuleVariant, QuantityRef, SolverState)
physics/ingestion ───────────► llm_core + physics/domain   (LLM → ParsedExercise)
exercise/domain ─────────────► shared_kernel/domain        (ParsedExercise lives here)
```

Nothing in `path_discovery` or `llm_core` imports from `physics`.

---

## Directory Structure

```
prototype_v3/
├── shared_kernel/
│   ├── domain/
│   │   ├── value_object.py
│   │   ├── exceptions.py
│   │   ├── quantity_ref.py        ← QuantityRef
│   │   ├── rule_variant.py        ← RuleVariant
│   │   └── solver_state.py        ← SolverState
│   └── contracts/
│
├── path_discovery/
│   ├── domain/
│   ├── engines/
│   │   ├── numerical_bfs/         ← BFS engine
│   │   └── symbolic/              ← placeholder
│   └── application/
│
├── llm_core/
│   ├── openai_adapter.py          ← subject-agnostic OpenAI wrapper
│   └── correction_store.py        ← subject-agnostic correction lookup
│
├── subject_modules/
│   ├── physics/
│   │   ├── domain/
│   │   │   ├── core_laws.py       ← kinematic + trig primitives (parametric)
│   │   │   ├── dynamics_laws.py
│   │   │   ├── structural_laws.py
│   │   │   ├── linking_laws.py
│   │   │   ├── encounter_rules.py
│   │   │   ├── events.py          ← PhysicsEvent enum + event_constraints()
│   │   │   ├── scenario.py        ← ScenarioDef (organizational only)
│   │   │   ├── skill_rules.py     ← rules_for_exercise() — single generic function
│   │   │   ├── relation_spec.py
│   │   │   ├── quantities.py
│   │   │   ├── derived_shortcuts.py
│   │   │   └── policies.py
│   │   ├── engine/
│   │   └── ingestion/
│   │       ├── engine/
│   │       │   ├── prompt_builder.py
│   │       │   ├── response_parser.py
│   │       │   ├── regime_rule_registry.py
│   │       │   ├── scoped_quantity_builder.py
│   │       │   └── mappers.py
│   │       └── application/
│   │           └── use_cases/
│   └── math/                      ← placeholder
│
├── exercise/
│   └── domain/
│       └── exercise.py            ← ParsedExercise (Pydantic model)
│
├── bootstrap/
├── student_input_parser/
├── submission_evaluation/
├── interfaces/
└── tests/
```

---

## Core Data Structures

### QuantityRef — `shared_kernel/domain/quantity_ref.py`

A reference to a scalar physical quantity in the scoped solver. Identical semantics to v2's `physics/domain/quantity_ref.py`, moved here so the solver can use it without importing physics.

```python
@dataclass(frozen=True)
class QuantityRef(ValueObject):
    name: str
    phase: str | None = None        # None → global or body constant
    body: int | None = None         # None → global constant
    end_phase: str | None = None    # set → this is a segment quantity

    # Invariants:
    # - name must not be empty
    # - end_phase requires phase
    # - phase requires body
    # - body must be positive

    @property
    def is_global(self) -> bool: ...
    @property
    def is_body_constant(self) -> bool: ...
    @property
    def is_segment(self) -> bool: ...
    def render(self) -> str: ...     # stable string id for cycle detection
```

Phase strings are arbitrary — `"p0"`, `"launch_0"`, `"apex_1"` are all valid. No constraint on format.

### RuleVariant — `shared_kernel/domain/rule_variant.py`

One deterministic, fully-scoped rule. Identical to v2's `physics/domain/rule_models.py::RuleVariant`, moved here.

```python
@dataclass(frozen=True)
class RuleVariant:
    id: str
    family: str
    needs: tuple[QuantityRef, ...]
    produces: QuantityRef
    compute_fn: ComputeFn          # Callable[..., float]
    formula_text: str = ""
    input_names: tuple[str, ...] = ()
```

### SolverState — `shared_kernel/domain/solver_state.py`

Immutable known-quantity set. Renamed from v2's `State` for clarity.

```python
@dataclass(frozen=True)
class SolverState:
    quantities: dict[QuantityRef, float] = field(default_factory=dict)

    def has(self, ref: QuantityRef) -> bool: ...
    def has_all(self, refs: tuple[QuantityRef, ...]) -> bool: ...
    def get(self, ref: QuantityRef) -> float: ...
    def with_quantity(self, ref: QuantityRef, value: float) -> "SolverState": ...
    def signature(self) -> str: ...    # for cycle detection, same logic as v2
```

### ParsedExercise — `exercise/domain/exercise.py`

The central output of the LLM pipeline and input to the solver. This is a Pydantic model (not just a dataclass) because it is also used as a `response_format` in OpenAI structured outputs.

```python
class SegmentRegime(BaseModel):
    from_phase: str
    to_phase: str
    tags: list[str]                # must be keys in TAG_RULE_EFFECTS

class ParsedExercise(BaseModel):
    phases: list[str]              # ordered, e.g. ["launch_0", "apex_1", "impact_2"]
    phase_events: dict[str, str]   # phase_id → event name, e.g. {"apex_1": "apex"}
    segment_regimes: list[SegmentRegime]
    body_count: int = 1
    known: dict[str, float]        # QuantityRef.render() → value
    unknown: str                   # QuantityRef.render() of the goal
    relations: list[RelationSpec] = []

    @model_validator(mode="after")
    def validate_structure(self) -> "ParsedExercise":
        # 1. All phase_events keys must be in phases
        # 2. All segment from_phase/to_phase must be in phases
        # 3. All segment tags must be known KNOWN_REGIME_TAGS
        # 4. All QuantityRef renders in known/unknown must parse cleanly
        # Raises ValidationError on any violation.
        ...
```

The `known` and `unknown` fields use `QuantityRef.render()` strings as keys (e.g. `"vx_launch_0_b1"`, `"dx_launch_0_impact_2_b1"`). This is stable and human-readable.

`ParsedExercise` replaces v2's `ExerciseDefinition`. There is no `scenario_id` field.

---

## Module Specs

### `shared_kernel/domain/`

Contains `QuantityRef`, `RuleVariant`, `SolverState`, `ValueObject`, `InvariantViolation`. No subject-specific imports. These are the shared types that both the solver and physics domain use.

### `path_discovery/engines/numerical_bfs/`

BFS solver. Imports `RuleVariant` and `SolverState` from `shared_kernel`. No physics imports.

Core algorithm is unchanged from v2. The only difference is the import path:

```python
# v3
from prototype_v3.shared_kernel.domain.rule_variant import RuleVariant
from prototype_v3.shared_kernel.domain.solver_state import SolverState
```

`path_discovery/engines/symbolic/` is an empty placeholder for a future sympy-based solver.

### `llm_core/`

Generic LLM infrastructure — no physics knowledge.

**`openai_adapter.py`** — wraps the OpenAI client. Accepts messages and a `response_format` Pydantic model. Returns the parsed model instance. Has no concept of exercises, phases, or rules.

```python
def parse_structured(
    messages: list[dict],
    response_format: type[BaseModel],
    model: str = "gpt-4o",
) -> BaseModel: ...
```

**`correction_store.py`** — stores and retrieves LLM correction examples. Lookup key is a frozenset of regime tags (not scenario_id). Returns correction pairs `(raw_text, corrected_json)`.

Why tags-only as key: two exercises with the same regime tags share the same physical vocabulary and are likely to share the same LLM error patterns. v2 used `scenario_id` as key, which prevented reuse across structurally similar exercises.

Caveat: exercises with the same tags but very different phase structures might receive inapplicable corrections. See Open Questions.

### `subject_modules/physics/domain/`

#### `core_laws.py` — parametric kinematic primitives

All rule generators take explicit `start_phase`, `end_phase`, and `body` parameters. No default phase names. No convenience wrappers.

Functions written in v3:

- `projectile_vertical_motion_laws(start: str, end: str, body: int) -> tuple[RuleVariant, ...]`
- `projectile_horizontal_motion_laws(start: str, end: str, body: int) -> tuple[RuleVariant, ...]`
- `projectile_launch_decomposition_rules(launch_phase: str, body: int) -> tuple[RuleVariant, ...]`
- `kinematics_1d_const_accel_core_laws(start: str, end: str, body: int) -> tuple[RuleVariant, ...]`
- `kinematics_1d_uniform_core_laws(start: str, end: str, body: int) -> tuple[RuleVariant, ...]`
- etc.

The decomposition rules include **all 6 variants** (forward + inverse):

```python
# Forward:  vm, th → vx      (vx = vm·cos(th))
# Forward:  vm, th → vy      (vy = vm·sin(th))
# Inverse:  vx, th → vm      (vm = vx / cos(th),  guard: th ≠ 90°)
# Inverse:  vy, th → vm      (vm = vy / sin(th),  guard: th ≠ 0°)
# Inverse:  vx, vm → th      (th = acos(vx / vm))
# Inverse:  vy, vm → th      (th = asin(vy / vm))
```

v2 only had the first two. Without the inverse rules, the solver cannot find `vm` or `th` when only components are given.

#### `events.py` — PhysicsEvent enum and constraints

```python
class PhysicsEvent(str, Enum):
    APEX         = "apex"
    GROUND_IMPACT = "ground_impact"
    SAME_LEVEL   = "same_level"
    HORIZ_LAUNCH = "horiz_launch"
    FREE_FALL_DROP = "free_fall_drop"


def event_constraints(
    event: PhysicsEvent,
    phase_id: str,
    body: int,
    phases: list[str],          # full phase list, for segment-spanning constraints
) -> tuple[RuleVariant, ...]:
    ...
```

Each event produces a small set of `RuleVariant`s with `needs=()` (zero-argument) or with specific dependencies:

| Event | Constraint |
|---|---|
| `APEX` | `vy_phase = 0` |
| `HORIZ_LAUNCH` | `vy_launch_phase = 0` |
| `FREE_FALL_DROP` | `vy_launch_phase = 0` |
| `SAME_LEVEL` | `dy_first_to_last = 0` (segment quantity spanning full trajectory) |
| `GROUND_IMPACT` | `y_phase = 0` |

`GROUND_IMPACT` does **not** hardcode the sign of `vy`. The sign of `vy` at impact is determined by the kinematic rules (velocity update laws), which will produce the correct sign given the initial conditions and regime. Hardcoding `vy < 0` would break any scenario where impact is upward (e.g. ceiling impact). See Open Questions if sign ambiguity causes BFS to return wrong-signed results in practice.

#### `scenario.py` — ScenarioDef (organizational only)

`ScenarioDef` is a data record used by the teacher UI and curriculum tools. It is **not part of the solve pipeline**.

```python
@dataclass(frozen=True)
class ScenarioDef:
    id: str
    label: str
    phases: tuple[str, ...]               # semantic names: "launch_0", "apex_1", ...
    body_count: int
    phase_events: dict[str, str]          # phase_id → event name
    segment_regimes: dict[tuple[str, str], list[str]]   # (from, to) → tags
```

No `allowed_rule_families` field — that is derived at runtime from `segment_regimes` via `resolve_segment_rule_families()`.

No `PhaseIndex` class — phases are plain strings.

`SCENARIOS` dict and `resolve_scenario()` remain for teacher tooling.

#### `skill_rules.py` — single generic function

```python
def rules_for_exercise(exercise: ParsedExercise, body: int) -> tuple[RuleVariant, ...]:
    seg_families = resolve_segment_rule_families(exercise.segment_regimes)
    return (
        all_physics_rules(exercise.phases, body, seg_families)
        + infer_event_constraints(exercise.phase_events, body, exercise.phases)
    )
```

`all_physics_rules(phase_ids, body, segment_rule_families)` iterates over phase pairs and calls the parametric primitives from `core_laws.py`. It uses `phase_ids[0]` (not hardcoded `"p0"`) as the launch phase for decomposition rules.

`infer_event_constraints` calls `event_constraints()` for each `(phase_id, event)` pair in `exercise.phase_events`.

No per-scenario functions. No legacy fallback paths.

### `subject_modules/physics/ingestion/`

#### `regime_rule_registry.py`

Kept from v2 with one removal:

- `TAG_RULE_EFFECTS` — unchanged
- `KNOWN_REGIME_TAGS` — unchanged
- `resolve_rule_families_from_tags()` — unchanged
- `resolve_segment_rule_families()` — unchanged, this is the per-segment version (correct)
- `resolve_rule_families_from_segments()` — **not written** (this is the buggy global-exclude version from v2)
- `build_dynamic_scenario_def()` — **not written** (not needed, ScenarioDef is not in the solve path)

#### `prompt_builder.py`

Builds the system + user messages for OpenAI. Outputs a `list[dict]` (messages) to pass to `llm_core.openai_adapter`.

Phase naming rule: phase ids follow `"{event}_{index}"` pattern — e.g. `"launch_0"`, `"apex_1"`, `"impact_2"`. The prompt communicates this convention to the model.

LLM extraction uses **two-step calling**:

1. **Step 1 — Chain-of-thought**: ask the model to reason through the problem in free text (how many bodies, what events, what regime between phases, what is known/unknown).
2. **Step 2 — Structured extraction**: pass the CoT output as context, then call with `response_format=ParsedExercise` to get the validated JSON.

This is necessary because `response_format` (structured outputs) constrains the model to emit only schema-conforming JSON, which prevents free-text reasoning in the same call.

#### `mappers.py`

```python
def to_parsed_exercise(extraction: ParsedExercise) -> ParsedExercise:
    ...
```

In v3 this is nearly a pass-through — the structured output from the LLM is already a `ParsedExercise`. The mapper's job is to:
1. Run `QuantityRef` construction from the string keys in `known`/`unknown` via `scoped_quantity_builder`
2. Return a validated `ParsedExercise`

No `ScenarioDef` registry lookup.

#### `response_parser.py`

Parses the raw OpenAI API response into a `ParsedExercise`. With structured outputs, this is mostly deserialization. No `scenario_id` field in the schema.

#### `correction_store.py`

Stores correction examples. Lookup by `frozenset(regime_tags)` across all segments. `scenario_id` is never used.

### `subject_modules/math/`

Empty placeholder. Future math module would provide its own `domain/` with math rules and `ingestion/` with a math-specific prompt builder. It would reuse `shared_kernel` types and `path_discovery/engines/` directly.

---

## Validation Layer

After the LLM produces a `ParsedExercise`, the `@model_validator` in the Pydantic model runs these checks before any solve-time code executes:

1. Every key in `phase_events` must be in `phases`
2. Every `from_phase` and `to_phase` in `segment_regimes` must be in `phases`
3. Every tag in every `segment_regimes[i].tags` must be in `KNOWN_REGIME_TAGS`
4. `unknown` must be a parseable `QuantityRef.render()` string
5. Every key in `known` must be a parseable `QuantityRef.render()` string

Failures raise `ValidationError` immediately — before `rules_for_exercise()` or the BFS see the data.

---

## v2 Reference Notes

These notes exist to explain *why* v3 makes certain choices. v2 is reference, not base.

**Why no `scenario_id` in `ParsedExercise`:**
v2's LLM pipeline produced a `scenario_id` → looked it up in the `SCENARIOS` registry → fetched phases and allowed families. This meant the LLM had to classify the exercise into a known bucket. In v3 the LLM describes the exercise directly. Adding a new exercise type does not require a new entry in the registry.

**Why no `checkpoint_constraints.py`:**
v2's `checkpoint_constraints.py` (596 lines, 12 functions) encoded the same constraint logic 12 times with hardcoded phase ids. In v3, constraints follow from events. The file does not exist.

**Why phases are strings, not `PhaseIndex` objects:**
v2's `PhaseIndex` validated that ids start with `"p"`. This prevented semantic naming. In v3, `"apex_1"` is a valid phase id. No wrapper class needed.

**Why `resolve_rule_families_from_segments()` is not written:**
v2's version applied excludes globally across all segments — a bug documented in the source. v3 uses only `resolve_segment_rule_families()` which resolves per-segment. The buggy function is not reproduced.

**Why `projectile_launch_pair_laws` no longer exists as a named function:**
v2's version hardcoded `"p0"` as the start phase internally. The decomposition rules are now part of `projectile_launch_decomposition_rules(launch_phase, body)`, called parametrically from `all_physics_rules` using `phase_ids[0]`.

---

## Open Questions

### OQ-1: Sign of `vy` at impact — BFS ambiguity

The current design lets the BFS determine the sign of `vy` at `GROUND_IMPACT` from the kinematic rules rather than injecting it from the event. In practice, `projectile_vertical_motion_laws` produces two variants: one for ascending and one for descending. The BFS will explore both and may return a path with the wrong sign.

Options:
- (a) Accept it — the solver returns multiple paths, the teacher/student flow picks the correct one.
- (b) `GROUND_IMPACT` injects a signed constraint `vy ≤ 0` as a filter, not as a `RuleVariant`.
- (c) Add a `direction` field to `PhysicsEvent`: `GROUND_IMPACT(direction="descending")` for normal projectiles, `GROUND_IMPACT(direction="ascending")` for ceiling impacts.

Decision needed before implementing `events.py`.

### OQ-2: Multi-body events

`encounter_rules.py` links two bodies at a shared phase (same position or momentum transfer at collision). The current `PhysicsEvent` enum covers only single-body events. Multi-body scenarios need a way to express "at this phase, body 1 and body 2 are at the same position" or "at this phase, momentum is transferred".

Options:
- (a) Add `ENCOUNTER` / `COLLISION` / `SAME_POSITION` events to `PhysicsEvent`, with a `bodies: tuple[int, int]` parameter.
- (b) Multi-body constraints come from `relations` field on `ParsedExercise` (already exists as `RelationSpec`) — not from events.
- (c) Keep events single-body only; multi-body linking is a separate layer.

Decision needed before multi-body exercises can use the event pipeline.

### OQ-3: `correction_store` key granularity

Lookup by `frozenset(regime_tags)` pools corrections across all exercises that share tags. Two exercises with tags `{"free_flight", "constant_acceleration"}` but with 2 vs 3 phases will share corrections, even if the LLM errors are phase-count-specific.

Options:
- (a) Accept it — corrections are approximate anyway, over-matching is tolerable.
- (b) Add phase count to the key: `(frozenset(tags), phase_count)`.
- (c) Add phase topology hash to the key (which phases have which events).

### OQ-4: Two-step LLM calling — latency and cost

The two-step approach (CoT call + structured extraction call) doubles the number of API calls per exercise. For the prototype this is acceptable. For production at scale it may not be.

Options:
- (a) Keep two-step — quality is more important than cost at this stage.
- (b) Add a `reasoning: str` field to `ParsedExercise` and do it in one structured call. The model writes its reasoning into that field before filling the rest of the schema.
- (c) Use `o1`/`o3` models which do internal CoT — single call, no extra field needed.
