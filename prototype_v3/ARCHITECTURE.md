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

#### Symbol canonicalization — `scoped_quantity_builder.py`

The canonicalizer maps teacher-facing symbols to core quantity names. Key rules:

- `v0`, `u`, `v`, `a` are **ambiguous** — the LLM must output the explicit canonical form (`vx`, `vy`, `vm`, `ax`, `ay`). The canonicalizer does not guess from regime context.
- Indexed force symbols (`fx1`, `fx2`, `F1`, `th_F1`, ...) are accepted dynamically — any symbol matching `fx\d+`, `fy\d+`, `F\d+`, `th_F\d+` is valid.
- The singular unindexed `fx` does not exist — always `fx1`.
- `t` → `dt` (teacher "t" means segment duration).
- `theta` / `θ` → `th`.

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

class InteractionSpec(BaseModel):
    """High-level cross-body interaction as extracted by the LLM."""
    type: str                      # "encounter" | "overtake" | "collision"
    phase: str                     # phase where interaction occurs
    bodies: list[int]              # e.g. [1, 2]
    axes: list[str]                # ["x"] | ["y"] | ["x", "y"]
    shared_time_from: str = ""     # if set, bodies share time from this phase to interaction phase
                                   # → produces same_dt RelationSpec (explicit, not inferred)

class ParsedExercise(BaseModel):
    phases: list[str]              # ordered, e.g. ["launch_0", "apex_1", "impact_2"]
    phase_events: dict[str, str]   # phase_id → event name, e.g. {"apex_1": "apex"}
    segment_regimes: list[SegmentRegime]
    body_count: int = 1
    known: dict[str, float]        # QuantityRef.render() → value
    unknown: str                   # QuantityRef.render() of the goal
    interactions: list[InteractionSpec] = []   # LLM-level, mapper converts to relations
    relations: list[RelationSpec] = []         # populated by mapper, not by LLM

    @model_validator(mode="after")
    def validate_structure(self) -> "ParsedExercise":
        # 1. All phase_events keys must be in phases
        # 2. All segment from_phase/to_phase must be in phases
        # 3. All segment tags must be known KNOWN_REGIME_TAGS
        # 4. All QuantityRef renders in known/unknown must parse cleanly
        # 5. All interaction phases must be in phases
        # 6. All interaction body indices must be ≤ body_count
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

**`inverse_magnitude_vy` scope rule**: the rules that derive `vy` from `vm`/`vx` (or vice versa) exist **only inside `projectile_launch_decomposition_rules`**, i.e. they apply exclusively to the launch phase. At every other phase, `vy` must be derived through the kinematic chain (`vy_end = vy_start + ay·t`). This eliminates sign ambiguity: the kinematic chain is always signed correctly, and there is no competing unsigned inverse rule at non-launch phases.

The only exception is `GROUND_IMPACT` — if the kinematic chain is unavailable (under-constrained exercise), `events.py` provides a signed fallback rule `vy_impact = -sqrt(vm² - vx²)` (always negative, i.e. descending). This is a genuine fallback, not the primary derivation path.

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
| `GROUND_IMPACT` | `y_phase = 0` + signed `vy` fallback |

`GROUND_IMPACT` primary constraint: `y_phase = 0` (zero-argument rule).

`GROUND_IMPACT` also provides a **fallback** signed rule for `vy` at impact:
```python
RuleVariant(needs=(vm_ref, vx_ref), produces=vy_impact_ref,
    compute_fn=lambda *, vm, vx: -sqrt(vm**2 - vx**2))   # always negative (descending)
```
This fallback fires only when the kinematic chain cannot derive `vy_impact` (i.e. the exercise is missing time or intermediate velocity). The primary derivation path is always the kinematic chain `vy_end = vy_start + ay·t`, which produces the correct sign naturally.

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
        + encounter_linking_rules(tuple(exercise.relations))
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

#### LLM Ingestion Pipeline — full flow

```
exercise statement (text)
        │
        ▼
┌─────────────────────────────────────────────────────┐
│  Step 1: build_cot_prompt(statement)                │
│  → LLM call (free text)                             │
│  → cot_output: reasoning about structure            │
└─────────────────────────┬───────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────┐
│  Step 2: build_extraction_prompt(statement,         │
│                                  cot_output)        │
│  → LLM call with response_format=ParsedExercise     │
│  → raw_exercise: ParsedExercise (interactions set,  │
│                                  relations empty)   │
└─────────────────────────┬───────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────┐
│  mapper: to_parsed_exercise(raw_exercise)           │
│  1. InteractionSpec → RelationSpec                  │
│  2. QuantityRef construction (canonicalization)     │
│  3. Inject default origin (x=0, y=0 at phase[0])   │
│  → final ParsedExercise (fully resolved)            │
└─────────────────────────┬───────────────────────────┘
                          │
                          ▼
              ParsedExercise → rules_for_exercise → BFS
```

---

#### What the LLM receives

**From the system (injected into prompt):**

| Source | Content |
|---|---|
| `build_cot_prompt` | Exercise statement + reasoning questions |
| `build_extraction_prompt` | Statement + CoT output + allowed events vocabulary + allowed regime tags vocabulary + canonical symbol vocabulary + phase naming convention + static examples (7-9) + dynamic correction examples (0-2 from correction_store) |

**What the LLM does NOT receive:**
- `_SYMBOL_CANON` dict — the canonicalizer runs after the LLM, not before
- `KNOWN_REGIME_TAGS` as a code reference — only as a listed vocabulary in the prompt
- Any `ScenarioDef` or scenario_id hints

**What the LLM is responsible for outputting:**
- Canonical symbols directly: `vx`, `vy`, `vm`, `ax`, `ay` — never ambiguous `v0`, `a`, `u`
- Indexed force symbols: `fx1`, `fy1`, `F1`, `th_F1` — never unindexed `fx`
- Phase ids in `"{event}_{index}"` format: `"launch_0"`, `"apex_1"`, `"impact_2"`
- `interactions` with explicit `shared_time_from` when bodies share time

---

#### What the system adds AFTER the LLM (mapper responsibilities)

**1. Default origin convention**

For single-body exercises, the mapper injects `x=0` and `y=0` at `phases[0]` unless already present in `known`. This is a platform convention, not something the LLM should infer.

**2. InteractionSpec → RelationSpec conversion**

The LLM outputs high-level interactions (`encounter`, `overtake`, `collision`). The mapper converts them to structural `RelationSpec` objects (`same_x`, `same_y`, `same_dt`). The LLM does not output `RelationSpec` directly.

**3. QuantityRef construction**

The mapper calls `scoped_quantity_builder` to convert string keys in `known`/`unknown` into `QuantityRef` objects. This includes symbol canonicalization.

**What is NOT added by the system in v3 (removed from v2):**

- `_apply_descending_vy_sign()` — v2 had a post-processor that negated `vy` in descending scenarios. Removed: in v3 sign is handled by the kinematic chain and `GROUND_IMPACT` event.
- Keyword detection hacks — v2's `ingest_exercise_statement.py` had ~15 keyword sets (`_NO_FRICTION_KEYWORDS`, `_ROUGH_SURFACE_KEYWORDS`, etc.) that re-analyzed the statement text after LLM extraction to catch mistakes. Removed: the CoT step + better prompt handles this.
- `_apply_descending_vy_sign()` fallback — removed (see OQ-1 resolution).

---

#### `prompt_builder.py`

Two functions:

**`build_cot_prompt(statement: str) -> list[dict]`**

System message asks the model to reason in free text:
1. How many bodies and what does each do?
2. What events happen and in what order?
3. What physics regime applies between each pair of phases?
4. What is given and what is asked?

No JSON shape. No schema. Pure reasoning.

**`build_extraction_prompt(statement: str, cot_output: str) -> list[dict]`**

System message contains:
- Phase naming convention: `"{event}_{index}"`
- Allowed event values (from `PhysicsEvent` enum)
- Allowed regime tags (from `KNOWN_REGIME_TAGS`)
- Symbol vocabulary (canonical names only — see table below)
- Static examples (adapted from v2, with `scenario_id` removed and semantic phase names)
- Dynamic correction examples (from `correction_store`, 0-2 entries)

User message: statement + `\n\nReasoning:\n` + cot_output

`response_format=ParsedExercise` is set on this call.

**Symbol vocabulary in prompt** — only the genuinely useful hints, not what the canonicalizer already enforces:

| Symbol group | Rule in prompt |
|---|---|
| `vx`, `vy`, `vm` | Always use explicit axis-qualified form. Never `v0`, `u`, `v`. |
| `ax`, `ay` | Always explicit. Never `a`. |
| `fx1`, `fx2`, ... | Always indexed. Never `fx`. |
| `F1`, `th_F1` | Use when force given as magnitude + angle. |
| `dt`, `dx`, `dy` | Segment quantities (interval). Not state. |
| `x`, `y` | State quantities (position at checkpoint). Not segment. |
| `f`, `n`, `mu`, `w` | Friction, normal, coefficient, weight. |

**What is NOT in the prompt (handled by canonicalizer or validator):**
- Scope rules (state vs segment) — enforced by `_STATE_ONLY_SYMBOLS` / `_SEGMENT_ONLY_SYMBOLS`
- Unicode normalization (`θ → th`, `δx → dx`) — handled by canonicalizer
- Repeated position-vs-displacement rules — one clear example suffices, not 4 rules saying the same thing

**Static examples**: 7-9 examples adapted from v2 with:
- `scenario_id` field removed
- Phase ids updated to semantic naming (`"launch_0"` not `"p0"`)
- `interactions` updated to include `shared_time_from` where relevant

---

#### `scoped_quantity_builder.py` — v3 changes

**Removed:**
- `_2D_PROJECTILE_OVERRIDES` — the entire block that mapped `v0 → vm` in free_flight context. This was incorrect for horizontal launch (where `v0` should be `vx`).
- `_1D_OVERRIDES` — the block that mapped `v0 → vx` in 1D context.
- `_AMBIGUOUS_SYMBOLS` set — no longer needed since the LLM is required to output canonical symbols directly.
- Regime-based canonicalization logic (`_has_decomposition_context`, `_has_1d_context`).

**Kept:**
- `_SYMBOL_CANON` — direct mappings (`theta → th`, `x0 → x`, `t → dt`, etc.)
- `_STATE_ONLY_SYMBOLS` / `_SEGMENT_ONLY_SYMBOLS` — scope compatibility enforcement
- `build_quantity_ref()` — scope validation and QuantityRef construction

**Updated:**
- Indexed force symbols (`fx1`, `fy1`, `F1`, `th_F1`, ...) accepted via pattern match (`r"f[xy]\d+"`, `r"F\d+"`, `r"th_F\d+"`) — no need to enumerate them in `_SYMBOL_CANON`.
- `fx` (unindexed) removed from `_SYMBOL_CANON` — not a valid v3 symbol.

---

#### `correction_store.py` — v3 changes

`CorrectionExample` schema updated:
- `scenario_id` field removed
- `regime_tags` field added (replaces scenario_id for lookup)
- `phase_count` field added

Lookup key: `(frozenset(regime_tags), phase_count, frozenset(phase_events))` with fallback to `frozenset(regime_tags)` only (see OQ-3 resolution).

#### `mappers.py`

```python
def to_parsed_exercise(extraction: ParsedExercise) -> ParsedExercise:
    ...
```

The mapper receives the LLM-produced `ParsedExercise` (with `interactions` populated, `relations` empty) and returns a fully resolved `ParsedExercise` with `relations` populated.

Responsibilities:
1. Convert each `InteractionSpec` → one or more `RelationSpec` objects:
   - `encounter`/`overtake` + `axes=["x"]` → `RelationSpec(kind="same_x", ...)`
   - `encounter`/`overtake` + `axes=["y"]` → `RelationSpec(kind="same_y", ...)`
   - `shared_time_from` set → `RelationSpec(kind="same_dt", phase=shared_time_from, end_phase=interaction.phase, ...)`
   - `collision` → no relations produced (laws not yet implemented)
2. Run `QuantityRef` construction from string keys in `known`/`unknown` via `scoped_quantity_builder`

No `ScenarioDef` registry lookup. No implicit inference of `same_dt` — it is only added when `shared_time_from` is explicitly set by the LLM.

#### `response_parser.py`

Parses the raw OpenAI API response into a `ParsedExercise`. With structured outputs, this is mostly deserialization. No `scenario_id` field in the schema.

#### `correction_store.py`

Stores and retrieves LLM correction examples. `scenario_id` is never used.

Lookup key:
```python
(
    frozenset(all_regime_tags),          # what physics regime
    len(phases),                          # how many checkpoints
    frozenset(phase_events.values()),     # what events occur
)
```

Fallback: if no exact match exists, retry with `frozenset(all_regime_tags)` only. This ensures a correction is returned when available, even if the phase structure differs slightly.

### `dynamics_laws.py` — force decomposition and summation

#### Symbol convention for forces

Forces are always indexed, even when only one exists:

| Symbol | Meaning | Scope |
|---|---|---|
| `F1`, `F2`, ... | magnitude of force i (always positive) | segment |
| `th_F1`, `th_F2`, ... | angle of force i from horizontal (degrees) | segment |
| `fx1`, `fx2`, ... | horizontal component of force i (signed) | segment |
| `fy1`, `fy2`, ... | vertical component of force i (signed) | segment |
| `fnx` | net horizontal force (sum of all fxi) | segment |
| `fny` | net vertical force (sum of all fyi) | segment |
| `f` | friction force magnitude | segment |
| `n` | normal force | segment |
| `w` | weight magnitude | segment |
| `mu` | coefficient of friction | body_constant |

The singular `fx` (unindexed) does not exist in v3. Always `fx1`, `fx2`, etc.

#### `force_decomposition_rules(i, start, end, body)`

Analogous to `projectile_launch_decomposition_rules`. For force index `i`, generates 6 variants:

```python
# Forward:   Fi, th_Fi → fxi     (fxi = Fi·cos(th_Fi))
# Forward:   Fi, th_Fi → fyi     (fyi = Fi·sin(th_Fi))
# Inverse:   fxi, th_Fi → Fi     (Fi = fxi / cos(th_Fi),  guard: th_Fi ≠ 90°)
# Inverse:   fyi, th_Fi → Fi     (Fi = fyi / sin(th_Fi),  guard: th_Fi ≠ 0°)
# Inverse:   fxi, Fi → th_Fi     (th_Fi = acos(fxi / Fi))
# Inverse:   fyi, Fi → th_Fi     (th_Fi = asin(fyi / Fi))
```

Family: `dynamics.force_decomposition`.

Called from `all_physics_rules()` for each force index present in the exercise's known/unknown quantities.

#### `collinear_force_sum_rules(force_indices, start, end, body)`

Generates the net force sum for a given set of force indices:

```python
# fnx = fx1 + fx2 + ...    (Newton sum on x-axis)
# fny = fy1 + fy2 + ...    (Newton sum on y-axis)
```

Each direction produces variants in both directions (solve for fnx given fxi, or solve for one fxi given fnx and all others). Family: `dynamics.collinear_force_sum`.

The number of forces is determined at rule-generation time from the `ParsedExercise` — `all_physics_rules()` inspects `exercise.known` and `exercise.unknown` to count distinct force indices before calling this function.

#### v2 reference

v2 had `collinear_applied_force_sum_constraints` in `checkpoint_constraints.py` which hardcoded up to 2 forces and used unindexed `fx`. v3 generates the sum rule dynamically for any number of indexed forces.

---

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

### OQ-1: Sign of `vy` at impact — RESOLVED

`inverse_magnitude_vy` rules exist only inside `projectile_launch_decomposition_rules` (launch phase only). At all other phases, `vy` is derived through the kinematic chain which is inherently signed. `GROUND_IMPACT` provides a signed fallback rule (`vy = -sqrt(vm²-vx²)`) only when the kinematic chain is unavailable.

### OQ-2: Multi-body events — RESOLVED

Multi-body constraints are not `PhysicsEvent`. They are expressed via `InteractionSpec` in `ParsedExercise.interactions` (LLM output), which the mapper converts to `RelationSpec` objects in `ParsedExercise.relations`. `PhysicsEvent` remains strictly single-body. Collision laws are not yet implemented — `interaction_type="collision"` produces no relations until then.

### OQ-3: `correction_store` key granularity — RESOLVED

Key: `(frozenset(all_regime_tags), len(phases), frozenset(phase_events.values()))`. Fallback to `frozenset(tags)` only if no exact match.

### OQ-4: Two-step LLM calling — RESOLVED

The LLM is called **once per exercise**, by the teacher at upload time. The result is stored permanently in the database. Latency and cost are irrelevant — quality is the only criterion.

Decision: **two-step calling** (a). CoT call first (free-form reasoning), then structured extraction call with `response_format=ParsedExercise`. Maximum extraction quality at negligible one-time cost.
