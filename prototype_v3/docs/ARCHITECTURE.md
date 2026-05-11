# prototype_v3 — Architecture

## Design Goals

1. **Multi-subject** — the solver and core infrastructure know nothing about physics. Physics (and future math) live in isolated subject modules.
2. **Event-driven constraints** — a scenario is described by *what happens at each phase checkpoint* and *what physics regime applies between phases*, not by a hardcoded list of rule families per scenario id.
3. **Self-contained exercise representation** — the LLM output is a `ParsedExercise` that fully describes the problem. No registry lookup needed at solve time.
4. **Per-segment rule gating** — rule families are activated per segment, not globally across the whole exercise. This eliminates a known correctness bug in v2 where a `no_friction` tag on one segment excluded friction families from all other segments.
5. **Strict layer responsibilities** — the solver produces physics rigorously and does not carry student-style shortcuts. Granularity normalization (collapsing N atomic BFS steps to 1 student step) and symbol equivalence (`v ↔ vy/vm/vs` depending on context) are responsibilities of the recognizer/matcher layer (deferred student-side modules), never of the solver. The atomic-decomposition principle in `energy_laws.py` (RQ-5) and the absence of `n=w`/`fnx=fx−f` shortcuts (RQ-4) are direct consequences of this rule.

---

## Dependency Graph

```
path_discovery/engines/* ───► shared_kernel/domain        (subject-agnostic solver)
llm_core ───────────────────► (nothing)                   (pure LLM infra)
physics/domain ──────────────► shared_kernel/domain        (uses RuleVariant, QuantityRef, SolverState)
physics/ingestion ───────────► llm_core + physics/domain   (LLM → ParsedExercise)
```

Nothing in `path_discovery` or `llm_core` imports from `physics`.

Each subject module is fully self-contained: `ParsedExercise`, `RelationSpec`, `InteractionSpec`, `BodyTimeline` all live inside `physics/domain/`. There is no shared `exercise/` layer — if a math module is added, it defines its own equivalent structures with the freedom to express them as needed.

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
│   ├── llm_adapter.py             ← LLMAdapter Protocol (provider-agnostic interface)
│   ├── openai_adapter.py          ← OpenAI implementation of LLMAdapter
│   └── correction_store.py        ← subject-agnostic correction lookup
│
├── subject_modules/
│   ├── physics/
│   │   ├── domain/
│   │   │   ├── parsed_exercise.py ← ParsedExercise, BodyTimeline, SegmentRegime,
│   │   │   │                          InteractionSpec, RelationSpec
│   │   │   ├── core_laws.py       ← kinematic + trig primitives (parametric)
│   │   │   ├── dynamics_laws.py
│   │   │   ├── structural_laws.py    ← unified state↔segment + multi-segment composition (replaces v2 split with linking_laws.py)
│   │   │   ├── linking_laws.py       ← RESERVED: future cross-body coupling (rope tension, spring, Atwood). Empty in v3.0.
│   │   │   ├── encounter_rules.py
│   │   │   ├── interaction_rules.py
│   │   │   ├── events.py          ← PhysicsEvent enum + event_constraints()
│   │   │   ├── scenario.py        ← ScenarioDef (organizational only)
│   │   │   ├── skill_rules.py     ← rules_for_body() + all_rules_for_exercise()
│   │   │   ├── quantities.py
│   │   │   ├── derived_shortcuts.py    ← scalar↔vector identities at a phase (vm = sqrt(vx²+vy²))
│   │   │   ├── inclined_plane_laws.py ← NEW: existing laws (Newton, kinematics) expressed in slope frame (vs/as/ds)
│   │   │   └── energy_laws.py       ← NEW: Ek/Ug/Em definitions, conservation, work concept (W_net/W_gravity/W_friction/W_Fi), work-energy theorem
│   │   ├── engine/
│   │   └── ingestion/
│   │       ├── engine/
│   │       │   ├── prompt_builder.py
│   │       │   ├── response_parser.py
│   │       │   ├── regime_rule_registry.py
│   │       │   ├── scoped_quantity_builder.py
│   │       │   └── mappers.py
│   │       ├── correction_store.py    ← physics wrapper: CorrectionExample, build_lookup_key(), query()
│   │       └── application/
│   │           └── use_cases/
│   └── math/                      ← out of scope (no v3.x plan)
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
- `theta` / `θ` → `th` (projectile velocity angle).
- `φ` / `phi` → `phi` (inclined surface angle). Distinct from `th` — never overlap.
- **Energy / work canonical symbols** (state and segment scopes respectively): `Ek`, `Ug`, `Em` (state); `W_gravity`, `W_friction`, `W_net`, `W_applied`, `W_F<i>` (segment). Two-tier policy: canonical forms are the only outputs the prompt teaches the LLM to emit, but the canonicalizer additionally accepts a curated set of **safe aliases** (Greek textbook short forms `K → Ek`, `U → Ug`, `E → Em`, `W_βάρους → W_gravity`, `W_τριβής → W_friction`, `W_ολ → W_net`, `W_F_ολ → W_applied`, plus unicode `θ/φ/μ → th/phi/mu`) that have a **single unambiguous canonical**. Context-dependent forms (`v`, `v0`, `a`, `u`, `fx`, `F` without index, etc.) remain hard-rejected — they require physics reasoning to disambiguate, which is the LLM's job in Step 1 (CoT), not the canonicalizer's. See `scoped_quantity_builder.py` (Canonicalization policy) for the full lists and rationale.

### RuleVariant — `shared_kernel/domain/rule_variant.py`

One deterministic, fully-scoped rule. Carried over from v2's `physics/domain/rule_models.py::RuleVariant`, moved here, with the addition of an optional `tags` field for forward-compat with the future student-side recognizer/matcher (see "Forward-compat: rule and step tagging" below).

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
    tags: tuple[str, ...] = ()     # free-form labels (textbook_form, student_shortcut, skill:*, ...)
```

#### `compute_fn` kwargs convention

`compute_fn` is called as `compute_fn(**kw)`. The keys in `kw` follow this rule, in priority order:

1. If `input_names` is non-empty, `kw` keys are exactly `input_names` (one per entry of `needs`, same order). This is the convention used by every per-body rule (`core_laws`, `dynamics_laws`, `inclined_plane_laws`, `energy_laws`, `structural_laws`, `derived_shortcuts`, `events`).
2. If `input_names` is empty, `kw` keys are `QuantityRef.render()` strings of the corresponding `needs` entries. This is the fallback used by **multi-body rules** in `interaction_rules.py` (`composite_system_newton_rules`) where the same symbol (`m`, `fx1`) appears for different bodies and a flat `m`/`fx1` keyword would collide. The `_inverse_force_compute` / `_inverse_mass_compute` factories in `interaction_rules.py` rely on this fallback explicitly.

A `RuleVariant` constructor must pick exactly one of the two — never mix. The BFS engine builds the kwargs dict from `needs` using whichever rule applies and is unaware of the choice.

#### Forward-compat: rule and step tagging

`tags` is a free-form `tuple[str, ...]` defaulting to `()`. v3.0 emits no tags from any rule generator — every rule reaching the BFS has `tags=()`. The field is reserved for the student-side cycle (recognizer/matcher), where individual rule generators will be retroactively annotated with labels like:

- `"textbook_form"` — the rule expresses a Greek-textbook short form a student is likely to write directly (e.g. `K = ½mv²` as one step).
- `"student_shortcut"` — the rule collapses what is otherwise a multi-step BFS chain into a single derivation (e.g. `Ek = ½·m·vy²` for free fall, currently rejected by atomic-decomposition policy in RQ-5; could be added as a tagged shortcut later without breaking the chain).
- `"skill:<name>"` — curriculum-level skill ID (e.g. `"skill:newton_2_x_axis"`) for grading rubrics and curriculum filters.
- `"derivation:chain"` / `"derivation:direct"` — solution-style classification.

`tags` is propagated to `PathStep.tags` by the BFS unchanged (see `PathStep` definition below). The matcher reads tags off `PathStep` directly without touching the rule registry — `PathTree` is self-contained.

The reason for adding the field now even though no v3.0 generator uses it: retrofitting an extra field onto `RuleVariant` later would require touching every rule generator's constructor call (dozens of files) and breaks any persisted PathTree that omitted the field. Cost of adding now = one field with default; cost of adding later = whole-codebase migration.

### SolverState — `shared_kernel/domain/solver_state.py`

Immutable known-quantity set. Renamed from v2's `State` for clarity. **Post-PR-13e shape** carries an `implied_keys` annotation so the matcher can distinguish facts read from the exercise statement (explicit givens) from facts preloaded by smart-givens preloading (implied givens — regime constants and phase-event constants):

```python
@dataclass(frozen=True)
class SolverState:
    quantities: dict[QuantityRef, float] = field(default_factory=dict)
    implied_keys: frozenset[QuantityRef] = field(default_factory=frozenset)  # PR-13e

    def has(self, ref: QuantityRef) -> bool: ...
    def has_all(self, refs: tuple[QuantityRef, ...]) -> bool: ...
    def get(self, ref: QuantityRef) -> float: ...
    def with_quantity(self, ref: QuantityRef, value: float) -> "SolverState": ...
    def signature(self) -> str: ...    # for cycle detection, same logic as v2
```

**`implied_keys` semantics**: a subset of `quantities.keys()`. A QuantityRef is in `implied_keys` iff it was preloaded by `givens_preloader` (regime tag or phase event), not present in `exercise.known`. The BFS engine never reads this field — it only matters at `Path.from_steps` time, where it's used to split `PathDAG.initial_inputs` into `explicit_inputs` and `implied_inputs`. `with_quantity` always returns a state with the new quantity NOT in `implied_keys` (newly produced quantities are derivations, not implied givens).

**Subject-agnostic invariant**: the `implied_keys` field is opaque metadata at the shared-kernel level — there is no physics knowledge about WHY a key is implied. The annotation comes from the physics ingestion layer (Layer 3) and is consumed by the path_discovery DAG construction (Layer 1) without inspection of its semantic content.

### ParsedExercise — `physics/domain/parsed_exercise.py`

The central output of the physics LLM pipeline and input to the solver. This is a Pydantic model (not just a dataclass) because it is also used as a `response_format` in OpenAI structured outputs. It is physics-specific — a future math module would define its own equivalent in `math/domain/`.

```python
class SegmentRegime(BaseModel):
    from_phase: str
    to_phase: str
    tags: list[str]                # must be keys in TAG_RULE_EFFECTS

class BodyTimeline(BaseModel):
    """Per-body phase structure. Each body has its own independent phase sequence."""
    body: int                      # 1-indexed
    phases: list[str]              # ordered phases for this body, e.g. ["launch_0", "apex_1", "impact_2"]
    phase_events: dict[str, str]   # phase_id → event name, e.g. {"apex_1": "apex"}
    segment_regimes: list[SegmentRegime]   # regime tags per segment for this body

class InteractionSpec(BaseModel):
    """High-level cross-body interaction as extracted by the LLM."""
    type: str                      # "encounter" | "overtake" | "collision"
                                   # NOTE: "collision" is OUT OF SCOPE for v3.0 — see OQ-2.
                                   # The LLM still emits it for genuine collision exercises
                                   # (κρούση) so the system knows the exercise exists; the
                                   # mapper produces no relations and Stage 3 emits a
                                   # `collision_out_of_scope_v3` warning that surfaces the
                                   # exercise as `needs_review`.
    body_phases: dict[int, str]    # body_index → phase_id at the interaction point
                                   # e.g. {1: "ground_2", 2: "meet_1"}
    axes: list[str]                # ["x"] | ["y"] | ["x", "y"]
    shared_time_from: dict[int, str] = {}
                                   # body_index → phase_id where the shared time interval starts
                                   # set when bodies start simultaneously from different phases
                                   # e.g. {1: "launch_0", 2: "start_0"} → produces same_dt RelationSpec

class RelationSpec(BaseModel):
    """Structural cross-body equality constraint, produced by the mapper from InteractionSpec
    or emitted directly by the LLM (kinematic coupling: same_ax, same_as, same_vm, same_phi)."""
    kind: str                      # see "RelationSpec.kind canonical list" below
    body_a: int
    body_b: int
    phase_a: str                   # body_a's phase at the interaction
    phase_b: str                   # body_b's phase at the interaction
    end_phase_a: str = ""          # for same_dt/same_ax/same_as: end of the shared interval
    end_phase_b: str = ""          # for same_dt/same_ax/same_as: end of the shared interval

# RelationSpec.kind canonical list (v3.0):
#   Positional / temporal (mapper-derived from InteractionSpec):
#     "same_x"   — x[body_a, phase_a] = x[body_b, phase_b]
#     "same_y"   — y[body_a, phase_a] = y[body_b, phase_b]
#     "same_dt"  — dt[body_a, phase_a→end_phase_a] = dt[body_b, phase_b→end_phase_b]
#   Kinematic coupling (LLM-emitted directly, not via InteractionSpec):
#     "same_ax"  — ax[body_a, phase_a→end_phase_a] = ax[body_b, phase_b→end_phase_b]
#     "same_as"  — as[body_a, ...] = as[body_b, ...]  (slope-frame variant)
#     "same_vm"  — vm[body_a, phase_a] = vm[body_b, phase_b]
#                  (two bodies reach the same speed; common in collision / pulley setups)
#     "same_phi" — phi[body_a, <unique inclined segment>] = phi[body_b, <unique inclined segment>]
#                  (two bodies on the same inclined plane — shared surface angle).
#                  v3.0 scope restriction: accepted ONLY when each referenced body has
#                  exactly one inclined segment (and therefore a single well-defined phi
#                  value). The `phase_a`/`phase_b`/`end_phase_*` fields are ignored — the
#                  mapper resolves the segment automatically by looking up each body's
#                  unique inclined segment. Stage 2 raises `same_phi_requires_unique_incline`
#                  if either body has zero or ≥2 inclined segments (a compound scenario
#                  where a body traverses two different inclines cannot express a single
#                  shared-angle constraint and must instead emit per-segment relations
#                  manually — out of scope for the Greek high-school curriculum, which
#                  does not contain compound-incline exercises; if a future curriculum
#                  expansion needs them, promote the phase fields to required and rewrite
#                  the Stage 2 rule accordingly).
#   Out of scope for v3.0 (add later if needed):
#     same_vx, same_vy  — component-wise velocity equality (rarely stated, decomposition covers it)
#     same_m            — physics-irrelevant for solving

class NewtonThirdLawPair(BaseModel):
    """Cross-body Newton 3rd law pair — declares that two forces are action/reaction
    of the same underlying interaction. Extracted directly by the LLM from the problem
    statement; no mapping step. Component-wise `F_a = −F_b` on every axis shared by
    the two bodies' frames at this segment.

    One pair per interaction, per segment. If the same interaction spans multiple
    segments (body A in contact with B through phases p0→p1 and p1→p2) the LLM
    emits one pair per segment."""
    segment: tuple[str, str]        # (start_phase_id, end_phase_id)
    body_a: int
    force_index_a: int              # the F_{ia} of body_a that participates in the pair
    body_b: int
    force_index_b: int              # the F_{ib} of body_b that participates in the pair

class GoalSpec(BaseModel):
    """One sub-question of an exercise. An exercise carries `list[GoalSpec]`
    so a single LLM extraction supports multi-question statements (the norm
    in Greek high-school: one statement, sub-questions α / β / γ / ...)."""
    id: str                        # stable identifier; lowercase ASCII (e.g. "alpha", "q1")
                                   # — used as dict key in PathTree maps and acceptance fixtures
    label: str                     # Greek text summary of the question, for UI display
                                   # (e.g. "ταχύτητα στην πρόσκρουση"). Free-form, never
                                   # parsed by the system.
    quantity: str                  # QuantityRef.render() of this goal's target
                                   # (e.g. "vy|impact_1|b1")
    extra_known: dict[str, float] = {}
                                   # Per-goal additions/overrides to the shared `known`.
                                   # Used when sub-questions introduce parameter changes
                                   # (e.g. α: μ=0.3, β: μ=0.5). Keys override values
                                   # already present in `ParsedExercise.known` for this
                                   # goal's solve only — Stage 2 emits a warning when an
                                   # override happens, since it indicates intentional
                                   # variation per goal.

class ParsedExercise(BaseModel):
    body_timelines: list[BodyTimeline]     # one per body; replaces flat phases/phase_events/segment_regimes
    known: dict[str, float]        # QuantityRef.render() → value (SHARED across all goals)
    goals: list[GoalSpec]          # one entry per sub-question; non-empty
    interactions: list[InteractionSpec] = []                # LLM-level, mapper converts to relations
    relations: list[RelationSpec] = []                      # populated by mapper, plus LLM-emitted same_ax/same_as
    newton_third_law_pairs: list[NewtonThirdLawPair] = []   # cross-body N3 pairs, LLM-extracted

    @computed_field
    @property
    def body_count(self) -> int:
        """Derived from body_timelines length — never carried as a separate field.
        Eliminates the v2-style drift where body_count and len(body_timelines) could
        disagree and force a redundant cross-check validator."""
        return len(self.body_timelines)

    @model_validator(mode="after")
    def validate_structure(self) -> "ParsedExercise":
        #  1. body_timelines non-empty; body indices unique and form 1..body_count
        #  2. Per timeline: all phase_events keys must be in that timeline's phases
        #  3. Per timeline: all phase_events values must be members of PhysicsEvent
        #     (lowercase string enum: "apex", "ground_impact", "same_level")
        #  4. Per timeline: all segment from_phase/to_phase must be in that timeline's phases
        #  5. Per timeline: all segment tags must be in KNOWN_REGIME_TAGS
        #  6. All QuantityRef renders in `known`, in every `goal.quantity`, and in every
        #     `goal.extra_known` key must parse cleanly
        #  7. Per interaction: all body_phases keys must be valid body indices ≤ body_count
        #  8. Per interaction: each body_phases[i] must be in body_timelines[i].phases
        #  9. Per interaction: if shared_time_from is set, its keys must be valid body
        #     indices ≤ body_count, and each shared_time_from[i] must be in
        #     body_timelines[i].phases
        # 10. Per NewtonThirdLawPair: body_a != body_b; both ≤ body_count
        # 11. Per NewtonThirdLawPair: segment (start, end) must appear as a SegmentRegime
        #     in BOTH body_a's and body_b's timelines (shared interaction interval)
        # 12. Per NewtonThirdLawPair: force_index_a must appear in at least one of
        #     `known`, any `goal.quantity`, or any `goal.extra_known` key, of the form
        #     f[xysn]{i}|start|end|b{body_a} or F{i}|start|end|b{body_a} or
        #     th_F{i}|start|end|b{body_a} (flat-frame axes x,y OR inclined-frame axes s,n);
        #     same for force_index_b with body_b
        # 13. `goals` is non-empty; every `goal.id` is unique within the list
        # 14. Each `goal.id` is a non-empty lowercase ASCII identifier (regex `[a-z][a-z0-9_]*`)
        # Raises ValidationError on any violation.
        ...
```

The `known` field uses `QuantityRef.render()` strings as keys (e.g. `"vx|launch_0|b1"`, `"dx|launch_0|impact_2|b1"`). The same convention applies to `goal.quantity` and `goal.extra_known` keys. This is stable and human-readable.

`ParsedExercise` replaces v2's `ExerciseDefinition`. There is no `scenario_id` field. There is no singular `unknown` field — multi-question exercises were a v2 blind spot, and v3 surfaces them through `goals: list[GoalSpec]` from the start. All supporting types (`BodyTimeline`, `SegmentRegime`, `InteractionSpec`, `RelationSpec`, `NewtonThirdLawPair`, `GoalSpec`) live in the same file.

---

## Module Specs

### `shared_kernel/domain/`

Contains `QuantityRef`, `RuleVariant`, `SolverState`, `ValueObject`, `InvariantViolation`. No subject-specific imports. These are the shared types that both the solver and physics domain use.

### `path_discovery/engines/numerical_bfs/`

BFS solver. Imports `RuleVariant` and `SolverState` from `shared_kernel`. **No physics imports** — fully subject-agnostic per RQ-2.

#### Algorithm

Deque-based BFS with **three correctness-preserving optimizations** (PR-13c, PR-13d, PR-13e):

1. **Smart-givens preloading (PR-13e)** — before the BFS even starts, the ingestion layer preloads regime constants (e.g. `ax = 0` for `free_flight` segments) and phase-event constants (e.g. `vy = 0` at `apex`, `Δy = 0` across `same_level`) directly into the segment's initial state. Rules that previously emitted these facts as zero-arg BFS steps are removed from the rule library. Net effect: chain depth on multi-segment projectile-style fixtures drops from 16+ to ~9, branching factor drops correspondingly. See §"Smart-givens preloading (post-PR-13e)".

2. **Goal-relevance pruning (PR-13d)** — before the BFS loop starts, a one-time backward sweep from the goal computes the set of *goal-relevant rules*: rules whose `produces` is the goal, or transitively contributes to producing it. The BFS then only iterates over this filtered tuple. For complex multi-segment acceptance fixtures the active rule count drops from ~190 to ~30–50, collapsing the branching factor at every depth.

3. **Eager derivation-fingerprint dedup (PR-13c)** — each successor state's path is fingerprinted (frozenset of variant_ids) before enqueueing; duplicates are skipped. The fingerprint set is seeded with the empty path's fingerprint at startup and grows monotonically.

All three run on top of the standard guards: `try/except (ArithmeticError, ValueError)` numerical safety, `is_finite_number(produced_value)` finiteness check, and the per-rule `state.has_all(needs)` precondition.

v2's «lazy dedup-when-queue-overflows» policy is dropped; eager dedup is `O(1)` per fire and bounds the queue to one entry per unique rule subset. Goal-relevance pruning is the structural complement — eager dedup prevents *redundant* exploration of equivalent fingerprints, while goal-relevance pruning prevents *irrelevant* exploration of rule subsets that cannot reach the goal regardless of ordering. Smart-givens preloading addresses an orthogonal axis: it prevents the BFS from emitting steps that a student would treat as auxiliary givens rather than derivations. Together the three optimizations close the M2 acceptance gate for every v3.0 fixture except `encounter_simple` (out-of-scope: simultaneous-equation system).

#### v3 changes (vs v2 reference)

**1. Subject-agnostic input contract** (RQ-2). Function signature changes:

```python
# v2
def discover_paths(
    exercise: ExerciseDefinition,
    rules: tuple[RuleVariant, ...],
    config: DiscoveryConfig | None = None,
) -> PathTree:
    initial_state         = exercise.initial_state()             # ← physics-coupled
    active_rule_families  = set(exercise.active_rule_families)   # ← physics-coupled
    ...
    if goal_reached(state, exercise.goal):                       # ← physics-coupled
        ...

# v3
def discover_paths(
    initial_state: SolverState,
    goal: QuantityRef,
    rules: tuple[RuleVariant, ...],
    config: DiscoveryConfig | None = None,
) -> PathTree:
    ...
    if state.has(goal):                                          # ← primitive check
        ...
```

The caller (`generate_path_trees` use case in `path_discovery/application/use_cases/`) performs all `ParsedExercise → primitive` conversion **once per goal**: `initial_state` from `_build_initial_state(exercise)` (which preloads smart-givens implied constants per §"Smart-givens preloading") then merged with the per-goal `extra_known` (RQ-3), and `goal: QuantityRef` from `QuantityRef.from_render(goal_spec.quantity)` (RQ-1) for each `goal_spec` in `exercise.goals`. The BFS engine itself stays single-goal — it is invoked once per `GoalSpec` and the orchestrator collects the resulting `PathTree` instances into a `dict[goal_id, PathTree]`. The BFS **engine** never imports a physics type — it satisfies the design-goal directional dependency *Nothing in `path_discovery/{engines,domain}/` imports from `physics`* (the wiring `application/` layer is where physics types necessarily enter; see Dependency Graph and Guard 1's narrowed scope).

**2. Removal of the `active_rule_families` filter inside the rule expansion loop** (RQ-2). v2 lines 75–76:

```python
# v2 — REMOVED in v3
for rule in rules:
    if active_rule_families and rule.family not in active_rule_families:
        continue
    ...
```

In v3, rule activation is resolved **per-segment** upstream by `regime_rule_registry.resolve_segment_rule_families()` and `skill_rules.all_rules_for_exercise()` before the rules tuple reaches the BFS. Each rule arriving at the engine is already scoped to the segment(s) where its regime tags activate. The BFS fires every rule whose `needs` are satisfied — no in-loop family check.

This change is the engine-level half of design goal #4 (per-segment rule gating); the upstream half lives in `regime_rule_registry.py` and `skill_rules.py`. Together they eliminate the v2 «`no_friction` on segment 1 excludes friction rules globally even from segment 2» correctness bug.

#### Cycle detection — derivation fingerprint, not state signature

Public function (renamed from v2's `_derivation_fingerprint`; see plan-deviations PR-03):

```python
def derivation_fingerprint(steps: tuple[PathStep, ...]) -> frozenset[str]:
    """Fingerprint = set of rule variant IDs applied (order-independent).
    Two paths that applied the same rules in different order are logically
    equivalent. Paths using different rules are distinct."""
    return frozenset(step.variant_id for step in steps)
```

The fingerprint compares **the set of rule IDs already applied along the path**, not the resulting state's quantities. Two paths reaching identical states via different rule chains are treated as **distinct** (this is the explicit path multiplicity the system is built for); two paths applying the same set of rules in different order are treated as equivalent (logically the same derivation).

#### Eager dedup (post-PR-13c)

The `visited: set[frozenset[str]]` set is created at BFS start, seeded with the empty path's fingerprint (`{frozenset()}`), and consulted on **every** successor before enqueueing:

```python
fingerprint = derivation_fingerprint(next_steps)
if fingerprint in visited:
    continue
visited.add(fingerprint)
queue.append((next_state, next_steps))
```

This guarantees the queue contains at most one entry per unique rule subset — the BFS state space is bounded by `2^|rules|` even on adversarial inputs, and in practice by the much smaller count of actually-reachable rule subsets given the `state.has_all(needs)` precondition.

**Why eager (vs v2's lazy)**: v2's lazy mode (activate-on-overflow) was sized for ≤80 path goals. v3's complex multi-segment acceptance fixtures (`multi_segment_friction`, `projectile_45deg`) generate exponentially-many ordering permutations of the same rule sets, which exceed any reasonable queue threshold before the dedup activates — by then the queue has millions of entries that must still drain. Eager dedup is `O(1)` extra work per fire and removes that failure mode entirely. Path semantics are unchanged: every distinct rule subset reaching the goal is still discovered exactly once. Only marginal performance is given up on trivial exercises (microseconds of fingerprint computation), which is dominated by anything else the engine does.

#### Goal-relevance pruning (post-PR-13d)

Before the BFS loop, a one-time backward sweep from the goal filters the rule tuple to the **goal-relevant subset**: rules whose `produces` is the goal, plus rules whose `produces` is transitively needed by some goal-relevant rule. Implemented as a fixed-point iteration over the static rule library (each rule contributes its `needs` to the relevant-quantity set whenever its `produces` becomes relevant):

```python
def _compute_goal_relevant_rules(
    rules: tuple[RuleVariant, ...], goal: QuantityRef
) -> tuple[RuleVariant, ...]:
    """Backward sweep — keep only rules transitively contributing to `goal`."""
    relevant_qty: set[QuantityRef] = {goal}
    relevant_ids: set[str] = set()
    while True:
        added = False
        for rule in rules:
            if rule.id in relevant_ids:
                continue
            if rule.produces in relevant_qty:
                relevant_ids.add(rule.id)
                for need in rule.needs:
                    if need not in relevant_qty:
                        relevant_qty.add(need)
                        added = True
        if not added:
            break
    return tuple(r for r in rules if r.id in relevant_ids)
```

**Correctness invariant** (no false pruning): a rule is dropped only when neither it nor any of its `produces`-consumers can reach the goal. Equivalently: every rule whose firing could appear on some goal-bound path is retained. Proof sketch — by induction on the iteration count of the fixed point: round 0 keeps all direct producers of `goal`; round `k+1` keeps every producer of a quantity needed by a round-`k` rule. Since rule chains have finite depth (bounded by the rule count), the iteration converges in `O(R)` rounds, and any rule on any goal-bound chain has been added by then. Path multiplicity, ordering, and dedup semantics are unaffected — the BFS explores fewer rule subsets but the same set of *reachable* rule subsets relative to the goal.

**Static, not state-dependent**: pruning ignores the initial state. A rule whose `needs` are not in the initial state but might be produced later is still kept. (Removing such rules would lose orphan-augmented paths the matcher uses for «redundant valid step» feedback — see §"PathDAG".)

**Why structural pruning is necessary on top of eager dedup**: eager dedup prevents *re-exploring* a rule subset, but it does not prevent *first-exploring* an irrelevant rule subset. Without pruning, a complex fixture with ~190 rules generates a tree of fingerprints whose breadth at depth `d` is bounded by `C(190, d)` — for `d=10` this is `~10^15` candidate subsets even after `state.has_all(needs)` filtering keeps only a polynomial fraction. The diagnostic in PR-13d review showed BFS exhausting 200K expansions while reaching only depth 9–10, with 275K–475K queue/visited entries — almost all on rule subsets that cannot reach the goal regardless of how they extend. Pruning eliminates those subsets at their root.

**Performance**: backward sweep is `O(R²)` worst case (each fixed-point round scans all `R` rules; convergence in ≤`R` rounds). For the v3 acceptance fixtures (`R ≤ 200`, convergence in ≤8 rounds), this is sub-millisecond — invisible compared to the BFS itself. The pruning runs **once per goal**, not per BFS step.

**Subject-agnostic invariant preserved**: the pruning logic operates entirely on `RuleVariant` and `QuantityRef`, both shared-kernel types. No physics imports are introduced.

#### Smart-givens preloading (post-PR-13e)

A high-school student writing the projectile-45° solution doesn't write «αₓ = 0» or «vᵧ_apex = 0» as derivation steps — those are *implicit givens* of the problem. The student states «αφού ελεύθερη πτώση…» and uses αₓ = 0 as if it were data. Pre-PR-13e, the BFS engine forced the solver to derive these facts as one-rule-per-fact zero-arg emissions (`projectile.free_flight_ax::launch_0::apex_1::b1`, `events.apex::vy_zero::apex_1::b1`, etc.), inflating the chain length by a factor of ~2× on multi-segment projectile fixtures. PR-13e moves these facts out of the BFS and into the segment's initial state, treating them as **implied givens** alongside the explicit givens from `exercise.known`.

##### What gets preloaded

Two categories, both declarative consequences of the problem statement rather than derived facts:

1. **Regime constants** — declared per regime tag in `regime_rule_registry`:
   - `free_flight` → `ax = 0`, `ay = -g` (per segment).
   - `uniform_velocity` → `a = 0` along the motion axis (per segment).
   - `no_friction` → `μ = 0` (per segment).

2. **Phase-event constants** — declared per phase event in `physics/domain/events.py` `PHASE_EVENT_CONSTANTS`:
   - `apex` → `vy = 0` at the phase carrying this event.
   - `same_level` (between phases p_i, p_j) → `Δy|p_i|p_j = 0` (span quantity).

3. **Inclined-plane gravity decomposition (PR-13e.1)** — declared in the `inclined_plane` `TagRuleEffect`:
   - `gs = g·sin(φ)` (slope-axis gravity component, per segment).
   - `gn = g·cos(φ)` (normal-axis gravity component, per segment).
   - `φ` is segment-scoped in `exercise.known` (`phi|<from>|<to>|b<body>`); the level-Β evaluator's symbol-lookup falls back to segment-scoped render strings when a segment context is supplied.

##### How preloading works

Preloading is performed in the ingestion use case that builds the `SolverState` from a `ParsedExercise`:

```python
def _build_initial_state(exercise: ParsedExercise) -> SolverState:
    quantities = {QuantityRef.from_render(k): v for k, v in exercise.known.items()}
    implied: dict[QuantityRef, float] = {}

    # Regime constants — per body × per segment × per regime tag.
    for body_timeline in exercise.body_timelines:
        for segment_regime in body_timeline.segment_regimes:
            seg_ctx = _SegmentContext(
                from_phase=segment_regime.from_phase,
                to_phase=segment_regime.to_phase,
                body=body_timeline.body,
            )
            for tag in segment_regime.tags:
                effect = TAG_RULE_EFFECTS.get(tag)
                if effect is None or not effect.preloaded_constants:
                    continue
                # `preloaded_constants` is a tuple of (name, ConstantSpec)
                # pairs (kept tuple, not dict, so TagRuleEffect stays hashable).
                for const_name, spec in effect.preloaded_constants:
                    ref = _build_segment_quantity_ref(
                        const_name, segment_regime, body_timeline.body
                    )
                    # PR-13e.1: pass segment context so level-Β evaluator can
                    # resolve segment-scoped symbols like `phi` correctly via
                    # `phi|<from>|<to>|b<body>` fallback.
                    value = _resolve_constant_value(
                        spec, exercise.known, segment=seg_ctx
                    )
                    implied[ref] = value

    # Phase-event constants — per body × per phase event.
    for body_timeline in exercise.body_timelines:
        for phase_id, event_name in body_timeline.phase_events.items():
            constraint = PHASE_EVENT_CONSTANTS.get(event_name)
            if constraint is None:
                continue
            ref, value = _build_phase_event_constant(
                constraint, phase_id, body_timeline, exercise.known
            )
            implied[ref] = value

    # Implied givens override explicit only when not already present (defensive
    # — explicit always wins; this catches inconsistent fixtures).
    for ref, value in implied.items():
        if ref not in quantities:
            quantities[ref] = value
    return SolverState(quantities=quantities, implied_keys=frozenset(implied) - frozenset(exercise.known))
```

##### Constant value resolution

The `ConstantSpec.expression` is a small DSL. **Level Α** (PR-13e initial) supported literal / symbol / `-symbol`. **Level Β** (PR-13e.1, added for inclined-plane support) extends it with multiplication and trig:

| Pattern | Meaning | Level |
|---|---|---|
| `"0"`, `"-9.81"`, `"3.14"` | Literal float | Α |
| `"g"`, `"theta"`, `"vm"` | Lookup symbol in `exercise.known` (global first, then segment-scoped render `name\|<from>\|<to>\|b<body>`) | Α |
| `"-g"`, `"-theta"` | Negation | Α |
| `"g*m"`, `"2*g"` | Multiplication of two factors | Β |
| `"sin(phi)"`, `"cos(theta)"` | Trig in degrees (per IBD-3 degrees-at-data-boundary). `tan` and inverse trig are NOT supported | Β |
| `"g*sin(phi)"`, `"-g*sin(phi)"` | Combined: the canonical inclined-plane decomposition pattern | Β |

Grammar (recursive descent):
```
expr   := term ('*' term)*
term   := unary | factor
unary  := '-' factor
factor := number | call | symbol | '(' expr ')'
call   := name '(' expr ')'   where name in {sin, cos}
```

Anything else (division, addition, `tan`, `asin`, …) raises `InvariantViolation` at preloading time so the spec author gets immediate feedback rather than a confusing BFS failure.

**Segment-scoped symbol lookup**: when a regime constant is being resolved for a particular segment, the evaluator receives a `_SegmentContext(from_phase, to_phase, body)` and falls back to `name|<from>|<to>|b<body>` lookup if `name` is not in `exercise.known` as a global key. This is how `phi` resolves correctly in `g*sin(phi)` even though `phi` is per-segment.

##### Rule-library cleanup (drop, not no-op)

The emitter functions whose entire output is now preloaded **are removed from the rule library**:

- `core_laws.py::projectile_free_flight_acceleration_rules` — produced `ax|...` and `ay|...` per segment with zero-arg compute_fns. Dropped.
- `events.py::events_apex_vy_zero_rules` — produced `vy|<apex_phase>|<body>` with zero-arg compute_fn. Dropped.
- `events.py::events_same_level_dy_zero_rules` — produced `dy|<p_i>|<p_j>|<body>` with zero-arg compute_fn. Dropped.

These functions are not kept as no-ops because (a) their entire purpose was emission of facts now preloaded, (b) keeping them would create two sources of truth for the same fact, and (c) the test suite is updated in lock-step. The corresponding entries in `regime_rule_registry.TAG_RULE_EFFECTS.includes` are removed for the same reason.

Other rule families (e.g. `kinematics.const_accel`, `structural.x_composition`, `dynamics.weight_y`) remain unchanged — they emit derivation steps that a student writes explicitly.

##### Subject-agnostic invariant

The preloading logic lives in `physics/ingestion/engine/givens_preloader.py` (Layer 3). The `regime_rule_registry` was already physics-aware. The `path_discovery` BFS engine (Layer 1) consumes only `SolverState`, `QuantityRef`, and `RuleVariant` — exactly as before. **No new physics imports cross into Layer 1.** CI guard: `tests/architecture/test_import_graph.py` Guard 1 unchanged.

##### `PathDAG.explicit_inputs` vs `PathDAG.implied_inputs`

A student grading `m=2 kg` differently from `aₓ=0` matters: the first is a fact from the exercise statement, the second is a consequence of the regime that no student writes as a step. The matcher needs to distinguish these so that:
- A student who writes the explicit givens correctly but omits the implied ones is **not penalised** — the implied givens are not derivation steps to begin with.
- A student who confuses an implied given for an explicit one (e.g. claims `m = 0` because of free-flight) is given specific feedback.

Therefore `PathDAG.initial_inputs` is split into two separate frozensets in PR-13e:

```python
@dataclass(frozen=True)
class PathDAG:
    rules: frozenset[str]
    contributing_rules: frozenset[str]
    dependencies: Mapping[str, frozenset[str]]
    explicit_inputs: frozenset[str]   # render strings from exercise.known
    implied_inputs: frozenset[str]    # render strings preloaded from regime/event constants
```

The construction algorithm in `Path.from_steps(steps, initial_state, goal)` populates these from the `SolverState`'s `implied_keys` annotation (added in PR-13e — see §"`SolverState`" below for the schema bump).

##### Performance

Preloading runs once per `ParsedExercise → SolverState` transformation, in `O(B × S × T + B × E)` where B = bodies, S = segments per body, T = average tags per segment, E = phase events per body. For v3.0 fixtures (B ≤ 2, S ≤ 3, T ≤ 4, E ≤ 3) this is ~50 operations per fixture — sub-millisecond.

Net BFS impact: chain depth on `projectile_45deg.alpha` drops from 16 to ~9. Forward BFS with default `DiscoveryConfig` (`max_depth=10`) finds the goal path in <10s. M2 gate runtime drops from 2:33 (post-PR-13d, with `projectile_45deg.alpha` xfailed) to <30s (PR-13e, all 12 fixtures passing).

#### `DiscoveryConfig`

Lives in `discovery_engine.py` (co-located with the BFS, per RQ-12):

```python
@dataclass(frozen=True)
class DiscoveryConfig:
    max_depth: int = 10
    max_paths: int = 20_000           # PR-BFS-1: raised 400 → 20_000 (cap counts UNIQUE
                                      # contributing-cores post-A′; Phase 0 spike
                                      # validated 1818× headroom — biggest observed
                                      # collapse factor was 4833× on projectile_45deg/gamma).
                                      # History: v2=80, PR-13b=400, PR-BFS-1=20_000.
    max_total_states: int = 1_000_000 # PR-13c: adversarial-input safety cap on visited
```

`max_queue_size` was **dropped** in PR-13c (was the lazy-dedup activation threshold). With eager dedup the queue size is naturally bounded; no separate threshold is needed. `max_total_states` is the visited-set safety cap for adversarial inputs and should never trigger in production — surfaces via `PathTree.states_saturated` (PR-BFS-1).

PR-13d adds **no new config field**: goal-relevance pruning is unconditional (correctness-preserving and pure win on reachable-goal scenarios; on unreachable goals it returns 0 paths faster). Eager dedup followed the same pattern in PR-13c.

#### `PathStep` / `Path` / `PathTree` — `path_discovery/domain/`

Carried over from v2 with v3 additions across PRs 02, 13c. **Post-PR-13c shape**:

```python
@dataclass(frozen=True)
class PathStep:
    variant_id: str
    family: str
    produced: QuantityRef
    produced_value: float
    formula_text: str = ""
    tags: tuple[str, ...] = ()                            # PR-02: forwarded from RuleVariant.tags
    rule_needs: tuple[QuantityRef, ...] = ()              # ← NEW PR-13c: forwarded from RuleVariant.needs

@dataclass(frozen=True)
class Path:
    steps: tuple[PathStep, ...] = field(default_factory=tuple)
    dag: PathDAG | None = None                            # ← NEW PR-13c: built at construction

    @property
    def signature(self) -> str:
        return " -> ".join(step.variant_id for step in self.steps)

    @classmethod
    def from_steps(
        cls,
        steps: tuple[PathStep, ...],
        initial_state: SolverState,
        goal: QuantityRef,
    ) -> Path:
        """Construct a Path with its DAG computed eagerly. The BFS engine
        always uses this constructor. Direct `Path(steps=...)` instantiation
        leaves `dag=None` — used only for unit tests of unrelated machinery."""
        ...

@dataclass(frozen=True)
class PathTree:
    paths: tuple[Path, ...] = field(default_factory=tuple)
    paths_saturated: bool = False                         # PR-02: True if max_paths hit and BFS queue non-empty
    unique_cores_count: int = 0                           # ← NEW PR-BFS-1: distinct frozenset(contributing_rules) count == len(paths)
    total_path_permutations_collapsed: int = 0            # ← NEW PR-BFS-1: telemetry — finalizations merged via merge_dags()
    states_saturated: bool = False                        # ← NEW PR-BFS-1: surfaces max_total_states cap event (independent of paths_saturated)
    # PR-13c: `dedup_activated` field DROPPED — eager dedup is unconditional now.
```

**`paths_saturated` semantics (post-PR-BFS-1)**: set to `True` when `len(paths) == config.max_paths` AND the BFS queue was non-empty at exit. Post-PR-BFS-1 `len(paths)` counts UNIQUE CONTRIBUTING-CORES (orphan permutations collapse via A′ at-finalization dedup); the cap thus expresses a strategic-diversity ceiling, not a raw enumeration ceiling. Set to `False` when the BFS exited because the queue emptied (complete enumeration up to `max_depth`) or the goal was reached and no further exploration was requested.

**`states_saturated` semantics (PR-BFS-1)**: set to `True` when `len(visited_partial) >= config.max_total_states` triggered the adversarial-input safety break. Independent of `paths_saturated` — can fire even when the goal is not reached (path-explosion bypassed by partial-state cycle).

**`unique_cores_count` semantics (PR-BFS-1)**: distinct `frozenset(contributing_rules)` fingerprint count. Equals `len(paths)` post-A′. Useful for telemetry alongside `total_path_permutations_collapsed` (count of finalizations that merged into an existing core).

`PathStep` propagation rules:
- `tags`: copied verbatim from `RuleVariant.tags` — no transformation, no filtering. v3.0 always produces `tags=()`. Unconditional so future tagged rules flow through without engine changes.
- `rule_needs` (PR-13c): copied verbatim from `RuleVariant.needs` so `Path.from_steps` can build the DAG without re-looking-up rules. This is the **only** field that materially affects `PathDAG` construction; `produced` already carries the produces-side.

#### `PathDAG` — partial-order representation of a path (NEW in PR-13c)

Every `Path` carries a `PathDAG` that captures the rule-level dependency structure of that specific solution. The DAG is the canonical input for the future student-side **matcher** (Layer 4-5): it lets the matcher accept any topologically-valid ordering of the path's rules, distinguish goal-contributing steps from valid-but-ancillary («orphan») steps, and grade student submissions on a four-tier feedback granularity rather than binary right/wrong.

```python
@dataclass(frozen=True)
class PathDAG:
    """Partial-order rule graph for ONE Path.

    Fields:
      rules:               every variant_id present in `Path.steps`. Equals
                           `derivation_fingerprint(steps)`.
      contributing_rules:  subset of `rules` lying on a chain that produces
                           the goal quantity. Computed by backward traversal
                           from the goal step.
      dependencies:        variant_id → frozenset of OTHER variant_ids in
                           this path whose `produces` appears in this
                           variant's `needs`. A rule with empty deps relies
                           only on quantities already in `explicit_inputs`
                           or `implied_inputs`.
      explicit_inputs:     render strings of QuantityRefs supplied by
                           `exercise.known` (and the per-goal `extra_known`).
                           These are the facts the student reads from the
                           exercise statement.
      implied_inputs:      render strings of QuantityRefs preloaded by
                           `givens_preloader` from regime tags (e.g.
                           `ax|launch_0|apex_1|b1` from `free_flight`) and
                           phase events (e.g. `vy|apex_1|b1` from `apex`).
                           These are facts the student treats as auxiliary
                           givens — never as derivation steps. The matcher
                           uses this distinction to give different feedback
                           for «omitted explicit given» vs «omitted implied
                           given» (the latter is not a student error).
    """
    rules: frozenset[str]
    contributing_rules: frozenset[str]
    dependencies: Mapping[str, frozenset[str]]
    explicit_inputs: frozenset[str]
    implied_inputs: frozenset[str]

    @property
    def depth(self) -> int:
        return len(self.rules)

    @property
    def contributing_count(self) -> int:
        return len(self.contributing_rules)

    @property
    def orphan_count(self) -> int:
        return len(self.rules) - len(self.contributing_rules)

    @property
    def orphan_rules(self) -> frozenset[str]:
        return self.rules - self.contributing_rules

    @property
    def initial_inputs(self) -> frozenset[str]:
        """Backward-compat property — union of explicit + implied inputs.

        Pre-PR-13e callers that read `initial_inputs` continue to work.
        New callers (matcher) read `explicit_inputs` and `implied_inputs`
        separately for differentiated feedback.
        """
        return self.explicit_inputs | self.implied_inputs
```

##### Construction algorithm (`Path.from_steps`)

Three passes over `steps` (each `O(N)` in path length, `N ≤ ~15` for typical exercises). Pass 1 indexes producers by their output render string; Pass 2 walks every step's `rule_needs` to build dependency edges (a need that matches a previous step's `produced` becomes an edge, otherwise the need was supplied by `explicit_inputs` or `implied_inputs`); Pass 3 does a backward BFS from the goal-quantity render string through the produced-by index to mark every step that contributes to the goal chain. The split between `explicit_inputs` and `implied_inputs` is read from `SolverState.implied_keys` (annotated by `givens_preloader` at ingestion time). Total cost `O(N · max_needs)` where `max_needs ≤ 4` for the entire rule library.

```python
def _build_dag(
    steps: tuple[PathStep, ...],
    initial_state: SolverState,
    goal: QuantityRef,
) -> PathDAG:
    rules = frozenset(s.variant_id for s in steps)
    all_initial = {ref.render() for ref in initial_state.quantities}
    implied = {ref.render() for ref in initial_state.implied_keys}
    explicit_inputs = frozenset(all_initial - implied)
    implied_inputs = frozenset(implied)

    # Pass 1: produced-by index
    produced_by = {s.produced.render(): s.variant_id for s in steps}

    # Pass 2: dependency edges
    deps: dict[str, frozenset[str]] = {}
    step_by_id = {s.variant_id: s for s in steps}
    for s in steps:
        edges: set[str] = set()
        for need_ref in s.rule_needs:
            need_key = need_ref.render()
            if need_key in produced_by:
                edges.add(produced_by[need_key])
            # else: need_key is in explicit_inputs or implied_inputs → no dep edge
        deps[s.variant_id] = frozenset(edges)

    # Pass 3: contributing-rules backward traversal
    contributing: set[str] = set()
    queue: list[str] = [goal.render()]
    while queue:
        target = queue.pop()
        producer = produced_by.get(target)
        if producer is None or producer in contributing:
            continue
        contributing.add(producer)
        for need_ref in step_by_id[producer].rule_needs:
            queue.append(need_ref.render())

    return PathDAG(
        rules=rules,
        contributing_rules=frozenset(contributing),
        dependencies=deps,
        explicit_inputs=explicit_inputs,
        implied_inputs=implied_inputs,
    )
```

##### Why orphan rules are KEPT (not collapsed)

The LLM is specified (per `prompt_builder.py`) to emit **every physically-valid rule** for each segment, not just the rules strictly needed for the active goal. Consequently a single goal typically has a minimal contributing chain and many orphan-augmented variants reachable in BFS — the same strategy expressed with extra valid intermediate algebra. The system intentionally **keeps all such variants as distinct paths** so the matcher can distinguish:

- *Student wrote a step that's valid but unnecessary for this goal* → matches an orphan-augmented path → **MILD CORRECTION** feedback.
- *Student wrote a step that doesn't fit the exercise* → no path contains it → **HARD ERROR** feedback.

Collapsing orphan variants into the minimal path would erase this distinction and force the matcher into binary right/wrong, defeating the system's pedagogical goal.

##### Four-tier matcher feedback contract

A future matcher (Layer 4-5; not implemented in v3.0) consumes `PathTree` + the student's submitted rule sequence and produces one of four verdicts:

| Tier | Trigger | Pedagogical message |
|---|---|---|
| **correct** | Student steps form a topological sort of some path's `contributing_rules`, no extra steps | «Σωστή και βέλτιστη στρατηγική» |
| **redundant_step** | Student matched a path's `contributing_rules`, plus extra rules that lie in `path.orphan_rules` of the same path | «Σωστή λύση. Έγραψες περιττά αλλά έγκυρα βήματα» |
| **ordering_error** | Student used only rules in some path, but at least one rule fired before its dependencies in that path | «Σωστές οι εξισώσεις, λάθος σειρά: X πρέπει μετά τα Y, Z» |
| **invalid_step** | Student wrote at least one rule that appears in NO discovered path | «Η εξίσωση X δεν στέκει σε αυτό το πλαίσιο» |

The matcher selects the best-fit path by ranking candidates on contributing-overlap first, orphan-overlap second, then enforces partial-order on the matched path's `dependencies`. Implementation (Layer 4-5) lives outside `path_discovery/`; this section documents the **contract** the discovery engine produces, so `Path.dag` is shaped to be matcher-ready.

##### Path ranking metadata for the matcher

`PathDAG.depth`, `contributing_count`, and `orphan_count` are derived properties exposed for path-list ranking. The matcher prefers paths with low `orphan_count` (cleaner strategy) when scores otherwise tie, and rejects paths with `paths_saturated=True` PathTrees when the student step set isn't a perfect contributing match (truncation possibility).

#### PathTree persistence format

**Decision**: JSON with `variant_id`-keyed steps (option α). The persisted shape is a thin envelope around `Path`/`PathStep`/`PathTree` that contains *no Python callables, no closures, no class references* — only stable identifiers and primitive values. The runtime `RuleVariant` (with its `compute_fn`) is reconstructed at matcher-load time via `all_rules_for_exercise(exercise)` (recompute-on-demand, see §"Persistence policy" in the Teacher → Matcher Contract).

**Wire schema** (one file per exercise, keyed by exercise id; one JSON per goal embedded in `path_trees`). **Schema bumped to version 3 in PR-13e** to split `dag.initial_inputs` into `dag.explicit_inputs` and `dag.implied_inputs`, reflecting the smart-givens preloading that distinguishes facts read from the exercise statement from facts preloaded by regime/event constants. Schema v2 (PR-13c) added `PathDAG` metadata and `rule_needs`; v1 was the original shape. Loader supports all three with sequential migration cascade (v1 → v2 → v3):

```json
{
  "schema_version": 3,
  "exercise_id": "<stable id, separately keyed in storage>",
  "path_trees": {
    "alpha": {
      "paths": [
        {
          "steps": [
            {
              "variant_id": "kinematics.const_accel::vy_end_from_vy_start::launch_0::impact_1::b1",
              "family": "kinematics.const_accel",
              "produced": "vy|impact_1|b1",
              "produced_value": -24.494897427831779,
              "formula_text": "v = v₀ + a·t",
              "tags": [],
              "rule_needs": ["vy|launch_0|b1", "ay|launch_0|impact_1|b1", "dt|launch_0|impact_1|b1"]
            }
            /* ... more steps ... */
          ],
          "dag": {
            "rules": ["kinematics.const_accel::...", "..."],
            "contributing_rules": ["kinematics.const_accel::..."],
            "dependencies": {
              "kinematics.const_accel::...": ["projectile.free_flight_ay::..."],
              "projectile.free_flight_ay::...": []
            },
            "explicit_inputs": ["m|b1", "g", "vy|launch_0|b1"],
            "implied_inputs": ["ax|launch_0|impact_1|b1", "ay|launch_0|impact_1|b1"]
          }
        }
        /* ... more paths ... */
      ],
      "paths_saturated": false
    },
    "beta": { /* ... */ }
  }
}
```

**What is persisted**:
- Per `PathStep`:
  - `variant_id` — the deterministic `RuleVariant.id` string (stable across runs).
  - `family` — for fast bucketing without re-parsing `variant_id`.
  - `produced` — `QuantityRef.render()` string (round-trips via `QuantityRef.from_render`).
  - `produced_value` — float. NaN/Inf cannot occur (BFS rejects via `is_finite_number`).
  - `formula_text` — string (UI display).
  - `tags` — list of strings (empty in v3.0; populated by future student-side cycle).
  - `rule_needs` (PR-13c) — list of QuantityRef render strings, copied from `RuleVariant.needs`. Lets `Path.from_steps` rebuild the DAG on load without re-looking-up the rule library.
- Per `Path`: the full `PathDAG` block — `rules`, `contributing_rules`, `dependencies` (variant_id → list of variant_ids), `explicit_inputs` (PR-13e), `implied_inputs` (PR-13e). The pre-PR-13e `initial_inputs` field is the union of the two new fields and is exposed as a derived property for backward-compat.
- Per `PathTree`: only `paths` and `paths_saturated`. `dedup_activated` is no longer emitted (always `True` post-PR-13c, redundant signal).

**What is NOT persisted**:
- `compute_fn` (Python callable, won't pickle stably across deploys — recompute via the `variant_id → RuleVariant` lookup that the matcher does anyway).
- The full `RuleVariant` object — only its `id` is needed to find it in the recomputed library.

**Schema version policy** (DF-3): the loader applies a **sequential migration cascade** based on the input `schema_version` field:
- **v1 → v2** (`_migrate_v1_to_v2`): drops `dedup_activated`, defaults `rule_needs=()` per step (matcher will look up the live `RuleVariant` to fill it), defaults `dag=None` per path (loader does not recompute the DAG from initial_state/goal — those are not in the JSON envelope).
- **v2 → v3** (`_migrate_v2_to_v3`): for each path's `dag`, splits the legacy `initial_inputs` field into `explicit_inputs` (verbatim copy) and `implied_inputs` (defaults to `[]`). The split is conservative: legacy data is assumed all-explicit because pre-PR-13e there was no concept of implied givens. The matcher reading a migrated v2-blob therefore sees the correct *union* (via the `initial_inputs` derived property) but cannot distinguish explicit-vs-implied for legacy paths. Re-running the BFS produces v3-native blobs with the proper split.
- v1 blobs cascade through both migrations in sequence (v1 → v2 → v3).
- Each migration is a standalone, side-effect-free function with its own unit tests.
- Unknown versions raise `InvariantViolation`.

```python
SUPPORTED_SCHEMA_VERSIONS = frozenset({1, 2, 3})
CURRENT_SCHEMA_VERSION = 3

def load_path_trees(blob: dict) -> dict[str, PathTree]:
    version = blob["schema_version"]
    if version not in SUPPORTED_SCHEMA_VERSIONS:
        raise InvariantViolation(...)
    if version == 1:
        blob = _migrate_v1_to_v2(blob)
        version = 2
    if version == 2:
        blob = _migrate_v2_to_v3(blob)
    return _parse_v3(blob)
```

**Why JSON over pickle / protobuf**:
- **Cross-version stable**: a v3.0 PathTree must still load in v3.4 even after rule generators evolved. JSON's text shape decouples from Python class definitions; pickle binds to import paths and would break on every refactor.
- **Diffable in PRs**: when fixtures grow `expected_paths.json`-style golden files, reviewers can read them. Pickle and protobuf are opaque.
- **Greek text round-trips cleanly**: `formula_text` may contain Greek (e.g. «έργο βάρους»); UTF-8 JSON with `ensure_ascii=False` keeps it readable.
- **Small enough**: a typical `PathTree` has 5–60 paths × 3–10 steps × ~6 small fields per step → 50–500 KB per exercise per goal serialized. SQLite/Postgres `JSONB` storage is happy at that size; bulk-import of 10K exercises stays under 5 GB. Migration to a binary format if scale ever warrants is a local change.

**Schema versioning**: the top-level `schema_version: int` field follows the same DF-3 sequential-version + migrate-on-load policy as `corrections.json`. v3.0 ships at `schema_version: 1`. Field add-without-rename → no version bump. Field rename or restructure → bump and write a `_migrate_v1_to_v2` chain in the loader.

**Forward-compat field defaults at `schema_version: 1`**: a missing `paths_saturated` key on a `tree_blob` defaults to `False` — see the loader's `tree_blob.get("paths_saturated", False)` below. Same convention for `dedup_activated`. This is intentional and is **not** treated as a malformed payload: it lets early v3.0-pre fixtures (written before the field was finalized) and any out-of-band tooling that omits the flag round-trip through the loader without bumping `schema_version`. Unknown `schema_version` values, by contrast, raise — only missing-field tolerance is granted; unknown-version tolerance is not.

**`variant_id` stability contract**: every `RuleVariant.id` is deterministic from `(family, scope_tuple, body_index, named_inverse_or_forward)` — the `id` formatter MUST be a pure function of these inputs and MUST NOT include line numbers, hashes, memory addresses, or other ephemeral data. This is the contract that makes recompute-on-demand match. Implementer note: a CI test (`tests/architecture/test_variant_id_stability.py`) that re-runs `all_rules_for_exercise` twice on the same `ParsedExercise` and asserts the two `id` sets are equal catches accidental nondeterminism (e.g. set-iteration order leaking into the id, dict-hash randomization).

**Loader** (sketch, lives in `path_discovery/domain/path_tree_io.py`):

```python
def load_path_trees(blob: dict, rule_library: tuple[RuleVariant, ...]) -> dict[str, PathTree]:
    by_id = {rv.id: rv for rv in rule_library}
    trees: dict[str, PathTree] = {}
    for goal_id, tree_blob in blob["path_trees"].items():
        paths = tuple(
            Path(steps=tuple(
                PathStep(
                    variant_id=s["variant_id"],
                    family=s["family"],
                    produced=QuantityRef.from_render(s["produced"]),
                    produced_value=s["produced_value"],
                    formula_text=s.get("formula_text", ""),
                    tags=tuple(s.get("tags", ())),
                )
                for s in p["steps"]
            ))
            for p in tree_blob["paths"]
        )
        trees[goal_id] = PathTree(
            paths=paths,
            paths_saturated=tree_blob.get("paths_saturated", False),
        )
    return trees
```

The loader takes `rule_library` as input (built upstream via `all_rules_for_exercise`), so any caller that needs to *also* call rule.compute_fn on a loaded step can do `by_id[step.variant_id].compute_fn(...)`. The matcher's off-tree fallback (§Matcher algorithm step 2.b) does exactly this.

**What the matcher persists separately from `path_trees`** (out of scope for the PathTree blob): the `ParsedExercise` itself (canonical exercise data, persisted independently as the source of truth from which `rule_library` is recomputed) and the matcher's session state (student step history, classification log) — neither belongs in `path_trees.json`.

#### Symbolic engine placeholder

`path_discovery/engines/symbolic/` is an empty placeholder for a future sympy-based solver, intended as a fallback when the numerical BFS reports `paths_found == 0` and the Stage 4 gap report indicates a deadlock that algebraic substitution would resolve. Out of scope for v3.0.

### `llm_core/`

Generic LLM infrastructure — no physics knowledge.

**`llm_adapter.py`** — provider-agnostic Protocol interface. Any LLM backend must implement this:

```python
from typing import Protocol
from pydantic import BaseModel

class LLMAdapter(Protocol):
    def parse_structured(
        self,
        messages: list[dict],
        response_format: type[BaseModel],
    ) -> BaseModel:
        """Send messages to the LLM and return a parsed Pydantic model instance.
        The implementation is responsible for model selection, API key management,
        retry logic, and rate limiting. The caller knows nothing about the provider."""
        ...
```

**`openai_adapter.py`** — OpenAI implementation of `LLMAdapter`. Wraps the OpenAI client with structured outputs (`response_format`). Future alternatives (`anthropic_adapter.py`, `gemini_adapter.py`) implement the same Protocol without changes to any caller.

The `model` identifier is passed at construction time (not per-call) so the caller never needs to know which provider string format to use:

```python
class OpenAIAdapter:
    def __init__(self, api_key: str, model: str = "gpt-4o") -> None: ...
    def parse_structured(self, messages, response_format) -> BaseModel: ...
```

`container.py` instantiates the correct adapter based on `BootstrapSettings.llm_provider` (see RQ-8). The physics ingestion layer (`prompt_builder`, `ingest_statement`) only ever sees `LLMAdapter` — never the concrete class.

**`correction_store.py` — DELETED in PR-C2 (Decision 0.D Option b sealed 2026-05-06).** The generic `(key: frozenset[str], wrong: str, correct: str)` store had a single concrete consumer (`physics/ingestion/correction_store.py::PhysicsCorrectionStore`) that didn't actually import the generic — the wrapper was always standalone. The generic abstraction was YAGNI for v3.0; if a future v3.x subject (e.g., chemistry) needs a parallel store, fork the physics implementation rather than reintroduce a single-consumer abstraction. See `reviews/spot-checks/2026-05-05-correction-store-disposition.md` §5 for the full rationale.

The canonical correction store in v3.0 is `physics/ingestion/correction_store.py` (sole implementation, no llm_core dependency).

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

**Parametric refactor for inclined plane reuse:**

Both `kinematics_1d_const_accel_core_laws` and `kinematics_1d_uniform_core_laws` delegate to private parametric helpers that accept quantity name arguments:

```python
def _kinematics_1d_const_accel(
    start: str, end: str, body: int,
    vel: str, acc: str, disp: str,
    family: str,
) -> tuple[RuleVariant, ...]:
    vel_start = state(vel, start, body)
    vel_end   = state(vel, end, body)
    acc_ref   = segment(acc, start, end, body)
    disp_ref  = segment(disp, start, end, body)
    # identical rule structure (v=v₀+at, s=v₀t+½at², v²=v₀²+2as, etc.)
    # every emitted RuleVariant carries `family=family` (caller-supplied)

def _kinematics_1d_uniform(
    start: str, end: str, body: int,
    vel: str, disp: str,
    family: str,
) -> tuple[RuleVariant, ...]:
    vel_start = state(vel, start, body)
    vel_end   = state(vel, end, body)
    disp_ref  = segment(disp, start, end, body)
    # uniform motion rules:
    # disp = vel_start · dt   (and 2 inverses)
    # vel_end = vel_start     (constant velocity — needed so BFS can derive vel_end)
    # vel_start = vel_end     (reverse)
    # every emitted RuleVariant carries `family=family` (caller-supplied)

def kinematics_1d_const_accel_core_laws(start, end, body):
    return _kinematics_1d_const_accel(
        start, end, body, vel="vx", acc="ax", disp="dx",
        family="kinematics.const_accel",
    )

def kinematics_1d_uniform_core_laws(start, end, body):
    return _kinematics_1d_uniform(
        start, end, body, vel="vx", disp="dx",
        family="kinematics.uniform",
    )

# in inclined_plane_laws.py:
def inclined_kinematics_const_accel_laws(start, end, body):
    return _kinematics_1d_const_accel(
        start, end, body, vel="vs", acc="as", disp="ds",
        family="inclined_plane.kinematics_const_accel",
    )

def inclined_kinematics_uniform_laws(start, end, body):
    return _kinematics_1d_uniform(
        start, end, body, vel="vs", disp="ds",
        family="inclined_plane.kinematics_uniform",
    )
```

Same mathematical structure, different QuantityRef names. The inclined variants live in `inclined_plane_laws.py` and operate on the inclined-frame kinematic quantities: `vs` (state), `as` (segment), `ds` (segment) — distinct from `vx`/`ax`/`dx` (standard horizontal frame).

**Family attribution — `kinematics.const_accel` and `kinematics.uniform` are SEPARATE families (B4 — RESOLVED).** Rules emitted by `kinematics_1d_const_accel_core_laws` carry `family="kinematics.const_accel"`; rules emitted by `kinematics_1d_uniform_core_laws` carry `family="kinematics.uniform"`. They are **not** unified under a single family even though `uniform` is numerically a special case of `const_accel` with `ax = 0`. Reasons:

1. **Greek HS curriculum separation**: «Ομαλή ευθύγραμμη κίνηση» (Α' Λυκείου Κεφ. 1.1) and «Ομαλά μεταβαλλόμενη κίνηση» (Α' Λυκείου Κεφ. 1.2) are taught as distinct chapters — the curriculum mapping in `families.md` already binds them to different `curriculum:` entries. Collapsing them into one family would force `families.md` to choose one chapter, mis-tagging the other.
2. **Inclined-plane precedent**: `inclined_plane.kinematics_const_accel` and `inclined_plane.kinematics_uniform` are already separate families (see `inclined_plane_laws.py` section). The world-frame counterparts must mirror this — anything else creates an asymmetry where the matcher can distinguish "uniform on slope" from "const-accel on slope" but cannot make the same distinction on flat surfaces.
3. **Matcher pedagogical clarity**: when a student writes `x = v·t` (uniform formula), the matcher classifies it as `skill:uniform_motion` (mapped from `family="kinematics.uniform"`). When a student writes `x = v₀·t + ½·a·t²` (const-accel formula), `skill:const_accel`. A unified family would force the matcher to look at `produced_value` shapes or other surface heuristics to recover the distinction — fragile and unnecessary.
4. **Cleaner rule sets**: `_kinematics_1d_uniform` emits 3 variants (`disp = vel·dt` + 2 inverses + `vel_end = vel_start` + reverse); `_kinematics_1d_const_accel` emits ~6+ variants. Tagging the smaller set with the larger family name leaks "uniform is a special case of const-accel" into every persisted PathStep — false in the curriculum sense.

**Implementation rule**: every rule produced by `_kinematics_1d_uniform` carries `family="kinematics.uniform"` (or `"inclined_plane.kinematics_uniform"` for the slope-frame caller); every rule produced by `_kinematics_1d_const_accel` carries `family="kinematics.const_accel"` (or `"inclined_plane.kinematics_const_accel"`). The helpers themselves accept the family string as a parameter, set by the caller — the parametric helpers do not hard-code the family name.

**Tag-to-family activation**: the existing `regime_rule_registry.py` mapping is correct as documented — `constant_acceleration` tag includes `kinematics.const_accel` (flat) and `inclined_plane.kinematics_const_accel` (inclined); `uniform_velocity` tag includes `kinematics.uniform` (flat) and `inclined_plane.kinematics_uniform` (inclined). The `multi_segment_friction` fixture's `must_contain_rule_families: ["kinematics.const_accel", "kinematics.uniform"]` assertion is therefore well-founded — segment 1 (`constant_acceleration`) emits the former, segment 2 (`uniform_velocity`) emits the latter.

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


def event_constraints(
    event: PhysicsEvent,
    phase_id: str,
    body: int,
    phases: list[str],          # this body's phase list, for segment-spanning constraints
) -> tuple[RuleVariant, ...]:
    ...
```

Each event produces a small set of `RuleVariant`s with `needs=()` (zero-argument) or with specific dependencies:

| Event | Constraint | `RuleVariant.family` |
|---|---|---|
| `APEX` | `vy_phase = 0` | `events.apex` |
| `SAME_LEVEL` | `dy_first_to_last = 0` (segment quantity spanning full trajectory) | `events.same_level` |
| `GROUND_IMPACT` | `y_phase = 0` + signed `vy` fallback | `events.ground_impact` |

**Family naming convention**: every `RuleVariant` emitted by `event_constraints()` carries a family string with the `events.` prefix (`events.apex`, `events.ground_impact`, `events.same_level`). This makes events a distinct family domain from the solution-strategy domains (`kinematics.*`, `energy.*`, `dynamics.*` ∪ `flat.*` ∪ `inclined_plane.*`, `cross_body.*`, `structural.*`). The strategy bucketer in `min_paths_per_strategy` uses this prefix to skip event steps when classifying a path's bucket — see RQ-11.

**Scope of `PhysicsEvent`**: only **observable physical events during motion** — moments a teacher would mark on a trajectory diagram and that constrain quantities the BFS would otherwise be unable to derive. Initial conditions (zero starting velocity, single-axis launch) are **not** events — they belong in `ParsedExercise.known` as direct quantity emissions. See v2 Reference Notes for the full rationale on why `HORIZ_LAUNCH` and `FREE_FALL_DROP` were removed from this enum.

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

#### `skill_rules.py` — two-level rule assembly

```python
def rules_for_body(exercise: ParsedExercise, body: int) -> tuple[RuleVariant, ...]:
    """Per-body rules only. No cross-body relations."""
    timeline = next(t for t in exercise.body_timelines if t.body == body)
    seg_families = resolve_segment_rule_families(timeline.segment_regimes)
    return (
        all_physics_rules(exercise, timeline.phases, body, seg_families)
        + infer_event_constraints(timeline.phase_events, body, timeline.phases)
    )

def all_rules_for_exercise(exercise: ParsedExercise) -> tuple[RuleVariant, ...]:
    """Top-level entry point. Called once per exercise before the BFS."""
    per_body = tuple(chain.from_iterable(
        rules_for_body(exercise, b)
        for b in range(1, exercise.body_count + 1)
    ))
    cross_body = (
        encounter_linking_rules(tuple(exercise.relations))
        + newton_third_law_linking_rules(tuple(exercise.newton_third_law_pairs), exercise)
        + composite_system_newton_rules(exercise)
    )
    return per_body + cross_body
```

The three cross-body generators are each called exactly once at the top level — they produce constraints that belong to no single body. Calling any of them inside `rules_for_body` would add the same rules N times (once per body).

- `encounter_linking_rules` — positional/temporal equalities (same_x, same_y, same_dt) from `RelationSpec`s with kinds that encode interaction points.
- `newton_third_law_linking_rules` — component-wise action/reaction equalities (`F_a_x = −F_b_x`, `F_a_y = −F_b_y`) from `NewtonThirdLawPair`s.
- `composite_system_newton_rules` — the "treat the system as one body" Newton equation, emitted automatically whenever a connected component of bodies is linked by both an N3 pair AND a `same_ax` / `same_as` relation on the same segment. This is what unblocks the BFS on coupled multi-body problems; see `interaction_rules.py` for why.

Each body gets rules derived from its own `BodyTimeline`. Bodies with different regimes (e.g. body 1 in free_flight, body 2 in constant_velocity) open different rule families and have no phase-name overlap.

`all_physics_rules(exercise, phase_ids, body, segment_rule_families)` iterates over phase pairs and calls the parametric primitives from `core_laws.py`.

**Launch decomposition gating**: `projectile_launch_decomposition_rules` is called only if the first segment's rule families include `kinematics.projectile_launch_decomposition` — i.e. only when the body actually has a projectile launch. A body with `constant_velocity` or `constant_acceleration` as its first segment regime does not get decomposition rules, even though it has a `phases[0]`. The check is:

```python
first_seg_families = segment_rule_families.get((phase_ids[0], phase_ids[1]), set())
if "kinematics.projectile_launch_decomposition" in first_seg_families:
    rules += projectile_launch_decomposition_rules(phase_ids[0], body)
```

`infer_event_constraints` calls `event_constraints()` for each `(phase_id, event)` pair in `timeline.phase_events`.

No per-scenario functions. No legacy fallback paths.

#### `dynamics_laws.py` — force decomposition and summation

> **Scope note**: This section documents the v3 additions and changes only. Existing rule functions carried over from v2 (`weight_magnitude_laws`, `newton_axis_laws`, `friction_scalar_laws`, `weight_y_laws`, etc.) are not re-documented here — their specs live in `v2/dynamics_laws.py`. References to these functions below assume the v2 definitions remain in force.

#### Symbol convention for forces

Forces are always indexed, even when only one exists:

| Symbol | Meaning | Scope |
|---|---|---|
| `F1`, `F2`, ... | magnitude of force i (always positive) | segment |
| `th_F1`, `th_F2`, ... | angle of force i from horizontal (degrees) | segment |
| `fx1`, `fx2`, ... | horizontal component of force i (signed) | segment |
| `fy1`, `fy2`, ... | vertical component of force i (signed) | segment |
| `fnx` | net horizontal force on body (full balance: Σ signed fxi, plus `fx_friction` on rough segments) | segment |
| `fny` | net vertical force on body (full balance: n - w + Σ signed fyi) | segment |
| `f` | friction force magnitude (positive) | segment |
| `fx_friction` | friction's x-axis component (signed; sign from motion-direction tag) | segment |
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

Called from `all_physics_rules()` for each force index present **for this body** across the exercise's render-string surface (`exercise.known`, every `goal.quantity`, every `goal.extra_known` key — see `_all_quantity_keys()`), filtered by `|b{body}` suffix.

#### `collinear_force_sum_rules(force_indices, start, end, body, has_friction)`

Generates the net horizontal-force sum for a given set of external force indices:

```python
# no_friction segment:    fnx = fx1 + fx2 + ...
# with friction segment:  fnx = fx_friction + fx1 + fx2 + ...
# + all solve-for-one-unknown variants
```

The y-axis counterpart is **not** produced here — vertical force balance on a flat surface is handled by `flat_fy_force_sum_rules` in the "Flat-surface y-axis force balance" section below, which includes the weight term and the normal force. `collinear_force_sum_rules` is now x-axis only.

Family: `dynamics.collinear_force_sum`.

The `has_friction` parameter decides whether the signed term `fx_friction` enters the sum. `fx_friction` is itself tied to the friction magnitude `f` via the motion-direction rule families `flat.fx_friction_moving_right` / `flat.fx_friction_moving_left` (see "Flat-surface x-axis friction" below). The caller sets `has_friction` based on tag presence:

```python
has_friction = (
    "flat.fx_friction_moving_right" in families or
    "flat.fx_friction_moving_left" in families
)
rules += collinear_force_sum_rules(force_indices, start, end, body, has_friction=has_friction)
```

When `has_friction=False` the sum is purely over external force components. When `force_indices` is empty and `has_friction=True`, the sum degenerates to `fnx = fx_friction` — still emitted so the solver can close the loop.

The number of external forces is determined at rule-generation time — `all_physics_rules()` inspects `exercise.known`, every `goal.quantity` in `exercise.goals`, and every key in `goal.extra_known` to count distinct force indices **for the specific body** before calling this function. The filter is on the `|b{body}` suffix in the QuantityRef render string:

```python
import re
_FORCE_IDX = re.compile(r"^f[xy](\d+)\||^F(\d+)\||^th_F(\d+)\|")

def _all_quantity_keys(exercise: ParsedExercise) -> list[str]:
    """Union of every render-string surface in the exercise: shared known
    keys, every goal's quantity, every goal's extra_known keys."""
    keys = list(exercise.known.keys())
    for goal in exercise.goals:
        keys.append(goal.quantity)
        keys.extend(goal.extra_known.keys())
    return keys

def _extract_force_indices(exercise: ParsedExercise, body: int) -> set[int]:
    body_suffix = f"|b{body}"
    indices: set[int] = set()
    for key in _all_quantity_keys(exercise):
        if not key.endswith(body_suffix):
            continue
        m = _FORCE_IDX.match(key)
        if m:
            indices.add(int(m.group(1) or m.group(2) or m.group(3)))
    return indices
```

The set is computed **once per body** for the entire exercise, not once per goal. A force index that is referenced by any sub-question's goal or extra_known is in scope for **all** goals' BFS runs — the rule library is shared. This is correct: a force does not appear or disappear depending on which sub-question is being solved; the LLM either extracts it as part of the structure or it does not exist.

Per-body extraction is necessary because in a multi-body exercise body 1 may have `fx1, fx2` while body 2 has only `fx1`. Passing global indices to body 2's rule generator would produce rules referencing `fx2|...|b2` which does not exist.

If no force indices are found for the body, `collinear_force_sum_rules` is not called.

##### `_segment_force_indices(exercise, body, start, end)` — segment-scoped variant

**Placement**: lives in `skill_rules.py`, alongside `_extract_force_indices` (per RQ-9). Both helpers inspect `ParsedExercise` (a physics-level object) and are called only from `all_physics_rules()` — they belong with their caller, not with the law modules. Neither `dynamics_laws.py` nor `energy_laws.py` import these helpers: `all_physics_rules()` computes the index sets per segment and passes them as parameters into the law generators (see the dispatcher snippets at the end of this file).

Used (indirectly via `all_physics_rules`) for `energy_laws.py` mechanical-conservation gating, work-of-external-force-per-segment generation, and work-net-sum term-list assembly. Same matching logic as `_extract_force_indices`, but additionally constrained to the specific segment by inspecting the QuantityRef scope tail. A force quantity is segment-scoped — its render string is `f<comp><i>|<start>|<end>|b<body>` (e.g. `fx1|launch_0|impact_1|b1`), or `F<i>|<start>|<end>|b<body>` for the magnitude form, or `th_F<i>|<start>|<end>|b<body>` for the angle form. The helper filters on the full `|<start>|<end>|b<body>` tail:

```python
def _segment_force_indices(
    exercise: ParsedExercise, body: int, start: str, end: str
) -> set[int]:
    seg_suffix = f"|{start}|{end}|b{body}"
    indices: set[int] = set()
    for key in _all_quantity_keys(exercise):
        if not key.endswith(seg_suffix):
            continue
        m = _FORCE_IDX.match(key)
        if m:
            indices.add(int(m.group(1) or m.group(2) or m.group(3)))
    return indices
```

Properties:

- **Per-segment, not per-body**: an exercise where body 1 has `F1` only on segment `(launch_0, contact_1)` will return `{1}` for that segment and `set()` for any subsequent segment. This is exactly the input that `energy.work_external_force_*` and `energy.work_net_sum` need: a force that is not present in a segment contributes no `W_Fi` term to that segment's net work.
- **No body-constant forces**: v3 has no body-constant force quantities — every applied force is scoped to a specific segment by construction (a force exists during the segment it is applied to, not for the body as a whole). The regex therefore never needs a body-suffix-only fallback.
- **Friction is not in the index set**: `_FORCE_IDX` matches only indexed force quantities (`fx1`, `fy1`, `F1`, `th_F1`). Friction (`f`, `fx_friction`, `fs_friction`) is intentionally excluded — its presence is tracked separately via the motion-direction tags (`moving_right`/`moving_left`/`sliding_down`/`sliding_up`), and its work is generated by the dedicated `energy.work_friction_*` families, not via the `W_Fi` term-list path.
- **Relation to `_extract_force_indices`**: the body-level helper returns `⋃_segments _segment_force_indices(...)` over all of a body's segments. Post-PR-γ (2026-05-11, LT-4) **all flat-frame dispatch consumers use the per-segment set**: `force_decomposition_rules`, `collinear_force_sum_rules`, and `flat_fy_force_sum_rules` are emitted only for segments where the relevant force index is actually present. The inclined dispatcher already used this discipline pre-PR-γ. The body-level helper `_extract_force_indices` is retained for `composite_system_newton_rules` cross-body propagation hooks but is no longer used in the per-body dispatch loop.

#### v2 reference

v2 had `collinear_applied_force_sum_constraints` in `checkpoint_constraints.py` which hardcoded up to 2 forces and used unindexed `fx`. v3 generates the sum rule dynamically for any number of indexed forces, and the friction contribution enters through a signed `fx_friction` term gated by motion-direction tags (see below).

#### Flat-surface y-axis force balance — NEW (replaces v2 `horizontal_rough_surface_constraints`)

v2 derived `n` on horizontal surfaces via the shortcut `n = w` (family `rough_surface.constraint_normal_horizontal` in `checkpoint_constraints.py:163-194`). This breaks the moment an external vertical force component acts on the body (e.g. applied force at angle via `force_decomposition_rules` producing a nonzero `fyi`). v3 removes the shortcut and replaces it with a proper y-axis force-balance treatment, mirroring the inclined-plane perpendicular-axis pattern (`inclined_plane.perp_force_sum` + `inclined_plane.perp_equilibrium` + `inclined_plane.newton_perp`; see OD-3 for the inclined-plane resolution).

**Sign convention** (identical to `wy` and to the inclined perp axis): +y is up in the world frame. Weight contributes `-w` (downward). Normal contributes `+n` (upward). External force components `fyi` are produced signed by `force_decomposition_rules` as `fyi = Fi·sin(th_Fi)`.

##### `flat_fy_force_sum_rules(force_indices, start, end, body)` — dynamic sum

Generates the net vertical-force sum for a given set of external force indices:

```python
# fny = n - w + fy1 + fy2 + ...
# + all solve-for-one-unknown variants (same 6-variant-style pattern as
#   collinear_force_sum_rules and inclined_plane.perp_force_sum)
```

Family: `flat.fy_force_sum`.

The number of external force terms is determined at rule-generation time — `all_physics_rules()` inspects the per-segment force indices returned by `_segment_force_indices(exercise, body, start, end)` (same helper used for `collinear_force_sum_rules` and the inclined dispatcher, post-PR-γ 2026-05-11). The terms included are `fyi` for each index `i` present in the segment. Friction's vertical component on a horizontal surface is zero by definition, so it does not appear as an `fyi` term (and is instead handled on the x-axis via `fx_friction`, see below).

If `force_indices` is empty the rule degenerates to `fny = n - w` (trivial two-term balance), which is still emitted so that `flat_fy_equilibrium` can close the loop and derive `n`.

##### `flat_fy_equilibrium_rules(start, end, body)` — zero-argument rule

```python
# fny = 0
```

Family: `flat.fy_equilibrium`. Always active when the segment has the `contact` tag **and** does **not** have `inclined_plane` (the inclined perp-axis handles that case instead) **and** does **not** have `vertical_motion` (reserved for future scenarios where the body lifts off the surface — see `flat.newton_y` below). Under these conditions the body rests on a horizontal surface with `ay = 0`, so the net vertical force is zero.

From `fny = 0` combined with `flat_fy_force_sum_rules`, the BFS derives:

```
n = w - (fy1 + fy2 + ...)
```

which generalises correctly whether external vertical forces are present or not.

##### `flat_newton_y_rules(start, end, body)` — optional, deferred

```python
# fny = m·ay   (+ inverses: ay = fny / m,  m = fny / ay)
```

Family: `flat.newton_y`. Gated by a future `vertical_motion` tag. Included here for design completeness; implementation can wait until an exercise in scope actually needs vertical acceleration on a flat surface (e.g. body momentarily lifting off, elevator problems). Not required for v3.0 acceptance exercises.

##### BFS path comparison

**Before (v2)** — rough horizontal surface, horizontal push only:
```
1. rough_surface.constraint_normal_horizontal:  n = w      [1-step shortcut]
2. dynamics.friction:                           f = μ·n
```

**After (v3)** — same exercise:
```
1. weight_magnitude_laws:     w = m·g
2. flat_fy_force_sum_rules:   fny = n - w                   [rule available]
3. flat_fy_equilibrium_rules: fny = 0
4. inverse of flat_fy_force_sum_rules:  n = w + fny = w     [same result via longer path]
5. dynamics.friction:         f = μ·n
```

**After (v3)** — rough surface with applied force F at angle θ above horizontal:
```
1. weight_magnitude_laws:         w = m·g
2. force_decomposition_rules(1):  fy1 = F1·sin(th_F1)       [signed, positive when upward]
3. flat_fy_force_sum_rules:       fny = n - w + fy1         [includes all external fy]
4. flat_fy_equilibrium_rules:     fny = 0
5. inverse of flat_fy_force_sum_rules:  n = w - fy1         [correct: smaller n]
6. dynamics.friction:             f = μ·n = μ·(w - fy1)     [correct: smaller friction]
```

v2 would give `n = w` at step 1 and `f = μ·w`, overestimating friction — physically wrong.

##### Flat-surface x-axis friction — NEW

`f` (from `friction_scalar_laws`) is a positive magnitude. To enter `collinear_force_sum_rules` correctly it needs a signed x-axis component `fx_friction`. The sign depends on the body's direction of motion in the world frame:

- Body moving in +x direction → friction acts in −x → `fx_friction = −f`
- Body moving in −x direction → friction acts in +x → `fx_friction = +f`

This mirrors the inclined-plane `fs_friction` + `sliding_down` / `sliding_up` pattern exactly (see OD-3 and `inclined_plane_laws.py`). The direction is extracted by the LLM from the problem statement as a regime tag — `moving_right` or `moving_left` — and is **not** inferred at solve time.

**Why world-frame, not per-body-local.** On a flat surface the quantities `vx`, `ax`, `fnx`, `dx` are world-frame: they are shared across bodies so that cross-body `same_x` relations in encounter exercises remain sound (two bodies moving in opposite directions cannot each define their own "positive = direction of motion"). Therefore the sign of friction must come from the body's motion direction rather than a per-body axis reorientation. The inclined-plane case works differently because `vs`/`as`/`ds` are already per-body-local slope-frame quantities — there the convention is fixed per OD-2.

##### `flat_fx_friction_moving_right_rules(start, end, body)` — gated by `moving_right` tag

```python
# fx_friction = -f   (friction opposes rightward motion)
# f = -fx_friction   (inverse,  guard: fx_friction ≤ 0)
```

Family: `flat.fx_friction_moving_right`.

##### `flat_fx_friction_moving_left_rules(start, end, body)` — gated by `moving_left` tag

```python
# fx_friction = +f   (friction opposes leftward motion)
# f = fx_friction    (inverse,  guard: fx_friction ≥ 0)
```

Family: `flat.fx_friction_moving_left`.

**New quantity** in `quantities.py`:

```python
def flat_fx_friction(start: str, end: str, body: int) -> QuantityRef: ...   # fx_friction, segment (signed)
```

**Mutually exclusive tags**: `moving_right` and `moving_left` cannot both appear on the same segment. The LLM emits exactly one per segment that also carries `rough_surface`. On `no_friction` segments neither tag is emitted, `fx_friction` is absent from `collinear_force_sum_rules`, and the x-axis sum reduces to `fnx = fx1 + fx2 + ...` (external forces only).

**Integration with `collinear_force_sum_rules`**: the caller in `all_physics_rules()` inspects the segment's rule families and passes `has_friction=True` when either `flat.fx_friction_moving_right` or `flat.fx_friction_moving_left` is present. `collinear_force_sum_rules` then adds `fx_friction` to its term list. See the `collinear_force_sum_rules` spec above for the exact caller snippet.

##### What is removed from the v2 port

When porting v2's `checkpoint_constraints.py` to v3, the following constructs are dropped entirely:

- `horizontal_rough_surface_constraints` (the entire function and all its variants)
- Family `rough_surface.constraint_normal_horizontal` (`n = w`, `w = n`) — replaced by `flat.fy_force_sum` + `flat.fy_equilibrium` on the `contact` tag
- Family `rough_surface.constraint_horizontal_net_force` (`fnx = fx - f` and permutations) — replaced by `flat.fx_friction_moving_right` / `flat.fx_friction_moving_left` (gated by motion-direction tags), feeding into the extended `collinear_force_sum_rules` as a signed `fx_friction` term

The v2 shortcut assumed friction was always subtracted — it happened to be correct only for bodies moving in +x, and silently gave wrong answers for bodies moving in −x. v3 makes the sign explicit and extracted by the LLM, with no hidden default.

The `rough_surface` regime tag itself is kept and continues to activate `dynamics.friction` (`f = μ·n`). See `regime_rule_registry.py` section for the updated tag effects and the new `moving_right` / `moving_left` tags.

---

#### `inclined_plane_laws.py` — NEW file (not in v2)

Re-expression of existing laws (Newton's 2nd, kinematics, force decomposition) in the slope coordinate frame. No new fundamental physics — the same `RuleVariant` structure as `dynamics_laws.py` and `core_laws.py`, but scoped to slope-frame quantities (`vs`/`as`/`ds`) instead of the standard horizontal frame (`vx`/`ax`/`dx`). As more inclined-plane topics are added (energy on slope, circular motion on slope, etc.) they extend this file — not `dynamics_laws.py` or `core_laws.py` — because they share the same frame specialization.

Most quantities are **segment quantities** — they belong to the specific segment where the body is on the incline. Exception: `vs` (velocity along slope) is a **state quantity** (value at a phase checkpoint). If the body transitions to a flat surface in the next segment, `phi`, `gs`, `gn`, `as`, `ds` are simply absent from that segment's rules.

##### Symbol: `phi`

The incline angle. Segment quantity: `phi|start|end|b1`. Distinct from `th` (velocity angle, state quantity used in projectile launch decomposition).

The LLM may receive `θ` or `φ` from the teacher — the canonicalizer maps both to `phi` when they appear as segment givens in an `inclined_plane` regime. `th` remains reserved for the projectile velocity angle (state quantity). The distinction is enforced by the prompt: in an `inclined_plane` segment, the angle of the surface is always `phi`.

##### New quantities in `quantities.py`

```python
def incline_angle(start: str, end: str, body: int) -> QuantityRef: ...        # phi,         segment
def incline_gs(start: str, end: str, body: int) -> QuantityRef: ...           # gs,          segment  (gravity along slope)
def incline_gn(start: str, end: str, body: int) -> QuantityRef: ...           # gn,          segment  (gravity perpendicular to slope)
def incline_ds(start: str, end: str, body: int) -> QuantityRef: ...           # ds,          segment
def incline_vs(phase: str, body: int) -> QuantityRef: ...                     # vs,          state
def incline_as(start: str, end: str, body: int) -> QuantityRef: ...           # as,          segment
def incline_fns(start: str, end: str, body: int) -> QuantityRef: ...          # fns,         segment  (net slope force)
def incline_fnn(start: str, end: str, body: int) -> QuantityRef: ...          # fnn,         segment  (net perpendicular force)
def incline_fs_friction(start: str, end: str, body: int) -> QuantityRef: ...  # fs_friction, segment  (friction's slope component, signed)
def incline_an_perp(start: str, end: str, body: int) -> QuantityRef: ...      # an_perp,     segment  (acceleration perpendicular to slope; 0 for body on surface)
```

##### `inclined_gravity_decomposition_rules(start, end, body)` — 8 variants

```python
# Forward:  g, phi → gs     (gs = g·sin(phi),     gravity component along slope)
# Forward:  g, phi → gn     (gn = g·cos(phi),     gravity component perpendicular to slope)
# Inverse:  gs, phi → g     (g = gs / sin(phi),   guard: phi ≠ 0°)
# Inverse:  gn, phi → g     (g = gn / cos(phi),   guard: phi ≠ 90°)
# Inverse:  gs, g → phi     (phi = asin(gs / g))
# Inverse:  gn, g → phi     (phi = acos(gn / g))
# Cross:    gs, gn → phi    (phi = atan(gs / gn),  guard: gn ≠ 0)
# Cross:    gs, gn → g      (g = sqrt(gs² + gn²))
```

Family: `inclined_plane.gravity_decomposition`.

These rules unlock the inclined coordinate system. Once `gs` and `gn` are derived:
- `inclined_plane.perp_force_sum` + `inclined_plane.perp_equilibrium` use `gn` to derive `n` naturally
- `friction_scalar_laws` (existing) uses `n` to produce `f = μ·n`
- `inclined_plane.newton_slope` + `inclined_plane.slope_force_sum` use `gs`, `fs_friction` to derive `as`

`newton_axis_laws` and `weight_magnitude_laws` do **not** take `gs`/`gn` as inputs. They are unaware of the inclined frame. The inclined-frame physics is fully expressed through the new rule families in this file.

##### Perpendicular axis: `inclined_plane.perp_force_sum`, `inclined_plane.perp_equilibrium`, `inclined_plane.newton_perp`

The old `inclined_normal_force_rules` shortcut (`n = m·gn`) is replaced by a proper perpendicular-axis treatment, analogous to the slope axis. This is necessary because the shortcut breaks when external vertical forces act on the body (e.g. a rope pulling at an angle).

**`inclined_plane.perp_force_sum`** — sums all perpendicular components (analogous to `inclined_plane.slope_force_sum`):

Positive direction for the perpendicular axis = **into the surface** (same orientation as `gn`). Under this convention `gn > 0` (gravity component into surface, magnitude), and the normal force points **out** of the surface — its directional contribution to the perp-axis sum is therefore subtracted. The quantity `n` itself is the **magnitude** of the normal force (always `n > 0`), consistent with `dynamics.friction: f = μ·n` (where both `μ` and `f` are magnitudes). The minus sign on `n` in the perp-sum formula encodes the "out of surface" direction; it is **not** a sign on the value of `n`:

> **Rationale for the `gn − n` algebraic form** (design decision, kept by choice): the perp-axis sum is written so that gravity (always pointing into the surface) is the positive anchor `+gn`, the normal force (always pointing out) appears with explicit `−n`, and external perp components `fni` enter signed by their physical direction. This yields a symmetric algebraic treatment between the two inclined axes — `fnn = gn − n + Σfn`, `fns = gs + fs_friction + Σfs` — where the directional facts about gravity and surface contact are fixed by the formula structure rather than by the sign of the quantity values. Flipping to "positive = out of surface" would force `gn` to be negative everywhere (contradicting its natural definition `gn = g·cos(phi) > 0`), and would require a separate sign convention inside `inclined_gravity_decomposition_rules`. Keeping the current form preserves a single positive convention for all magnitudes (`n`, `gn`, `gs`, `f`, `m`, `g`) — which is what the rest of the rule library assumes (`f = μ·n`, `w = m·g`, etc.). The PathTree renderer can display `n` directly as the normal-force magnitude when it is the goal; no presentation-layer sign flip needed. See also the identical choice on the flat `fny` axis.

```python
# fnn = gn - n + fn1 + fn2 + ...
# (dynamic sum; number of external perp components determined at rule-generation time)
# + all solve-for-one-unknown variants
```

The count of external perpendicular force terms is determined the same way as force indices in `collinear_force_sum_rules` — by inspecting every render-string surface in the exercise (`exercise.known`, every `goal.quantity`, every `goal.extra_known` key — see `_all_quantity_keys()`) for `fn*` entries scoped to the body.

**`inclined_plane.perp_equilibrium`** — zero-argument rule, always active when `inclined_plane` tag is present (body stays on surface):

```python
# fnn = 0
```

From `fnn = 0` + `perp_force_sum` the solver derives `n = gn + external_perp_components` naturally. No need for a hardcoded `n = m·gn` shortcut.

**`inclined_plane.newton_perp`** — Newton's 2nd law in the perpendicular direction:

```python
# fnn = m·an_perp   (+ inverses: an_perp = fnn / m,  m = fnn / an_perp)
```

For basic exercises `an_perp = 0`, so `perp_equilibrium` (`fnn = 0`) already handles it. `newton_perp` is included for completeness and future scenarios where the body leaves the surface.

**Flat surface analogue — resolved, same pattern:** The perp-axis approach above has a direct flat-surface counterpart, defined in `dynamics_laws.py` as `flat_fy_force_sum_rules` + `flat_fy_equilibrium_rules` + `flat_newton_y_rules`. These replace v2's `horizontal_rough_surface_constraints` hardcode (`n = w`) which lived in `checkpoint_constraints.py`, not `weight_y_laws`. `weight_y_laws` itself is carried over from v2 unchanged — it correctly produces `wy = -m·g` and is not the source of any shortcut. See RQ-4 (resolved) for full discussion.

##### Slope axis: `inclined_plane.newton_slope`, `inclined_plane.slope_force_sum`, and friction sign rules

**`inclined_plane.newton_slope`** — Newton's 2nd law along the slope (always active with `inclined_plane`):

```python
# fns = m·as   (+ inverses: as = fns / m,  m = fns / as)
```

**`inclined_plane.slope_force_sum`** — net slope force sum (dynamic, analogous to `collinear_force_sum_rules`):

```python
# no_friction segment:   fns = gs + fs1 + fs2 + ...
# with friction segment: fns = gs + fs_friction + fs1 + fs2 + ...
# (+ all solve-for-one-unknown variants in both cases)
```

`gs` is always included (gravity always acts along the slope). `fs_friction` is included **only when friction is active** — i.e. when `sliding_down` or `sliding_up` is in the segment's rule families (detected at rule-generation time, not at BFS time). Additional indexed slope forces `fs1`, `fs2`, ... are included when their parent force index appears in `_extract_force_indices`.

The function signature reflects this: `inclined_slope_force_sum_rules(start, end, body, has_friction: bool)`. The caller passes `has_friction` based on tag presence:

```python
has_friction = (
    "inclined_plane.fs_friction_down" in families or
    "inclined_plane.fs_friction_up" in families
)
rules += inclined_slope_force_sum_rules(start, end, body, has_friction=has_friction)
```

**Friction sign rules** — gated by motion-direction tags:

- Tag `sliding_down` → rule family `inclined_plane.fs_friction_down`:
  ```python
  # fs_friction = -f   (friction opposes downward motion: acts up the slope, negative)
  # f = -fs_friction   (inverse,  guard: fs_friction ≤ 0)
  ```
- Tag `sliding_up` → rule family `inclined_plane.fs_friction_up`:
  ```python
  # fs_friction = +f   (friction opposes upward motion: acts down the slope, positive)
  # f = fs_friction    (inverse,  guard: fs_friction ≥ 0)
  ```

The LLM extracts the motion direction from the problem statement and outputs `sliding_down` or `sliding_up` as a tag on the relevant segment. These are mutually exclusive regime tags. When neither is present (e.g. `no_friction` segment), `fs_friction` is absent from the slope_force_sum and the solver does not need it.

##### `inclined_frame_force_decomposition_rules(i, start, end, body)` — 6 variants

When an external force is given as horizontal/vertical components `fxi`/`fyi` (already produced by `force_decomposition_rules`), this function decomposes them into the slope frame. Required when the problem gives a force at an arbitrary angle (e.g. horizontal push on an inclined body).

New quantities in `quantities.py`:
```python
def incline_fs(i: int, start: str, end: str, body: int) -> QuantityRef: ...    # fsi,      segment (slope component of external force i)
def incline_fn(i: int, start: str, end: str, body: int) -> QuantityRef: ...       # fni,      segment (perp/n-axis component of external force i)
```

Rules (rotation of force vector by incline angle `phi` under OD-2: +s = down-slope, +n = into-surface — see ARCH:1648). Two forward equations + four inverses = 6 variants per force index:
```python
# Forward:  fxi, fyi, phi → fsi   (fsi = fxi·cos(phi) − fyi·sin(phi); slope component, consistent with gs = g·sin(phi))
# Forward:  fxi, fyi, phi → fni   (fni = −fxi·sin(phi) − fyi·cos(phi); perp/n-axis component, consistent with gn = g·cos(phi))
#
# Inverses of the slope equation (guards as noted):
# Inverse:  fsi, fyi, phi → fxi   (fxi = (fsi + fyi·sin(phi)) / cos(phi),  guard: phi ≠ 90°)
# Inverse:  fsi, fxi, phi → fyi   (fyi = (fxi·cos(phi) − fsi) / sin(phi),  guard: phi ≠ 0°)
#
# Inverses of the perp equation (guards as noted):
# Inverse:  fni, fyi, phi → fxi   (fxi = −(fni + fyi·cos(phi)) / sin(phi),  guard: phi ≠ 0°)
# Inverse:  fni, fxi, phi → fyi   (fyi = −(fni + fxi·sin(phi)) / cos(phi),  guard: phi ≠ 90°)
```

**Slope-frame convention invariant**: all slope-frame quantities (`gs`, `gn`, `fsi`, `fni`, `ds`, `vs`, `as`) consistently use OD-2: `+s = down-slope`, `+n = into-surface`. Substituting gravity (fx=0, fy=−g, where g is the positive scalar 9.81) into the formulas above MUST produce `fs = +g·sin(phi)` (== `gs`) and `fn = +g·cos(phi)` (== `gn`). Pinned by `tests/physics/test_inclined_plane_laws.py::TestInclinedFrameForceDecomposition::test_phi_30_gravity_consistency_with_gs_gn`. Pre-PR-A6 (closes findings 1.7 + 8.1 of post-implementation review 2026-05-04) the forward formulas used `+ fyi·sin(phi)` / `+ fxi·sin(phi)`, projecting onto an up-slope-positive axis that contradicted `gs`/`gn`/`ds`. See decision spot-check `reviews/spot-checks/2026-05-04-slope-frame-convention.md`.

The two equations share `fxi` and `fyi` as unknowns, so in practice once `phi` plus either of `{fsi, fni}` and one of `{fxi, fyi}` are known, the whole 2×2 rotation closes. The BFS picks whichever inverse it can fire first. No rule here derives `phi` itself — `phi` is a segment given from the LLM (inclined-plane angle).

Family: `inclined_plane.slope_force_decomposition`.

**Gating**: called from `all_physics_rules()` for each external force index present, analogous to `force_decomposition_rules`. Not in TAG includes — dynamically gated by presence of `fxi`/`fyi` quantities scoped to the body. On flat surfaces, `phi` is never in the state so these rules can't fire.

**Chain**: `F1`, `th_F1` → `force_decomposition_rules` → `fx1`, `fy1` → `inclined_frame_force_decomposition_rules` → `fs1`, `fn1` → `slope_force_sum` / `perp_force_sum`.

##### `inclined_path_geometry_rules(start, end, body)` — 6 variants

`ds` is the **signed** slope-frame displacement (segment quantity, OD-2 convention: `ds > 0` when the body moves down the incline, `ds < 0` when it moves up). `dy` is the standard **signed** vertical displacement (`dy = y_end − y_start`; `dy < 0` for descending motion, `dy > 0` for ascending motion). `dx` is the standard **signed** horizontal displacement.

Sign relation between `dy` and `ds`: a body moving down the slope (`ds > 0`) descends (`dy < 0`); a body moving up the slope (`ds < 0`) ascends (`dy > 0`). Their magnitudes are related by `|dy| = ds · sin(phi)` for `ds > 0`; with signs included, `dy = −ds · sin(phi)` holds for both directions of motion.

Sign relation between `dx` and `ds`: assumes the **incline tilts down toward +x** (low end at higher x, high end at lower x). Under this assumption, a body moving down the slope (`ds > 0`) moves in the +x direction (`dx > 0`); a body moving up moves toward −x. The relation is `dx = ds · cos(phi)`. Exercises with the opposite tilt are encoded by reflecting the world-frame x-axis (the LLM places the slope in the +x-tilt orientation when extracting; the result reads correctly in physical units regardless).

```python
# dy = -ds·sin(phi)       (vertical descent from slope-frame displacement, signed)
# ds = -dy / sin(phi)     (slope-frame displacement from vertical, signed,  guard: phi ≠ 0°)
# phi = asin(-dy / ds)    (incline angle from |dy|/ds geometry; -dy/ds is always ≥ 0 since dy and ds always have opposite signs)
# dx = ds·cos(phi)        (horizontal displacement from slope-frame displacement, signed; assumes incline tilts toward +x)
# ds = dx / cos(phi)      (slope-frame displacement from horizontal,  guard: phi ≠ 90°)
# phi = acos(dx / ds)     (incline angle from dx/ds geometry; dx and ds have the same sign under the +x-tilt convention so dx/ds is always ≥ 0)
```

Family: `inclined_plane.path_geometry`.

`dy` and `dx` retain their standard meanings. `ds` is the new quantity that bridges the inclined kinematic frame to the standard axes. The energy families (`energy.gravitational_pe_definition`, `energy.work_gravity`, `energy.mechanical_conservation` — see `energy_laws.py`) use the world-frame vertical state quantity `y`; on an inclined segment the solver derives `dy = y_end − y_start` via structural composition, then reaches `ds` via this geometry rule (or equivalently uses the `W_gravity = −m·g·dy` variant directly, since `dy = y_end − y_start` and `W_gravity = m·g·(y_start − y_end)`).

##### `inclined_kinematics_const_accel_laws(start, end, body)`

Delegates to `_kinematics_1d_const_accel(start, end, body, vel="vs", acc="as", disp="ds")` from `core_laws.py`. Produces the same rule variants as `kinematics_1d_const_accel_core_laws` but scoped to `vs`/`as`/`ds`:

- `vs_end = vs_start + as·dt`
- `ds = vs_start·dt + ½·as·dt²`
- `vs_end² = vs_start² + 2·as·ds`
- etc. (full set of solve variants)

Family: `inclined_plane.kinematics_const_accel`.

##### `inclined_kinematics_uniform_laws(start, end, body)`

Delegates to `_kinematics_1d_uniform(start, end, body, vel="vs", disp="ds")`. For uniform motion along the incline (`as = 0`).

Family: `inclined_plane.kinematics_uniform`.

##### `inclined_velocity_magnitude_rules(phase, body)` — bridge between slope and magnitude

On an inclined surface the body is constrained to the slope, so its total speed `vm` equals the absolute value of its slope-frame signed velocity `vs` — there is no perpendicular component (guaranteed by `inclined_plane.perp_equilibrium`: `an_perp = 0`). This family closes the energy chain on inclined segments: without it, `Ek ← vm` has no way to reach `vs`, and exercises asking for kinetic / mechanical energy on an incline cannot be solved.

Per-phase (state-scoped), 3 variants:

```python
# Forward (unconditional):
#   vs → vm       (vm = sqrt(vs²),   equivalently vm = |vs|)
#
# Inverse, gated by sliding_down (vs > 0 guaranteed by OD-2 convention):
#   vm → vs       (vs = +vm)
#
# Inverse, gated by sliding_up (vs < 0 guaranteed by OD-2 convention):
#   vm → vs       (vs = −vm)
```

Family split into three sub-families for clean tag gating:

- `inclined_plane.velocity_magnitude_definition` — the forward variant only. **Unconditional** per phase (emitted for every phase of every body whose first-adjacent segment carries `inclined_plane`). The formula `vm = sqrt(vs²)` is always valid — it needs no sign information.
- `inclined_plane.velocity_sign_down` — the `vs = +vm` inverse variant. Tag-gated by `sliding_down` (included in that tag's `TagRuleEffect`).
- `inclined_plane.velocity_sign_up` — the `vs = −vm` inverse variant. Tag-gated by `sliding_up`.

**Why this split rather than a single 2-variant family**: the inverse direction (`vm → vs`) has two different numeric answers depending on motion direction, and the only way to discriminate between them is the motion-direction tag. Keeping the variants in separate families lets the tag registry gate them directly, consistently with how `flat.fx_friction_moving_right` / `flat.fx_friction_moving_left` and `inclined_plane.fs_friction_down` / `inclined_plane.fs_friction_up` already work.

**Rest case (`vs = 0`)**: the forward variant gives `vm = 0` unconditionally, without needing any motion tag. Covers equilibrium / launch-from-rest phases on inclines (body placed on the slope with `vs_start = 0`).

**Per-phase vs per-segment scope**: `vs` and `vm` are both state quantities — emitted at phase checkpoints. The family is called per phase, not per segment. The segment's motion-direction tag (`sliding_down` or `sliding_up`) gates the inverse variants for the phases bounding that segment. If a body changes direction between two segments (e.g. slides up then down, with `apex` in between), the two runs emit different gated inverses — both are still consistent because the `vs` value at the apex phase is zero, so both inverses agree (vs = ±0 = 0).

##### Integration with `all_physics_rules()`

When `inclined_plane` is in the segment's rule families, `all_physics_rules` calls:

```python
rules += inclined_gravity_decomposition_rules(start, end, body)
# inclined_normal_force_rules removed — n is now derived via perp_force_sum + perp_equilibrium
rules += inclined_perp_force_sum_rules(start, end, body)           # fnn = gn - n + fn*
rules += inclined_perp_equilibrium_rules(start, end, body)         # fnn = 0
rules += inclined_newton_perp_rules(start, end, body)              # fnn = m·an_perp
rules += inclined_newton_slope_rules(start, end, body)             # fns = m·as
has_friction = (
    "inclined_plane.fs_friction_down" in families or
    "inclined_plane.fs_friction_up" in families
)
rules += inclined_slope_force_sum_rules(start, end, body, has_friction=has_friction)  # fns = gs [+ fs_friction] + fs*
for i in _extract_force_indices(exercise, body):
    rules += inclined_frame_force_decomposition_rules(i, start, end, body)  # fxi,fyi,phi → fsi,fni
rules += inclined_path_geometry_rules(start, end, body)
if "inclined_plane.kinematics_const_accel" in families:
    rules += inclined_kinematics_const_accel_laws(start, end, body)  # gated by constant_acceleration tag
if "inclined_plane.kinematics_uniform" in families:
    rules += inclined_kinematics_uniform_laws(start, end, body)      # gated by uniform_velocity tag

# Slope-to-magnitude velocity bridge — per phase, unconditional forward variant
# plus motion-direction-gated inverses (required so energy families can reach vs via vm).
for phase_id in (start, end):
    rules += inclined_velocity_magnitude_definition_rules(phase_id, body)   # vm = sqrt(vs²)
    if "inclined_plane.velocity_sign_down" in families:
        rules += inclined_velocity_sign_down_rules(phase_id, body)          # vs = +vm
    if "inclined_plane.velocity_sign_up" in families:
        rules += inclined_velocity_sign_up_rules(phase_id, body)            # vs = −vm
```

Deduplication for shared phases: `rules_for_body` concatenates per-segment rule lists, so a phase shared between two consecutive inclined segments would generate its magnitude-definition rule twice. `RuleVariant` ids are deterministic (`"inclined_plane.velocity_magnitude_definition::{phase}::b{body}"`), so the BFS cycle-detection already deduplicates on id before running — no runtime impact.

The `inclined_plane` tag excludes the standard horizontal kinematic families so that `vx`/`ax`/`dx` rules do not fire in inclined segments (see `regime_rule_registry.py`).

##### What does NOT change

- BFS engine: unchanged
- `ParsedExercise` / `BodyTimeline`: unchanged
- `encounter_rules.py`: unchanged
- Events (`events.py`): no new events for basic inclined plane. Future compound scenario (inclined → projectile): at the shared transition phase checkpoint (whatever name the LLM assigns — e.g. `"B"`, `"bottom"`, `"end"`), rules converting slope-frame velocity to Cartesian will be needed — e.g. `vx|<phase>|b1 = vs|<phase>|b1·cos(phi|...|b1)` and `vy|<phase>|b1 = ±vs|<phase>|b1·sin(phi|...|b1)`. `<phase>` is the LLM-extracted phase name — not a reserved keyword; the system treats it identically to any other phase. These rules operate on the standard `vs`/`vx`/`vy` state quantities — no new quantity names needed. Sign of `vy` depends on direction of travel (down-slope → negative `vy`). Implementation: new rule family in `inclined_plane_laws.py`, gated by a future `inclined_to_projectile` tag.

---

#### `energy_laws.py` — NEW file (not in v2)

Complete rewrite of v2's single `projectile_gravity_energy_laws` function (which had only 2 variants and no concept of work). The v3 module decomposes mechanical energy into first-class quantities, introduces **work** (έργο) as a concept, and provides the full work-energy theorem alongside mechanical energy conservation.

> **Relation to v2**: v2's `energy.gravity_conservation` family (one rule: `½m·vm² + m·g·y` conserved, 2 variants) is replaced by the family set below. The physics is identical — only the decomposition and the number of reachable paths change. See RQ-5 (resolved) for the migration analysis.

##### Design principle: atomic decomposition, no shortcuts

Every law is decomposed into its smallest physically meaningful rule, so the BFS can chain them in any direction. No monolithic formulas. No hardcoded vx = 0 / dy = 0 cases — the bridge rules (`vm² = vx² + vy²` in `derived_shortcuts.py`, `dy = y_end − y_start` in `structural_laws.py`) are the only way components and magnitudes talk to each other. A free-fall exercise reaches `Ek` from `vy` via `vx = 0 → vm² = vx² + vy² → vm → Ek`, a 5-step chain with full physical transparency. No direct `Ek = ½·m·vy²` shortcut is introduced — it would duplicate the general chain and bake in an assumption (vx = 0) that the BFS is perfectly capable of deriving itself. See RQ-5 for the Option A / Option B discussion that settled this.

##### New quantities

**State quantities** (one value per phase checkpoint):

| Symbol | Meaning |
|---|---|
| `Ek` | kinetic energy = ½·m·vm² (≥ 0) |
| `Ug` | gravitational potential energy = m·g·y (signed; depends on choice of origin for y) |
| `Em` | mechanical energy = Ek + Ug |

**Segment quantities** (one value per segment):

| Symbol | Meaning |
|---|---|
| `W_gravity` | work done by gravity over the segment |
| `W_friction` | work done by friction over the segment (≤ 0 when friction is present; absent from state when segment has no friction) |
| `W_F1`, `W_F2`, ... | work done by external force i over the segment (indexed the same way as `F1`, `F2`, …) |
| `W_applied` | sum of works of all indexed external forces over the segment (= Σᵢ W_Fᵢ); answers «έργο των εξωτερικών/ασκούμενων δυνάμεων» / «έργο της συνισταμένης των F₁, F₂, …». Distinct from `W_net` which also includes `W_gravity` and `W_friction` |
| `W_net` | total work done on the body over the segment (= W_gravity + W_friction + W_applied) |

Added to `quantities.py`:

```python
def kinetic_energy(phase: str, body: int) -> QuantityRef: ...             # Ek,          state
def gravitational_pe(phase: str, body: int) -> QuantityRef: ...           # Ug,          state
def mechanical_energy(phase: str, body: int) -> QuantityRef: ...          # Em,          state
def work_gravity(start: str, end: str, body: int) -> QuantityRef: ...     # W_gravity,   segment
def work_friction(start: str, end: str, body: int) -> QuantityRef: ...    # W_friction,  segment
def work_external(i: int, start: str, end: str, body: int) -> QuantityRef: ...  # W_Fi,  segment
def work_applied(start: str, end: str, body: int) -> QuantityRef: ...     # W_applied,   segment
def work_net(start: str, end: str, body: int) -> QuantityRef: ...         # W_net,       segment
```

The LLM canonical-symbol rules (see `prompt_builder.py`) accept Greek-notation aliases commonly used in textbooks (`K` → `Ek`, `U` → `Ug`, `E` → `Em`, Greek `Α` / Greek `W` subscripts → `W_…`). Canonicalization happens in `scoped_quantity_builder.py`.

##### `energy_kinetic_definition_rules(phase, body)` — 3 variants

```python
# Forward:   m, vm → Ek       (Ek = ½·m·vm²)
# Inverse:   Ek, m → vm        (vm = √(2·Ek/m),   guards: m > 0,  Ek ≥ 0)
# Inverse:   Ek, vm → m        (m = 2·Ek/vm²,     guard: vm ≠ 0)
```

Family: `energy.kinetic_definition`. **Unconditional** — added for every phase of every body by `all_physics_rules()`. The identity `Ek = ½·m·vm²` always holds; no regime tag can disable it.

##### `energy_gravitational_pe_definition_rules(phase, body)` — 4 variants

```python
# Forward:   m, g, y → Ug     (Ug = m·g·y)
# Inverse:   Ug, g, y → m     (m = Ug/(g·y),     guards: g·y ≠ 0)
# Inverse:   Ug, m, y → g     (g = Ug/(m·y),     guards: m·y ≠ 0)
# Inverse:   Ug, m, g → y     (y = Ug/(m·g),     guards: m·g ≠ 0)
```

Family: `energy.gravitational_pe_definition`. **Unconditional**. The value of `Ug` depends on the choice of origin for `y`; this choice is part of the problem statement (the LLM extracts `y` values at each phase using the stated reference level).

##### `energy_mechanical_definition_rules(phase, body)` — 3 variants

```python
# Forward:   Ek, Ug → Em      (Em = Ek + Ug)
# Inverse:   Em, Ug → Ek      (Ek = Em − Ug)
# Inverse:   Em, Ek → Ug      (Ug = Em − Ek)
```

Family: `energy.mechanical_definition`. **Unconditional**.

##### `energy_mechanical_conservation_rules(phase_pairs, body)` — 2 variants per pair

```python
# Em_start → Em_end            (Em_end = Em_start)
# Em_end → Em_start            (Em_start = Em_end)
```

Family: `energy.mechanical_conservation`.

**Spanning scope**: all-pairs within a consecutive chain of conservative segments. A "conservative segment" for a body is one where (a) the segment's rule families include either `no_friction` or `free_flight` (no dissipation) **and** (b) no external forces are present for this body in this segment (no `F*`/`fx*`/`fy*`/`fs*`/`fn*` entries scoped to `|start|end|b{body}`). The second condition is checked via `_segment_force_indices(exercise, body, start, end)` — the segment-scoped counterpart of `_extract_force_indices()` (see `skill_rules.py`).

Why both conditions are required: mechanical energy is conserved only when every force doing work is conservative. Gravity is conservative (and contributes `ΔUg`, already accounted for in `Em`). Friction is dissipative (fails condition a). An applied external force — even one as simple as a constant horizontal push — is generally non-conservative in the sense relevant here: it transfers energy into or out of the mechanical system, violating `Em_start = Em_end`. Such cases are handled by the work-energy theorem instead (below), which remains correct in all cases.

**Chain assembly**: `all_physics_rules()` walks `phase_ids[0..n]`, flags each segment `(phase_ids[i], phase_ids[i+1])` as conservative or not, groups contiguous runs of conservative segments, and for each run emits conservation rules between every pair of phases in the run. If segment 0 is conservative, segment 1 isn't, and segments 2–3 are conservative, two independent runs are produced (no rule spans the gap at segment 1).

This is the **generalisation** of the v2 `energy.gravity_conservation` family, which always applied within `free_flight` segments — v3 extends it to any conservative segment regardless of regime (smooth incline, free fall, projectile), with correct gating when the regime changes.

##### `energy_work_energy_theorem_rules(start, end, body)` — 3 variants

```python
# W_net, Ek_start → Ek_end     (Ek_end = Ek_start + W_net)
# W_net, Ek_end → Ek_start     (Ek_start = Ek_end − W_net)
# Ek_start, Ek_end → W_net     (W_net = Ek_end − Ek_start)
```

Family: `energy.work_energy_theorem`. **Unconditional per segment**. The theorem `W_net = ΔEk` is a direct consequence of Newton's 2nd law integrated over displacement; it holds regardless of which forces are present. Combined with `energy.work_net_sum` (below), it provides the energy-balance path for any segment.

##### `energy_work_gravity_rules(start, end, body)` — 5 variants

```python
# Forward:   m, g, y_start, y_end → W_gravity
#            (W_gravity = m·g·(y_start − y_end))
# Inverse:   W_gravity, g, y_start, y_end → m     (guards: g ≠ 0, y_start ≠ y_end)
# Inverse:   W_gravity, m, y_start, y_end → g     (guards: m ≠ 0, y_start ≠ y_end)
# Inverse:   W_gravity, m, g, y_end → y_start     (guards: m·g ≠ 0)
# Inverse:   W_gravity, m, g, y_start → y_end     (guards: m·g ≠ 0)
#
# dy-direct variants (used when y_start/y_end are not in state but dy is):
# Forward:   m, g, dy → W_gravity                 (W_gravity = −m·g·dy,  since dy = y_end − y_start)
# Inverse:   W_gravity, g, dy → m                 (guards: g ≠ 0, dy ≠ 0)
# Inverse:   W_gravity, m, dy → g                 (guards: m ≠ 0, dy ≠ 0)
# Inverse:   W_gravity, m, g → dy                 (guards: m·g ≠ 0)
```

Family: `energy.work_gravity`. **Unconditional per segment**. Expresses work done by gravity as `−ΔUg`. Consistent with `Ug = m·g·y`: `W_gravity = Ug_start − Ug_end` by substitution. The `dy`-direct variants are algebraically equivalent and exist so the BFS can still derive `W_gravity` on inclined segments where `y_start` / `y_end` may not be in state but `dy = ds · sin(phi)` is reachable via `inclined_plane.path_geometry`. Sign convention: `dy = y_end − y_start`; a falling body has `dy < 0`, so `W_gravity = −m·g·dy > 0` (gravity does positive work when body descends).

##### Work of friction on a flat surface

Uses the signed segment quantities `fx_friction` (from `flat.fx_friction_moving_right` / `flat.fx_friction_moving_left` in `dynamics_laws.py`) and `dx` (signed horizontal displacement). The product is the scalar work of friction — sign cancels correctly in both motion directions:

- `moving_right`: `fx_friction = −f`, `dx > 0` → `W_friction = (−f)(+dx) = −f·|dx|` (dissipative, correct)
- `moving_left`:  `fx_friction = +f`, `dx < 0` → `W_friction = (+f)(−|dx|) = −f·|dx|` (dissipative, correct)

```python
# fx_friction, dx → W_friction     (W_friction = fx_friction · dx)
# W_friction, fx_friction → dx     (guard: fx_friction ≠ 0)
# W_friction, dx → fx_friction     (guard: dx ≠ 0)
```

Family: `energy.work_friction_flat`. Tag-gated: included by `moving_right` and `moving_left` (the same tags that include the `flat.fx_friction_*` families — the motion direction drives both the friction-sign rule and the friction-work rule).

##### Work of friction on an inclined surface

Exactly parallel to the flat case, using slope-frame quantities. Uses `fs_friction` (from `inclined_plane.fs_friction_down` / `inclined_plane.fs_friction_up` in `inclined_plane_laws.py`) and `ds` (signed slope displacement, positive = down the slope per OD-2).

- `sliding_down`: `fs_friction = −f`, `ds > 0` → `W_friction = −f·|ds|` (dissipative)
- `sliding_up`:   `fs_friction = +f`, `ds < 0` → `W_friction = −f·|ds|` (dissipative)

```python
# fs_friction, ds → W_friction     (W_friction = fs_friction · ds)
# W_friction, fs_friction → ds     (guard: fs_friction ≠ 0)
# W_friction, ds → fs_friction     (guard: ds ≠ 0)
```

Family: `energy.work_friction_inclined`. Tag-gated: included by `sliding_down` and `sliding_up`.

##### Work of an external force — flat segments

On a flat horizontal contact segment, the body is constrained to the surface, so y does not change (`dy = 0` by surface contact). The 2D work integral `W_Fi = fxi·dx + fyi·dy` collapses to the horizontal-component term:

```python
# fxi, dx → W_Fi                   (W_Fi = fxi · dx)
# W_Fi, fxi → dx                   (guard: fxi ≠ 0)
# W_Fi, dx → fxi                   (guard: dx ≠ 0)
```

Family: `energy.work_external_force_flat`. Per force index `i`, per segment, per body. **Dynamic gating**: called from `all_physics_rules()` for each force index in `_segment_force_indices(exercise, body, start, end)`, when the segment does **not** carry `inclined_plane` (and does not carry the future `vertical_motion` tag). The correctness condition "dy = 0 on flat contact" is a geometric consequence of surface contact, not a shortcut — it is the flat counterpart of `dn = 0` on an inclined surface (already baked into `inclined_plane.perp_equilibrium`).

**Limitation — free flight segments**: `energy.work_external_force_flat` does not fire on `free_flight` segments (no surface contact → `dy ≠ 0`). v3.0 acceptance exercises do not include free-flight problems with external forces (beyond gravity), so no rule family is specified for that case. If such an exercise enters scope later, the correct rule is `W_Fi = fxi·dx + fyi·dy` (full 2D), gated by `free_flight`.

##### Work of an external force — inclined segments

On an inclined segment, the body is constrained to the surface (`dn = 0` by `inclined_plane.perp_equilibrium`). The work integral in the slope frame collapses to the slope-component term:

```python
# fsi, ds → W_Fi                   (W_Fi = fsi · ds)
# W_Fi, fsi → ds                   (guard: fsi ≠ 0)
# W_Fi, ds → fsi                   (guard: ds ≠ 0)
```

Family: `energy.work_external_force_inclined`. Per force index `i`, per segment, per body. Dynamically gated by force index presence in the segment **and** the segment carrying the `inclined_plane` tag. The slope-frame components `fsi`, `fni` are produced by `inclined_frame_force_decomposition_rules` (see `inclined_plane_laws.py`).

##### `energy_work_applied_sum_rules(start, end, body, force_indices)` — dynamic sum of external-force works

Sum of the works of all *indexed external* forces on the segment. Distinct from `W_net` (which also includes gravity and friction). Answers Greek phrases like «έργο της συνισταμένης των F₁, F₂», «συνολικό έργο των ασκούμενων δυνάμεων», «έργο των εξωτερικών δυνάμεων».

```python
# 0 indexed external forces:        rule NOT emitted (W_applied is undefined / trivially 0
#                                   — emitting would create dead state)
# 1 indexed external force i:       W_applied = W_Fi   (identity; useful so the LLM can
#                                                       output W_applied as goal even when
#                                                       only one external force exists)
# 2+ indexed external forces i,j,…: W_applied = W_Fi + W_Fj + …
# + all solve-for-one-unknown variants (same 6-variant-style pattern as
#   collinear_force_sum_rules and energy.work_net_sum)
```

Family: `energy.work_applied_sum`. **Per segment, dynamic.** The term list is computed at rule-generation time from `_segment_force_indices(exercise, body, start, end)`. Unlike `W_net`, the gravity and friction terms are **never** included.

Caller snippet (in `all_physics_rules()`):

```python
seg_force_indices = _segment_force_indices(exercise, body, start, end)
if seg_force_indices:                         # skip emission when no external forces
    rules += energy_work_applied_sum_rules(start, end, body, seg_force_indices)
```

Relation to `W_net`: there is no rule directly equating `W_applied` and `W_net` — they are connected indirectly via the term lists. If the BFS knows `W_gravity`, `W_friction`, and `W_applied`, it derives `W_net = W_gravity + W_friction + W_applied` through `energy.work_net_sum` (which we keep specified in terms of individual `W_Fi` rather than `W_applied` for symmetry with the force-sum rules). The two families are intentionally redundant — every `W_net` derivation has both a "via individual W_Fi" path and a "via W_applied" path, and the BFS is happy to find both.

##### `energy_work_net_sum_rules(start, end, body, has_friction, force_indices)` — dynamic sum

The total work on the body is the algebraic sum of the works of all forces acting during the segment:

```python
# no_friction, no external forces:   W_net = W_gravity
# no_friction, external forces i,j:  W_net = W_gravity + W_Fi + W_Fj
# with friction, no external forces: W_net = W_gravity + W_friction
# with friction, external forces:    W_net = W_gravity + W_friction + W_Fi + W_Fj + ...
# + all solve-for-one-unknown variants (same 6-variant-style pattern as
#   collinear_force_sum_rules)
```

Family: `energy.work_net_sum`. **Unconditional per segment**, but the term list is computed at rule-generation time by inspecting the segment's rule families and force indices. The caller snippet:

```python
has_friction = (
    "energy.work_friction_flat" in families or
    "energy.work_friction_inclined" in families
)
seg_force_indices = _segment_force_indices(exercise, body, start, end)
rules += energy_work_net_sum_rules(start, end, body, has_friction, seg_force_indices)
```

Note: `W_gravity` is always included because gravity always acts. There is no flag to omit it.

##### Why `free_flight` counts as conservative

`free_flight` means "body is not in contact with any surface, only gravity acts". No friction, no contact forces, no external applied forces (in v3.0 scope). This is by construction a conservative situation — mechanical energy is conserved. Adding `free_flight` alongside `no_friction` in the `energy.mechanical_conservation` inclusion list is therefore not a convenience shortcut; it reflects the physical content of the tag.

##### Integration with `all_physics_rules()`

```python
# Energy state-quantity definitions — unconditional per phase
for phase_id in phase_ids:
    rules += energy_kinetic_definition_rules(phase_id, body)
    rules += energy_gravitational_pe_definition_rules(phase_id, body)
    rules += energy_mechanical_definition_rules(phase_id, body)

# Per-segment work rules
conservative_flags: list[bool] = []
for i in range(len(phase_ids) - 1):
    start, end = phase_ids[i], phase_ids[i + 1]
    families = segment_rule_families[(start, end)]
    seg_force_indices = _segment_force_indices(exercise, body, start, end)

    # Unconditional per segment
    rules += energy_work_energy_theorem_rules(start, end, body)
    rules += energy_work_gravity_rules(start, end, body)

    # Friction work — tag-gated via motion direction families
    if "energy.work_friction_flat" in families:
        rules += energy_work_friction_flat_rules(start, end, body)
    if "energy.work_friction_inclined" in families:
        rules += energy_work_friction_inclined_rules(start, end, body)

    # External force work — dynamic per force index
    for force_idx in seg_force_indices:
        if "inclined_plane" in families:
            rules += energy_work_external_force_inclined_rules(force_idx, start, end, body)
        else:
            rules += energy_work_external_force_flat_rules(force_idx, start, end, body)

    # Applied-work sum — only when at least one external force is present
    if seg_force_indices:
        rules += energy_work_applied_sum_rules(start, end, body, seg_force_indices)

    # Net-work sum — dynamic term list
    has_friction = (
        "energy.work_friction_flat" in families or
        "energy.work_friction_inclined" in families
    )
    rules += energy_work_net_sum_rules(start, end, body, has_friction, seg_force_indices)

    # Track conservativeness for the spanning conservation rule below
    has_no_dissipation = "no_friction" in families or "free_flight" in families
    conservative_flags.append(has_no_dissipation and not seg_force_indices)

# Mechanical conservation — all-pairs within each contiguous conservative run
for run in _contiguous_true_runs(conservative_flags):
    # run = [i, i+1, ..., j]  (contiguous segment indices, all conservative)
    phases_in_run = phase_ids[run[0] : run[-1] + 2]   # all phase ids touched
    rules += energy_mechanical_conservation_rules(phases_in_run, body)
```

`_contiguous_true_runs(flags: list[bool]) -> list[list[int]]` is a small utility that partitions a boolean list into runs of consecutive `True` indices. Example: `_contiguous_true_runs([True, True, False, True, True, True]) == [[0, 1], [3, 4, 5]]`. Lives in `physics/domain/_util.py` (package-private). No spanning rule crosses a dissipative or externally-forced segment.

##### What does NOT change

- `core_laws.py`, `dynamics_laws.py`, `inclined_plane_laws.py`: unchanged. Energy laws are a new file, not woven into the existing physics modules. Rationale: energy is a cross-cutting derived concept that applies across kinematic regimes (flat, inclined, free flight) — it earns its own file rather than being split.
- BFS engine: unchanged.
- `ParsedExercise` / `BodyTimeline`: unchanged. The LLM does not emit energy quantities directly; it emits positions, velocities, forces, masses. Energy quantities appear only as BFS-internal derived quantities — except when the problem statement explicitly asks for `Ek`, `Ug`, or `Em` (in which case the LLM outputs them as canonical symbols and `scoped_quantity_builder.py` validates the scope).

---

#### `structural_laws.py` — within-body position/displacement composition

Holds the rules that bridge **state quantities** (`x`, `y` at a phase) with **segment quantities** (`dx`, `dy`, `dt`, `ds` over a phase pair), and the rules that compose segment quantities additively across multiple consecutive segments. This module unifies what v2 split between `linking_laws.py` (state↔segment) and `structural_laws.py` (segment↔segments).

**Module organization principle**: every rule in this file expresses a **purely structural identity** about coordinates — no physics content, no regime gating. The identities hold by definition of the quantities (`dy = y_end − y_start` is true regardless of whether the segment is inclined, has friction, or anything else). All rules are emitted unconditionally.

##### State↔segment composition (all-pairs, 3 variants per axis per pair)

```python
# Family: structural.x_composition  (all-pairs, unconditional)
# For every ordered pair (phases[i], phases[j]) with j > i:
#   x_i, x_j → dx_ij                  (dx_ij = x_j − x_i)
#   x_i, dx_ij → x_j                  (x_j = x_i + dx_ij)
#   x_j, dx_ij → x_i                  (x_i = x_j − dx_ij)

# Family: structural.y_composition  (all-pairs, unconditional)
# For every ordered pair (phases[i], phases[j]) with j > i:
#   y_i, y_j → dy_ij                  (dy_ij = y_j − y_i)
#   y_i, dy_ij → y_j                  (y_j = y_i + dy_ij)
#   y_j, dy_ij → y_i                  (y_i = y_j − dy_ij)
```

These are the bridges that let energy reasoning reach `y_start`/`y_end` from `dy` (and vice versa) — see `energy_laws.py` → `energy.work_gravity` for the use case.

**Why all-pairs, not just consecutive** (system-goal pull-through): a student who knows endpoint coordinates `x_A` and `x_C` writes the total displacement directly as `dx_AC = x_C − x_A` in a single step, without reaching for the intermediate `x_B`. v2 (`linking_laws.py:100-129`) emitted state↔segment for every `(i, j)` pair — preserving this student-natural derivation. An earlier v3 draft restricted emission to consecutive pairs `(phase_ids[i], phase_ids[i+1])` and pushed multi-segment spans onto `structural.segment_composition`. That restriction breaks the common case where intermediate state values are unknown: `dx_AC = dx_AB + dx_BC` requires both per-segment dxs, which both require the unknown `x_B`. Restoring all-pairs costs O(n²) extra rules per body (with n ≤ ~5 phases in practice → ≤ 30 extra rules), zero memory pressure, and keeps the BFS able to reproduce the most natural student step. The fingerprint-based dedup (see BFS section) collapses paths that don't use the new rules, so path counts on simple problems are unchanged.

**No `structural.s_composition` in v3.0.** The slope-frame state position `s` is not introduced as a quantity. Inclined exercises reach `ds` either through kinematic chains (`ds = vs·dt + ½·as·dt²`) or through `inclined_plane.path_geometry` (`ds ↔ dy` via `phi`). If a future exercise needs absolute slope position `s` at phase checkpoints, the family can be added without affecting any other rule.

##### Multi-segment additive composition (all-pairs spanning)

```python
# Family: structural.segment_composition  (multi-segment additive)
# For axis ∈ {x, y, t, s} and any pair (phases[i], phases[j]) with j > i+1:
#   d{axis}|phases[i]|phases[j]|bN
#       = d{axis}|phases[i]|phases[i+1]|bN
#       + d{axis}|phases[i+1]|phases[i+2]|bN
#       + ...
#       + d{axis}|phases[j-1]|phases[j]|bN
# + (j − i) solve-for-one-segment inverses
```

Per body, per additive axis, all-pairs over the body's `phase_ids`. Lets the solver compose displacements across regime changes — a projectile with three segments (`launch_0 → apex_1 → impact_2 → return_3`) can directly reach `dy|launch_0|return_3|b1` from the three sub-segment `dy`s.

**Additive segment names** are the inline constant `_ADDITIVE_SEGMENTS = ("dt", "dx", "dy", "ds")` — only segment quantities that compose by addition across consecutive sub-intervals. Magnitudes (`vm`, `f`) and segment quantities that depend on the segment endpoints (`W_*`) are **not** additive and must not be in this list.

**`ds` gating** (per-span, not per-tag-presence): `ds` exists as a quantity only on segments tagged `inclined_plane`. The spanning rule `ds|p_i|p_j = ds|p_i|p_{i+1} + … + ds|p_{j-1}|p_j` references each per-segment `ds` term directly — so the rule is well-formed only when **every** intermediate segment in the span `(phases[i], …, phases[j])` carries `inclined_plane`. A span that mixes flat and inclined segments would reference an undefined `ds` on the flat sub-segment and produce a broken rule.

The generator therefore checks the full span:

```python
def _ds_span_is_inclined(phases, segment_rule_families, i, j):
    return all(
        "inclined_plane" in segment_rule_families.get((phases[k], phases[k + 1]), set())
        for k in range(i, j)
    )
```

If any segment in the span is non-inclined, the `ds` spanning rule for `(phases[i], phases[j])` is skipped. `dt`, `dx`, `dy` have no such gate — they exist on every segment regardless of frame.

##### Cross-segment shared-quantity linking (generic helper)

```python
def constant_segment_quantity_linking_rules(
    qty_name: str,
    family_name: str,
    segments: tuple[tuple[str, str], ...],
    body: int,
) -> tuple[RuleVariant, ...]:
```

Generic linking helper: given a list of `(start, end)` segment pairs for a body and a quantity name, emits bidirectional value-copy rules `qty[seg_i] = qty[seg_j]` for every pair `(i, j)` within the supplied list. Caller supplies the family name string.

**v3 callers** (per IBD-2 Case 3, see `skill_rules.py`):
- Shared-acceleration linking on flat segments: `constant_segment_quantity_linking_rules("ax", "kinematics.constant_acceleration_link_x", flat_shared_segments, body)`
- Shared-acceleration linking on inclined segments: `constant_segment_quantity_linking_rules("as", "kinematics.constant_acceleration_link_s", inclined_shared_segments, body)`

Per-frame partitioning (flat vs inclined) lives in the caller, not here — see IBD-2 Case 3 for the partitioning algorithm. This helper is purely mechanical: it takes a list of segments and links them.

##### Integration with `all_physics_rules()`

```python
# State↔segment composition — all-pairs, unconditional
for i in range(len(phase_ids)):
    for j in range(i + 1, len(phase_ids)):
        rules += structural_x_composition_rules(phase_ids[i], phase_ids[j], body)
        rules += structural_y_composition_rules(phase_ids[i], phase_ids[j], body)

# Multi-segment additive composition — all pairs spanning > 1 segment, per additive axis.
# Internally iterates over _ADDITIVE_SEGMENTS = ("dt", "dx", "dy", "ds") and emits the
# spanning rules for each axis. The ds axis is gated per-span (see _ds_span_is_inclined).
rules += structural_segment_composition_rules(phase_ids, body, segment_rule_families)

# Cross-segment shared-quantity linking — only when `constant_acceleration_shared`
# segments exist (per-frame, see IBD-2 Case 3 for partitioning)
if len(flat_shared) >= 2:
    rules += constant_segment_quantity_linking_rules(
        "ax", "kinematics.constant_acceleration_link_x", flat_shared, body,
    )
if len(inclined_shared) >= 2:
    rules += constant_segment_quantity_linking_rules(
        "as", "kinematics.constant_acceleration_link_s", inclined_shared, body,
    )
```

The all-pairs state↔segment generation and the additive multi-segment generation are independent layers: the first lets the BFS reach `dx|p_i|p_j` directly from `x|p_i` and `x|p_j` (one rule fire); the second lets it reach the same `dx|p_i|p_j` by summing per-segment dxs (multiple rule fires through ad­ditive composition). The two paths are intentionally redundant — different student strategies use different chains, and both should appear in the PathTree.

##### v2 reference

v2 split this functionality across two modules:
- `linking_laws.py` had state↔segment composition (`structural.state_segment_link_x` / `_y`) and `constant_segment_quantity_linking_rules`
- `structural_laws.py` had multi-segment composition (`structural.segment_dt_composition` / `_dx_` / `_dy_`)

The split was incremental, not designed: both files emitted `structural.*` families with overlapping responsibilities. v3 unifies them under one module with a clear ownership rule («within-body position/displacement composition») and a single canonical family naming scheme. Family names are renamed: v2's `structural.state_segment_link_x` → v3's `structural.x_composition`; v2's three `structural.segment_d*_composition` families → v3's single `structural.segment_composition` covering all axes.

---

#### `derived_shortcuts.py` — scalar↔vector identities at a phase

Single-purpose module holding the **2D velocity magnitude identity**:

```python
# Family: kinematics.velocity_magnitude_2d  (per phase, unconditional)
# Forward only:  vx, vy → vm           (vm = sqrt(vx² + vy²),  always ≥ 0)
```

Emitted for every phase of every body by `all_physics_rules()`. Required so that the energy chain `Ek → vm → vx/vy` can close on flat-frame motion — without this rule, the BFS has no path from kinematic components to the kinetic-energy definition (`Ek = ½·m·vm²`).

##### Forward-only — no `vm → vx` or `vm → vy` inverses

The inverse direction is **sign-ambiguous**: from `vm` and `vx`, the inverse `vy = ±sqrt(vm² − vx²)` has two solutions, and the canonicalizer cannot pick the right one without segment-context reasoning (which is the LLM's job in CoT, not the rule engine's).

The signed value of `vy` at any post-launch phase is reachable through the **kinematic chain** (`vy_end = vy_start + ay·dt`) which is inherently signed-correct. The special case of `vy_impact` in under-constrained free-fall problems is covered by the `GROUND_IMPACT` event's signed fallback rule (`vy = −sqrt(vm² − vx²)`, always negative — see `events.py`). At the launch phase only, `projectile_launch_decomposition_rules` (in `core_laws.py`) provides the signed inverses because the launch direction makes the sign unambiguous.

This three-place split (forward-only here, signed launch inverses in `core_laws.py`, signed impact fallback in `events.py`) is the same atomic-decomposition pattern that RQ-5 / OQ-1 set for energy reasoning: every signed derivation has an explicit physical context that justifies the sign, and there is no unsigned shortcut that could silently pick the wrong branch.

##### What is NOT here

- **Slope-frame `vm ↔ vs` bridge** (`vm = sqrt(vs²)` plus motion-direction-gated inverses): lives in `inclined_plane_laws.py` under `inclined_plane.velocity_magnitude_definition` / `velocity_sign_down` / `velocity_sign_up`. Same conceptual role but inclined-frame; placed in the inclined module because the gating tags (`sliding_down` / `sliding_up`) belong there.
- **Force magnitude ↔ component bridges** (`fx, fy ↔ F, th_F`): live in `dynamics_laws.py` under `force_decomposition_rules`. Indexed per force, with a full 6-variant set; the sign issue does not apply because `F` is a magnitude (≥ 0 by definition) and `th_F` carries the direction.
- **Square-of-velocity identity** (`vm² = vx² + vy²` directly without sqrt): not emitted as a separate rule — algebraically redundant with the magnitude rule above.

##### v2 reference

v2's `derived_shortcuts.py` held only `projectile_same_level_shortcuts(body)` which emitted a single rule `dt|p0|p2|b{body} = 2·vy|p0|b{body} / g` (family `projectile.same_level_shortcut_time`). This rule is **dropped in v3** for three reasons:

1. Hardcoded phase names `p0`/`p2` — incompatible with v3's semantic phase naming (`launch_0`, `impact_2`, etc.).
2. Monolithic shortcut combining apex symmetry + kinematic chain + same-level constraint — violates the v3 atomic-decomposition principle (RQ-5).
3. The same numerical answer is reachable in v3 through the explicit chain `APEX event → vy_apex = 0 → kinematic chain → dt_launch_apex → SAME_LEVEL event → kinematic chain over full trajectory → dt_launch_impact = 2·vy_launch/g`. The longer chain is what v3 wants — every step has a named family and a physical justification, which is what the path-tree solver is for.

The `vm = sqrt(vx² + vy²)` rule that replaces it is not a substitute for `dt = 2·vy/g`; it is a different identity that v2 happened not to express explicitly. v2 reached `vm` via `projectile_launch_decomposition_rules` (launch phase only, with angle); v3 generalises this to every phase via the angle-free Pythagorean form.

---

#### `linking_laws.py` — RESERVED for future cross-body coupling

**STATUS: Empty in v3.0. Reserved as a slot for future cross-body coupling laws that do not fit into `interaction_rules.py` or `encounter_rules.py`.**

The file exists in the directory tree so that future PRs adding rope/spring/Atwood mechanics have an obvious home. **No imports of this module from anywhere else in v3.0.** The module-level docstring states the reserved status and the future scope categories (rope tension across pulleys, spring coupling, Atwood machines) but contains no functions or rule families.

**Why kept rather than deleted from the directory tree**: signalling. A reader who sees only `interaction_rules.py` and `encounter_rules.py` might wonder where rope physics would go; the reserved `linking_laws.py` slot answers that question by appearing in the same physics/domain neighbourhood as the cross-body modules.

**Why not v3.0 scope**:
- Rope across a pulley changes the direction of the tension vector at the pulley — it cannot be modelled as a symmetric `F_a = −F_b` N3 pair (which `interaction_rules.py` handles for collinear contact).
- Spring coupling needs the relative-displacement law `F_spring = k·(x_b − x_a − L_0)`, which introduces a new quantity (spring constant `k`) and a new rule family that doesn't fit the existing `cross_body.*` taxonomy.
- Atwood machines compose rope-over-pulley with N3 and are fundamentally different from collinear contact chains.

These are deliberately out of scope for v3.0 (see "Cross-body limitations" in `interaction_rules.py`); the empty placeholder makes that scope decision visible at the file level rather than buried in design docs.

**v2 reference**: v2 had a populated `linking_laws.py` doing state↔segment composition and shared-quantity linking — that functionality moves into `structural_laws.py` in v3 (see the `structural_laws.py` section above). The v3 `linking_laws.py` slot has different intended scope from v2's; it is a reuse of the file name, not a port.

---

#### `encounter_rules.py` — cross-body equality rules

```python
def encounter_linking_rules(relations: tuple[RelationSpec, ...]) -> tuple[RuleVariant, ...]:
    ...
```

Converts each `RelationSpec` into a pair of bidirectional `RuleVariant`s:

| `kind` | Rule produced (forward + reverse) | Family |
|---|---|---|
| `same_x` | `x[body_a, phase_a] ↔ x[body_b, phase_b]` | `cross_body.encounter_linking` |
| `same_y` | `y[body_a, phase_a] ↔ y[body_b, phase_b]` | `cross_body.encounter_linking` |
| `same_dt` | `dt[body_a, phase_a→end_a] ↔ dt[body_b, phase_b→end_b]` | `cross_body.encounter_linking` |
| `same_ax` | `ax[body_a, phase_a→end_a] ↔ ax[body_b, phase_b→end_b]` | `cross_body.shared_acceleration` |
| `same_as` | `as[body_a, phase_a→end_a] ↔ as[body_b, phase_b→end_b]` | `cross_body.shared_acceleration` |
| `same_vm` | `vm[body_a, phase_a] ↔ vm[body_b, phase_b]` | `cross_body.shared_speed` |
| `same_phi` | `phi[body_a, seg_a] ↔ phi[body_b, seg_b]` where `seg_a` / `seg_b` are each body's unique inclined segment | `cross_body.shared_incline` |

Each direction is a `RuleVariant` with `needs=(ref_source,)`, `produces=ref_target`, `compute_fn=lambda x: x`. Bidirectionality is necessary because the BFS does not know which body's quantity will be resolved first.

**`same_phi` segment resolution**: `phi` is a segment quantity (`phi|start|end|b{body}`), not a body constant. The `same_phi` generator looks up each body's inclined segment by scanning `body_timeline.segment_regimes` for the single segment whose `tags` contain `inclined_plane`, and uses that segment's `(from_phase, to_phase)` to construct the `QuantityRef`. Stage 2 has already guaranteed each referenced body has exactly one inclined segment (`same_phi_requires_unique_incline`), so the lookup is unambiguous. If that invariant is later relaxed (e.g. compound inclined exercises enter scope), `RelationSpec.kind="same_phi"` will need `phase_a` / `end_phase_a` / `phase_b` / `end_phase_b` promoted from "ignored" to "required" and the Stage 2 rule rewritten accordingly.

**`same_ax`/`same_as` double role**: the same `RelationSpec` objects that emit shared-acceleration rules here are also inspected by `composite_system_newton_rules` (see `interaction_rules.py`) as a second edge condition for connected-component detection. `encounter_linking_rules` emits the value-copy rule unconditionally; `composite_system_newton_rules` emits the composite Newton equation only when both an N3 pair AND a `same_ax`/`same_as` relation cover the same segment.

---

#### `interaction_rules.py` — Newton 3rd law + composite system Newton

Two generators that together solve the multi-body coupling problem: when bodies interact (contact, rope, etc.), their per-body Newton equations form a coupled system that numerical forward-propagation BFS cannot resolve alone. The generators provide the missing rules.

---

##### Why the BFS deadlocks without these rules

Each body's Newton equation contains the interaction force as an unknown. Neither equation fires first because each needs the other's result. The system is algebraically solvable (3 equations, 3 unknowns once same_ax is added) but the BFS has no symbolic substitution — it only fires a rule when every input is already a known number. This creates a dependency cycle that blocks all three rules simultaneously.

---

##### Generator 1 — `newton_third_law_linking_rules`

```python
def newton_third_law_linking_rules(
    pairs: tuple[NewtonThirdLawPair, ...],
    exercise: ParsedExercise,
) -> tuple[RuleVariant, ...]:
```

For each `NewtonThirdLawPair`, determines the axes shared by `body_a` and `body_b` at that segment (from their respective regime tags: flat frame → `("x", "y")`, inclined frame → `("s", "n")`), then emits **two** `RuleVariant`s per axis:

```
forward:  F_{ia}|seg|a_axis  =  −F_{ib}|seg|b_axis
          needs=(fb_axis_ref,), produces=fa_axis_ref, compute_fn=lambda *, v: -v

reverse:  F_{ib}|seg|b_axis  =  −F_{ia}|seg|a_axis
          needs=(fa_axis_ref,), produces=fb_axis_ref, compute_fn=lambda *, v: -v
```

Family: `cross_body.newton_third_law`. **Always active** when the pair exists — no tag gate.

**Sign**: component-wise negation (`F_a_x = −F_b_x`) naturally encodes equal magnitude / opposite direction in the same world-frame axis. Works for any angle of contact force because the angle information is already embedded in the force components as produced by `force_decomposition_rules`. No angle parameter needed in the pair spec.

**Frame mismatch**: if `body_a` is in flat frame (x,y) and `body_b` is in inclined frame (s,n), `shared_axes` returns `None` and the generator raises `ConfigurationError("cross-frame N3 pair not supported in v3.0")`. This case (body on incline interacting with body on flat floor with different frame) is out of scope for v3.0.

**Role of this rule alone**: given that `F_1_B_x` is derived first (Newton on body B after `a` is known), the N3 rule immediately produces `F_2_A_x` without requiring body A's Newton equation to fire again. This also provides cross-check paths: the BFS will find `F_2_A_mag = F_1_B_mag` as a second path confirming the result.

---

##### Generator 2 — `composite_system_newton_rules`

```python
def composite_system_newton_rules(
    exercise: ParsedExercise,
) -> tuple[RuleVariant, ...]:
```

**What it does**: automatically finds groups of bodies that move together (same acceleration, connected by N3 pairs) and emits a single "treat-the-system-as-one-body" Newton rule for each group. This is the primary mechanism that unblocks the BFS deadlock.

**Algorithm**:

```python
# The iteration domain is the set of (start_phase, end_phase) tuples that appear as the
# `segment` field of at least one NewtonThirdLawPair in `exercise.newton_third_law_pairs`.
# N3 pairs are the only source of composite-worthy couplings in v3.0 — iterating over the
# cartesian product of all bodies' timelines would be wasteful and ambiguous (bodies can
# have independent phase names per OD-4). A segment tuple is validated in Stage 2 to appear
# in BOTH body_a's and body_b's timelines (validator rule #9), so the tuple is a sound
# shared key across the participating bodies.

composite_segments = frozenset(pair.segment for pair in exercise.newton_third_law_pairs)

for segment in composite_segments:
    # Step 1: build undirected graph
    # nodes  = bodies that have this (start_phase, end_phase) tuple as a segment in their
    #          own timeline (enforced by Stage 2 validator rule #9)
    # edges  = (body_a, body_b) exist when:
    #   (i)  NewtonThirdLawPair(body_a, body_b, segment=segment) present  AND
    #   (ii) RelationSpec(kind=same_ax OR same_as, body_a, body_b, covering segment) present

    # Step 2: find connected components
    for component in connected_components(graph):
        if len(component) < 2:
            continue

        # Step 3: verify shared frame (all bodies same regime at this segment)
        axes = shared_axes_of_component(component, segment, exercise)
        if axes is None:   # mixed flat/incline → skip with warning
            continue

        # Step 4: partition forces
        # internal = forces that appear in an N3 pair whose BOTH sides are within component
        # external = all other forces of all bodies in the component
        internal_refs = internal_forces(component, segment, exercise)
        external_refs = all_forces(component, segment, exercise) - internal_refs

        # Step 5: emit RuleVariants per axis
        # `rep_body = min(component)` is a stable canonical choice. The `a_ref` is scoped
        # to rep_body's phase names, but Stage 2 has already verified that the `segment`
        # tuple exists in every participating body's timeline, so the (start_phase, end_phase)
        # key is meaningful across the whole component. The `same_ax` / `same_as` relation
        # edges in the graph (Step 1 (ii)) are what propagate a_ref's value to the other
        # bodies' scoped acceleration quantities — they are emitted separately by
        # `encounter_linking_rules`.
        rep_body = min(component)   # canonical representative body for the 'a' QuantityRef
        for axis in axes:
            a_ref = segment_qty(f"a{axis}", segment, rep_body)   # ax or as of rep_body
            a_key = a_ref.render()                               # keyword-arg key into kw dict
            m_refs = [body_const_qty("m", body) for body in component]
            f_ext_refs = [f for f in external_refs if f.component == axis]

            # Forward: a_common from external forces + masses
            # needs = (*f_ext_refs, *m_refs)
            # produces = a_ref
            # compute_fn: a = Σ f_ext / Σ m
            yield make_variant(needs=(*f_ext_refs, *m_refs), produces=a_ref,
                               fn=_forward_compute(f_ext_refs, m_refs),
                               family="cross_body.composite_system_newton")

            # Inverse per external force: solve for one F given a and the others
            for i, fi_ref in enumerate(f_ext_refs):
                other_f = [f for j, f in enumerate(f_ext_refs) if j != i]
                yield make_variant(needs=(a_ref, *m_refs, *other_f), produces=fi_ref,
                                   fn=_inverse_force_compute(m_refs, other_f, a_key),
                                   family="cross_body.composite_system_newton")

            # Inverse per mass: solve for one m given a and all F_ext
            for i, mi_ref in enumerate(m_refs):
                other_m = [m for j, m in enumerate(m_refs) if j != i]
                yield make_variant(needs=(a_ref, *f_ext_refs, *other_m), produces=mi_ref,
                                   fn=_inverse_mass_compute(f_ext_refs, other_m, a_key),
                                   family="cross_body.composite_system_newton")
```

**Closure-capture discipline**: the `fn` for each variant must close over the specific `f_ext_refs` / `other_f` / `other_m` / `a_key` values *at rule-generation time*. Inline `lambda **kw: ...` bodies that reference loop variables directly (as in an earlier draft) are a late-binding bug — Python closures capture by name, so every inverse rule would end up referencing the final iteration's `other_f` / `other_m`. The `_forward_compute` / `_inverse_force_compute` / `_inverse_mass_compute` factory helpers are defined at module scope; each returns a fresh function whose free variables are bound as default arguments or captured via explicit parameters. Example of the force-inverse factory:

```python
def _inverse_force_compute(m_refs, other_f, a_key):
    m_keys = tuple(m.render() for m in m_refs)
    other_keys = tuple(f.render() for f in other_f)
    def _fn(**kw):
        return sum(kw[k] for k in m_keys) * kw[a_key] - sum(kw[k] for k in other_keys)
    return _fn
```

Same pattern for the mass-inverse and forward factories. This is not an aesthetic choice — the direct-lambda form is a latent bug that will silently produce wrong `compute_fn` bindings in any component with ≥ 2 external forces or ≥ 2 masses.

**Why `same_ax` is the second edge condition** (not just N3 pair alone): two bodies can have an N3 pair on a segment yet have different accelerations — e.g. body A sliding on top of body B while B is stationary. In that case no composite rule should be emitted (their Newton equations decouple). The composite only applies when the bodies genuinely form a rigid moving unit, which the LLM signals explicitly via `RelationSpec(kind="same_ax")`.

**Internal vs external classification**: any force whose `force_index` appears in a `NewtonThirdLawPair` where *both* bodies are in the component is classified as internal. Forces from external agents (hands, motors, gravity, normal from the floor, friction from external surfaces) are external. Weight is always external even though it appears in every body — it is not in any N3 pair.

**Scope**: collinear systems only (all bodies share the same axis frame). Covers: contact chains, coupled blocks, trains with wagons. Does NOT cover: Atwood machines (rope over pulley changes direction of the N3 axis), spring-coupled systems, or bodies in different surface frames. These are tagged as v3.0 out of scope — see "Cross-body limitations" below.

---

##### Worked example — body A pushes body B (F on A)

```
ParsedExercise:
  body_timelines: [{body=1, phases=["p0","p1"], regimes=[{(p0,p1): [contact,no_friction,constant_acceleration]}]},
                   {body=2, phases=["p0","p1"], regimes=[{(p0,p1): [contact,no_friction,constant_acceleration]}]}]
  # Note: `moving_right` / `moving_left` are NOT emitted here — they are only meaningful
  # on rough surfaces where friction direction matters. On `no_friction` segments motion
  # direction has no effect on the rule families that fire.
  known:   {F1|p0|p1|b1: 20, th_F1|p0|p1|b1: 0, m|b1: 3, m|b2: 2, th_F1|p0|p1|b2: 0}
  goals:   [GoalSpec(id="alpha", label="κοινή επιτάχυνση", quantity="ax|p0|p1|b1", extra_known={})]
  relations: [RelationSpec(kind=same_ax, body_a=1, body_b=2, end_phase_a=p1, end_phase_b=p1)]
  newton_third_law_pairs: [NewtonThirdLawPair(segment=(p0,p1), body_a=1, force_index_a=2,
                                                               body_b=2, force_index_b=1)]
```

BFS round-by-round:

```
Round 1:
  force_decomposition body1 F1:   F1|b1=20, th=0  →  fx1|p0|p1|b1 = 20     ✓ fires
  composite_system_newton (x):
    component={1,2}, external={fx1|p0|p1|b1=20}, Σm=5
    needs=(fx1|b1=20, m|b1=3, m|b2=2), produces ax|p0|p1|b1
    ax = 20 / 5 = 4                                                          ✓ fires

Round 2 (ax|p0|p1|b1 = 4 now known):
  same_ax linking (relation):     ax|p0|p1|b1=4  →  ax|p0|p1|b2 = 4         ✓ fires
  — GOAL ax|p0|p1|b1 already found above ✓

Round 3 (ax|p0|p1|b2 = 4 now known):
  Newton body2 x-axis:  fx1|p0|p1|b2 = m|b2 * ax|p0|p1|b2 = 2*4 = 8        ✓ fires
  force_decomp body2 inverse:  F1|p0|p1|b2 = fx1|p0|p1|b2/cos(0) = 8        ✓ fires

Round 4 (fx1|p0|p1|b2 = 8 now known):
  N3 linking (x-axis):  fx2|p0|p1|b1 = −fx1|p0|p1|b2 = −8                  ✓ fires
  Newton body1 x-axis (inverse solve F2):
    fx1|b1 + fx2|b1 = m|b1 * ax|b1
    20 + (−8) = 3*4 = 12   ✓ consistent cross-check

  force_decomp body1 inverse F2:  F2|p0|p1|b1 = |fx2|/cos(180°) = 8         ✓
```

Final result: `ax = 4 m/s²`, `F_contact = 8 N`. Multiple paths found (via body2 Newton + N3 linking), confirming the answer independently.

**Same exercise with F on body B** (rear pushes front → force on B, B drags A):

The composite sees: `external = {fx1|p0|p1|b2 = 20}`, `Σm = 5` → `ax = 20/5 = 4`. Identical result. The composite does not care which body carries the external force — it sums all external forces across the component.

##### Worked example — 3-body chain (no extra rules needed)

```
ParsedExercise:
  body_timelines: [
    {body=1, phases=["p0","p1"], regimes=[{(p0,p1): [contact, no_friction, constant_acceleration]}]},
    {body=2, phases=["p0","p1"], regimes=[{(p0,p1): [contact, no_friction, constant_acceleration]}]},
    {body=3, phases=["p0","p1"], regimes=[{(p0,p1): [contact, no_friction, constant_acceleration]}]},
  ]
  known: {F1|p0|p1|b1: 30, th_F1|p0|p1|b1: 0, m|b1: 2, m|b2: 3, m|b3: 5}
  goals: [GoalSpec(id="alpha", label="κοινή επιτάχυνση αλυσίδας", quantity="ax|p0|p1|b1", extra_known={})]
  relations: [
    RelationSpec(kind=same_ax, body_a=1, body_b=2, end_phase_a=p1, end_phase_b=p1),
    RelationSpec(kind=same_ax, body_a=2, body_b=3, end_phase_a=p1, end_phase_b=p1),
  ]
  newton_third_law_pairs: [
    NewtonThirdLawPair(segment=(p0,p1), body_a=1, force_index_a=2, body_b=2, force_index_b=1),  # 1↔2 contact
    NewtonThirdLawPair(segment=(p0,p1), body_a=2, force_index_a=2, body_b=3, force_index_b=1),  # 2↔3 contact
  ]
```

The connected-components algorithm in `composite_system_newton_rules` picks up `{1, 2, 3}` as a single component (transitive closure of N3 + same_ax edges). Forces 1↔2 and 2↔3 are classified internal (both endpoints in component); only `F1` on body 1 is external. The composite emits one Newton equation per shared axis:

```
fx1|b1 = (m|b1 + m|b2 + m|b3) · ax  →  30 = 10 · ax  →  ax = 3 m/s²
```

`same_ax` linking propagates `ax` to bodies 2 and 3. Per-body Newton then derives the contact forces: `fx1|b2 = (m|b2 + m|b3) · ax = 8·3 = 24` (contact force from 1 on 2 propels both 2 and 3); `fx1|b3 = m|b3 · ax = 5·3 = 15` (contact force from 2 on 3 propels only 3). N3 linking confirms `fx2|b1 = -24`, `fx2|b2 = -15` as cross-checks.

**No new rules needed beyond the 2-body case.** The algorithm scales to any chain length — the connected-components graph just gets bigger. The only constraint is the `composite_system_newton` axis-frame check: every body in the component must share the same frame at the segment (all flat or all inclined). Mixed-frame chains hit `ConfigurationError` per CD-2.

---

##### Cross-body limitations (v3.0 out of scope)

| Scenario | Why skipped | Planned fix |
|---|---|---|
| Incline ↔ flat interaction | `shared_axes` returns None — body_a uses (s,n), body_b uses (x,y), no common axis | Future: rotation matrix between frames |
| Atwood / pulley rope | Rope changes force direction across the pulley — the two tension forces point in opposite directions in DIFFERENT axes on each body. Cannot model as collinear N3 pair. | Future: `rope_constraint_rules` that handles the direction change via rope-geometry rules |
| Spring-coupled bodies | Spring force is proportional to relative displacement, not a fixed force index. No static F_i exists. | Future: `spring_laws` generator |
| Collision (κρούση) | Requires impulse / momentum-conservation / coefficient-of-restitution physics. None of these are atomic rules in v3.0; the BFS has no concept of momentum as a conserved quantity across an instantaneous interaction. | Future: dedicated `collision_laws.py` introducing `p` (momentum) state quantity, conservation rule across the collision phase pair, and elastic / inelastic / perfectly-inelastic variants gated by tags. |
| 3-body chains | Automatically supported by the connected-components algorithm — any number of bodies in a collinear chain forms a single component. No extra work. | Already works. |

---

### `subject_modules/physics/ingestion/`

#### `regime_rule_registry.py`

Kept from v2 with one removal and one addition.

> **Scope note**: This document only specifies the v3 additions and modifications to `TAG_RULE_EFFECTS`. Existing tags (`rough_surface`, `no_friction`, `contact`, `free_flight`, `projectile_launch`, `constant_acceleration`, `uniform_velocity`, etc.) retain their v2 `includes`/`excludes` sets except where explicitly extended below. Their full definitions live in `v2/regime_rule_registry.py`.

**New tag: `inclined_plane`**

```python
"inclined_plane": TagRuleEffect(
    includes=frozenset({
        "inclined_plane.gravity_decomposition",
        # inclined_plane.normal_force removed — replaced by perp_force_sum + perp_equilibrium
        "inclined_plane.path_geometry",
        "inclined_plane.perp_force_sum",
        "inclined_plane.perp_equilibrium",
        "inclined_plane.newton_perp",
        "inclined_plane.newton_slope",
        "inclined_plane.velocity_magnitude_definition",  # ← NEW: vm = sqrt(vs²), unconditional forward
        # inclined_plane.slope_force_sum is NOT listed here — gated dynamically like collinear_force_sum_rules
        # inclined_plane.kinematics_const_accel and inclined_plane.kinematics_uniform are NOT here —
        # gated by constant_acceleration / uniform_velocity tags respectively (see below)
        # inclined_plane.velocity_sign_down / velocity_sign_up are NOT here — gated by sliding_down / sliding_up
    }),
    excludes=frozenset({
        "dynamics.weight_y",          # wy = -m·g is world-frame; inclined uses gs/gn instead, no need to pollute state
        "flat.fy_force_sum",          # replaced by inclined_plane.perp_force_sum (slope-frame)
        "flat.fy_equilibrium",        # replaced by inclined_plane.perp_equilibrium
        "kinematics.const_accel",     # horizontal vx/ax/dx laws must not fire — inclined uses vs/as/ds via inclined_plane.kinematics_const_accel
        "kinematics.uniform",         # same — inclined uses inclined_plane.kinematics_uniform on uniform-velocity slope segments
    }),
),
```

**New tags: `sliding_down` and `sliding_up`**

```python
"sliding_down": TagRuleEffect(
    includes=frozenset({
        "inclined_plane.fs_friction_down",
        "energy.work_friction_inclined",      # W_friction = fs_friction · ds (signed)
        "inclined_plane.velocity_sign_down",  # vs = +vm  inverse of velocity-magnitude bridge
    }),
),
"sliding_up": TagRuleEffect(
    includes=frozenset({
        "inclined_plane.fs_friction_up",
        "energy.work_friction_inclined",      # same family, sign cancellation handled by fs_friction sign
        "inclined_plane.velocity_sign_up",    # vs = −vm  inverse of velocity-magnitude bridge
    }),
),
```

**Extended existing tags for inclined plane kinematics:**

```python
"constant_acceleration": TagRuleEffect(
    includes=frozenset({
        ...,  # existing flat-surface families (unchanged)
        "inclined_plane.kinematics_const_accel",   # ← NEW: fires when segment is inclined + accelerating
    }),
),
"uniform_velocity": TagRuleEffect(
    includes=frozenset({
        ...,  # existing flat-surface families (unchanged)
        "inclined_plane.kinematics_uniform",        # ← NEW: fires when segment is inclined + uniform
    }),
),
```

On flat segments `vs`/`as`/`ds` never enter the state, so the inclined kinematic rules never fire — natural gating, no exclusion needed.

**Extended `contact` tag for flat-surface y-axis force balance:**

```python
"contact": TagRuleEffect(
    includes=frozenset({
        ...,  # existing v2 families (unchanged)
        "flat.fy_force_sum",     # ← NEW: net vertical force sum on flat surface
        "flat.fy_equilibrium",   # ← NEW: fny = 0 when body rests on horizontal surface
        # flat.newton_y is NOT listed here — gated by future `vertical_motion` tag
    }),
),
```

The two new families implement the flat-surface analogue of `inclined_plane.perp_force_sum` + `inclined_plane.perp_equilibrium`. They derive `n` from the vertical force balance instead of the v2 shortcut `n = w`. See `dynamics_laws.py` section "Flat-surface y-axis force balance" for the rule specs and RQ-4 for the motivation.

**Override rule** (enforced in `skill_rules.all_physics_rules`): when a segment has both `contact` and `inclined_plane`, the two `flat.*` families are **not** added to that segment's rule pool — the inclined-plane perp-axis families handle the perpendicular force balance instead. The flat and inclined approaches are mutually exclusive per segment.

**Slimmed `rough_surface` tag** (drops v2 shortcut families):

```python
"rough_surface": TagRuleEffect(
    includes=frozenset({
        "dynamics.friction",   # f = μ·n (carried over from v2, unchanged)
        # rough_surface.constraint_normal_horizontal   — REMOVED (v2 shortcut: n = w;
        #   replaced by flat.fy_force_sum + flat.fy_equilibrium on `contact` tag)
        # rough_surface.constraint_horizontal_net_force — REMOVED (v2 shortcut: fnx = fx - f;
        #   replaced by flat.fx_friction_moving_right / flat.fx_friction_moving_left,
        #   fed into the extended collinear_force_sum_rules as a signed fx_friction term)
    }),
),
```

The `rough_surface` tag in v3 means exactly one thing: "friction is active on this segment, so `f = μ·n` applies". The v2 shortcut families `rough_surface.constraint_normal_horizontal` (hardcoded `n = w`) and `rough_surface.constraint_horizontal_net_force` (hardcoded `fnx = fx − f`) are both dropped. The x-axis net-force sum is generated dynamically by `collinear_force_sum_rules`, with the friction contribution entering through the signed `fx_friction` term gated by the motion-direction tags below. The `n` value is derived from the `flat.fy_force_sum` + `flat.fy_equilibrium` pair on the `contact` tag.

**New tags: `moving_right` and `moving_left`** — flat-surface motion-direction tags, analogous to the inclined plane's `sliding_down` / `sliding_up`:

```python
"moving_right": TagRuleEffect(
    includes=frozenset({
        "flat.fx_friction_moving_right",
        "energy.work_friction_flat",   # ← NEW: W_friction = fx_friction · dx (signed)
    }),
),
"moving_left": TagRuleEffect(
    includes=frozenset({
        "flat.fx_friction_moving_left",
        "energy.work_friction_flat",   # ← NEW: same family, sign cancellation handled by fx_friction sign
    }),
),
```

These two tags are **mutually exclusive per segment** and only meaningful together with `rough_surface`. The LLM emits exactly one on every rough flat segment where friction is active, based on the body's direction of motion in the world frame. On `no_friction` segments neither tag is emitted. They pull in the signed-friction rule families `flat.fx_friction_moving_right` / `flat.fx_friction_moving_left` defined in `dynamics_laws.py` (see "Flat-surface x-axis friction" in that section for the rule specs). The motivation and the reason this cannot collapse into a single "positive = direction of motion" convention is explained there (world-frame axes are shared across bodies for cross-body encounters; per-body reorientation would break `same_x` relations).

**Extended existing tags for mechanical energy conservation:**

```python
"no_friction": TagRuleEffect(
    includes=frozenset({
        ...,  # existing v2 families (unchanged)
        "energy.mechanical_conservation",   # ← NEW: Em_start = Em_end (gated per conservative run)
    }),
),
"free_flight": TagRuleEffect(
    includes=frozenset({
        ...,  # existing v2 families (unchanged)
        "energy.mechanical_conservation",   # ← NEW: projectile / free-fall segments are conservative
    }),
),
```

The tag inclusion is necessary but **not sufficient** for the conservation rule to fire on a given pair of phases. `skill_rules.all_physics_rules` applies two additional guards before emitting `energy.mechanical_conservation`:

1. **Segment must carry no external forces**: if `_segment_force_indices(exercise, body, start, end)` returns a non-empty set, the segment can have `W_Fi ≠ 0` and `Em` is not preserved. In that case the work-energy theorem (`energy.work_energy_theorem`, always unconditional) is the correct tool, not conservation.
2. **All-pairs spanning only over contiguous conservative runs**: conservation is emitted for **every** pair `(phases[i], phases[j])` with `i < j` where every segment in between is simultaneously `no_friction` (or `free_flight`) **and** free of external forces. This lets the BFS chain `Em_p0 = Em_p2` directly across an apex when `p0 → p1` and `p1 → p2` are both conservative — essential for projectile energy problems.

See `energy_laws.py` — subsection "`energy.mechanical_conservation`" — for the pseudocode of the conservative-run scan that produces the pair list.

**Reserved future tag: `vertical_motion`** — not implemented in v3.0, but the name is reserved. When added, it will enable `flat.newton_y` and disable `flat.fy_equilibrium` on the same segment (body lifting off the surface has `ay ≠ 0`).

**`constant_acceleration` as safe default**: for exercises that don't explicitly state motion type, the LLM outputs `constant_acceleration`. If the force analysis gives `as = 0`, the const_accel rules produce `vs_end = vs_start + 0·dt = vs_start` — numerically identical to uniform motion. No dynamic rule switching needed.

**Why keep `uniform_velocity` as a separate tag** (design decision): the const_accel default already subsumes uniform motion numerically, so `uniform_velocity` could in principle be folded away. It is retained because textbook exercises frequently use explicit phrasing ("κινείται με σταθερή ταχύτητα", "ομαλή κίνηση") that maps cleanly to this tag, and having the tag present in the LLM output is useful signal for: (a) prompt-side validation (the canonicalizer can double-check the extracted `as = 0` against the explicit motion claim), (b) downstream curriculum / teacher-UI tooling that filters exercises by motion type, (c) future `rule_selector.py` work on the student side where "same kinematic family, different pedagogical labelling" matters. The cost is one extra tag in `KNOWN_REGIME_TAGS`; the benefit is a clean semantic channel separating "the LLM inferred constant acceleration" from "the statement said uniform motion outright". Not worth collapsing.

`inclined_plane` is always combined with kinematic tags from the same segment (`constant_acceleration`, `uniform_velocity`, etc.) and optionally with `rough_surface` or `no_friction`. The tag combinations are not hardcoded — the LLM outputs whichever tags describe the physical regime of each segment independently. Examples:

| Scenario | Tags on segment |
|---|---|
| Smooth incline, accelerating | `inclined_plane`, `no_friction`, `constant_acceleration` |
| Rough incline, accelerating down | `inclined_plane`, `rough_surface`, `constant_acceleration`, `sliding_down` |
| Rough incline, accelerating up  | `inclined_plane`, `rough_surface`, `constant_acceleration`, `sliding_up` |
| Smooth incline, uniform speed | `inclined_plane`, `no_friction`, `uniform_velocity` |

- `TAG_RULE_EFFECTS` — extended with `inclined_plane`, `sliding_down`, `sliding_up`, `moving_right`, `moving_left`, plus the new `contact`-extension entries for `flat.fy_force_sum` and `flat.fy_equilibrium`, and the new energy-family entries `energy.mechanical_conservation` (on `no_friction` and `free_flight`), `energy.work_friction_flat` (on `moving_right` / `moving_left`), `energy.work_friction_inclined` (on `sliding_down` / `sliding_up`). The `inclined_plane` tag's `includes` also carries `inclined_plane.velocity_magnitude_definition` (forward-only, unconditional bridge `vm = sqrt(vs²)`); the motion-direction-gated inverses `inclined_plane.velocity_sign_down` / `velocity_sign_up` ride on `sliding_down` / `sliding_up` respectively. The unconditional energy families (`energy.kinetic_definition`, `energy.gravitational_pe_definition`, `energy.mechanical_definition`, `energy.work_energy_theorem`, `energy.work_gravity`, `energy.work_net_sum`, and the per-force `energy.work_external_force_{flat,inclined}` families) are not tag-gated — they are emitted unconditionally by `skill_rules.all_physics_rules` for every segment / phase pair in the exercise (see `energy_laws.py`)
- **Structural cross-body families** — `cross_body.newton_third_law` and `cross_body.composite_system_newton` are **not** in `TAG_RULE_EFFECTS` and are **not** tag-gated. They are emitted unconditionally by `interaction_rules.py` generators whenever the `ParsedExercise` contains `newton_third_law_pairs` (for N3 linking) or whenever connected components of 2+ bodies are detected (for composite Newton). `regime_rule_registry` does not filter these families — they activate purely from exercise structure, not from segment regime tags.
- `KNOWN_REGIME_TAGS` — extended with `"inclined_plane"`, `"sliding_down"`, `"sliding_up"`, `"moving_right"`, `"moving_left"`
- `resolve_rule_families_from_tags(tags: frozenset[str]) -> RegimeRuleEffect` — unchanged. Consumes a tag set for one segment, returns a `RegimeRuleEffect(includes, excludes)` pair where `includes` is the rule families the tags activate and `excludes` is families the tags suppress. The caller in `resolve_segment_rule_families` merges `includes` across tags and applies `excludes` last.
- `resolve_segment_rule_families(segment_regimes: list[SegmentRegime]) -> dict[tuple[str, str], frozenset[str]]` — unchanged, this is the per-segment version (correct). Iterates each `SegmentRegime`, calls `resolve_rule_families_from_tags(regime.tags)`, returns a dict keyed by `(start_phase, end_phase)` → set of active rule families. Used by `skill_rules.rules_for_body` and `skill_rules.all_physics_rules`.
- `resolve_rule_families_from_segments()` — **not written** (this is the buggy global-exclude version from v2)
- `build_dynamic_scenario_def()` — **not written** (not needed, ScenarioDef is not in the solve path)

#### `prompt_builder.py`

Builds the system + user messages for OpenAI. Outputs a `list[dict]` (messages) to pass to `llm_core.openai_adapter`.

Phase naming rule: phase ids follow `"{event}_{index}"` pattern — e.g. `"launch_0"`, `"apex_1"`, `"impact_2"`. The prompt communicates this convention to the model.

LLM extraction uses **two-step calling**:

1. **Step 1 — Chain-of-thought**: ask the model to reason through the problem in free text (how many bodies, what events, what regime between phases, what shared knowns are given, what each sub-question asks for). Correction examples (if any match) are injected as a `user_msg` **before** the problem statement in this call — they must be present during reasoning, not after (see RQ-15).
2. **Step 2 — Structured extraction**: pass the CoT output as context, then call with `response_format=ParsedExercise` to get the validated JSON. No corrections in this step.

This is necessary because `response_format` (structured outputs) constrains the model to emit only schema-conforming JSON, which prevents free-text reasoning in the same call.

The system prompt is **identical** in both steps and is kept static (no dynamic content) so it is cacheable across API calls. All dynamic content (problem statement, corrections) goes in the user turn.

**Prompt content — what stays vs what is removed vs what is restructured:**

The v2 prompt had ~50% of its extraction rules duplicating logic already enforced by `scoped_quantity_builder`. In v3:

- **Removed**: rules that repeat what the canonicalizer/validator enforces (scope rules for state vs segment, symbol mappings that are in `_SYMBOL_CANON`, repeated position-vs-displacement variations)
- **Kept**: high-level structure rules (how to identify phases, events, regimes), Greek terminology hints, static examples (updated for semantic phase naming and no `scenario_id`)
- **Principle**: the prompt is not a symbol reference manual. It communicates structure. The canonicalizer enforces symbols.

**LLM symbol responsibility**: the LLM must output canonical symbols directly — `vx`, `vy`, `vm`, `ax`, `ay`, `fx1`, `fx2`, and the energy/work canonical symbols `Ek`, `Ug`, `Em`, `W_gravity`, `W_friction`, `W_net`, `W_applied`, `W_F1`, `W_F2`, … The prompt explicitly trains toward canonical output and lists the textbook short forms as discouraged. The canonicalizer (`scoped_quantity_builder.py`) accepts a small curated set of **safe aliases** for unambiguous textbook short forms (`K → Ek`, `W_βάρους → W_gravity`, `W_F_ολ → W_applied`, etc. — see the Canonicalization policy section) silently as a fallback. Context-dependent forms (`v0`, `a`, `u`, `fx` without index, `F` without index) remain **hard-rejected** because their correct canonical depends on segment frame, motion direction, or component-vs-magnitude — disambiguation is the LLM's job in Step 1 CoT, not the canonicalizer's. The system never guesses physics meaning from regime context.

**Phase references in rules and examples**: all rules and static examples use semantic phase naming. References to `p0` become `phases[0]` or `launch_0` / `drop_0` depending on context. Example:

```
# v2 (wrong):
"Falls from height 30m" → y=30 at p0, NOT dy=+30

# v3 (correct):
"Falls from height 30m" → y=30 at the launch phase (phases[0]), NOT dy=+30
```

All 9 static examples updated: `p0 → launch_0`, `p1 → apex_1` or `impact_1`, `p2 → impact_2` or `return_2` depending on scenario. No `scenario_id` field in any example.

**Default origin — `body 1` convention and auto-injection policy** (spec-level contract):

1. **`body 1` is defined as** "the first body referenced in the problem statement". The LLM is instructed in the prompt to number bodies in the order they appear in the Greek text. For single-body exercises this is trivially "the body". For multi-body exercises (encounter, collision, rope-coupled), `body 1` is the body the teacher introduces first (typically the subject of the opening clause: "εκτοξεύεται **σώμα Α** με ταχύτητα..."). The numbering is a pure narrative ordering, not a physical ordering. `body_index=0` is reserved (never emitted).

2. **Auto-injection is opt-in, not mandatory.** The mapper inspects `exercise.known` for *any* position quantity at `body 1`'s first phase (`x|<phase_0>|b1` or `y|<phase_0>|b1`, matched by QuantityRef prefix). Behaviour:
   - **No position at all in `known` for `b1`** (pure kinematic problem that doesn't fix a frame): mapper injects `x|<phase_0>|b1 = 0.0` **and** `y|<phase_0>|b1 = 0.0` into `exercise.known`. This makes the statement frame-anchored so the solver can use structural composition rules without reaching for undefined quantities.
   - **At least one absolute position given for `b1`** (e.g. statement specifies "from a tower of height 30m" → `y|launch_0|b1 = 30`): mapper injects nothing. The LLM's explicit value wins; adding `y = 0` beside `y = 30` would contradict.
   - **Other bodies (b2, b3, ...)**: never receive automatic injection. Their initial positions must come from the statement (if the statement ties them to body 1 via an interaction, `RelationSpec(same_x|same_y)` does the work; otherwise the exercise is under-constrained and Stage 3 surfaces a `blocking_fields` warning).

3. **Why not mandatory injection**: over-injection breaks exercises where the teacher deliberately leaves the origin open (e.g. "two bodies separated by distance d" — neither body is at `0`, only their relative positions matter; the LLM outputs `x|<phase_0>|b1 = 0` + `x|<phase_0>|b2 = d` or similar). The opt-in rule preserves the LLM's intent while protecting the common case where the LLM legitimately omits an obvious origin.

4. **Prompt responsibility**: the prompt explicitly tells the LLM "do not emit `x=0, y=0` at the first phase of body 1 — the system injects it automatically when no other absolute position is given". This avoids the LLM double-emitting the origin and also tells it that omitting the origin is the correct default.

5. **Consequence on `Ug` reference level**: when auto-injection sets `y|<phase_0>|b1 = 0`, the gravitational potential energy at that phase is `Ug|<phase_0>|b1 = m·g·0 = 0` by construction — that phase becomes the chosen reference level for `Ug` throughout the exercise. The prompt explicitly tells the LLM: «Όταν το statement δεν δίνει απόλυτο ύψος και ζητάει "δυναμική ενέργεια στο σημείο εκκίνησης", η απάντηση είναι 0 by construction (η αρχική θέση γίνεται αυτόματα reference level). Μην εκπέμπεις goal για `Ug|<phase_0>|b1` σε αυτή την περίπτωση — εκπέμπεις απευθείας `Ug|<phase_0>|b1 = 0` στο `known` εάν χρειάζεται.» When the statement does give an absolute height (e.g. «από ύψος 30m»), the LLM emits the explicit `y` value, no auto-injection happens, and `Ug` derives normally with the statement's chosen reference.

**Rules that remain in v3 prompt (kept from v2):**

- Greek terminology priority: `λείο/λεία/χωρίς τριβές → no_friction`, `τριβή/τραχύ → rough_surface`. The `no_friction` tag is NOT just "no friction force" — it is also the signal that the solver may apply mechanical-energy conservation on that segment (provided no external applied forces act on the body). Always emit `no_friction` on smooth contact segments, even if the exercise does not explicitly ask for energy — the BFS may still need it to close an energy path.
- Force role distinction: `fx1` = applied horizontal force, `f` = friction magnitude, `fnx` = net/resultant. Never rewrite applied force as net force.
- Do NOT invent extra checkpoints — add a new phase ONLY when regime actually changes (force stops, contact changes, apex/impact/encounter occurs). Do not split a segment just because the solution has two steps.
- `"Falls from height 30m"` → `y=30` at launch phase, NOT `dy=+30`
- Downward `dy` is negative (sign convention)
- **Initial conditions emit directly to `known`, not via events.** Whatever values are zero (or otherwise fixed) at the launch phase — typical cases: a body «αφήνεται να πέσει» (released) has `vx=0` and `vy=0` at launch; a body «εκτοξεύεται οριζόντια» (horizontally launched) has `vy=0` at launch with `vx` given by the statement; a body «εκτοξεύεται με γωνία θ και ταχύτητα v₀» has both `vx` and `vy` derived from `vm=v₀` and `th=θ` via `projectile_launch_decomposition` — must appear in `ParsedExercise.known` as explicit quantity emissions. There are **no** `HORIZ_LAUNCH` / `FREE_FALL_DROP` events — these were removed from `PhysicsEvent` because they were nothing more than initial-condition markers redundant with direct `known` emission (see v2 Reference Notes for the rationale). `PhysicsEvent` is reserved for observable physical events during motion (`APEX`, `GROUND_IMPACT`, `SAME_LEVEL`). Specifically:
   - **Vertical-only motion** («αφήνεται να πέσει», «ρίχνεται κατακόρυφα», «εκτοξεύεται κατακόρυφα προς τα πάνω/κάτω»): emit BOTH `vx|<launch_phase>|b<i> = 0` AND `vy|<launch_phase>|b<i> = 0` in `known` (or `vy = ±v₀` for upward/downward initial speed `v₀`). Without `vx = 0`, the BFS cannot derive `vm = sqrt(vx² + vy²)` at launch (blocks the energy chain) and the `GROUND_IMPACT` signed-`vy` fallback `vy = -sqrt(vm² − vx²)` cannot fire (blocks the ballistic-impact closure).
   - **Horizontal-only motion at launch** («εκτοξεύεται οριζόντια με ταχύτητα v₀»): emit `vy|<launch_phase>|b<i> = 0` and `vx|<launch_phase>|b<i> = v₀` in `known`.
  Discovered while authoring `tests/fixtures/acceptance/free_fall_simple` — see NOTES.md (D-1).
- **Cross-body Newton 3rd law pairs.** Whenever the statement describes bodies exerting forces on each other via direct contact, rope/string tension, or any other internal interaction, emit a `NewtonThirdLawPair` for each interaction, per segment where the interaction is active. Trigger phrases: `"σώμα σπρώχνει σώμα"`, `"σώμα Α ωθεί"`, `"σώματα σε επαφή"`, `"νήμα συνδέει"`, `"τάση νήματος"`, `"σώμα Β τραβά"`, `"σώμα πάνω σε σώμα"` (and analogous constructions). For each interaction: identify which force index on body A (`force_index_a`) and which force index on body B (`force_index_b`) are the action/reaction pair — these are the forces the LLM already listed in `known` for each body. Do NOT invent extra forces; the N3 pair references forces that must already exist in the bodies' force lists.
- **"Κινούνται μαζί" → `same_ax` relation.** When the statement says bodies move together, share the same acceleration, or are in rigid contact without slipping (`"κινούνται μαζί"`, `"με κοινή επιτάχυνση"`, `"ταυτόχρονα"`, `"σε επαφή χωρίς ολίσθηση"`), emit a `RelationSpec(kind="same_ax", ...)` covering the shared segment. For inclined-plane bodies sharing the same slope acceleration, use `kind="same_as"` instead. The `same_ax` / `same_as` relation is what allows `composite_system_newton_rules` to detect that a composite rule should be emitted; without it the BFS will deadlock on the coupled Newton equations.
- **Force indices on interaction forces.** When a body has both an external force (e.g. hand push) AND a contact/reaction force, always assign distinct indices: the external force gets index 1 (`F1`, `fx1`, `fy1`, `th_F1`), the interaction force gets index 2 (`F2`, `fx2`, `fy2`, `th_F2`). If a body has ONLY an interaction force (e.g. body B in a "A pushes B" problem), that force is index 1 (`F1`, `fx1`). Never use index 0. Never merge an external force and a reaction force under the same index.
- **`dx` and `vx` are signed components, NOT magnitudes.** `dx = x_end − x_start` by definition. The LLM must not output `dx` as a "distance travelled" — it must reason from the end position minus the start position at the phases bounding the segment. Example: a body that starts at `x = 10` and moves leftwards, ending at `x = 2`, has `dx = 2 − 10 = −8`, not `+8`. Same discipline for `vx` per phase: a body moving with speed 5 m/s to the left at a phase has `vx = −5`, not `+5`. The canonicalizer never flips signs, and the physics rules (friction work, Newton's 2nd law x-axis, kinematics) depend on the signed value being correct. The LLM's internal reasoning should always be "where is the body at the end phase minus where it was at the start phase", not "how far did it travel".
- `constant_acceleration_shared` only when statement explicitly says acceleration is constant across ALL segments
- Mass → `body_constant` scope
- Prefer weak extraction over hallucinated completeness — omit if not stated

**New rules in v3 prompt (not in v2):**

- **Multi-question extraction via `goals: list[GoalSpec]`.** Greek high-school exercises typically carry 2–4 sub-questions (α, β, γ, ...). The LLM extracts the **shared structure once** (one `ParsedExercise`: bodies, phases, regimes, shared `known`) and emits **one `GoalSpec` per sub-question** in `goals`. Each `GoalSpec` carries:
   - `id`: lowercase ASCII identifier — `"alpha"`, `"beta"`, `"gamma"` for Greek-lettered sub-questions, or `"q1"`, `"q2"`, ... for numbered ones. Stable; the matcher uses `id` as dict key.
   - `label`: the Greek summary phrase from the question (e.g. `"ταχύτητα στην πρόσκρουση"`). Free text, never parsed by the system — only displayed in UI.
   - `quantity`: the `QuantityRef.render()` of what the question asks (e.g. `"vy|impact_1|b1"`).
   - `extra_known`: per-goal additions/overrides to the shared `known`. Use this **only** when the sub-question explicitly varies a parameter ("α) αν μ=0.3, β) αν μ=0.5..." → `extra_known={"mu|b1": 0.3}` and `{"mu|b1": 0.5}` respectively). Empty `{}` for the typical case where all sub-questions share the same setup. Do **not** use `extra_known` to inject the answer of (α) into (β) — the BFS is independent per goal and re-derives intermediate quantities as needed.
- Force as magnitude + angle: if statement gives `F=10N` at `θ=30°`, output `F1` and `th_F1` as segment givens — do NOT decompose manually into `fx1`/`fy1`. The solver handles decomposition via `force_decomposition_rules`.
- Per-body timelines: output one `BodyTimeline` per body. Each body's phases are independent — body 1 may have `["launch_0", "apex_1", "ground_2"]` while body 2 has `["rest_0", "start_1"]`. Phase names for one body have no meaning for another.
- Phase naming convention: `"{event}_{index}"` — e.g. `launch_0`, `apex_1`, `impact_2`, `drop_0`, `contact_start_1`. Index is per-body and resets at 0.
- Interaction `body_phases`: map each body to the phase it is at when the interaction occurs. These are phase names from each body's own timeline, not a shared global name.
- `interactions.shared_time_from`: set this field when the statement says bodies start at the same time (e.g. "ξεκινούν ταυτόχρονα"). Provide a per-body mapping `{body_index: start_phase_in_that_bodys_timeline}`. Leave empty if start times differ or are unknown.

  **Worked example.** Statement: *"Από την κορυφή ενός πύργου ύψους 20m εκτοξεύεται οριζόντια σώμα A με ταχύτητα 10 m/s. Την ίδια στιγμή, από τη βάση του πύργου εκτοξεύεται κατακόρυφα προς τα πάνω σώμα B με ταχύτητα 15 m/s. Πότε συναντώνται;"*
  Body A has timeline `["launch_0", "meet_1"]`; body B has timeline `["launch_0", "meet_1"]` (names per body). The two bodies start simultaneously and meet at phase `meet_1`.
  ```
  interactions: [
      InteractionSpec(
          interaction_type="encounter",
          body_phases={1: "meet_1", 2: "meet_1"},
          axes=["x", "y"],
          shared_time_from={1: "launch_0", 2: "launch_0"},
      )
  ]
  ```
  The mapper (see `mappers.py`) converts this single `InteractionSpec` into **three** `RelationSpec`s:
  - `RelationSpec(kind="same_x", body_a=1, body_b=2, phase_a="meet_1", phase_b="meet_1")`
  - `RelationSpec(kind="same_y", body_a=1, body_b=2, phase_a="meet_1", phase_b="meet_1")`
  - `RelationSpec(kind="same_dt", body_a=1, body_b=2, phase_a="launch_0", phase_b="launch_0", end_phase_a="meet_1", end_phase_b="meet_1")` — the `shared_time_from` field produces this same-duration rule.

  If the bodies did not start at the same time (e.g. A launches, then B launches 1 second later), `shared_time_from` would be omitted and only the two positional relations would be emitted — `dt` would be independently unknown per body.
- **Static bodies always get 2 phases.** A body in force equilibrium (even with no motion, no time) must be modelled with 2 phases and a segment regime. The first phase is the initial state, the second is the analysis state. Example: a 5kg block resting on a surface → `phases=["rest_0", "rest_1"]`, `segment_regimes=[{from_phase: "rest_0", to_phase: "rest_1", tags: ["contact", "no_friction"]}]`. The `dt` quantity is irrelevant and will never be requested. Single-phase bodies are reserved exclusively for reference/anchor bodies (positional origin only, no force analysis).
- **Inclined plane identification.** Greek terms: `"κεκλιμένο επίπεδο"`, `"κεκλιμένη επιφάνεια"` → tag `inclined_plane` on the segment. Combined with `rough_surface` if friction is present, `no_friction` if smooth, plus `constant_acceleration` or `uniform_velocity` depending on the motion.
- **Inclined plane angle is `phi`, always a segment quantity.** The angle of the inclined surface (γωνία κλίσης / γωνία κεκλιμένου) is output as `phi` regardless of the symbol used in the statement (`θ`, `φ`, `α`). It is a segment given: `phi|start|end|b1`. Never output it as `th` (which is reserved for the projectile velocity angle) and never as a body_constant (since `phi` can change if the body transitions to a different surface).
- **Inclined plane motion direction tags.** For rough inclined segments, also output `sliding_down` if the body moves down the slope, or `sliding_up` if it moves up. These tags determine the sign of friction in the force sum — without one of them, friction has no effect on `as`. For smooth (`no_friction`) segments, omit both. Examples: "σώμα αφήνεται από ηρεμία σε κεκλιμένο" → `sliding_down`; "σώμα εκτοξεύεται ανηφορικά" → `sliding_up`.
- **Inclined plane coordinate system: positive direction = down the incline.** The inclined frame uses `vs` (velocity along slope), `as` (acceleration along slope), `ds` (displacement along slope) — NOT `vx`/`ax`/`dx` which remain reserved for the standard horizontal frame. `dy` and `dx` retain their standard meanings (vertical and horizontal respectively). `ds` is the new quantity: path length along the inclined surface. Convention: positive `ds` and `vs` point **down the incline** — a body sliding down has positive `vs`, `as`, `ds`. This matches student intuition for the majority of exercises.
- **Height on inclined plane.** If the statement gives a height `h`, output it as `y` state quantity at the relevant phase (vertical height, standard axes). The solver derives `ds` from `dy` and `phi` via `inclined_plane.path_geometry`. Do NOT manually compute `ds = h/sin(phi)` in the extraction.
- **`constant_acceleration_shared` only with explicit statement evidence.** Apply this tag to a segment only when the statement explicitly says the acceleration does not change across multiple segments (e.g. "η επιτάχυνση παραμένει σταθερή σε όλη τη διαδρομή"). A body that accelerates in one segment and decelerates in another has different `ax` per segment — use `constant_acceleration` on each individually. Never infer `constant_acceleration_shared` from kinematics alone.
- **Energy and work canonical symbols.** Use `Ek` (κινητική ενέργεια), `Ug` (δυναμική ενέργεια του βάρους), `Em` (μηχανική ενέργεια) for energy state quantities. Use `W_gravity` (έργο βάρους), `W_friction` (έργο τριβής), `W_net` (ολικό έργο — όλες οι δυνάμεις, συμπεριλαμβανομένων βάρους και τριβής), `W_applied` (έργο των εξωτερικών/ασκούμενων F-δυνάμεων μαζί — χωρίς βάρος/τριβή), and `W_F1`, `W_F2`, … (έργο μίας συγκεκριμένης δύναμης Fi) for work segment quantities. The canonicalizer accepts unambiguous textbook short forms (`K → Ek`, `U → Ug`, `E → Em`, `W_βάρους → W_gravity`, `W_τριβής → W_friction`, `W_ολ → W_net`, `W_F_ολ → W_applied`, plus unicode `θ/φ/μ`) silently as a fallback — but the prompt teaches the canonical forms because they are unambiguous and do not require alias-table maintenance. The Greek terminology in the statement (e.g. "βρείτε την κινητική ενέργεια στο σημείο Β") is a hint about which canonical symbol to emit, not a symbol to be transcribed verbatim.

  **Disambiguation rules for W-symbols** (this is the part the LLM must reason about in CoT, the canonicalizer cannot do it):
  - «έργο της δύναμης F» / «έργο της Fi» → `W_F<i>` (single force, by index).
  - «έργο των δυνάμεων F₁, F₂» / «έργο των ασκούμενων δυνάμεων» / «έργο των εξωτερικών δυνάμεων» / «έργο της συνισταμένης των F₁, F₂» → `W_applied`.
  - «ολικό έργο» / «συνολικό έργο» / «έργο της συνισταμένης» (without specifying which forces) → `W_net`. By default in Greek physics curricula, "συνισταμένη" without qualifier means the resultant of *all* forces on the body (gravity + friction + applied).
  - «έργο βάρους» / «W_β» → `W_gravity`.
  - «έργο τριβής» / «W_τ» → `W_friction`.
  - Borderline: if a statement says only «το έργο της συνισταμένης», default to `W_net`. If it says «το έργο της συνισταμένης των F₁ και F₂» (explicit force list), use `W_applied`. If genuinely ambiguous, prefer `W_net` (broader meaning) and leave a CoT note.
- **When to emit energy/work quantities at all.** Energy and work quantities are normally **derived** by the BFS — do NOT emit them in `known` or as goal targets unless the statement explicitly references them. Emit `Ek` / `Ug` / `Em` only when the statement gives or asks for a specific energy value at a phase (e.g. "η μηχανική ενέργεια στο Α είναι 50 J" → `Em` in `known` at phase A; "βρείτε την κινητική ενέργεια στο Β" → a `GoalSpec` whose `quantity` is `Ek|B|b1`). Emit `W_gravity` / `W_friction` / `W_F1` / `W_applied` / `W_net` only when the statement gives or asks for a specific work value over a segment (e.g. "βρείτε το έργο της τριβής από Α έως Β" → a `GoalSpec` with `quantity="W_friction|A|B|b1"`; "βρείτε το έργο της συνισταμένης των F₁, F₂" → a `GoalSpec` with `quantity="W_applied|<start>|<end>|b1"`). Standard force/kinematic problems should NOT emit any energy quantities — the BFS will introduce them automatically as intermediate quantities when they appear on a path to a goal.
- **Energy/work scope rules.** `Ek`, `Ug`, `Em` are state quantities — they live at a specific phase, render as `<symbol>|<phase>|b<body>`. `W_gravity`, `W_friction`, `W_net`, `W_applied`, `W_F1`, `W_F2`, … are segment quantities — they live over a (start, end) phase pair, render as `<symbol>|<start>|<end>|b<body>`. Never emit `Ek` with segment scope or `W_gravity` with state scope; the canonicalizer enforces this.

#### `scoped_quantity_builder.py` — v3 changes

**Removed:**
- `_2D_PROJECTILE_OVERRIDES` — mapped `v0 → vm` in `free_flight` context. Incorrect for horizontal launch (where `v0 = vx`) and free fall (where `v0 = vy`).
- `_1D_OVERRIDES` — mapped `v0 → vx` in 1D context.
- `_AMBIGUOUS_SYMBOLS` set and all regime-based inference logic.

**Added:**
- `φ → phi`, `phi → phi` — incline angle aliases. Distinct from `theta/θ → th` (projectile velocity angle).
- **Energy / work canonical symbols** registered in `_SYMBOL_CANON` as **identity entries** (the canonical forms themselves) **plus a curated set of safe aliases**: `Ek → Ek`, `Ug → Ug`, `Em → Em`, `W_gravity → W_gravity`, `W_friction → W_friction`, `W_net → W_net`, `W_applied → W_applied`, `W_F<i> → W_F<i>` (any positive integer `i`). See the policy below for the full alias list and rationale.
- **Scope binding** for the new symbols, enforced by the same scope-validator that handles `vx` / `fx1` / `f`:
  - `Ek`, `Ug`, `Em` → must be state-scoped (`<symbol>|<phase>|b<body>`); reject if segment-scoped.
  - `W_gravity`, `W_friction`, `W_net`, `W_applied`, `W_F<i>` → must be segment-scoped (`<symbol>|<start>|<end>|b<body>`); reject if state-scoped.

##### Canonicalization policy (C5 — RESOLVED)

The canonicalizer operates on **LLM-emitted JSON keys** in `ParsedExercise.known`, in every `GoalSpec.quantity`, and in every `GoalSpec.extra_known` key — not on the Greek statement text. The LLM's job in Step 1 (CoT) is to interpret the Greek and pick the correct canonical; the canonicalizer's job is to validate and map a small, deliberate set of safe aliases.

Three disjoint sets:

```python
# scoped_quantity_builder.py

CANONICAL_SET = {
    # kinematics (state, segment)
    "x", "y",                              # state position
    "vx", "vy", "vm", "vs",                # velocity components / magnitude / slope-frame
    "ax", "ay", "as", "an_perp",           # acceleration
    "dx", "dy", "ds", "dt",                # segment displacements / duration
    # dynamics
    "g", "m", "mu", "n", "w", "f",         # constants and scalars
    "phi", "th",                           # angles
    "fx_friction", "fs_friction",          # signed friction components
    "fnx", "fny", "fns", "fnn",            # net force per axis
    "gs", "gn",                            # PR-13e.1: slope-frame gravity components (preloaded)
    # energy / work
    "Ek", "Ug", "Em",
    "W_gravity", "W_friction", "W_net", "W_applied",
    # NOTE: indexed quantities are matched by regex, not stored here:
    #   F<i>, fx<i>, fy<i>, th_F<i>, fn<i>, fs<i>, W_F<i>
}

SAFE_ALIASES = {
    # ── Unicode → ASCII (always 1:1 unambiguous) ──
    "θ": "th", "Θ": "th",
    "φ": "phi", "Φ": "phi",
    "μ": "mu",
    # ── Energy textbook short forms (always 1:1 unambiguous) ──
    "K": "Ek", "Kc": "Ek", "K_c": "Ek",
    "U": "Ug", "U_g": "Ug", "Up": "Ug",
    "E": "Em", "E_μηχ": "Em", "E_mech": "Em",
    # ── Greek work forms (always 1:1 unambiguous) ──
    "W_β": "W_gravity", "W_βάρους": "W_gravity", "W_w": "W_gravity",
    "W_τ": "W_friction", "W_τριβής": "W_friction",
    "W_ολ": "W_net", "W_ολικό": "W_net", "W_total": "W_net",
    # NOTE: bare "W_F" is intentionally NOT aliased — it visually collides with
    # the indexed forms W_F1, W_F2, ... (single-force work). An LLM regression
    # to "W_F" meaning "sum of external-force works" would be silently rewritten
    # to W_applied while the LLM may have intended single-force W_F1. Reject as
    # ambiguous; force the LLM to use one of the explicit forms below.
    "W_εξ": "W_applied", "W_F_total": "W_applied",
    "W_F_ολ": "W_applied", "W_applied_total": "W_applied", "W_F_sum": "W_applied",
}

AMBIGUOUS_FORBIDDEN = {
    # Symbols whose correct canonical depends on segment frame, regime tags,
    # or component vs magnitude — the canonicalizer cannot infer this without
    # doing physics reasoning, which is the LLM's responsibility in Step 1 (CoT).
    "v",        # vx / vy / vm / vs ?
    "v0", "v_0", "u",   # initial-of-which-axis ?
    "a", "a0",  # ax / ay / as ?
    "fx",       # applied (fx1) vs net (fnx) ?
    "fy",       # idem
    "F",        # F1 / F2 / ... ?  (must be indexed)
    "W_F",      # single-force W_F<i> vs sum-of-applied W_applied?
                # visually identical to indexed forms; force explicit form.
}

def canonicalize(symbol: str) -> str:
    """Map an LLM-emitted symbol to its canonical form, or raise."""
    if symbol in CANONICAL_SET:
        return symbol
    if symbol in SAFE_ALIASES:
        return SAFE_ALIASES[symbol]      # silent — no log, no warning
    if symbol in AMBIGUOUS_FORBIDDEN:
        raise AmbiguousSymbol(
            f"{symbol!r} is context-dependent — the LLM must disambiguate "
            f"in Step 1 (CoT) and emit one of the canonical forms (e.g. "
            f"{_suggestions_for(symbol)}). The canonicalizer does not infer "
            f"physics meaning from regime tags."
        )
    if _matches_indexed_force(symbol):    # fx1, fy2, F3, th_F1, fn2, fs1, W_F1, ...
        return symbol                     # identity for any positive integer index
    raise UnknownSymbol(
        f"{symbol!r} is not in the canonical table or any safe-alias set. "
        f"If this is a legitimate physics quantity, add it to CANONICAL_SET; "
        f"otherwise this is an LLM extraction bug."
    )
```

**Why this three-tier policy:**

- **Silent aliases**: every entry in `SAFE_ALIASES` has **exactly one** correct canonical regardless of context. `K` is always `Ek`, `W_βάρους` is always `W_gravity`, `θ` is always `th`. Accepting them silently costs nothing in correctness and saves the LLM a Step 2 retry.
- **Hard reject**: every entry in `AMBIGUOUS_FORBIDDEN` has **multiple** possible canonicals depending on frame / segment / motion-direction / component-vs-magnitude. The only entity in the pipeline that can resolve this is the LLM in Step 1 with full statement context. A canonicalizer that resolved them would either (a) bake in physics knowledge (violation of layering), or (b) silently pick wrong canonicals on edge cases.
- **Unknown reject**: an unrecognised symbol means either the LLM hallucinated (extraction bug — surface it) or a new physics concept entered the system without being added to the canonical table (codebase bug — fix the table). Silent accept would mask both.

**Aliases live with their canonicals, not with the LLM**: the prompt explicitly trains the LLM toward canonical output (`Ek` not `K`, `W_gravity` not `W_βάρους`). The aliases exist as a **fallback** for cases where the LLM regresses to textbook notation despite the prompt — which happens, especially with smaller models and long CoT chains. Logging is deliberately omitted: a silent alias should not be a debugging signal because it indicates "LLM did the easy thing instead of the canonical thing", which is acceptable behaviour, not a bug.

**Module-import-time invariant** (PR-14): `_validate_disjoint_sets()` asserts at import time that the three sets are pairwise disjoint and that every value in `SAFE_ALIASES` appears in `CANONICAL_SET`. Catches accidental drift if a future contributor adds a symbol in two places (e.g. typo causes `K` to appear in both CANONICAL_SET and SAFE_ALIASES.keys()). Failure raises `InvariantViolation` at import time, surfacing immediately rather than at the first `canonicalize()` call.

**Scope binding API** (PR-14, separate from canonicalize): `build_scoped_quantity(symbol, scope_info) -> QuantityRef` validates that the symbol's scope binding matches the caller-supplied scope, raising `ScopeMismatch` on disagreement. Scope rules:
- **state** (`<sym>|<phase>|b<i>`): `x`, `y`, `vx`, `vy`, `vm`, `vs`, `Ek`, `Ug`, `Em`, `th`.
- **segment** (`<sym>|<from>|<to>|b<i>`): `dx`, `dy`, `ds`, `dt`, `ax`, `ay`, `as`, `an_perp`, `fnx`, `fny`, `fns`, `fnn`, `fx_friction`, `fs_friction`, `gs`, `gn`, `phi`, `n`, `w`, `f`, `W_gravity`, `W_friction`, `W_net`, `W_applied`, `W_F<i>`, `F<i>`, `fx<i>`, `fy<i>`, `fs<i>`, `fn<i>`, `th_F<i>`.
- **body_constant** (`<sym>|b<i>`): `m`, `mu`.
- **global** (`<sym>`, no suffix): `g`.

`ScopeMismatch` exception names the symbol and the expected vs supplied scope kind, so caller (Pydantic validators in `parsed_exercise.py`, hooked in PR-15a) can return useful Stage 2 error to the LLM retry loop.

**Forbidden-list reclassifications vs the previous draft**:
- `W_F_ολ` was previously listed as forbidden ("semantic nonsense") but is now mapped to `W_applied`. The new canonical `W_applied` (sum of works of all indexed external forces — see `energy_laws.py`) is precisely what the Greek phrase «ολικό έργο των δυνάμεων F» refers to.
- `W_total` was previously forbidden but is now mapped to `W_net`. The English form is unambiguous.
- Bare `W_F` (without suffix) is **rejected** (added to `AMBIGUOUS_FORBIDDEN`). It collides visually with the indexed `W_F1`, `W_F2`, … forms and an LLM emission of `W_F` could mean either "single-force work" (intent: `W_F1` etc.) or "sum of applied" (intent: `W_applied`). The disambiguation must happen in Step 1 (CoT); the canonicalizer refuses to guess.

**Principle**: the canonicalizer maps **unambiguous** known aliases (`θ → th`, `K → Ek`, `W_βάρους → W_gravity`, `W_F_ολ → W_applied`) but never guesses **context-dependent** symbol meaning from regime tags. If the LLM outputs `v0`, `a`, `fx`, or any other ambiguous form, it is an error that must be retried with explicit canonical disambiguation in the LLM's CoT.

#### `mappers.py`

```python
def to_parsed_exercise(extraction: ParsedExercise) -> ParsedExercise:
    ...
```

The mapper receives the LLM-produced `ParsedExercise` (with `interactions` populated, `relations` empty) and returns a fully resolved `ParsedExercise` with `relations` populated.

Responsibilities:
1. Convert each `InteractionSpec` → one or more `RelationSpec` objects.

   For `encounter`/`overtake`, given `body_phases = {body_a: phase_a, body_b: phase_b}`:
   - `axes=["x"]` → `RelationSpec(kind="same_x", body_a=..., body_b=..., phase_a=phase_a, phase_b=phase_b)`
   - `axes=["y"]` → `RelationSpec(kind="same_y", body_a=..., body_b=..., phase_a=phase_a, phase_b=phase_b)`
   - `shared_time_from` set → `RelationSpec(kind="same_dt", body_a=..., body_b=..., phase_a=shared_time_from[body_a], phase_b=shared_time_from[body_b], end_phase_a=phase_a, end_phase_b=phase_b)`

   `collision` → **out of scope for v3.0** (see OQ-2 and CD-5). The mapper drops the spec silently — no relations produced, no exception raised. The original `InteractionSpec(type="collision")` remains in `exercise.interactions` so Stage 3 can see it and emit `warning_codes += ("collision_out_of_scope_v3",)`, which classifies the outcome as `needs_review` and surfaces the exercise to the teacher UI as "v3.0 cannot solve collision exercises". The teacher decides whether to wait for v3.x or rewrite the statement as a non-collision encounter.

2. Merge LLM-emitted `same_ax` / `same_as` / `same_vm` / `same_phi` `RelationSpec`s into `exercise.relations`. These are emitted directly by the LLM (not derived from `InteractionSpec`) and require no mapping — just validation:
   - `same_ax` / `same_as` / `same_vm`: referenced bodies exist, `phase_a` / `phase_b` (and `end_phase_a` / `end_phase_b` for the segment-scoped variants) appear in the corresponding body timelines.
   - `same_phi`: referenced bodies exist; each body has exactly one segment tagged `inclined_plane` in its timeline (Stage 2 rule `same_phi_requires_unique_incline` enforces this); `phase_a` / `phase_b` / `end_phase_*` fields on the incoming spec are ignored. The mapper normalizes them to empty strings and lets `encounter_linking_rules` resolve the actual segment scope at rule-generation time via each body's unique inclined segment. If either body has zero or ≥2 inclined segments the mapper surfaces the Stage 2 error; no `same_phi` rule is emitted.

3. Pass `newton_third_law_pairs` through unchanged. The mapper does not transform N3 pairs — it only validates them (body indices exist, segment appears in both timelines, force indices appear in `known ∪ goals[*].quantity ∪ goals[*].extra_known.keys()`). Validation errors here surface an LLM extraction bug, not a solver bug.

4. Run `QuantityRef` construction from string keys in `known`, in every `goal.quantity`, and in every `goal.extra_known` key, via `scoped_quantity_builder`

No `ScenarioDef` registry lookup. No implicit inference of `same_dt` — it is only added when `shared_time_from` is explicitly set by the LLM.

#### `response_parser.py`

Parses the raw OpenAI API response into a `ParsedExercise`. With structured outputs, this is mostly deserialization. No `scenario_id` field in the schema.

#### `correction_store.py`

Physics-specific correction store with JSON persistence + auto-harvest hook. PR-C2 (Decision 0.D Option b sealed 2026-05-06): formerly described as a «wrapper over llm_core/correction_store.py», but the wrapper was always standalone (no llm_core import) and the generic was deleted. This module is the canonical correction store in v3.0. `scenario_id` is never used.

**Backend: JSON file** (`corrections.json`). Chosen over SQLite because the v3.0 corrections collection is small (< 100 entries), commit-friendly (diffs reviewable in PRs), and zero-ops (no DB migration story). Migration to SQLite is trivial when scale warrants.

**File location**: `subject_modules/physics/ingestion/corrections.json` (commit-tracked). Loaded once per `PhysicsCorrectionStore` construction; reloaded on every new container build.

**JSON schema** (one entry per correction):

```json
{
  "corrections": [
    {
      "id": "uuid-v4",
      "statement": "Σώμα μάζας 2kg εκτοξεύεται με γωνία 30°...",
      "wrong_output": { "..." : "..." },
      "correct_output": { "..." : "..." },
      "correction_reason": "LLM omitted segment_regimes for the ascent phase",
      "regime_tags": ["projectile_launch", "free_flight"],
      "phase_counts": [3],
      "phase_events": ["apex", "ground_impact"],
      "source": "manual" | "auto_harvest",
      "harvested_at": "2026-04-16T12:34:56Z",
      "harvest_stage": "stage_2_cross_reference" | null
    }
  ]
}
```

`CorrectionExample` dataclass (physics layer, frozen):

```python
@dataclass(frozen=True)
class CorrectionExample:
    id: str                               # stable UUID, used for deduplication
    statement: str
    wrong_output: dict
    correct_output: dict
    correction_reason: str
    regime_tags: tuple[str, ...]          # all tags across all body timelines, flattened
    phase_counts: tuple[int, ...]         # sorted phase count per body, e.g. (2, 3) for 2-body
    phase_events: tuple[str, ...]         # all event names across all body timelines, sorted
    source: str = "manual"                # "manual" | "auto_harvest"
    harvest_stage: str | None = None      # stage id when source == "auto_harvest"
```

**Public API:**

- `build_lookup_key(exercise: ParsedExercise) -> frozenset[str]` — encodes regime tags, sorted phase counts, and phase event names into an opaque `frozenset[str]` for the generic store.

- `query(exercise: ParsedExercise) -> list[CorrectionExample]` — calls `build_lookup_key`, queries the generic store. Fallback: if no exact match, retries with tags-only key (`frozenset(all_tags)`).

- `query_by_text(statement_text: str) -> list[CorrectionExample]` — for Step 1 (CoT) injection, where a full `ParsedExercise` does not yet exist. Tokenizes the statement, matches against statements of stored corrections by Jaccard similarity ≥ 0.3 (configurable), returns top 2. RQ-15 requires this to fire at Step 1, before the LLM has produced an extraction.

- `harvest(statement_text: str, wrong_extraction: dict, correct_extraction: dict, *, reason: str, stage: str) -> None` — **auto-harvest hook for Stage 2 validation retries.** Called by `ingest_statement` when a Stage 2 cross-reference retry succeeds after LLM feedback. Constructs a `CorrectionExample` with `source="auto_harvest"` and `harvest_stage=stage`, computes the lookup key from `correct_extraction`, appends to the JSON file, and reloads. Deduplication: if a correction with identical `(statement, wrong_output, correct_output)` already exists, the harvest is a no-op.

**Auto-harvest policy**: only successful retries harvest. If all retries fail, nothing is stored (the case is a genuine extraction failure, not a correction-worthy pattern). Manual review of auto-harvested entries is expected before they are treated as first-class corrections — they are tagged `source="auto_harvest"` so a reviewer can filter.

**Auto-harvest data quality controls** — three guards prevent the store from drifting into a poison source:

1. **Capacity cap with LRU eviction**: `MAX_CORRECTIONS = 500` per `corrections.json`. When `len(corrections) >= 500` and a new auto-harvest entry arrives, the oldest `auto_harvest` entry (by `harvested_at`) is evicted; `manual` entries are never auto-evicted. The cap protects against unbounded JSON growth (a runaway retry loop would otherwise dump hundreds of near-duplicate corrections).

2. **Confidence scoring**: each `CorrectionExample` carries a `confidence: float` field, default `1.0` for `manual` and `0.6` for `auto_harvest`. When a new auto-harvest entry arrives whose lookup key collides with an existing entry but whose `correct_output` **disagrees**, both entries' confidence is multiplied by `0.5`. When they **agree** (same `correct_output` for the same key), the existing entry's confidence is bumped toward `1.0` via `confidence = 1 - 0.5 * (1 - confidence)`. Result: contradictory auto-harvests decay; reinforced ones strengthen.

3. **Confidence-weighted retrieval**: `query_by_text` ranks by `confidence * jaccard_similarity` (not raw Jaccard); `query` exact-match returns entries sorted by `confidence` descending. Top-3 cap at injection time. An entry whose confidence falls below `0.2` is excluded from retrieval (kept in the file for audit but treated as inert).

Schema additions to `CorrectionExample`:

```python
@dataclass(frozen=True)
class CorrectionExample:
    # ... existing fields ...
    confidence: float = 1.0               # NEW — drives retrieval ranking
    harvested_at: str | None = None       # NEW — ISO 8601, used for LRU eviction
```

Schema additions to `corrections.json` per entry: `"confidence": 0.6`, `"harvested_at": "2026-04-30T..."`. Entries from PR-17 ship with `schema_version: 1` already supporting these fields (no migration); the version-bump path remains DF-3.

**Manual-review queue is deferred to v3.x.** A `corrections.pending.json` file with a teacher-promotion workflow was considered but adds UI overhead without clear v3.0 value — the confidence-decay mechanism above provides organic protection. If real-world data shows the decay is insufficient (e.g. a tight cluster of mutually-reinforcing wrong corrections), the v3.x manual-review queue layers on top of this contract without breaking it.

**Persistence ordering**: writes are atomic (write to `corrections.json.tmp`, `os.replace`). The file is UTF-8, 2-space indented, with `ensure_ascii=False` so Greek statements stay readable in PRs.

**v2 corrections — discarded, not migrated.** The v3 `corrections.json` starts **empty**. Any corrections accumulated in v2 (whether from ad-hoc `correction_store.py` entries or any other channel) are **not** ported. Rationale: v2's correction format is coupled to `scenario_id` lookup keys and ambiguous symbol normalisation that no longer exists in v3 (see RQ-1, RQ-13, OQ-5). Migrating them would require translating each v2 correction into the v3 `(statement, regime_tags, phase_counts, phase_events)` schema — a per-entry manual exercise that is not worth the effort given the v2 store's small size and the fact that v3 auto-harvest will repopulate the store organically as Stage 2 retries succeed. Cost of discarding: a few weeks of slightly-less-helpful corrections during early v3 deployment until auto-harvest catches up. Cost of migrating: SME translation work that produces lower-quality entries than auto-harvest will. Discard wins.

#### `ingest_statement` use case — orchestration

```python
def ingest_statement(
    statement_text: str,
    extraction_payload: str | None = None,
    *,
    container: Container,
    skip_cot: bool = False,
    max_validation_retries: int = 3,
) -> TeacherStatementIngestionResult:
    llm_adapter      = container["llm_adapter"]
    correction_store = container["correction_store"]

    # Step 1 — CoT (skipped in cached/fixture mode).
    cot_reasoning = ""
    if not skip_cot:
        corrections = correction_store.query_by_text(statement_text)
        cot_messages = build_cot_prompt(statement_text, corrections=corrections)
        cot_reasoning = llm_adapter.parse_structured(
            cot_messages, CotReasoningModel,
        ).reasoning

    # Step 2 — structured extraction + Stage 2 cross-reference retry loop.
    retry_feedback: list[str] = []
    original_wrong_payload: dict | None = None
    attempts = max_validation_retries if extraction_payload is None else 1

    for attempt_index in range(attempts):
        # Tiered retry escalation (RQ-16): on the last attempt, re-run Step 1 (CoT)
        # with the validation feedback so a structurally wrong CoT can be re-reasoned
        # rather than band-aid patched at Step 2. Earlier attempts use the original
        # CoT — many Stage 2 errors are surface-level and re-running Step 2 alone
        # is enough.
        if (attempt_index > 0
                and attempt_index == attempts - 1
                and extraction_payload is None
                and not skip_cot
                and retry_feedback):
            cot_messages = build_cot_prompt(
                statement_text,
                corrections=corrections,
                structural_feedback=retry_feedback,
            )
            cot_reasoning = llm_adapter.parse_structured(
                cot_messages, CotReasoningModel,
            ).reasoning

        if extraction_payload is None:
            extraction_messages = build_extraction_prompt(
                statement_text, cot_reasoning,
                validation_feedback=retry_feedback,   # empty on first attempt
            )
            raw_exercise = llm_adapter.parse_structured(
                extraction_messages, StatementExtraction,
            )
        else:
            raw_exercise = StatementExtraction.model_validate_json(extraction_payload)

        # Stage 1 — Pydantic structural validation happens inside parse_structured /
        # model_validate_json. If it raises, we let the exception bubble up (unrecoverable).

        # Step 3 — mapper.
        parsed_exercise = to_parsed_exercise(raw_exercise)

        # Stage 2 — cross-reference validation.
        errors = validate_parsed_exercise(parsed_exercise)
        if not errors:
            break  # clean extraction

        if attempt_index == 0:
            original_wrong_payload = raw_exercise.model_dump()
        retry_feedback = [
            f"{e.field}: {e.message} (suggest: {e.suggestion})" for e in errors
        ]
        if extraction_payload is not None or attempt_index + 1 == attempts:
            # Cached mode never retries; final attempt failures surface as issues.
            return _guarded_result(statement_text, errors, cot_reasoning)
    else:
        return _guarded_result(statement_text, errors, cot_reasoning)

    # Stage 2 retry succeeded after ≥1 feedback round — auto-harvest the correction.
    if attempt_index > 0 and original_wrong_payload is not None:
        correction_store.harvest(
            statement_text=statement_text,
            wrong_extraction=original_wrong_payload,
            correct_extraction=raw_exercise.model_dump(),
            reason="; ".join(retry_feedback),
            stage="stage_2_cross_reference",
        )

    # Stage 3 — solve-time precondition check (diagnostic, not fail-fast).
    precondition_report = check_solve_preconditions(parsed_exercise)
    path_preparation_outcome = _classify_outcome(precondition_report)
    # _classify_outcome returns one of: "ready", "needs_review", "weak", "fallback".
    # See "Outcome code list" table in the Stage 3 section for the rules.

    # DTO composition.
    snapshot = StatementExtractionSnapshot(
        scenario=_scenario_hint(raw_exercise),
        givens=_symbol_hints(parsed_exercise.known),
        goals=tuple(
            StatementGoalHint(
                id=g.id,
                label=g.label,
                quantity_hint=_symbol_hint(g.quantity),
                extra_known_hints=_symbol_hints(g.extra_known),
            )
            for g in parsed_exercise.goals
        ),
        phase_events=tuple(parsed_exercise.body_timelines[0].phase_events.items()),
        regime_segments=tuple(parsed_exercise.body_timelines[0].segment_regimes),
        cot_reasoning=cot_reasoning,
    )
    return TeacherStatementIngestionResult(
        contract_version="teacher_statement_ingestion.v2",
        outcome_code=path_preparation_outcome,
        summary="...",
        statement_text=statement_text,
        extraction_snapshot=snapshot,
        path_preparation=PathPreparation(
            outcome_code=path_preparation_outcome,
            summary=precondition_report.summary,
            parsed_exercise=parsed_exercise,
            blocking_fields=precondition_report.blocking_fields,
            warning_codes=precondition_report.warning_codes,
        ),
        raw_extraction_payload=raw_exercise.model_dump_json(),
        issues=tuple(precondition_report.issues),
    )
```

**Correction-store timing (RQ-15 resolution)**: corrections are queried by raw statement text and injected into the **Step 1 (CoT)** prompt only. Step 2 sees only the CoT output plus the statement plus any retry feedback, never the correction list. Rationale: the CoT is where the LLM interprets the statement — that is where prior misreadings need to be corrected. Once the CoT is committed, Step 2's job is a mechanical translation into the structured schema; correction examples there would only add noise and token cost.

**Cached/fixture mode (`skip_cot=True`, `extraction_payload != None`)**: Step 1 is bypassed and `cot_reasoning` stays empty on the snapshot. Step 2 runs exactly once — no retry loop, because the fixture is what it is; failures surface as a `_guarded_result`. This is the test-suite hot path — deterministic, zero LLM cost.

**Stage 2 retry loop — tiered escalation** (live mode only, RQ-16): when `validate_parsed_exercise` returns cross-reference errors, the error messages are folded into a `validation_feedback` block prepended to the Step 2 prompt on retry ("On your previous attempt you referenced phase p3 which is not in the phases list. Please fix."). The retry schedule across `max_validation_retries=3` attempts is:

- **Attempt 1** (initial): Step 1 (CoT) + Step 2 with the original `cot_reasoning`. No validation feedback yet.
- **Attempt 2** (1st retry): Step 2 only, with `validation_feedback`. Original CoT preserved. Catches surface-level errors (typos in regime entries, wrong force indices, key normalization mistakes) without paying for a second CoT call.
- **Attempt 3** (2nd retry, last): **re-runs Step 1** with the validation feedback as `structural_feedback` parameter on `build_cot_prompt`, then Step 2 from the new CoT. Catches structural CoT mistakes (timeline gaps, frame mismatches, regime/event coherence errors) that no amount of Step 2 feedback alone can fix because the underlying reasoning is wrong.

Cost profile: most successful extractions land at attempt 1. Most retries clear at attempt 2. The Step 1 re-run only fires in the rare case both attempts 1 and 2 failed — bounded extra cost, surgical when needed. See the "Validation strategy" section below for the full stage layout and the error catalogue that drives the feedback format.

#### Application layer — ingestion orchestrators

Two thin use cases wrap `ingest_statement` and the BFS to provide a stable
application contract for the CLI and any UI:

- **`generate_paths_from_statement(statement_text: str, extraction_payload: str, *, container: Container, discovery_config: DiscoveryConfig | None = None) -> TeacherStatementPathFlowResult`** — cached/fixture mode. Calls `ingest_statement(..., skip_cot=True)` → `generate_path_trees(parsed_exercise)` (returns `dict[goal_id, PathTree]`) → composes `TeacherStatementPathFlowResult`. No LLM call. Used by the test suite and by any caller that already has a Step 2 JSON.

- **`generate_paths_from_live_statement(statement_text: str, *, container: Container, discovery_config: DiscoveryConfig | None = None) -> TeacherStatementPathFlowResult`** — live LLM mode. Runs the two-step extraction (Step 1 CoT + Step 2 structured) via `container["llm_adapter"]`, serializes the Step 2 output to JSON, and delegates to `generate_paths_from_statement` with `skip_cot=True` on the nested `ingest_statement` call. All LLM-provider, API-key, and model configuration comes from the container — no adapter/api_key/model kwargs on the signature.

  **Exception scope** (narrow, not blanket): only **provider-level exceptions** are caught and converted to a `TeacherStatementPathFlowResult(outcome_code="guarded", path_trees={}, ...)` with a single `IngestionIssue(code="llm_provider_failure")`. The set is:

  ```python
  PROVIDER_EXCEPTIONS = (
      LLMProviderError,            # baseline class on llm_core.llm_adapter (see below)
      httpx.HTTPError,             # network / timeout / connection
      asyncio.TimeoutError,        # explicit timeout
  )
  ```

  Programmer errors (mapper bugs, validator logic mistakes, `KeyError` on container, `AttributeError` on a malformed `ParsedExercise`, `ValueError` from `QuantityRef.from_render` on corrupt data) are **not** caught — they bubble up so they surface in tests and dev logs instead of being silently downgraded to "guarded". The `LLMAdapter` Protocol exposes a `class LLMProviderError(Exception)` baseline that every adapter (`openai_adapter`, future `anthropic_adapter`, `gemini_adapter`) raises in place of provider-specific exceptions, so the catch list does not need to know which provider is in use.

**Why two entry points and not one parameterized function**: the "will this call the LLM?" distinction is a first-class concern — it determines cost, latency, and determinism of the call site. Surfacing it in the function name (rather than a `live=True` flag) makes the intent visible at every consumer and makes test mocking trivial.

**DTOs** (`physics/ingestion/application/dto.py`, ~110 lines, 8 frozen dataclasses): `IngestionIssue`, `StatementSymbolHint`, `StatementScenarioHint`, `StatementGoalHint`, `StatementExtractionSnapshot`, `PathPreparation`, `TeacherStatementIngestionResult`, `TeacherStatementPathFlowResult`. Key v3 changes vs the v2 version:

| v2 concept | v3 status | Reason |
|---|---|---|
| `ExerciseCandidate` wrapper (half-ready exercise) | **REMOVED** | v3 uses hard-fail: either a valid `ParsedExercise` lands on `path_preparation.parsed_exercise`, or `issues` contains a `severity="error"` entry. The v2 soft-fail state rarely helped and leaked LLM errors downstream. |
| `PathPreparation.prepared_context: ExerciseContext` | **REMOVED** | No `ExerciseContext` in v3 (exercises are self-contained). |
| `PathPreparation.prepared_exercise: ExerciseDefinition` | **RENAMED** → `parsed_exercise: ParsedExercise` | Type change follows the domain model. |
| `StatementScenarioHint.resolved_scenario_id`, `used_registered_shape`, `regime_segments_used` | **REMOVED** | No scenario registry; regime segments are mandatory on `ParsedExercise`. |
| `StatementExtractionSnapshot.regime_derived_families: tuple[str, ...]` | **REMOVED** | v2 computed a global family-resolution list — root cause of the per-segment gating bug. v3 resolves per-segment inside `skill_rules` and does not expose the list. |
| `StatementExtractionSnapshot.goal: StatementSymbolHint` (singular) | **REPLACED** → `goals: tuple[StatementGoalHint, ...]` | Multi-question support; one hint per sub-question (id, label, quantity_hint, extra_known_hints). |
| `TeacherStatementPathFlowResult.path_tree: PathTree` (singular) | **REPLACED** → `path_trees: dict[str, PathTree]` (keyed by `goal_id`) | Multi-question support; one PathTree per goal, keyed by the goal id. |
| *(new in v3)* `StatementExtractionSnapshot.cot_reasoning: str` | **ADDED** | Carries the Step 1 free-text reasoning for debugging; empty in cached mode. |
| *(new in v3)* `StatementGoalHint(id, label, quantity_hint, extra_known_hints)` dataclass | **ADDED** | Per-goal projection of `GoalSpec` for the snapshot. |

Contract version strings **bump from `v1` to `v2`**: `teacher_statement_ingestion.v2`, `teacher_statement_path_flow.v2`. The `goal` → `goals` and `path_tree` → `path_trees` field reshapes are wire-breaking by the rules in "DTO invariants" below (rename + restructure), so a version bump is required. v3.0 ships at `v2` from the start; no `v1` consumers exist (the v3 codebase has no production deployment).

**DTO invariants** (apply to every dataclass in `dto.py`):

- **Immutable**: every DTO is a `@dataclass(frozen=True)`. No setter paths. Mutation requires `dataclasses.replace`.
- **JSON round-trip safe**: every field is one of `str`, `int`, `float`, `bool`, `None`, `tuple` of the above, or another DTO. No `dict` with non-string keys, no `set`, no callables, no `datetime` (use ISO strings). The Pydantic `ParsedExercise` embedded inside `PathPreparation` round-trips via `model_dump()` / `model_validate()`.
- **Versioned**: top-level result DTOs (`TeacherStatementIngestionResult`, `TeacherStatementPathFlowResult`) carry `contract_version: str`. Field add/remove/rename in the same DTO bumps the version (`teacher_statement_ingestion.v1` → `.v2`). Adding a new optional field with a default value is **not** a version bump (backward-compat); removing or renaming **is**.
- **No solver internals**: DTOs surface application-level outcomes (codes, summaries, parsed exercise, issues). They do **not** carry `RuleVariant`, `SolverState`, `PathTree`'s internal fingerprints, or `GapReport`. Those are debug artifacts (CLI `--diagnostic-report` flag, see Stage 4).

CI guard: `tests/architecture/test_dto_serializable.py` instantiates each DTO with synthetic data, runs `dataclasses.asdict` → `json.dumps` → `json.loads` → reconstruct via the DTO's `__init__`, asserts equality. Catches accidentally-introduced non-serializable fields (e.g. a `set`, a `datetime`, a `Callable`) before they leak into the wire format.

### `subject_modules/physics/engine/` — numeric and student-side stubs

The `physics/engine/` directory holds three files, only one of which is on the v3 teacher-side hot path.

- **`validators.py`** (direct port, ~12 lines) — `is_finite_number(value)` wraps `math.isfinite`. Called by the BFS discovery engine to reject any `RuleVariant` evaluation whose numeric output is NaN or Inf (typically from division by a still-unknown symbol that bound to zero). Without this guard, the queue accumulates garbage states.

- **`rule_selector.py`** (v2: 1211 lines) — **STUDENT-SIDE, OUT OF SCOPE for v3.0.** Defines `BoundStep` plus static per-scenario binding tables that map student-recognized skill surfaces to canonical variant IDs. Consumed only by `submission_evaluation/` and `student_input_parser/`. The v3.0 teacher build must not import this module; the student-side recognizer will be redesigned from scratch once the teacher side is complete (the v2 approach depends on scenario-registry lookups that no longer exist).

- **`target_resolution.py`** (v2: 134 lines) — **STUDENT-SIDE, OUT OF SCOPE for v3.0.** Defines `FamilyTargetResolution` and `resolve_family_target_alias()` — alias translation for student inputs. Same story as `rule_selector.py`: consumed only by `submission_evaluation/`, cannot be ported as-is, deferred to the future student-side cycle.

Both student-side stubs are kept as placeholders so the v3 directory tree mirrors v2's shape, with their docstrings clearly marking the out-of-scope status. Any teacher-side import of either file is a design bug.

### `subject_modules/math/`

**Out of scope. No v3.x plan.** The directory exists in the tree purely as a structural reminder that the architecture is multi-subject by design (path_discovery and llm_core have zero physics imports — see Dependency Graph). It is **not** a roadmap commitment. A math (or any non-physics) subject module is a real design exercise that has not been undertaken: identifying which `shared_kernel` types are genuinely subject-agnostic vs which carry hidden physics assumptions (e.g. is `RuleVariant.compute_fn: Callable[..., float]` general enough for symbolic-algebra rules that would naturally produce expressions, not floats?), what the math equivalent of `ParsedExercise` looks like, what events/regimes mean for a non-physics domain. None of that is decided. Adding any actual math content here without doing that design work first would lock the v3 architecture into shapes that may not generalize.

If a future cycle picks up math (or any other subject), it starts with a `Subject Protocol` design doc, a tiny end-to-end fixture, and a re-evaluation of `shared_kernel` boundaries — not by filling this directory.

---

## Rule family naming convention

All rule families follow a **hierarchical dotted identifier**: `<domain>.<subfamily>`, where:

- **`<domain>`** is one of the canonical physics domains (single word, lowercase, underscores):
  `kinematics`, `dynamics`, `flat`, `inclined_plane`, `energy`, `structural`, `cross_body`
- **`<subfamily>`** is a short descriptive identifier (underscores allowed inside, but no dots).

Examples: `kinematics.const_accel`, `dynamics.newton_axis`, `flat.fy_force_sum`, `inclined_plane.slope_force_sum`, `energy.mechanical_conservation`, `cross_body.newton_third_law`.

**Why dots (not underscores only):**
- Prefix filtering: `family.startswith("inclined_plane.")` cleanly selects every inclined family. Used in the tag registry (`regime_rule_registry.py`) and in debug/trace tooling.
- Visual parse: domain pops out immediately in BFS trace output (`inclined_plane.slope_force_sum::p0_p1::b1` vs `inclined_plane_slope_force_sum_p0_p1_b1`).
- Forward-compatible: a third-level qualifier (e.g. `inclined_plane.friction.down`) can be added later without renaming existing families.

**Canonical family list** (v3.0, grouped by domain):

**`kinematics.*`** — pure kinematic laws (no forces):
- `kinematics.const_accel` (per-axis kinematic chain, `v = v₀ + a·t` and friends)
- `kinematics.uniform` (constant-velocity kinematics, `dx = v·dt`)
- `kinematics.projectile_launch_decomposition` (6-variant `vm↔vx,vy` + `th` chain)
- `kinematics.velocity_magnitude_2d` (forward-only `vm = sqrt(vx² + vy²)`, per phase, unconditional; lives in `derived_shortcuts.py`. Inverse direction is sign-ambiguous and is *not* emitted — signed `vy`/`vx` come from the kinematic chain or from `projectile_launch_decomposition` (launch phase only) or from the `GROUND_IMPACT` event signed-fallback rule.)
- `kinematics.constant_acceleration_link_x` (cross-segment `ax` equality emitted when `constant_acceleration_shared` tag is present on ≥2 flat segments; produced by the generic `constant_segment_quantity_linking_rules` helper in `structural_laws.py`)
- `kinematics.constant_acceleration_link_s` (cross-segment `as` equality emitted when `constant_acceleration_shared` tag is present on ≥2 inclined segments; same helper, different quantity name)

**`dynamics.*`** — force balance and Newton's laws (flat world frame):
- `dynamics.weight_magnitude` (`w = m·g`)
- `dynamics.weight_y` (`wy = −m·g`)
- `dynamics.friction` (`f = μ·n` + inverses)
- `dynamics.newton_axis` (`f_net_axis = m·a_axis`, per axis)
- `dynamics.force_decomposition` (`fxi, fyi ↔ Fi, th_Fi`, per force index)
- `dynamics.collinear_force_sum` (x-axis dynamic force sum over indices + friction)

**`flat.*`** — flat-surface constraints (replaces v2 `rough_surface.*`):
- `flat.fy_force_sum` (net vertical force sum)
- `flat.fy_equilibrium` (`fny = 0` when body rests on horizontal surface)
- `flat.newton_y` (reserved for future `vertical_motion` tag)
- `flat.fx_friction_moving_right` (`fx_friction = −f`)
- `flat.fx_friction_moving_left` (`fx_friction = +f`)

**`inclined_plane.*`** — slope-frame physics:
- `inclined_plane.gravity_decomposition` (`gs, gn ↔ g, phi`, 8 variants)
- `inclined_plane.path_geometry` (`ds, dn ↔ dx, dy` via `phi`, 6 variants)
- `inclined_plane.perp_force_sum`, `inclined_plane.perp_equilibrium`, `inclined_plane.newton_perp`
- `inclined_plane.slope_force_sum`, `inclined_plane.newton_slope`
- `inclined_plane.slope_force_decomposition` (`fsi, fni ↔ Fi, th_Fi` in slope frame, per force index)
- `inclined_plane.fs_friction_down`, `inclined_plane.fs_friction_up`
- `inclined_plane.kinematics_const_accel`, `inclined_plane.kinematics_uniform`
- `inclined_plane.velocity_magnitude_definition` (`vm = sqrt(vs²)`, unconditional forward)
- `inclined_plane.velocity_sign_down` (`vs = +vm`, gated by `sliding_down`)
- `inclined_plane.velocity_sign_up` (`vs = −vm`, gated by `sliding_up`)

**`energy.*`** — energy laws (full scope, B1 decision):
- `energy.kinetic_definition`, `energy.gravitational_pe_definition`, `energy.mechanical_definition`
- `energy.mechanical_conservation` (gated per conservative-run segment set)
- `energy.work_energy_theorem`, `energy.work_gravity`
- `energy.work_friction_flat`, `energy.work_friction_inclined`
- `energy.work_external_force_flat`, `energy.work_external_force_inclined`
- `energy.work_applied_sum` (dynamic term list, indexed external forces only — `Σ W_Fi`)
- `energy.work_net_sum` (dynamic term list, all forces — `W_gravity + W_friction + Σ W_Fi`)

**`structural.*`** — within-body position/displacement composition (lives in `structural_laws.py`):
- `structural.x_composition` (all-pairs state↔segment for x: `dx_ij = x_j − x_i` with 3 variants — forward + 2 inverses — for every ordered phase pair `(phases[i], phases[j])` with `j > i`)
- `structural.y_composition` (all-pairs state↔segment for y: `dy_ij = y_j − y_i` with 3 variants — forward + 2 inverses — for every ordered phase pair `(phases[i], phases[j])` with `j > i`)
- `structural.segment_composition` (multi-segment additive composition: `d{x,y,t,s}_whole = Σ d{x,y,t,s}_part`, all-pairs spanning over each body's `phase_ids`. One family covering all four additive segment quantities — `dt`, `dx`, `dy`, `ds`. The `ds` axis is emitted per-span only when **every** segment in the span carries the `inclined_plane` tag.)

**`cross_body.*`** — multi-body linking:
- `cross_body.encounter_linking` (positional/temporal: `same_x`, `same_y`, `same_dt`)
- `cross_body.shared_acceleration` (`same_ax`, `same_as`)
- `cross_body.shared_speed` (`same_vm`)
- `cross_body.shared_incline` (`same_phi`)
- `cross_body.newton_third_law` (component-wise `F_a = −F_b`)
- `cross_body.composite_system_newton` (`Σ F_external = (Σ m_i) · a_common` for rigid-unit components)

**Addition rule**: new families must pick an existing domain if the physics fits. A new `<domain>` is introduced only for a genuinely new axis of description (e.g. `rotation.*` when angular dynamics is added). Every new family id must be added to this list in the same PR that introduces the rule.

### Companion artifact: `subject_modules/physics/domain/families.md`

The canonical family list above lives in this architecture document for design-discussion purposes. For runtime tooling (curriculum filters, skill mapping, the future student-side recognizer/matcher, teacher-UI exercise tagging, gap-report renderer), the same data needs a structured, machine-readable form with stable IDs. That form is `families.md`, a separate file checked into the physics-domain directory.

`families.md` content per family:

| Field | Example |
|---|---|
| Stable family ID | `inclined_plane.slope_force_sum` |
| Greek name | «Άθροισμα δυνάμεων κατά μήκος του κεκλιμένου» |
| Φυσική περιγραφή (1 πρόταση) | «Net force along the slope is the algebraic sum of slope-aligned gravity, friction (signed), and slope components of external forces.» |
| Σχολικό κεφάλαιο | «Β' Λυκείου — Δυναμική σε κεκλιμένο επίπεδο» |
| Status | `active` \| `reserved` \| `deprecated` |
| First-introduced version | `v3.0` |

**Why a separate file instead of inlining here**:
- This document is a *design artifact* — it changes when architectural decisions change.
- `families.md` is *operational data* — it changes when curriculum mapping evolves, when Greek terminology is refined, when a family graduates from `reserved` to `active`. These changes happen at a different cadence and by different reviewers (curriculum SMEs vs architects).
- The file is consumable by tooling. The teacher UI can read `families.md` directly to populate filter dropdowns; the gap-report renderer can pull the Greek name when explaining why a path is missing.

**Format**: the per-family record is **YAML** (one document per family, separated by `---`), not free-form Markdown. Despite the `.md` filename (kept for reviewer familiarity and to render acceptably in GitHub), the actual content is a YAML stream wrapped in a single fenced block, parseable by `yaml.safe_load_all`. Rationale: the matcher, teacher UI, and gap-report renderer all consume this file programmatically. A Markdown table or `**bold**` field labels would force every consumer to ship its own ad-hoc parser, with each one diverging on edge cases (escaped quotes, multi-line descriptions, Greek text). YAML supports comments (curriculum SMEs annotate without breaking parsers), multi-line strings (the «Φυσική περιγραφή» field is occasionally 2-3 sentences), and round-trips cleanly through `ruamel.yaml` for tooling that needs to preserve formatting on edits. Schema example:

```yaml
- id: inclined_plane.slope_force_sum
  greek_name: Άθροισμα δυνάμεων κατά μήκος του κεκλιμένου
  description: >
    Net force along the slope is the algebraic sum of slope-aligned gravity,
    friction (signed), and slope components of external forces.
  curriculum: Β' Λυκείου — Δυναμική σε κεκλιμένο επίπεδο
  status: active                  # active | reserved | deprecated
  introduced_in: v3.0
  defined_in: physics/domain/inclined_plane_laws.py::slope_force_sum_rules
---
- id: energy.work_energy_theorem
  ...
```

The `defined_in` field is `<file>::<generator_function>` so a reader can jump directly to the rule generator (one file holds many families). A small CI test (`tests/architecture/test_families_md.py`) validates that every family ID emitted at runtime by `all_rules_for_exercise()` across the acceptance fixtures has a corresponding entry in `families.md`, and conversely that no `active` entry references a non-existent generator.

**Authoritative source rule**: when this architecture document and `families.md` disagree on a family ID's meaning or naming, **the architecture document wins** for v3.0 (since it predates the operational artifact). After v3.0 ships, the relationship inverts: `families.md` becomes authoritative for runtime and this document becomes historical record. Until then, every PR that adds or renames a family must update both files in the same commit.

---

## Validation strategy

v3 is optimized for **producing correct PathTrees most of the time**, not for rejecting bad inputs fastest. Validation runs in four stages, each tuned to a different failure mode. The earlier stages are strict (fail or retry); the later stages are diagnostic (report and proceed).

```
Stage 1 (Pydantic structural)    [UNRECOVERABLE — raise]
    ↓
Stage 2 (Cross-reference)        [RECOVERABLE — LLM retry loop, auto-harvest]
    ↓
Stage 3 (Solve preconditions)    [DIAGNOSTIC — fallback outcome, BFS still runs]
    ↓
    BFS
    ↓
Stage 4 (Post-BFS gap report)    [DIAGNOSTIC — reports which quantities gapped]
```

### Stage 1 — Pydantic structural validation (unrecoverable)

Runs inside `StatementExtraction.model_validate_json` / `parse_structured`. Catches wire-level failures: malformed JSON, missing required fields, wrong types, out-of-range enum values. With OpenAI structured outputs these are extremely rare (the schema is enforced server-side).

Checks:
- Schema types and required fields (Pydantic built-ins)
- Enum values: every `regime_tag` ∈ `KNOWN_REGIME_TAGS`, every `PhaseEvent` ∈ the event enum, every `RelationSpec.kind` ∈ the canonical kinds list (see RelationSpec.kind block earlier)
- Range checks: `phi ∈ [0°, 90°]`, `m > 0`, `μ ≥ 0`, `g > 0`
- `body_count == len(body_timelines)` and body ids unique in `[1, body_count]`

Failures raise `ValidationError` and bubble up to the caller (live or cached mode). No retry — if the JSON is structurally broken, feedback to the LLM would not help.

### Stage 2 — Cross-reference validation (recoverable via LLM retry)

Runs in `validate_parsed_exercise(parsed_exercise) -> list[ValidationError]` (function in `physics/domain/parsed_exercise.py`, called from `ingest_statement`). Catches **consistency** failures that Pydantic cannot see: references that must resolve to sibling data.

```python
@dataclass(frozen=True)
class ValidationError:
    field: str            # dotted path, e.g. "body_timelines[0].segment_regimes[1].to_phase"
    code: str             # stable machine-readable code (see catalogue below)
    message: str          # human + LLM-readable description
    suggestion: str       # concrete fix hint ("use phase_id 'apex_1' which is defined")
```

**Cross-reference check catalogue:**

| `code` | Check |
|---|---|
| `unknown_phase_in_regime` | every `SegmentRegime.{start_phase, end_phase}` exists in `timeline.phases` |
| `unknown_phase_in_event` | every `PhaseEvent.phase` exists in `timeline.phases` |
| `unknown_body_in_relation` | every `RelationSpec.{body_a, body_b}` is in `[1, body_count]` |
| `unknown_phase_in_relation` | `RelationSpec.{phase_a, phase_b, end_phase_a, end_phase_b}` exist in the corresponding body's timeline (skipped for `same_phi` — its phase fields are ignored; segment scope is resolved at rule-generation time from each body's unique inclined segment, see `same_phi_requires_unique_incline` below) |
| `unknown_body_in_n3_pair` | every `NewtonThirdLawPair.{body_a, body_b}` is in `[1, body_count]` |
| `unknown_segment_in_n3_pair` | `NewtonThirdLawPair.segment` appears in BOTH bodies' timelines |
| `unknown_force_index_in_n3_pair` | `force_index_{a,b}` appears in `known ∪ goals[*].quantity ∪ goals[*].extra_known.keys()` as `f{x,y,s,n}{i}` |
| `unknown_body_in_interaction` | every key in `InteractionSpec.body_phases` is in `[1, body_count]` |
| `unknown_phase_in_interaction` | every `body_phases[i]` exists in body `i`'s timeline |
| `timeline_gap` | for every pair of consecutive segments `(p_i, p_{i+1})` and `(p_j, p_k)` in a body's timeline sorted by start-phase order, `p_{i+1} == p_j` (no unreachable phase between segments) |
| `timeline_overlap` | no two segments in a body's timeline share a phase other than their shared boundary |
| `tag_coherence_inclined_free_flight` | no segment has both `inclined_plane` and `free_flight` tags |
| `tag_coherence_contact_free_flight` | no segment has both `contact` and `free_flight` |
| `tag_coherence_friction_no_friction` | no segment has both `rough_surface` and `no_friction` |
| `tag_coherence_direction_exclusive` | no segment has both `moving_right` and `moving_left` (flat) or both `sliding_down` and `sliding_up` (inclined) |
| `tag_coherence_flat_direction_on_inclined` | no segment has `inclined_plane` together with `moving_right` or `moving_left` (those tags are flat-frame only; inclined segments use `sliding_down` / `sliding_up`) |
| `tag_coherence_inclined_direction_on_flat` | no segment has `sliding_down` or `sliding_up` without `inclined_plane` (those tags are inclined-frame only) |
| `tag_coherence_direction_requires_friction` | no segment has `moving_right` / `moving_left` without `rough_surface`, and no segment has `sliding_down` / `sliding_up` without `rough_surface`. Motion-direction tags are only meaningful when friction is present (their job is to set the sign of `fx_friction` / `fs_friction`); on `no_friction` segments friction is absent and the direction tag has no effect |
| `tag_coherence_frame_conflict` | no segment has both `inclined_plane` and any future `flat_surface` tag (mutually exclusive frames) |
| `frame_mismatch_in_relation` | `RelationSpec(kind="same_ax")` requires both bodies in flat frame at the referenced segment (neither body has `inclined_plane` on that segment); `RelationSpec(kind="same_as")` requires both bodies in inclined frame (both carry `inclined_plane`). Cross-frame acceleration equality is not supported in v3.0 (see IBD-2 Case 3). |
| `same_phi_requires_unique_incline` | `RelationSpec(kind="same_phi")` requires each referenced body to have exactly one inclined segment (where `phi` is defined). Raised when either body has zero inclined segments (nothing to equate) or ≥2 inclined segments (ambiguous — which phi?). Compound exercises with multiple distinct inclines per body do not occur in the Greek high-school curriculum, so this restriction is permanent for the v3.0 scope; if a future curriculum expansion adds them, the fix is to promote `phase_a` / `end_phase_a` / `phase_b` / `end_phase_b` from "ignored" to "required" and rewrite this rule to validate the explicit segment scope (no new relation kind needed). |
| `force_index_unreferenced` | every force index `i` appearing in `known ∪ goals[*].quantity ∪ goals[*].extra_known.keys()` has a corresponding segment that carries that force, and vice versa (no orphan indices) |
| `invalid_goal_quantity` | every `goal.quantity` parses as a valid `QuantityRef.render()` and references existing bodies/phases |
| `duplicate_goal_id` | no two `GoalSpec`s in `exercise.goals` share the same `id` |
| `empty_goals_list` | `exercise.goals` is non-empty (every exercise must ask at least one question) |
| `invalid_goal_id_format` | every `goal.id` matches `[a-z][a-z0-9_]*` (lowercase ASCII identifier) |
| `goal_extra_known_overrides_known` | a `goal.extra_known` key exists in shared `exercise.known` with a different value (warning only — intentional overrides are valid for parameter-variation sub-questions like α: μ=0.3, β: μ=0.5; flagged so reviewers can confirm intent) |

**Retry loop** (see `ingest_statement` pseudocode): on any Stage 2 failure, the error catalogue entries are formatted as bullet points and re-prompted to the LLM at Step 2 ("`validation_feedback` block" prepended to the extraction prompt). Up to 3 attempts. On the first retry the original wrong payload is stashed; on success with ≥1 retry, the (wrong, correct) pair is auto-harvested into `correction_store` with `source="auto_harvest"` and `harvest_stage="stage_2_cross_reference"`. On final-retry failure, the pipeline returns `_guarded_result` with the error list flattened into `IngestionIssue(severity="error")` entries.

**Feedback bullet format** (canonical):

```
[<code>] <field>: <message>
  Suggested: <suggestion>
```

Example:

```
[unknown_phase_in_event] body_timelines[0].phase_events.apex_2: phase 'apex_2' is not in body 1's phases ['launch_0', 'apex_1', 'impact_2']
  Suggested: use 'apex_1' (the only apex phase declared in this body's timeline)
```

The `code` is one of the 23 catalogue codes above. The `field` follows Pydantic's dotted-path convention. The `suggestion` is generated by the validator alongside the error — each Stage 2 check that emits a code also emits a fix hint based on the available context (e.g. "use the phase id you already declared", "remove the orphan force index"). Per-code suggestion templates live in `physics/domain/parsed_exercise.py::_SUGGESTION_TEMPLATES` (a `dict[str, Callable[[ValidationError], str]]`, one entry per code). Concrete Greek/English wording is implementation-time work; the **format and existence** are fixed by this contract.

### Stage 3 — Solve-time precondition check (diagnostic)

Runs in `check_solve_preconditions(parsed_exercise) -> PreconditionReport` (function in `physics/domain/parsed_exercise.py`). Called from `ingest_statement` right before DTO composition, and optionally again at the entry to `generate_path_trees` (belt and braces — cheap). Walks every goal in `parsed_exercise.goals` to populate the per-goal fields of `PreconditionReport`.

```python
@dataclass(frozen=True)
class PreconditionReport:
    ok: bool                                            # aggregate: True iff every goal is reachable
    summary: str
    blocking_fields: dict[str, tuple[str, ...]]         # goal_id → quantities preventing solve for that goal
    warning_codes: tuple[str, ...]                      # exercise-wide warnings (e.g. empty_rule_set, collision_out_of_scope_v3)
    issues: tuple[IngestionIssue, ...]                  # full list for DTO composition
    per_goal_outcome: dict[str, str]                    # goal_id → individual outcome ("ready" | "fallback")
                                                        # Used by _classify_outcome to derive the aggregate code.
```

**Precondition checks** (Stage 3 does NOT raise — it reports):

1. **Per-goal reachability**: for each `goal in exercise.goals`, build a producer graph of all candidate rules (`all_rules_for_exercise(parsed_exercise)`) and walk from `known ∪ goal.extra_known` toward `goal.quantity`. If no reachable rule chain exists for a given goal, populate `blocking_fields[goal.id]` with the quantities on that goal's shortest-missing frontier and mark `per_goal_outcome[goal.id] = "fallback"`. The rule library is shared across goals; only the start state and target differ. A goal that is reachable contributes `per_goal_outcome[goal.id] = "ready"` and an empty `blocking_fields` entry.
2. **Rules non-empty**: `len(all_rules_for_exercise(parsed_exercise)) > 0`. An empty rule set means segment regimes / tags failed to activate any family (LLM tagged the segments with unknown/inconsistent combinations). `warning_codes += ("empty_rule_set",)`. This is exercise-wide (not per-goal) since the rule library is shared.
3. **Given consistency**: all `known` keys parse to `QuantityRef` with bodies/phases that exist; same for every `goal.quantity` and every `goal.extra_known` key. Anything stray becomes a `warning_codes` entry, not a block — the BFS ignores unrecognised inputs gracefully.
4. **Out-of-scope interaction types**: any `InteractionSpec` in `exercise.interactions` with `type="collision"` triggers `warning_codes += ("collision_out_of_scope_v3",)`. Collision physics (momentum conservation, COR) is explicitly deferred (OQ-2, CD-5). The exercise is **not** blocked — the BFS still runs on whatever non-collision physics is reachable — but the warning surfaces it as `needs_review` so a teacher can rewrite the statement or hold the exercise back until v3.x adds collision laws. Forward-compat: when collision laws ship, this warning is removed and the same fixtures unlock automatically.

`ok` is the aggregate flag: `ok = True` iff every goal in `per_goal_outcome` is `"ready"` AND no `warning_codes` are present. A single unreachable goal makes `ok = False` for the whole exercise (the user-facing outcome falls back per the rules below).

Outcome (aggregate, per the per-goal report):
- All goals reachable AND no warnings → `path_preparation.outcome_code="ready"`, BFS runs for every goal normally.
- All goals reachable BUT `warning_codes` non-empty (e.g. `empty_rule_set`, `collision_out_of_scope_v3`) → `path_preparation.outcome_code="needs_review"`. BFS still runs for every goal, but the DTO signals the teacher UI that the extraction has suspicious flags worth a manual review before this exercise is shown to students.
- At least one goal unreachable (`per_goal_outcome` contains `"fallback"`) → `path_preparation.outcome_code="fallback"` (aggregate). BFS **still runs for every goal**, including the unreachable ones — they may find partial paths that illuminate the gap. The DTO's `blocking_fields` is keyed by goal_id so the CLI/UI can explain per goal which givens were missing. The reachable goals still produce normal `PathTree`s in `path_trees[goal_id]`; the unreachable goals get an empty `PathTree(paths=())`.
- `weak` outcome is **not** used in v3.0 multi-goal mode (it had been a single-goal "warnings only, goal probably reachable" case; with explicit per-goal reachability, every goal is either `ready` or `fallback`, so the `weak` middle ground disappears as a Stage 3 signal). The code is reserved in the outcome enum for forward-compat.

**Outcome code list (canonical):**

| Code | Meaning | BFS runs? | Teacher review expected? |
|---|---|---|---|
| `ready` | Clean extraction, no warnings | Yes | No |
| `needs_review` | Valid extraction, suspicious flags (e.g. empty rule set, weak regime tagging) | Yes | **Yes** — surface to UI |
| `weak` *(reserved, never produced in v3.0)* | Forward-compat slot; was the single-goal "warnings only, goal likely reachable" case. Subsumed by `needs_review` in v3.0 multi-goal mode. | n/a | n/a |
| `fallback` | `ok=False` blocking fields, partial solve possible | Yes | Yes |
| `guarded` | Stage 1/2 unrecoverable failure or LLM provider error | No | Yes (cannot proceed) |

**`_classify_outcome` decision rules** (canonical, multi-goal aware):

```python
def _classify_outcome(report: PreconditionReport) -> str:
    # Stage 3 only sees ok=True or ok=False reports — Stage 1/2 unrecoverable
    # failures bypass this function entirely and produce "guarded" upstream
    # via _guarded_result(). The "guarded" code is therefore not produced here.
    any_goal_unreachable = any(
        outcome == "fallback" for outcome in report.per_goal_outcome.values()
    )
    if any_goal_unreachable:
        return "fallback"           # at least one goal cannot be solved
    # All goals reachable from here.
    if report.warning_codes:
        return "needs_review"       # all goals reachable, but suspicious flags
    return "ready"                  # clean — every goal resolves with no warnings
```

`_classify_outcome` is total over its `PreconditionReport` input domain. `guarded` is produced only by `_guarded_result()` upstream, never by this function. `weak` is reserved for forward-compat (no Stage 3 path emits it in v3.0 multi-goal mode — see the Stage 3 outcome list above for why).

**Per-goal granularity is preserved** in `report.per_goal_outcome` and `report.blocking_fields`, so the teacher UI can show "α: ready (12 paths), β: fallback (missing μ, m), γ: ready (8 paths)" even when the aggregate code is `fallback`. The aggregate is a worst-case summary; the per-goal data is the actionable diagnostic.

The `needs_review` code is the explicit hook for the future teacher-UI workflow where a teacher confirms or edits the `ParsedExercise` before it is published to students. v3.0 emits it but does not yet implement the UI — the field is reserved so consumers can already filter on it.

Rationale for not raising: in practice the LLM sometimes produces a subtly incomplete `ParsedExercise` that still yields a usable PathTree (e.g. the goal is formally unreachable but the BFS finds an adjacent equivalent quantity). A strict gate would lose those successes.

### Stage 4 — Post-BFS gap diagnostic (diagnostic)

Runs in `build_gap_report(exercise, path_trees) -> dict[str, GapReport]` (function in `path_discovery/engines/numerical_bfs/diagnostics.py`). Called at the end of `generate_path_trees`, once per goal — returns one `GapReport` per `goal_id`. The function takes `path_trees: dict[str, PathTree]` and produces a same-keyed result dict.

```python
@dataclass(frozen=True)
class GapReport:
    paths_found: int
    reachable_quantities: tuple[str, ...]  # QuantityRef.render() strings reached by BFS for THIS goal
    unreached_quantities: tuple[str, ...]  # quantities on rule boundaries but never produced
    unfired_rule_families: tuple[str, ...]  # families with ≥1 variant whose needs were never all known
    suggested_missing_givens: tuple[str, ...]  # quantities that, if known, would unfreeze the nearest unfired rule
```

Each `GapReport` is scoped to one goal. The shared rule library means `unfired_rule_families` may overlap across goals (a rule unfired for one goal may also be unfired for another, since its `needs` are independent of which goal is being targeted). The `reachable_quantities` set, by contrast, is goal-specific — each goal's BFS ran from a goal-specific starting state (`known ∪ goal.extra_known`) and explored a different subgraph.

**`suggested_missing_givens` algorithm**: a single backward pass over the rule library after the BFS terminates. For each unfired rule (`rule.needs ⊄ reachable_quantities`), compute the missing input set `rule.needs − reachable_quantities`. Group by rule family; for each family, the suggestion set is the **smallest** missing-input set across that family's variants — a 2-input variant missing one quantity beats a 4-input variant missing three. Output is the union of those smallest sets.

```python
def _suggested_missing_givens(
    rules: tuple[RuleVariant, ...],
    reachable: set[str],         # render() strings reached by BFS
) -> tuple[str, ...]:
    by_family: dict[str, list[set[str]]] = defaultdict(list)
    for rule in rules:
        needs_strs = {ref.render() for ref in rule.needs}
        if needs_strs <= reachable:
            continue   # already firable, not unfired
        by_family[rule.family].append(needs_strs - reachable)
    suggestions: set[str] = set()
    for miss_lists in by_family.values():
        suggestions |= min(miss_lists, key=len)
    return tuple(sorted(suggestions))
```

The function deliberately does **not** prune by transitive goal-reachability — a full reverse-BFS from `goal` through `produces` would be precise but costly, and the consumer (gap-report renderer) can rank by surface heuristics (quantity name match against `goal`, segment proximity). The set is small in practice (≤ 5 entries for typical Greek high-school exercises) so over-reporting is harmless.

When 0 paths were found, the report points at the gap: "`as_p1_p2` is unreachable; to produce it you would need `phi` or `gs_p1_p2`; the rule family `inclined_plane.newton_slope` never fired because `m` and one of `{fns_p1_p2, gs_p1_p2}` were missing."

When paths exist but fewer than expected (e.g. only Newton path, no energy path), the report names the rule families that stayed dormant and why.

The GapReport is not part of the `TeacherStatementPathFlowResult` DTO (it would leak solver internals into the application contract). It is produced as a sibling artifact accessible via a debug-mode CLI flag (`--diagnostic-report`).

### Offline fixture validator

Standalone script (`scripts/validate_fixtures.py`) that runs Stages 1–3 on every fixture under `tests/fixtures/` as a CI gate. Catches fixture drift (fixture originally written against an older schema now fails validation). Runs in seconds — no LLM calls.

**CI integration**: `pytest` collects the script as a single test that fails with a joined error list if any fixture is invalid. Fast feedback, blocks merges on broken fixtures.

---

**Summary of where validation lives:**

| Stage | File | Called from | On failure |
|---|---|---|---|
| 1 | Pydantic in `parsed_exercise.py` | `parse_structured` / `model_validate_json` | raise `ValidationError` |
| 2 | `validate_parsed_exercise` in `parsed_exercise.py` | `ingest_statement` | LLM retry up to 3×, then `_guarded_result` |
| 3 | `check_solve_preconditions` in `parsed_exercise.py` | `ingest_statement`, `generate_path_trees` | aggregate `fallback` outcome (per-goal reachability preserved in `PreconditionReport.per_goal_outcome`); BFS still runs for every goal |
| 4 | `build_gap_report` in `path_discovery/engines/numerical_bfs/diagnostics.py` | `generate_path_trees` | one `GapReport` per goal_id; diagnostic artifact for CLI |
| Fixtures | `scripts/validate_fixtures.py` | CI | fails the build |

---

## Architecture invariants enforced by CI

The dependency graph and module-boundary rules in this document are not just documentation — they are **CI-enforced invariants**. Drift from these rules in a future PR is the most common way clean architectures rot, so each is encoded as a single test that runs on every commit. The tests live in `tests/architecture/` and run as part of the regular pytest suite (no extra tooling).

### `tests/architecture/test_import_graph.py`

Three import-direction guards:

```python
# Guard 1: path_discovery's subject-agnostic core (engines/ + domain/) never
# imports from physics. The application/ wiring layer is intentionally
# exempt — see «Application layer Guard 1 narrowing» note below + plan-
# deviations PR-18.
FORBIDDEN_FROM_SOLVER = {"prototype_v3.subject_modules.physics"}
SOLVER_MODULES = [
    "prototype_v3.path_discovery.engines.numerical_bfs.discovery_engine",
    "prototype_v3.path_discovery.engines.numerical_bfs.cycle_detection",
    "prototype_v3.path_discovery.engines.numerical_bfs.goal_reaching",
    "prototype_v3.path_discovery.engines.numerical_bfs.path_tree_builder",
    "prototype_v3.path_discovery.domain.path",
    "prototype_v3.path_discovery.domain.path_step",
    "prototype_v3.path_discovery.domain.path_tree",
    # NOTE: path_discovery.application.use_cases.generate_path_trees IS NOT
    # a SOLVER_MODULE — it is the wiring layer that imports physics types
    # (`ParsedExercise`, `all_rules_for_exercise_resolved`,
    # `preload_constants`) to feed the subject-agnostic BFS engine with
    # primitives. The orchestrator is intentionally subject-aware; the
    # invariant scopes to engines/ and domain/. See plan-deviations PR-18.
]
# (test asserts: no transitive import from any SOLVER_MODULE into FORBIDDEN_FROM_SOLVER.)

# Guard 2: llm_core never imports physics.
FORBIDDEN_FROM_LLM_CORE = {"prototype_v3.subject_modules.physics"}
LLM_CORE_MODULES = [
    "prototype_v3.llm_core.llm_adapter",
    "prototype_v3.llm_core.openai_adapter",
    "prototype_v3.llm_core.anthropic_adapter",
    # `llm_core.correction_store` deleted in PR-C2 (Decision 0.D Option b).
]

# Guard 3: solve-path teacher modules never import scenario.py or the student-side stubs.
FORBIDDEN_FROM_TEACHER_HOTPATH = {
    "prototype_v3.subject_modules.physics.domain.scenario",
    "prototype_v3.subject_modules.physics.engine.rule_selector",
    "prototype_v3.subject_modules.physics.engine.target_resolution",
}
TEACHER_HOTPATH = [
    "prototype_v3.subject_modules.physics.domain.skill_rules",
    "prototype_v3.subject_modules.physics.domain.core_laws",
    "prototype_v3.subject_modules.physics.domain.dynamics_laws",
    "prototype_v3.subject_modules.physics.domain.inclined_plane_laws",
    "prototype_v3.subject_modules.physics.domain.energy_laws",
    "prototype_v3.subject_modules.physics.domain.structural_laws",
    "prototype_v3.subject_modules.physics.domain.encounter_rules",
    "prototype_v3.subject_modules.physics.domain.interaction_rules",
    "prototype_v3.subject_modules.physics.ingestion.engine.mappers",
    "prototype_v3.subject_modules.physics.ingestion.engine.regime_rule_registry",
    "prototype_v3.subject_modules.physics.ingestion.engine.scoped_quantity_builder",
    "prototype_v3.subject_modules.physics.ingestion.application.use_cases.ingest_statement",
]
```

Implementation: a tiny AST walker collects `import …` and `from … import …` statements transitively from each entry point, and asserts no overlap with the forbidden set. ~80 lines, no external deps.

**Why these three guards specifically**:
- Guard 1 protects design goal #1 (multi-subject). A future math module would fail to load if `path_discovery` had silently grown a physics import.
- Guard 2 protects `llm_core` reusability for non-physics subjects.
- Guard 3 protects the v2 → v3 fix from regressing — `scenario.py` is the source of the registry-coupling that v3 deliberately removed; `rule_selector.py` / `target_resolution.py` carry student-side state that doesn't exist yet in v3 and would corrupt the teacher pipeline if linked.

### `tests/architecture/test_trig_imports.py`

Forbids direct `math.sin` / `math.cos` / `math.tan` / `math.asin` / `math.acos` / `math.atan` / `math.atan2` imports inside `subject_modules/physics/domain/`. Every angle-using rule must go through `physics/domain/_trig.py` (see IBD-3). One AST scan, ~20 lines.

### `tests/architecture/test_rule_kwargs_contract.py`

Asserts that every `RuleVariant` in the global rule library either (a) declares non-empty `input_names` matching `len(needs)` exactly, or (b) declares empty `input_names` and is in the explicit allowlist of multi-body rule generators (currently only `interaction_rules.py:composite_system_newton_rules`). Catches the late-binding closure-capture bug pattern documented in `interaction_rules.py` before it reaches runtime.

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
v2's version hardcoded `"p0"` as the start phase internally. The decomposition rules are now part of `projectile_launch_decomposition_rules(launch_phase, body)`, called parametrically from `all_physics_rules` using `phase_ids[0]` — and only when the first segment's rule families include `kinematics.projectile_launch_decomposition`.

**Why `HORIZ_LAUNCH` and `FREE_FALL_DROP` are not in `PhysicsEvent`:**
Both v2 events produced the **same** constraint (`vy_launch_phase = 0`) — they were functionally identical and added nothing the BFS could not already derive from `ParsedExercise.known`. An initial-condition marker is not an *observable physical event*; it is a quantity assignment dressed up as a regime tag. v3 moves these to direct `known` emission: a body released from rest emits `vx|<launch_phase>|b1 = 0` AND `vy|<launch_phase>|b1 = 0`; a body launched horizontally with speed `v₀` emits `vy = 0` and `vx = v₀`. The LLM has full visibility of which axes are zero at launch from the surface text — there is no information loss. `PhysicsEvent` is now a tighter abstraction: only events that name an observable moment with a constraint the BFS would otherwise miss (`APEX`: `vy=0` mid-trajectory; `SAME_LEVEL`: `dy_total=0`; `GROUND_IMPACT`: `y=0` plus signed-`vy` fallback). This makes the enum's semantic content honest and removes a redundancy the user identified during fixture authoring (see `tests/fixtures/acceptance/NOTES.md::D-3`). Discovery date: while authoring `free_fall_simple`.

---

## Open Questions

### OQ-1: Sign of `vy` at impact — RESOLVED

`inverse_magnitude_vy` rules exist only inside `projectile_launch_decomposition_rules` (launch phase only). At all other phases, `vy` is derived through the kinematic chain which is inherently signed. `GROUND_IMPACT` provides a signed fallback rule (`vy = -sqrt(vm²-vx²)`) only when the kinematic chain is unavailable.

### OQ-2: Multi-body events — RESOLVED

Multi-body constraints are not `PhysicsEvent`. They are expressed via `InteractionSpec` in `ParsedExercise.interactions` (LLM output), which the mapper converts to `RelationSpec` objects in `ParsedExercise.relations`. `PhysicsEvent` remains strictly single-body.

**Collision physics is explicitly out of scope for v3.0** (decision recorded here, surfaced operationally in CD-5, the cross-body limitations table, the mapper, and Stage 3). `interaction_type="collision"` is still a valid emission from the LLM — genuine collision exercises (κρούση) must be detectable by the system — but the mapper produces no relations from it, Stage 3 emits the `collision_out_of_scope_v3` warning code, and the resulting `outcome_code="needs_review"` surfaces the exercise to the teacher UI with a clear "cannot solve in v3.0" message. The exercise is **not** rejected — the BFS still runs and may find partial paths through whatever non-collision physics is reachable — but the teacher is told to either rewrite the statement as a non-collision encounter or hold the exercise until v3.x ships collision laws (`p` momentum quantity, momentum-conservation rule across the collision phase pair, elastic/inelastic variants gated by tags).

### OQ-3: `correction_store` key granularity — RESOLVED

Key: `(frozenset(all_regime_tags), tuple(sorted(len(t.phases) for t in body_timelines)), frozenset(all_phase_events))`. Fallback to `frozenset(all_regime_tags)` only if no exact match.

### OQ-5: `exercise/domain/` scope for multi-subject — RESOLVED

Each subject is fully self-contained. `ParsedExercise` and all supporting types moved to `physics/domain/parsed_exercise.py`. The `exercise/` top-level package is removed. A future math module defines its own data model in `math/domain/` with full freedom to express its structure differently. No shared exercise abstraction layer.

### OQ-4: Two-step LLM calling — RESOLVED

The LLM is called **once per exercise**, by the teacher at upload time. The result is stored permanently in the database. Latency and cost are irrelevant — quality is the only criterion.

Decision: **two-step calling** (a). CoT call first (free-form reasoning), then structured extraction call with `response_format=ParsedExercise`. Maximum extraction quality at negligible one-time cost.

---

## Implementation-Blocking Decisions

### IBD-1: `QuantityRef.render()` format and parsing — RESOLVED

**Problem**: v2's `render()` used `_` as separator everywhere. With semantic phase names like `"launch_0"`, `"contact_start_1"`, and indexed force names like `"th_F1"`, round-trip parsing (render string → QuantityRef) is ambiguous. Example: `"th_F1_launch_0_b1"` — where does the name end and the phase begin?

**Decision**: Change separator to `|` in `render()`.

```
# global
"g"

# body_constant
"m|b1"

# state
"vx|launch_0|b1"
"th_F1|launch_0|b1"

# segment
"dx|launch_0|impact_2|b1"
"fx1|contact_start_1|ground_2|b1"
```

**Parsing**: see `QuantityRef.from_render` in RQ-1 for the canonical implementation. It is the only inverse-parser in the system — no parallel `parse_quantity_ref` function exists. The RQ-1 version **validates the `b` prefix on the body segment** before calling `int(...)` on it, which this doc previously elided; the earlier draft here could raise `ValueError` inside `int("badphase"[1:])` instead of a clean `InvariantViolation` for a malformed 2-part string like `"m|badphase"`. Single source of truth: RQ-1.

`|` never appears in quantity names, phase names, or body suffixes. The format is unambiguous for any future quantity names or phase naming conventions.

This is a breaking change from v2's `_`-separated render format. Acceptable because v3 is a rebuild.

---

### IBD-2: `all_physics_rules()` edge cases — RESOLVED

The v3 `all_physics_rules(exercise, phase_ids, body, segment_rule_families)` function (called from `skill_rules.rules_for_body`) must handle the following cases explicitly:

**Case 1 — Single-phase body (`len(phase_ids) == 1`)**

Valid. Single-phase bodies are **reference/anchor bodies by definition** — a body used only as a positional reference (e.g. `x=0`, `y=0` origin) with no force analysis. `all_physics_rules` returns `()`. `rules_for_body` still calls `infer_event_constraints` which may return constraints for that phase.

**Static bodies with force analysis are not single-phase.** A body in equilibrium where forces are analysed (e.g. find normal force, find weight) always has 2 phases from the LLM — even if time plays no role. The LLM models the analysis interval as a segment:

```
phases=["static_0", "static_1"]
segment_regimes=[{from_phase: "static_0", to_phase: "static_1", tags: ["contact", "no_friction"]}]
```

This gives the segment the necessary `contact` / `no_friction` tags so that `weight_magnitude_laws`, `newton_axis_laws`, and `friction_scalar_laws` fire correctly. The `dt` quantity for this segment is simply never referenced — it is generated as a rule but the BFS never needs it to reach the goal.

The distinction is enforced at the prompt level, not the validator (see `prompt_builder.py` spec).

**Case 2 — Cross-segment spanning rules**

Two categories:

- **Consecutive-only**: kinematic rules (`kinematics_1d_const_accel_core_laws`, `kinematics_1d_uniform_core_laws`, `inclined_kinematics_const_accel_laws`, `inclined_kinematics_uniform_laws`, `projectile_vertical_motion_laws`, `projectile_horizontal_motion_laws`). Generated only for `(phase_ids[i], phase_ids[i+1])` pairs. Reason: these laws hold between adjacent states; applying them across a regime change is physically wrong.

- **All-pairs spanning**: `energy.mechanical_conservation` and `structural_segment_composition_rules`. `structural_segment_composition_rules` is generated for all `(phase_ids[i], phase_ids[j])` pairs where `j > i` (displacement composition is always valid across multiple segments). `energy.mechanical_conservation` uses a **restricted** all-pairs form: pairs `(phase_ids[i], phase_ids[j])` are emitted only when every intermediate segment `(phase_ids[k], phase_ids[k+1])` for `i ≤ k < j` is a *conservative segment* — i.e. it carries `no_friction` (or `free_flight`) **and** has no external-force indices in `_segment_force_indices`. This lets a student apply energy conservation from launch directly to impact through an apex in a conservative free-flight exercise, but blocks the rule from spanning a rough-surface segment where mechanical energy is actually dissipated. The full scan pseudocode lives in `energy_laws.py` under "`energy.mechanical_conservation`". The other energy families have their own spanning discipline, documented there:
  - `energy.kinetic_definition`, `energy.gravitational_pe_definition`, `energy.mechanical_definition` — **per-state** (one rule set per phase id, no spanning).
  - `energy.work_energy_theorem`, `energy.work_gravity`, `energy.work_friction_{flat,inclined}`, `energy.work_external_force_{flat,inclined}`, `energy.work_net_sum` — **per-segment** (one rule set per consecutive pair `(phase_ids[i], phase_ids[i+1])`, never spanning).

**Case 3 — `constant_acceleration_shared` linking rule (per-frame grouping)**

The cross-segment acceleration linking rule is generated when **at least two** of a body's segments carry the `constant_acceleration_shared` tag **within the same axis frame**. The v2 design took the first shared-accel segment's frame and used it globally for all shared-accel segments, which produced wrong rules when a body transitions between flat and inclined frames mid-exercise. v3 fixes this by grouping shared-accel segments by frame independently and emitting linking rules only within each frame's group. Implementation:

```python
shared_accel_segs = [
    (phase_ids[i], phase_ids[i+1])
    for i in range(len(phase_ids) - 1)
    if "constant_acceleration_shared" in segment_rule_families.get(
        (phase_ids[i], phase_ids[i+1]), set()
    )
]

# Partition shared-accel segments by frame: inclined (slope-aligned) vs flat (x-axis).
inclined_shared = [
    seg for seg in shared_accel_segs
    if "inclined_plane.kinematics_const_accel" in segment_rule_families.get(seg, set())
]
flat_shared = [
    seg for seg in shared_accel_segs
    if seg not in inclined_shared
]

# Emit linking rules only when ≥2 segments share a tag within the same frame.
# Each frame's group is linked independently — no cross-frame linking is produced.
if len(flat_shared) >= 2:
    rules += constant_segment_quantity_linking_rules(
        "ax", "kinematics.constant_acceleration_link_x",
        flat_shared, body,
    )
if len(inclined_shared) >= 2:
    rules += constant_segment_quantity_linking_rules(
        "as", "kinematics.constant_acceleration_link_s",
        inclined_shared, body,
    )
```

`constant_segment_quantity_linking_rules(qty_name, family_name, segments, body)` takes a list of `(start, end)` pairs and emits equality rules `qty[seg_i] = qty[seg_j]` (plus reverses) for every pair within the supplied list. Segments outside the list are never linked.

**Key properties of this per-frame design:**

1. **No frame confusion.** If segment `(p0, p1)` is flat and `(p1, p2)` is inclined and both carry `constant_acceleration_shared`, each group has only 1 member → **no linking rule is produced**. This is correct: `ax[flat]` and `as[inclined]` are quantities in different axis frames and cannot be equated without a trigonometric conversion (which would require a separate rule involving the incline angle — out of scope for v3.0).
2. **Single-segment tag is a no-op.** If only segment `(p1, p2)` has the tag, no linking rule is produced (nothing to link to). `constant_acceleration_shared` is relational by definition — it declares that ≥2 segments share the same acceleration.
3. **Tag independence is preserved.** A body that accelerates in one flat segment and decelerates in another has different `ax` values per segment → both segments get `constant_acceleration` individually, but neither gets `constant_acceleration_shared`. The tag is extracted directly from the statement (e.g. "η επιτάχυνση παραμένει σταθερή"), never inferred from the physics. This is enforced at the prompt level (see `prompt_builder.py` spec).
4. **Multi-flat, multi-inclined case.** If segments `(p0,p1)` and `(p1,p2)` are both flat+shared and `(p2,p3)` and `(p3,p4)` are both inclined+shared, two independent linking rule sets are emitted: `ax[p0→p1] = ax[p1→p2]` and `as[p2→p3] = as[p3→p4]`. The flat and inclined groups never cross-link.

**Cross-frame shared acceleration (deferred)**: Linking `ax[flat] ↔ as[inclined]` requires trigonometric mediation (`as = ax · cos(phi) + g · sin(phi) · …`) and is not in scope for v3.0. If an exercise genuinely needs this, the LLM must emit the shared acceleration on only one of the two frames (typically the flat pre-incline segment with a separate inclined kinematic rule chain), or a future `cross_frame_acceleration_rules` generator will be added.

**Case 4 — Empty `segment_regimes` with multiple phases**

If `timeline.phases` has ≥ 2 entries but `timeline.segment_regimes` is empty, this is a **`ValidationError`** in `ParsedExercise.validate_structure`. A body with multiple phases must declare at least one regime segment. Rationale: a timeline with phases but no regimes is an LLM extraction failure — it means the model identified checkpoints but forgot to describe the motion between them. Fail fast at validation rather than silently generating zero rules.

---

### IBD-3: Angle units convention — RESOLVED

**Problem**: angles appear in three different roles (`th` projectile velocity angle, `th_F<i>` external-force angle, `phi` incline angle) and in many trig formulas (`gs = g·sin(phi)`, `fxi = Fi·cos(th_Fi)`, `phi = atan(gs/gn)`). Python's `math.sin`/`math.cos`/`math.tan` accept radians; `math.asin`/`math.acos`/`math.atan` return radians. The Greek high-school convention — and what the LLM produces from statements like «γωνία 30°» — is degrees. Without a single explicit decision, individual rule authors can disagree on whether the value stored in `known` is radians or degrees, silently producing wrong numbers.

**Decision**: **Degrees at the data boundary, radians inside `compute_fn`.**

- The LLM emits angles in degrees. `scoped_quantity_builder.py` does not transform — `known["phi|p0|p1|b1"] = 30.0` means 30 degrees.
- `quantities.py` documents (in module docstring + per-quantity helper) that all angle quantities (`th`, `th_F<i>`, `phi`, plus `an_perp` if it acquires units later) are **stored and exchanged in degrees**. The unit is not encoded in the type (would over-engineer a single-unit system); it is a documented contract enforced by code review.
- All `compute_fn` implementations call `math.radians(value)` before passing to `math.sin/cos/tan`, and call `math.degrees(...)` on `math.asin/acos/atan` outputs. This is enforced by a single helper module so that no rule generator imports `math.sin` directly.

**`physics/domain/_trig.py`** — single source of trig with degree contracts:

```python
import math

def sin_deg(x_deg: float) -> float:
    return math.sin(math.radians(x_deg))

def cos_deg(x_deg: float) -> float:
    return math.cos(math.radians(x_deg))

def tan_deg(x_deg: float) -> float:
    return math.tan(math.radians(x_deg))

def asin_deg(x: float) -> float:
    return math.degrees(math.asin(x))

def acos_deg(x: float) -> float:
    return math.degrees(math.acos(x))

def atan_deg(x: float) -> float:
    return math.degrees(math.atan(x))

def atan2_deg(y: float, x: float) -> float:
    return math.degrees(math.atan2(y, x))
```

Every rule generator that needs trig imports from `_trig.py`. Direct `math.sin/cos/...` calls inside `physics/domain/` are forbidden — enforced by a CI lint rule (`tests/architecture/test_trig_imports.py`).

**Boundary safety**: at the rendering layer (PathTree → human-readable), angle values are displayed with a `°` suffix to match LLM/student convention. No conversion is performed — values flow through unchanged.

**Why not radians-throughout**: the LLM and the student both think in degrees. Storing radians would require a degrees↔radians conversion at both LLM ingestion (incoming) and PathTree rendering (outgoing), with two more places where the conversion can be forgotten. Storing degrees pushes the conversion to the single place that absolutely must do it (numeric trig), which is also the place that already imports math anyway.

**Scope of the contract**: applies to every angle quantity in `quantities.py`. If a future quantity (e.g. `omega` angular velocity) needs different units (rad/s for angular velocity is more natural), it is documented at that quantity's helper and gets its own `_trig.py` companion. The general principle: each quantity declares its unit at definition time; conversions live in named helpers, never inline.

---

### IBD-4: Numeric tolerance policy — RESOLVED

**Problem**: floating-point comparisons appear in three load-bearing places: (1) fixture assertions (`expected_goal_value` comparison in `tests/fixtures/acceptance/*/expected_paths.json`), (2) the future matcher's `student.expected_value ≈ S.produced_value` check (RQ-6), and (3) any future "is this state already known?" guard. Without a single decision, each call site picks its own tolerance and they will drift. The Greek-curriculum value range spans ~`1e-3` (small masses, μs, fractions) to ~`1e6` (kinetic energies of macro objects in J), and several legitimate goals pass through `0` (`vy` at apex, `vs` at instantaneous rest). No single absolute *or* single relative tolerance handles this range correctly.

**Decision**: **Hybrid tolerance via `math.isclose`** with system-wide defaults `rel_tol=1e-6`, `abs_tol=1e-9`. Encoded once in `shared_kernel/domain/numeric.py`:

```python
import math

# Single source of truth for "are these two scalar quantities equal?"
QUANTITY_REL_TOL = 1e-6
QUANTITY_ABS_TOL = 1e-9

def quantities_equal(a: float, b: float) -> bool:
    """Hybrid tolerance: relative for large values, absolute for zero-crossing.
    Used by fixture assertions and future matcher value comparison."""
    return math.isclose(a, b, rel_tol=QUANTITY_REL_TOL, abs_tol=QUANTITY_ABS_TOL)
```

**Where it applies**:
- **Fixture assertions** (`tests/fixtures/acceptance/`): replaces the per-fixture `tolerance: 0.001` field. The `expected_paths.json` schema drops the `tolerance` field; the assertion uses `quantities_equal(actual, expected)` unconditionally.
- **Future matcher** (v3.x): `S.produced_value ≈ student.expected_value` resolves to `quantities_equal(S.produced_value, student.expected_value)`.
- **Anywhere else** that compares two `produced_value` floats for equality.

**Where it does NOT apply**:
- **`_derivation_fingerprint`**: stays variant-id-set-based; never compares floats.
- **`SolverState.has(goal)`**: dictionary `in` check; the goal QuantityRef either is or isn't a key.
- **`is_finite_number(x)`**: NaN/Inf rejection only — orthogonal concern.

**Why the chosen defaults**: `rel_tol=1e-6` keeps a 7-digit physics answer agreeing to its first 6 significant figures (sufficient against unit mismatches and sign-convention bugs which always show up in the most-significant digit). `abs_tol=1e-9` lets a `vy=0` apex value match `vy=1e-12` (numerical-noise zero) without forcing every-rule-author to think about scale. Both are tight enough that real physics divergence (a wrong formula gives ≥ 0.1% relative error) is caught immediately.

**Cross-references**:
- `numeric.py` lives in `shared_kernel/domain/` (subject-agnostic — math, not physics). Implemented in PR-03 (already adds `is_finite_number` there).
- The fixture-schema simplification (drop `tolerance` field) is a PR-24 concern — `tests/fixtures/acceptance/*/expected_paths.json` regenerated without the field, fixture-loader updated.
- The matcher contract (§"Teacher → Matcher Contract") references this section as the source of truth for `≈`.

---

## Open Decisions

### OD-1: `dy` naming in inclined plane — RESOLVED

`dy` retains its standard meaning throughout the system: **vertical displacement** (segment quantity, standard axes). There is no conflict: the inclined frame introduces `ds` (displacement along slope) as the kinematic displacement quantity, and `dy` is the geometric bridge to the vertical axis. The "perpendicular y" of the inclined frame is never a named quantity in this system — a body on the surface has zero perpendicular displacement by definition, so no rule ever produces or consumes it.

### OD-2: x-axis sign convention for inclined plane — RESOLVED

**Positive = down the incline** (fixed convention). A body sliding down has positive `vs`, `as`, `ds`. This matches student intuition for the majority of exercises (sliding down = positive motion). `gs = g·sin(phi)` is always positive. Friction opposes motion: for downward sliding, `fs_friction = -f` → `fns = gs - f` → `as = fns/m > 0`; for upward sliding, `fs_friction = +f` → `fns = gs + f` → `as = fns/m > 0` (deceleration in the upward direction). The convention is stated once in the prompt and applied consistently.

---

## Open Decisions (new)

### OD-3: Newton's 2nd law along the inclined slope — RESOLVED

**Decision**: Option (a) — introduce `fns` and `fnn` as dedicated net-force quantities, mirroring the flat-surface `fnx`/`fny` system. Friction direction is encoded via motion-direction tags (`sliding_down`, `sliding_up`) extracted by the LLM, not inferred at solve time.

**What was introduced:**

- `fns` (segment quantity) — net force along the slope. Analogous to `fnx`. Used in `inclined_plane.newton_slope` and `inclined_plane.slope_force_sum`.
- `fnn` (segment quantity) — net force perpendicular to slope. Analogous to `fny`. Used in `inclined_plane.perp_force_sum`, `inclined_plane.perp_equilibrium`, and `inclined_plane.newton_perp`.
- `fs_friction` (segment quantity, signed) — friction's slope-axis component. Sign determined by motion-direction tag:
  - `sliding_down` tag → `fs_friction = -f` (friction acts up the slope, opposing downward motion)
  - `sliding_up` tag → `fs_friction = +f` (friction acts down the slope, opposing upward motion)

**Rule families added:**

```
inclined_plane.newton_slope:      fns = m·as  (+ inverses)
inclined_plane.slope_force_sum:   fns = gs [+ fs_friction] + fs1 + ...  (fs_friction included only when sliding_down or sliding_up tag present)
inclined_plane.fs_friction_down:  fs_friction = -f  (+ inverse)       [gated by sliding_down tag]
inclined_plane.fs_friction_up:    fs_friction = +f  (+ inverse)       [gated by sliding_up tag]
inclined_plane.perp_force_sum:    fnn = gn - n + fn1 + ...             (replaces n = m·gn shortcut)
inclined_plane.perp_equilibrium:  fnn = 0                             (body stays on surface)
inclined_plane.newton_perp:       fnn = m·an_perp  (+ inverses)
```

**Friction ambiguity resolved** by LLM extraction: the LLM reads the problem statement and outputs `sliding_down` or `sliding_up` as a regime tag on the segment. These are mutually exclusive. When neither is present (e.g. `no_friction` segment), `fs_friction` is absent from `slope_force_sum` and irrelevant.

**Normal force derivation**: `n = m·gn` shortcut removed. The solver now derives `n` naturally from `fnn = 0` (perp equilibrium) + `fnn = gn - n + external_perp` (perp force sum). This generalises correctly when external vertical forces are present.

**Flat surface analogue — resolved in parallel**: The same perp-axis pattern is applied to flat surfaces via `flat.fy_force_sum` + `flat.fy_equilibrium` + `flat.newton_y` families (`dynamics_laws.py`). These replace the v2 shortcut `n = w` which lived in `checkpoint_constraints.py:horizontal_rough_surface_constraints` — not `weight_y_laws`, which is physically correct and carried over unchanged. See RQ-4 for the full resolution.

**`sliding_down` and `sliding_up` added to `KNOWN_REGIME_TAGS` and `TAG_RULE_EFFECTS`** (see `regime_rule_registry.py` section).

---

### OD-4: `correction_store.py` module placement — REVISED 2026-05-06 (Decision 0.D)

**Original v3.0 decision**: split into a generic store in `llm_core/` and a physics-specific wrapper in `physics/ingestion/`.

**Revised decision (Decision 0.D Option b sealed 2026-05-06, shipped PR-C2)**: collapse the split. Generic `llm_core/correction_store.py` was DELETED. The `physics/ingestion/correction_store.py` was always standalone (didn't import the generic) — the wrapper was YAGNI for v3.0.

**Rationale for revision**: the generic store had a single concrete consumer that didn't actually use it as a backend. The «reusable for a future math module» argument never materialized — and if it does in v3.x, the right move is to fork the working physics implementation rather than reintroduce a single-consumer abstraction. See `reviews/spot-checks/2026-05-05-correction-store-disposition.md` for the full disposition spec.

**v3.0 reality**: `physics/ingestion/correction_store.py` is the canonical correction store. It defines `CorrectionExample` + `PhysicsCorrectionStore` + JSON persistence + auto-harvest hooks — all in one module, no llm_core dependency.

---

### OD-5: Inclined kinematics gating — RESOLVED

**Decision**: Option (a) — inclined kinematics gated by `constant_acceleration` / `uniform_velocity` tags, not by `inclined_plane`.

- `constant_acceleration` tag includes `inclined_plane.kinematics_const_accel`. On flat segments `as`/`ds` are absent so the rule never fires — natural gating.
- `uniform_velocity` tag includes `inclined_plane.kinematics_uniform`. Same natural gating.
- `inclined_plane` tag includes neither kinematic family directly.

**For exercises that don't state motion type**: LLM outputs `constant_acceleration` (safe default). If force analysis gives `as = 0`, const_accel rules produce `vs_end = vs_start + 0·dt = vs_start` — numerically identical to uniform. No dynamic rule switching needed; the superset handles both cases.

---

### OD-6: External force decomposition to slope frame — RESOLVED

**Decision**: Option (a) — add `inclined_frame_force_decomposition_rules(i, start, end, body)`.

Greek high school does include exercises with horizontal forces on inclined bodies. The rules are added, gated dynamically by force index presence (same as `force_decomposition_rules`). See `inclined_plane_laws.py` spec for full detail.

**Chain**: `F1`, `th_F1` → `force_decomposition_rules` → `fx1`, `fy1` → `inclined_frame_force_decomposition_rules` → `fs1`, `fn1` → enter `slope_force_sum` / `perp_force_sum`.

---

## Open Questions (Review Findings)

The following open questions were identified during a systematic review comparing v2's implementation against v3's architecture spec. They must be resolved before implementation begins.

### RQ-1: `QuantityRef.render()` separator and inverse parsing — RESOLVED

**Decision**: `|` is the v3 separator (breaking change from v2's `_`). Required because semantic phase names contain `_` (e.g. `contact_start_1`), making `_`-separated render strings ambiguous to parse.

**Render format**:
- Global: `name` (e.g. `g`)
- Body constant: `name|b{body}` (e.g. `m|b1`)
- State: `name|phase|b{body}` (e.g. `vx|launch_0|b1`)
- Segment: `name|phase|end_phase|b{body}` (e.g. `dx|launch_0|impact_2|b1`)

The `b` prefix on the body field disambiguates it from phase names.

**Inverse parsing**: `QuantityRef` gains a classmethod:

```python
@classmethod
def from_render(cls, s: str) -> "QuantityRef":
    parts = s.split("|")
    if len(parts) == 1:                        # global
        return cls(name=parts[0])
    if len(parts) == 2 and parts[1].startswith("b"):  # body constant
        return cls(name=parts[0], body=int(parts[1][1:]))
    if len(parts) == 3 and parts[2].startswith("b"):  # state
        return cls(name=parts[0], phase=parts[1], body=int(parts[2][1:]))
    if len(parts) == 4 and parts[3].startswith("b"):  # segment
        return cls(name=parts[0], phase=parts[1], end_phase=parts[2], body=int(parts[3][1:]))
    raise InvariantViolation(f"Cannot parse render string: {s!r}")
```

This lives on `QuantityRef` itself (in `shared_kernel/domain/quantity_ref.py`) — it is the inverse of `render()` and has no subject-specific knowledge.

---

### RQ-2: BFS engine input contract — RESOLVED

**Decision**: The v3 BFS accepts raw primitives, not an exercise object:

```python
def discover_paths(
    initial_state: SolverState,
    goal: QuantityRef,
    rules: tuple[RuleVariant, ...],
    config: DiscoveryConfig | None = None,
) -> PathTree:
```

This makes it fully subject-agnostic. The caller (`generate_path_trees` use case) handles `ParsedExercise` → primitives conversion, calling `discover_paths` once per `GoalSpec` in `exercise.goals`.

The `active_rule_families` filter inside the BFS loop is **removed**. In v3, rules are pre-filtered per-segment by `all_rules_for_exercise()` before being passed to the BFS. The BFS runs every rule it receives — no family check needed.

**Output shape (post-PR-13c)**: Each `Path` returned in the `PathTree` carries a `PathDAG` (built eagerly inside `Path.from_steps`) describing the rule-level partial order, contributing-vs-orphan classification, and initial-input set. The DAG is the canonical interface to the future student-side matcher (Layer 4-5) — every distinct rule subset reaching the goal is preserved as a separate `Path` so the matcher can distinguish *valid-but-redundant* student steps from *invalid* ones. Path semantics («exhaustive enumeration of distinct rule subsets that derive the goal») are unchanged from v2 — only the dedup is now eager (PR-13c) and the DAG metadata is added.

---

### RQ-3: `ParsedExercise` → `SolverState` conversion — RESOLVED

**Decision**: Standalone helper function inside the `generate_path_trees` use case (or a small helper module next to it). Not a method on `ParsedExercise` (that would couple physics to shared_kernel). The conversion happens in two layers — a shared base state built once per exercise, then per-goal augmentation with `extra_known`.

```python
def _build_initial_state(known: dict[str, float]) -> SolverState:
    """Build the SHARED base state from exercise.known. Called once per exercise."""
    quantities = {
        QuantityRef.from_render(key): value
        for key, value in known.items()
    }
    return SolverState(quantities=quantities)

# Per-goal augmentation lives on SolverState directly:
#   goal_state = base_state.merge(goal.extra_known)
# where SolverState.merge(extras: dict[str, float]) -> SolverState constructs a new
# SolverState with extras layered on top of the existing quantities (extras override
# on key collision — Stage 2 emits goal_extra_known_overrides_known if a collision
# is found, but the override is intentional behaviour for parameter-variation
# sub-questions).
```

Depends on `QuantityRef.from_render()` (resolved in RQ-1) and on `SolverState.merge()` (a thin overlay method on the shared-kernel value object).

---

### RQ-4: Flat-surface normal force shortcut — RESOLVED

**Attribution correction**: The shortcut is **not** in `weight_y_laws`. v2's `weight_y_laws` (`dynamics_laws.py:84-113`) correctly produces `wy = -m·g` — this is physically sound (weight's y-component is always `-mg` with +y up). Similarly `weight_magnitude_laws` (`w = m·g`) and `friction_scalar_laws` (`f = μ·n` + inverses) are all correct.

The actual shortcut lives in v2's `checkpoint_constraints.py:163-222` in the function `horizontal_rough_surface_constraints`, under two families:
- `rough_surface.constraint_normal_horizontal` — hardcodes `n = w` (and the inverse `w = n`).
- `rough_surface.constraint_horizontal_net_force` — hardcodes `fnx = fx − f` (and permutations).

Both are physically wrong in the general case:
- `n = w` is wrong whenever an external vertical force acts on the body (rope pulling upward, hand pushing down at angle, body stacked on top).
- `fnx = fx − f` assumes friction is always subtracted, which silently bakes in the convention "body moves in +x direction". A body moving in −x direction has friction acting in +x, so the correct expression is `fnx = fx + f`. v2 had no way to distinguish the two and gave wrong answers for the second case.

**Resolution**: Both families are removed from v3. The replacement mirrors the inclined-plane slope/perp-axis pattern exactly (see OD-3 — same design, different frame):

**Vertical axis** — replaces `n = w` shortcut. Analogous to `inclined_plane.perp_force_sum` + `inclined_plane.perp_equilibrium` + `inclined_plane.newton_perp`:

- `flat.fy_force_sum`: `fny = n − w + fy1 + fy2 + ...` (signed y-components, +y up; dynamic over external force indices)
- `flat.fy_equilibrium`: `fny = 0` (zero-argument rule, active when body rests on horizontal surface and has no vertical acceleration)
- `flat.newton_y` (optional): `fny = m·ay` for future scenarios with vertical motion off the surface

The solver derives `n` naturally from equilibrium + force sum, with correct physics in all cases.

**Horizontal axis** — replaces `fnx = fx − f` shortcut. Analogous to `inclined_plane.slope_force_sum` + `inclined_plane.fs_friction_down` / `inclined_plane.fs_friction_up`:

- A new signed segment quantity `fx_friction` is introduced (friction's x-axis component).
- Two new rule families, gated by new regime tags extracted by the LLM:
  - `flat.fx_friction_moving_right` (tag: `moving_right`) → `fx_friction = −f`
  - `flat.fx_friction_moving_left`  (tag: `moving_left`)  → `fx_friction = +f`
- `collinear_force_sum_rules` is extended to take a `has_friction` parameter. When true, it adds `fx_friction` as an additional signed term to its x-axis sum: `fnx = fx_friction + fx1 + fx2 + ...`

The direction of motion is no longer hidden — it is explicitly extracted by the LLM and emitted as a tag, exactly as `sliding_down` / `sliding_up` are extracted for inclined segments. The two tags are mutually exclusive per segment and only meaningful together with `rough_surface`.

**Sign convention**:
- Vertical: external `fyi` components are **signed** (produced by `force_decomposition_rules` as `fyi = Fi·sin(th_Fi)`), consistent with `wy` and with the inclined perp-axis convention.
- Horizontal: `fx_friction` is **signed**, set by the motion-direction tag. `fnx` and `fxi` are world-frame as in v2 (they have to be — they are shared across bodies for cross-body `same_x` relations in encounter exercises).

**Why the x-axis cannot just flip its own sign convention per body.** On an inclined surface, the slope-frame quantities (`vs`, `as`, `ds`) are **per-body-local** — each body has its own slope, so "positive = down the slope" (OD-2) is a body-local choice that does not conflict with anything. On a flat surface, `vx`, `ax`, `fnx`, `dx` are **world-frame** — they are shared across all bodies so that `same_x` relations work for two bodies moving in opposite directions (the canonical encounter exercise). Therefore the friction sign cannot be absorbed into the frame; it has to come from the body's motion direction, which is what `moving_right` / `moving_left` encode.

**Impact on simple exercises** (horizontal push on rough floor, body moving right, no vertical external forces): zero numerical change. The BFS finds `n = w` through `weight_magnitude → flat_fy_force_sum → flat_fy_equilibrium → solve for n` and the x-axis balance through `friction_scalar → flat_fx_friction_moving_right → collinear_force_sum_rules`. Same answer, a few extra node expansions.

**Impact on exercises with vertical external forces** (applied force at angle on rough surface — already supported via `force_decomposition_rules`): solver now gives the physically correct `n = w − Σ fyi`, not `n = w`.

**Impact on exercises where the body moves in −x**: solver now gives the physically correct `fnx = fx1 + fx2 + ... + f` (friction contribution has the opposite sign), whereas v2's `fnx = fx − f` would have given a wrong answer.

**Implementation details**:
- See `dynamics_laws.py` sections "Flat-surface y-axis force balance" and "Flat-surface x-axis friction" for the rule specs (`flat_fy_force_sum_rules`, `flat_fy_equilibrium_rules`, `flat_newton_y_rules`, `flat_fx_friction_moving_right_rules`, `flat_fx_friction_moving_left_rules`), and the extended `collinear_force_sum_rules(force_indices, start, end, body, has_friction)` signature.
- See `regime_rule_registry.py` section for the `contact` tag extension, the `rough_surface` tag slim-down, and the new `moving_right` / `moving_left` tag definitions.
- `horizontal_rough_surface_constraints` is **not ported** to v3 (already deleted along with all of `checkpoint_constraints.py`).
- **Cross-reference**: the design is identical to OD-3 (inclined plane Newton's 2nd law). Both resolutions are the same pattern applied in different frames — a net-force quantity (`fnx`/`fny` on flat, `fns`/`fnn` on slope) built by a dynamic force-sum rule, closed by an equilibrium rule, with friction entering as a signed term gated by a motion-direction tag.

---

### RQ-5: Energy laws specification — RESOLVED

**Decision**: rewrite from scratch as a dedicated module `physics/domain/energy_laws.py`. v2's single `projectile_gravity_energy_laws` function (one monolithic family `energy.gravity_conservation` with 2 variants, formula `½·m·vm_start² + m·g·y_start = ½·m·vm_end² + m·g·y_end`) is discarded. v3 decomposes mechanical energy into first-class quantities and introduces **work** (έργο) as a concept. The full specification lives in the `energy_laws.py` section of this document — the summary below records the design decisions and answers the sub-questions.

**Design principle**: atomic decomposition, no shortcuts. The BFS explores energy reasoning by chaining atomic rules — `Ek`, `Ug`, `Em`, `W_gravity`, `W_friction`, `W_Fi`, `W_net` are all first-class state/segment quantities. There is no direct `Ek = ½·m·vy²` shortcut for free-fall; the chain `Ek → vm (via definition) → vy (via the existing vm² = vx² + vy² decomposition)` uses the bridge rules already present in `core_laws.py` (**Option A**). On inclined segments the symmetric chain `Ek → vm → vs` closes through the bridge family `inclined_plane.velocity_magnitude_definition` (forward `vm = sqrt(vs²)`) plus the motion-direction-gated inverse families `inclined_plane.velocity_sign_down` (`vs = +vm`) / `inclined_plane.velocity_sign_up` (`vs = −vm`). See `inclined_plane_laws.py` → "velocity_magnitude_rules" subsection. Without this bridge, inclined-plane energy exercises would be unreachable by the BFS.

**Sub-questions answered:**

(a) **Not carried over as-is** — decomposed. `Ek`, `Ug`, `Em` become state quantities; `W_gravity`, `W_friction`, `W_Fi`, `W_net` become segment quantities. The definitions (`Ek = ½·m·vm²`, `Ug = m·g·y`, `Em = Ek + Ug`) are unconditional per-state rule families. Mechanical energy conservation `Em_start = Em_end` is emitted only on conservative segment runs (see point (c)).

(b) **Dedicated file** `physics/domain/energy_laws.py` (new). Separating energy from `core_laws.py` is justified by size (11 rule families, ~250 LoC) and by the unique gating logic (conservative-run scan, work-of-friction signed-quantity handling, dynamic external-force work term list).

(c) **Gating** — summary of the resolution (full matrix in `regime_rule_registry.py` section):
- `energy.kinetic_definition`, `energy.gravitational_pe_definition`, `energy.mechanical_definition` — unconditional per state.
- `energy.work_energy_theorem`, `energy.work_gravity`, `energy.work_net_sum`, `energy.work_external_force_{flat,inclined}` — unconditional per segment. (Work-energy theorem is always valid, even on dissipative segments.)
- `energy.work_friction_flat` — on `moving_right` / `moving_left` tags (uses signed `fx_friction · dx`).
- `energy.work_friction_inclined` — on `sliding_down` / `sliding_up` tags (uses signed `fs_friction · ds`).
- `energy.mechanical_conservation` — on `no_friction` or `free_flight` tags, **with two extra guards enforced in `skill_rules.all_physics_rules`**: (i) the segment(s) involved must carry no external forces (`_segment_force_indices` returns empty), (ii) spanning across multiple segments is allowed only when every intermediate segment is conservative under both conditions simultaneously. `constant_acceleration` does NOT unconditionally include conservation — a rough-surface rough-acceleration segment is explicitly dissipative. `inclined_plane` does NOT include it either; conservation on a smooth incline is picked up via the `no_friction` tag that also appears on that same segment. The `inclined_plane` tag's `excludes` list was verified to not drop any `energy.*` family (it only excludes `dynamics.weight_y`, two `flat.*` families, and the two flat-frame `kinematics.{const_accel, uniform}` families).

(d) **Both are in v3 scope**: the full work-energy theorem `W_net = ΔEk` (family `energy.work_energy_theorem`) and the kinetic-energy definition `Ek = ½·m·vm²` (family `energy.kinetic_definition`) are specified. They coexist with mechanical-energy conservation: work-energy always applies, conservation applies only on conservative runs. The BFS has redundant paths (more chains reach the same goal), which is the intended behaviour of the path-discovery solver.

**Cross-checks vs RQ-4 / OD-3** (from PS-1):
- Work of friction uses existing signed quantities (`fx_friction`, `fs_friction`), so sign cancellation is automatic in both motion directions — no absolute values, no direction-specific formulas. Verified against both `moving_right`/`moving_left` and `sliding_down`/`sliding_up` conventions.
- Work of gravity uses `dy` (world-frame vertical displacement), which is a state-delta quantity available on every segment regardless of frame. On inclined segments `dy = ds · sin(φ)` is supplied by `inclined_plane.path_geometry`, so `Ug` and `W_gravity` remain reachable from slope-frame solutions.
- Work of external forces has two families — `energy.work_external_force_flat` (`W_Fi = fxi · dx`, exploits `dy = 0` on flat) and `energy.work_external_force_inclined` (`W_Fi = fsi · ds`, exploits `dn = 0` on inclined). Emitted dynamically per force index, mirroring `collinear_force_sum_rules`.

See `energy_laws.py` section for the full family listing and the conservative-run scan pseudocode.

---

### RQ-6: Student-facing module status labels — RESOLVED

**Decision**: Change all docstrings in `student_input_parser/` and `submission_evaluation/` from `"STATUS: Unchanged from prototype_v2. Import fixes only."` to `"STATUS: Deferred — requires v3-specific redesign. Placeholder only."`.

These modules cannot work with v3's semantic phase names, new quantities (`vs`, `as`, `ds`, `fns`, `fnn`, `phi`), dynamic force indexing (`fx1` not `fx`), and multi-body timelines. They are explicitly out of scope for Phase 1 (teacher side). No architecture work is needed on them until the teacher side is implemented and validated.

---

### RQ-7: `generate_path_trees` use case orchestration — RESOLVED

**Decision**: The `generate_path_trees` use case (renamed from `generate_path_tree` to reflect its dict return) follows this flow:

```python
def generate_path_trees(
    exercise: ParsedExercise,
    config: DiscoveryConfig | None = None,
) -> dict[str, PathTree]:
    rules = all_rules_for_exercise(exercise)          # includes event constraints; computed ONCE, shared across all goals
    base_state = _build_initial_state(exercise.known)  # RQ-3 — shared base state
    trees: dict[str, PathTree] = {}
    for goal in exercise.goals:
        goal_state = base_state.merge(goal.extra_known)         # per-goal additions/overrides
        goal_ref = QuantityRef.from_render(goal.quantity)        # RQ-1, per goal
        trees[goal.id] = discover_paths(goal_state, goal_ref, rules, config)
    return trees
```

**Why one BFS per goal, independent**: see "How does BFS handle multi-goal" section in the Multi-goal exercises subsection above. Linear dependency between goals would be wrong physics-wise (would miss valid alternative paths for sub-questions). Each goal solves from the same shared base state plus its own `extra_known`, with the same shared rule library. No cascading from one goal's answer to the next; each PathTree is self-contained for its goal.

**Shared computation, per-goal exploration**: `all_rules_for_exercise()` and `_build_initial_state()` are computed once. The expensive parts (LLM extraction, rule-set construction) are paid once per exercise. The BFS runs N times — pure Python, milliseconds each.

**Event constraints**: Generated inside `all_rules_for_exercise()` → `rules_for_body()` → `infer_event_constraints()`. They are part of the rules tuple before the BFS sees them. Event constraints are body-scoped, not goal-scoped — they apply to every goal's solve uniformly.

**InteractionSpec → RelationSpec mapping**: Done in the ingestion pipeline (`mappers.py`), immediately after LLM extraction and before the `ParsedExercise` reaches the solver. By the time `generate_path_trees` is called, `exercise.relations` is already populated. The solver never sees `InteractionSpec`.

**Backward compatibility note**: there is no `generate_path_tree` (singular) — the function does not exist in v3.0. Callers always use `generate_path_trees` and select the relevant goal from the returned dict via `path_trees[goal_id]`.

---

### RQ-8: Bootstrap / Settings spec — RESOLVED

**Decision**: Two-level settings split.

**`BootstrapSettings`** — environment/config level (read from env vars / `.env` file):

```python
@dataclass
class BootstrapSettings:
    llm_api_key: str                       # required; from env LLM_API_KEY (or provider equivalent)
    llm_provider: str = "anthropic"        # "anthropic" (current) | "openai" | "gemini" (deferred)
    llm_model: str = "claude-opus-4-7"     # model identifier in the chosen provider's format
    debug: bool = False
```

> **v3.0 production target = Anthropic Claude** (`claude-opus-4-7`). `OpenAIAdapter` and `GeminiAdapter` are deferred to v3.x — the Protocol allows them to drop in without spec changes. See `implementation/reviews/plan-deviations.md` PR-04 entries.

`llm_provider` and `llm_model` are fully decoupled from the solver — they are only used by `container.py` when instantiating the `LLMAdapter`. The solver and physics domain never see them.

**`DiscoveryConfig`** — BFS algorithmic params (already resolved in RQ-12, lives in `discovery_engine.py`). Authoritative definition is in the `path_discovery/engines/numerical_bfs/` section above; reproduced here for the bootstrap reader:

```python
# Post-PR-BFS-1 shape:
@dataclass(frozen=True)
class DiscoveryConfig:
    max_depth: int = 10
    max_paths: int = 20_000             # PR-BFS-1: cap counts UNIQUE contributing-cores
                                        # post-A′. History: v2=80, PR-13b=400, PR-BFS-1=20_000.
    max_total_states: int = 1_000_000   # adversarial-input safety cap on visited-set size
```

`max_queue_size` was dropped in PR-13c (it was the lazy-dedup activation threshold; eager dedup makes it obsolete).

**`max_paths` calibration note (post-PR-BFS-1)**: counts UNIQUE CONTRIBUTING-CORES — the orphan-permutation explosion is collapsed via at-finalization A′ dedup (`merge_dags()`), so the cap expresses strategic-diversity, not raw enumeration. Empirical measurements at HEAD: max observed unique_cores across acceptance fixtures is 16 (`projectile_45deg/alpha`); cap=20_000 = 1250× headroom. The biggest collapse factor observed was 4833× on `projectile_45deg/gamma` (28_995 finalizations → 6 cores). The `paths_saturated` flag on `PathTree` surfaces the rare exercise that hits the cap; the new `total_path_permutations_collapsed` and `states_saturated` fields surface telemetry alongside.

`BootstrapSettings` does **not** hold BFS params — `DiscoveryConfig` owns them with sensible defaults. `container.py` constructs a `DiscoveryConfig` with those defaults; override is possible by passing a different config at call site.

**API key source**: env var takes precedence; `.env` file as fallback via `python-dotenv`. If neither exists → raise `RuntimeError` on first LLM call (not on import).

**Container**: dict-based DI with a strict static schema. `Container` is a `TypedDict` defined in `bootstrap/container.py`; `build_container` returns it; every consumer (`ingest_statement`, `generate_paths_from_statement`, `generate_paths_from_live_statement`) types its `container` parameter as `Container`. mypy strict catches missing-key bugs at type-check time; the dict-access pattern (`container["llm_adapter"]`) is unchanged from v2 ergonomics. No DI framework, no runtime schema validator — the TypedDict is the schema.

**`Container` TypedDict** (canonical definition, lives in `bootstrap/container.py`):

```python
from typing import TypedDict
from llm_core.llm_adapter import LLMAdapter
from path_discovery.engines.numerical_bfs import DiscoveryConfig
from subject_modules.physics.ingestion.correction_store import PhysicsCorrectionStore

class Container(TypedDict):
    llm_adapter: LLMAdapter                    # provider-agnostic LLM interface
    discovery_config: DiscoveryConfig          # BFS algorithmic params
    correction_store: PhysicsCorrectionStore   # physics-specific correction lookup + harvest
```

All three keys are required. Future expansion (logger, telemetry, alternate stores) is added via `NotRequired[X]` (Python 3.11+) when the second consumer materialises — premature for v3.0.

**Provider selection in `container.py`**:

```python
def build_container(settings: BootstrapSettings) -> Container:
    match settings.llm_provider:
        case "anthropic":
            adapter = AnthropicAdapter(api_key=settings.llm_api_key, model=settings.llm_model)
        case "openai":
            # Deferred to v3.x — same Protocol, drop-in when ready.
            raise NotImplementedError("OpenAIAdapter not implemented in v3.0")
        case _:
            raise ValueError(f"Unknown llm_provider: {settings.llm_provider}")
    return {
        "llm_adapter": adapter,
        "discovery_config": DiscoveryConfig(),
        "correction_store": PhysicsCorrectionStore.from_file(
            "subject_modules/physics/ingestion/corrections.json"
        ),
    }
```

The field `llm_api_key` is intentionally named generically — the provider determines how the key is used, not the field name. (Earlier drafts of this spec named it `openai_api_key` when OpenAI was the assumed default; renamed to `llm_api_key` when Anthropic became the production target — see plan-deviations PR-04.)

**Layering note**: `bootstrap/container.py` deliberately imports from `subject_modules/physics/` (for `PhysicsCorrectionStore`). This is the one allowed top-down coupling in the dependency graph — the bootstrap layer's job is to wire concrete subject implementations into the generic interfaces. The architecture invariant tests in `tests/architecture/test_import_graph.py` exempt `bootstrap/` from the «no `subject_modules.physics` imports» rule that applies to `path_discovery/`, `llm_core/`, and `shared_kernel/`.

**Token / cost budget per exercise** (back-of-envelope, **Anthropic Claude Opus 4.7** pricing as of 2026-05-08, verified empirically via Console: $5/1M input, $25/1M output — Anthropic reduced prices ~3× since 2026-04 spec write; cache write 1.25× input = $6.25/M, cache read 0.10× input = $0.50/M; ~4 chars per token for mixed Greek/English):

> **Provider note**: v3.0 production target is Anthropic Claude (`claude-opus-4-7`), not OpenAI. The `LLMAdapter` Protocol stays provider-agnostic; the implementation lives in `llm_core/anthropic_adapter.py` (PR-04). OpenAI/Gemini adapters can be added later without spec changes. See `implementation/reviews/plan-deviations.md` PR-04 entries.

| Component | Tokens | Notes |
|---|---|---|
| System prompt (static, cacheable via Anthropic prompt-caching) | 3,000–4,000 | Greek terminology, force-index convention, multi-goal rules, 9 static examples (`prompt_builder.py` consolidated). Same in Step 1 and Step 2. |
| Statement text (Greek, typical) | 100–400 | Single statement up to 4 sub-questions. |
| Correction examples (top-3, Step 1 only) | 0–600 | Empty on first deployments; populates via auto-harvest. |
| Step 1 CoT output (assistant) | 500–2,000 | Free-text Greek/English reasoning. |
| Step 2 prompt (system + statement + CoT + extraction directive) | 3,500–6,500 | CoT becomes assistant turn context. |
| Step 2 structured output (`ParsedExercise` JSON via tool-use) | 500–1,800 | Roughly 200 tokens per body × phase × goal. Anthropic returns it as a `tool_use` block — adapter validates as Pydantic. |
| Stage 2 retry tokens (rare, ~5% of exercises) | +1,000–3,000 | At most one re-run of Step 2 with `validation_feedback`; 3rd attempt re-runs Step 1. |

Aggregate per successful first-attempt extraction: ~7K–11K input + 1K–4K output → **~$0.18–$0.45 per exercise** at Opus 4.7 pricing (~6× the gpt-4o estimate it replaces). With 5% Stage 2 retry rate and rare 3rd-attempt CoT re-run: blended ~**$0.22–$0.55** per exercise. Bulk import of 1,000 exercises: **~$220–$550** one-time. 10,000 exercises: ~$2,200–$5,500. Justified by the design intent (OQ-4: pay once, store forever) and Opus's superior structured-extraction reliability for Greek-language exercises.

**Cost-reduction levers** (not enabled by default, available without spec changes):
- **Anthropic prompt-caching** on the static system prompt (~3.5K cacheable tokens) cuts repeat-call input cost ~10× on the cached portion. Single-batch ingestion sees the discount from the second call onward.
- **Sonnet for development / spot checks**: switch `BootstrapSettings.llm_model` to `claude-sonnet-4-6` (~$3 input / $15 output) for fixture authoring and CI smoke runs — ~5× cheaper than Opus, slightly lower extraction reliability acceptable for non-production work.
- **Scheduled live-mode workflow** (`.github/workflows/live-mode-weekly.yml`) defaults to a 2-fixture rotation per week — bounded ~$1–5/week at Opus pricing (well within hobby-tier budget).

These are estimates, not contracts — refine after the first batch of real extractions hits production. The numbers are recorded here so any downstream decision that depends on cost (e.g. "should we cache by statement-hash to skip re-extraction during dev?", "is two-step calling worth it?") has a baseline. The two-step design adds Step 1's output tokens (~500–2,000) to the bill; a one-step alternative would save those but loses the CoT-driven correction-injection point (RQ-15) — the cost trade is firmly in favour of two-step at this price level, even with Opus's higher per-token cost.

---

### RQ-9: `_extract_force_indices()` placement and edge cases — RESOLVED

**Decision**: Both `_extract_force_indices(exercise, body)` (body-level) and `_segment_force_indices(exercise, body, start, end)` (segment-level) live in `skill_rules.py`, together with their shared `_FORCE_IDX` regex and `_all_quantity_keys(exercise)` helper. They inspect `ParsedExercise` (a physics-level object) and are called only from `all_physics_rules()` — they belong with their caller, not in `dynamics_laws.py` or `energy_laws.py`. The law generators do not import these helpers; instead `all_physics_rules()` computes the index sets per body / per segment and passes them as parameters into the law calls (see the dispatcher snippets in §"Integration with all_physics_rules()" for the exact call shape).

Force indices are extracted from the **union** of `exercise.known`, every `goal.quantity` in `exercise.goals`, and every key in every `goal.extra_known` (see `_all_quantity_keys()` helper). If any sub-question asks for `fx1` but `F1`/`th_F1` are not given, the decomposition rules must still be generated — the BFS may derive `F1` and `th_F1` through other paths (Newton's law, geometry, etc.). Force indices at the body level are computed **once per body** for the whole exercise (not per goal); the rule library is shared across goals' BFS runs. Segment-level indices are computed **once per (body, segment)** at rule-generation time and passed into the law generators that consume them.

---

### RQ-10: `infer_event_constraints()` spec — RESOLVED

**Decision**: Simple loop, no extra logic:

```python
def infer_event_constraints(phase_events: dict[str, str], body: int, phases: list[str]) -> tuple[RuleVariant, ...]:
    rules: list[RuleVariant] = []
    for phase_id, event_name in phase_events.items():
        event = PhysicsEvent(event_name)   # raises ValueError if unknown
        rules.extend(event_constraints(event, phase_id, body, phases))
    return tuple(rules)
```

Unknown event names raise `ValueError` (fail fast). An event name that doesn't map to `PhysicsEvent` means the LLM extraction was wrong — silently skipping would produce incorrect solver behavior. This is the second line of defence: `ParsedExercise.validate_structure()` rule #3 already enforces `PhysicsEvent` membership at Stage 1, so reaching `event_constraints` with an unknown name implies a bypass of that validator.

---

### RQ-11: Test strategy and fixtures — PARTIALLY RESOLVED (acceptance fixtures required pre-implementation)

**Status**: the broader test strategy (mocking patterns, golden files, snapshot diffs) remains deferred to the implementation phase. **However**, the 6 acceptance fixtures themselves are required as a **pre-implementation deliverable**, not a parallel artifact — they are the only thing that gives the validation stages, the rule generators, and the BFS a concrete "definition of done".

**Required pre-implementation deliverables** (must exist before module work begins):

For each of the 6 acceptance exercises, a triplet of files under `tests/fixtures/acceptance/`:

1. `<id>.statement.txt` — the Greek problem statement, verbatim.
2. `<id>.parsed_exercise.json` — the expected `ParsedExercise` JSON (the Step 2 output the LLM should produce on this statement, by hand if necessary).
3. `<id>.expected_paths.json` — JSON object **keyed by `goal_id`**, one entry per `GoalSpec` in the fixture's `parsed_exercise.json`. Each entry is a per-goal expected-paths block with the following fields:
   - `min_paths_per_strategy: dict[str, int]` — minimum number of paths per high-level strategy for **this specific goal's PathTree** (e.g. `{"kinematic": 2, "energy": 1}`). Strategy buckets are derived from rule-family prefixes; the algorithm is canonical (set semantics — a path that touches multiple strategies counts in each):

     ```python
     _BUCKET_PREFIXES: dict[str, str | None] = {
         "kinematics.":     "kinematic",
         "energy.":         "energy",
         "dynamics.":       "newton",
         "flat.":           "newton",
         "inclined_plane.": "newton",
         "cross_body.":     "cross_body",
         "structural.":     "_structural",   # marker — promoted to "kinematic" only on pure-structural paths
         "events.":         None,            # passthrough — never buckets a path on its own
     }

     def bucket_of(family: str) -> str | None:
         for prefix, bucket in _BUCKET_PREFIXES.items():
             if family.startswith(prefix):
                 return bucket
         raise ValueError(f"Unknown family prefix in path step: {family!r}")

     def path_buckets(path: Path) -> frozenset[str]:
         raw = {bucket_of(s.family) for s in path.steps}
         raw.discard(None)                          # event steps drop out
         if raw == {"_structural"}:                 # pure-structural → kinematic
             return frozenset({"kinematic"})
         raw.discard("_structural")                 # mixed → drop the structural marker
         if not raw:
             # Pure-event path or empty: cannot happen in correct rule libraries.
             # Fail loudly so an unexpected path-shape regression is caught immediately.
             raise AssertionError(f"Path has no bucketable strategy family: {path}")
         return frozenset(raw)                      # type: ignore[arg-type]

     def paths_in_bucket(tree: PathTree, bucket: str) -> list[Path]:
         return [p for p in tree.paths if bucket in path_buckets(p)]
     ```

     **Bucket semantics** (set, not single-pick):
     - A path with `kinematics.const_accel` and `energy.work_energy_theorem` steps counts in **both** `"kinematic"` and `"energy"` buckets.
     - **Pure-`structural.*` paths** (no kinematic / energy / newton / cross_body family appears, only `structural.x_composition` / `structural.y_composition` / `structural.segment_composition`) are bucketed as `"kinematic"`: composition is the position/displacement skeleton on which kinematic reasoning rests, and a goal reachable through structural composition alone (e.g. `dx|p_i|p_j` from `x|p_i` and `x|p_j` directly given) is operationally a kinematic answer ("subtract the endpoints"). This convention keeps the bucket set closed and avoids a separate `"structural"` bucket that would never be the architecturally interesting outcome.
     - **Event-family steps** (`events.apex`, `events.ground_impact`, `events.same_level` — see `events.py` family naming convention above) do not bucket a path on their own. They pass through transparently, and the path is bucketed by its non-event families. Rationale: events encode boundary/closure conditions, not solution strategies; a path that closes via `events.ground_impact` after deriving `vm` from energy conservation is an *energy* path that happens to use an event-based final step.
     - **Pure-event paths** (every step is `events.*`) raise `AssertionError`: such a path means the rule library is producing a goal-reaching chain from event constraints alone, which would indicate either a missing strategy family or a fixture under-specification — fail-fast catches the regression at CI time.

     Assertion the test runner enforces: `len(paths_in_bucket(tree, b)) >= min_paths_per_strategy[b]` for every `b` in this goal's dict.
   - `must_contain_rule_families: list[str]` — every family ID listed here must appear in at least one `PathStep` across **this goal's** PathTree. Catches "the BFS reached the goal but skipped the architectural decision under test" regressions.
   - `must_not_contain_rule_families: list[str]` — no family ID listed here may appear in any `PathStep` of **this goal's** PathTree. Catches "v2 shortcut crept back in" regressions, e.g. `["rough_surface.constraint_normal_horizontal", "rough_surface.constraint_horizontal_net_force"]` for any flat-surface goal.
   - `expected_goal_value: float` — the numerical answer the BFS must produce for **this goal's** `quantity`, taken from any path's final `produced_value` in `path_trees[goal_id]`. Pinned with a tolerance so the fixture catches sign-convention bugs that `min_paths_per_strategy` cannot. Sign matters — for free-fall `vy_impact` the value is negative.
   - `tolerance: float` (default `1e-3`) — absolute tolerance for `expected_goal_value` comparison.

   Schema example (a single fixture with two sub-questions):

   ```json
   {
     "alpha": {
       "min_paths_per_strategy": {"kinematic": 1, "energy": 1},
       "must_contain_rule_families": ["energy.mechanical_conservation"],
       "must_not_contain_rule_families": ["rough_surface.constraint_normal_horizontal"],
       "expected_goal_value": -24.494897427831779,
       "tolerance": 0.001
     },
     "beta": {
       "min_paths_per_strategy": {"kinematic": 1},
       "must_contain_rule_families": ["kinematics.const_accel"],
       "must_not_contain_rule_families": [],
       "expected_goal_value": 2.449489742783178,
       "tolerance": 0.001
     }
   }
   ```

   Every `goal_id` listed in the fixture's `parsed_exercise.json` MUST have a matching key here (and vice versa). The CI fixture validator (`scripts/validate_fixtures.py`) enforces this 1:1 correspondence.

The 7 exercises (minimum coverage):

| ID | Scenario | Tests |
|---|---|---|
| `free_fall_simple` | Body dropped from height | `free_flight`, `GROUND_IMPACT`, energy conservation, `vy` sign at impact |
| `multi_goal_simple` | Same physics as `free_fall_simple` with 3 sub-questions (α/β/γ) | Multi-goal architecture, `dict[goal_id, PathTree]`, `expected_paths.json` keyed by goal_id, per-goal independent BFS |
| `projectile_45deg` | Angled launch, range/apex/impact | `projectile_launch_decomposition`, `APEX`, `SAME_LEVEL`, multi-segment energy conservation |
| `inclined_smooth` | Body sliding down smooth incline, find `vs_end` | `inclined_plane`, `no_friction`, `sliding_down`, slope-frame kinematics, energy conservation on slope |
| `inclined_rough_up` | Body launched up rough incline, find stopping point | `inclined_plane`, `rough_surface`, `sliding_up`, friction work, work-energy theorem |
| `multi_segment_friction` | Flat segment with friction → smooth segment, find `vx_final` | per-segment gating (the v2 `no_friction` global-exclude bug), `moving_right`, mixed regimes |
| `two_body_contact_flat` | Body A pushes body B on smooth flat surface, find `ax`, find contact force | `composite_system_newton`, `newton_third_law`, `same_ax`, force indices 1/2 |
| `encounter_simple` | Body A drops from 20m, body B launched up from below same instant — find meeting time | `InteractionSpec(type="encounter")` → mapper → `same_y` + `same_dt` `RelationSpec`s, `cross_body.encounter_linking`, `shared_time_from` semantics, two-body different-phase-names timeline schema |

**Why these 7 specifically**: each exercises a distinct architectural decision that has no v2 precedent. If any fails to produce the expected `ParsedExercise` (extraction) or `min_paths_per_strategy` (solver), the corresponding architectural decision is invalidated and must be revisited before further implementation.

**Stub LLM**: an `LLMAdapter` test double that returns the fixture's `parsed_exercise.json` for a matching `statement.txt` — lets the full pipeline (`generate_paths_from_live_statement` → ingest → mapper → BFS → PathTree) run end-to-end without a live LLM. This is the canonical integration test runner.

**Out-of-scope for pre-implementation**: golden-file PathTree diffs, regression snapshot tests, mutation testing — those come after the first green run.

**Pre-decided** (not requiring further discussion):
- Solver tests use handcrafted `ParsedExercise` objects — no LLM calls in tests.
- Ingestion tests use the stub LLM adapter described above.
- Path count assertions use `len(paths) >= MIN_EXPECTED` (minimum, not exact).
- Test locations: `tests/physics/` for solver-only, `tests/ingestion/` for LLM pipeline, `tests/fixtures/acceptance/` for the 6 fixtures, `tests/architecture/` for import-graph and trig-import lint rules.

---

### RQ-12: `DiscoveryConfig` placement — RESOLVED

**Decision**: Keep `DiscoveryConfig` in `discovery_engine.py`, co-located with the BFS engine (its only consumer). It is an implementation detail of the BFS algorithm, not a domain concept. The `generate_path_trees` use case can construct it from `BootstrapSettings` at call time if needed; the same `DiscoveryConfig` instance is reused across all per-goal BFS invocations within an exercise.

---

### RQ-13: Dead code in v2 `skill_rules.py` — RESOLVED

**Decision**: Do not port. Lines 428–454 of v2's `skill_rules.py` are unreachable (after `return` on line 427). Implementor note only — no architecture impact.

---

### RQ-14: `scenario.py` SCENARIOS dict — RESOLVED

**Decision**: Deferred. `ScenarioDef` and the `SCENARIOS` dict are organizational only — not used in the teacher-side solve pipeline. They serve teacher UI and curriculum tools.

`PhaseIndex` class is removed in v3; `ScenarioDef.phases` becomes `tuple[str, ...]` (plain strings). The `allowed_rule_families` field is removed (derived at runtime from segment regimes). These changes and new scenario entries (inclined plane, etc.) are applied when teacher UI work begins — not now.

---

### RQ-15: Correction examples injection point in two-step LLM calling — RESOLVED

**Core insight**: correction examples affect *structural decisions* (how many phases, which regime tags, what events). These decisions are made during Step 1 (CoT reasoning), not during Step 2 (JSON formatting). Injecting corrections only in Step 2 is too late — the model has already committed to its structural interpretation.

**Decision**: corrections are injected in **Step 1 (CoT call)**, before the model begins reasoning.

```
Step 1 (CoT):
  messages = [
    system_prompt,
    user_msg(formatted_corrections),    ← injected here if any matches found
    user_msg(problem_statement),
  ]
  → assistant_msg(cot_reasoning)

Step 2 (structured extraction):
  messages = [
    system_prompt,
    user_msg(problem_statement),
    assistant_msg(cot_reasoning),
    user_msg("Εξήγαγε το ParsedExercise."),
  ]
  → ParsedExercise   (response_format=ParsedExercise)
```

No corrections in Step 2 — by then the reasoning is complete and corrections would only affect formatting, not substance.

**Lookup key computation**: computed from the **problem statement text** before any LLM call, via surface-level keyword matching (no LLM needed):

```python
def _precompute_correction_key(statement: str) -> frozenset[str]:
    # keyword → tag mapping (every value must be in regime_rule_registry.KNOWN_REGIME_TAGS)
    hints = {
        "κεκλιμένο": "inclined_plane",
        "τριβή": "rough_surface",
        "λείο": "no_friction",
        "εκτόξευση": "projectile_launch",
        "ελεύθερη πτώση": "free_flight",          # Greek "free fall" → ballistic regime
        "σταθερή επιτάχυνση": "constant_acceleration",
        "ολίσθηση": "sliding_down",                # default direction; "ανηφορικά" handled separately
        "κινούνται μαζί": "constant_acceleration_shared",
        # ... etc.
    }
    return frozenset(tag for kw, tag in hints.items() if kw in statement.lower())
```

**Count**: top-3 corrections by key overlap (most matching tags). If 0 matches → omit the corrections user message entirely (do not send an empty message).

**Format of the corrections message**:

```
Διορθώσεις για παρόμοια προβλήματα:

❌ Λάθος: {wrong_extraction}
✅ Σωστό: {correct_extraction}

[repeated for each correction]
```

**Placement rationale**: injecting as a standalone `user_msg` before the problem statement (not inside the system prompt) keeps the system prompt static and cacheable across requests — important for API cost optimization. Dynamic content (corrections, which change per-problem) always goes in the user turn.

**Why keyword findings are NOT passed to the LLM as direct hints** (considered, rejected):

A natural-looking extension of `_precompute_correction_key` is to feed the derived tag set straight into the Step 1 prompt as a hypothesis ("this exercise looks like it involves: `inclined_plane`, `rough_surface`, `sliding_down` — start your reasoning from there"). This was considered and **rejected**. The keyword scan is used **exclusively** for correction-store lookup; its output never reaches the LLM directly. Four reasons:

1. **Anchor bias.** LLMs latch onto suggested classifications. If the keyword scan suggests `free_flight` for an exercise that says «οριζόντια ρίψη με ταχύτητα 5m/s» (which is `projectile_launch`, not `free_flight`), the LLM is more likely to ignore the «οριζόντια» qualifier because it has already been handed an answer. Without the hint, the LLM reads the full statement and gets it right.
2. **Polysemy.** «ρίψη» can mean `projectile_launch` or `free_flight`. «εκτοξεύεται» can mean either, plus simple initial velocity on flat. The keyword matcher picks one; the LLM, seeing it, may stop searching for alternatives.
3. **False positives propagate.** Statements like «λείο τμήμα στην αρχή, τραχύ μετά» activate both `no_friction` and `rough_surface` keywords. As a hint, this would suggest "both tags everywhere" — wrong; the correct extraction is per-segment. The keyword scan is shallow; pushing its findings to the LLM amplifies its shallowness.
4. **Reduced LLM autonomy.** Step 1 (CoT) exists so the LLM does physics reasoning from the raw statement (design goal #2). Hand-feeding tags shifts work back to a brittle keyword matcher and undermines the structural-reasoning purpose of the CoT call.

The correction-lookup channel is **immune** to these risks because the keyword set selects past *examples*, not present *classifications*. Examples teach by analogy ("here's how the LLM erred on a similar exercise, here's the fix"); classifications anchor by suggestion. False positives in the lookup just mean a few irrelevant correction examples appear in the prompt — annoying, not biasing. The LLM is free to disregard examples that don't match the current exercise; it is much less free to disregard a tag list it has been told represents the exercise.

This decision survives revisiting only if real-world Stage 2 retries fail systematically for reasons that a keyword-derived hint would have prevented — and even then, a safer middle path exists (frame keyword findings as **observations** not conclusions, only on the 3rd retry where Step 1 is re-run with structural feedback per RQ-16). Premature; not in v3.0.

---

### RQ-16: Stage 2 retry escalation strategy — RESOLVED

**Problem identified**: the original `ingest_statement` retry loop re-ran **Step 2 only** with `validation_feedback`, keeping the Step 1 CoT fixed across all attempts. This works for surface-level errors (regime entry typos, force index typos, key normalization) but fails for **structural CoT mistakes**: when the LLM misread the problem in Step 1 (e.g. invented a phase that doesn't exist, chose the wrong frame for a body, claimed two distinct inclines for a single body), Step 2 retries with the same wrong CoT either reproduce the same error or produce band-aid fixes that don't reflect the underlying physics.

The Stage 2 error catalogue mixes both kinds:

| Error code | Likely source |
|---|---|
| `unknown_force_index_in_n3_pair` | Step 2 (typo in index) |
| `unknown_phase_in_event` (well-formed phase list, mistyped event ref) | Step 2 |
| `timeline_gap` | Step 1 (failed to identify intermediate phase) |
| `frame_mismatch_in_relation` | Step 1 (didn't realize bodies are in different frames) |
| `tag_coherence_inclined_free_flight` | Step 1 (misread what body does in segment) |
| `same_phi_requires_unique_incline` | Step 1 (extracted multiple inclines for one body) |
| `unknown_phase_in_regime` | Either |

**Decision**: tiered escalation instead of straight Step 2 loop.

```
Attempt 1 (initial):
  Step 1 (CoT) → Step 2 (structured)
  → If Stage 2 errors: retry

Attempt 2 (1st retry):
  Step 2 only with validation_feedback (original CoT preserved)
  → Catches surface-level errors cheaply
  → If Stage 2 errors: retry

Attempt 3 (last retry):
  Step 1 with structural_feedback parameter → Step 2 with validation_feedback
  → Catches structural CoT mistakes by re-reasoning from scratch
  → If Stage 2 errors: _guarded_result
```

The total attempt budget stays at `max_validation_retries=3`. Only the rare case that hits attempt 3 pays for an extra Step 1 call — most retries clear at attempt 2.

**Implementation**:
- `build_cot_prompt(statement_text, *, corrections, structural_feedback=None)` — new optional `structural_feedback` parameter. When provided, prepends a `user_msg` to the CoT prompt explaining: «Στην προηγούμενη ερμηνεία σου του προβλήματος εντοπίστηκαν τα ακόλουθα structural inconsistencies. Σκέψου ξανά τη δομή της άσκησης από την αρχή.» followed by the formatted feedback bullet list.
- The `corrections` parameter still supplies the keyword-matched correction examples per RQ-15. On the Step 1 re-run, both `corrections` and `structural_feedback` are passed — the LLM gets prior-misreading hints **and** specific feedback on what just went wrong.
- The new CoT **replaces** the original `cot_reasoning` for the final Step 2 call. No accumulation of contradictory reasoning traces.
- `skip_cot=True` (cached/fixture mode) bypasses both retry strategies — the fixture is what it is, single attempt only.

**Why not always re-run Step 1**: 95%+ of extractions either succeed at attempt 1 or recover at attempt 2 with cheap Step 2 feedback. Re-running Step 1 every retry doubles cost for negligible benefit, and risks the second CoT diverging in new ways from a previously-mostly-correct first pass.

**Why not error-class-based routing** (Step-1-fixable vs Step-2-fixable): several error codes are genuinely ambiguous (`unknown_phase_in_regime` could be either). A static classifier would mis-route edge cases. The tiered approach lets the LLM's response itself prove which level the fix needs — if Step 2 retry clears, surface error; if not, the deeper CoT pass takes over.

**Auto-harvest interaction**: the `correction_store.harvest()` call in `ingest_statement` runs after the loop succeeds, with `original_wrong_payload` captured at attempt 1. Whether the success came at attempt 2 (Step 2 retry) or attempt 3 (Step 1 re-run), the recorded correction example pairs the **original wrong extraction** with the **final correct extraction** — giving the correction store a useful (wrong, correct) pair for similar future statements regardless of which retry tier produced the fix.

---

## Post-RQ-4 Scan Findings (RESOLVED)

After RQ-4 was resolved (commits `3c7d875` and the follow-up that introduced `fx_friction` + `moving_right` / `moving_left` tags), a second pass through the whole document was done to check for downstream consistency. Clean-cut findings were folded into the resolved sections above; the remaining cross-cutting concern (PS-1) was tracked separately and has since been resolved per RQ-5.

### PS-1: Interaction between RQ-4 / OD-3 sign conventions and RQ-5 energy laws — RESOLVED

**Resolution**: RQ-5 is resolved (see the `energy_laws.py` and `regime_rule_registry.py` sections). The three cross-checks originally tracked here have all been verified against the final energy spec:

1. **Inclined y-reachability — VERIFIED.** `Ug = m·g·y` and `W_gravity = m·g·(y_start − y_end)` both use the world-frame state quantity `y`, which on an inclined segment is reached via `dy = −ds · sin(φ)` (`inclined_plane.path_geometry`, OD-2-signed) + `y_end = y_start + dy` (`structural.y_composition`). Both links are already in scope. Additionally, `energy.work_gravity` includes a direct variant `W_gravity = −m·g·dy` (equivalent by `dy = y_end − y_start`, so `W_gravity = m·g·(y_start − y_end) = −m·g·dy`) that lets the solver skip the `y_start`/`y_end` hop when only `dy` is known — useful for pure inclined problems where the exercise gives `phi` and `ds` but not absolute heights. **Velocity bridge `vm ↔ vs`**: the family `inclined_plane.velocity_magnitude_definition` (forward `vm = sqrt(vs²)`, unconditional) plus the motion-direction-gated inverses on `sliding_down` / `sliding_up` close the chain `Ek → vm → vs` on inclined segments. Without this bridge inclined-plane energy exercises would be unreachable — the absence was a real bug in the first RQ-5 draft, introduced during the gap-close pass that added it.

2. **Friction work uses signed quantities, not unsigned — VERIFIED.** The original concern (that `moving_right`/`moving_left` might incorrectly gate energy families) was re-examined: the signed-quantity approach is actually *more* correct than `−f·|d|`, because `fx_friction` is defined so that `fx_friction · dx` evaluates to the correct (negative) work value automatically — `fx_friction` is negative when moving right (so `dx > 0`), positive when moving left (so `dx < 0`), and the product is negative either way. `f` itself is unsigned (magnitude from `f = μ·n`). `fx_friction` is the signed vector component. This is consistent with the rest of the v3 force-balance model (OD-3) and avoids introducing an absolute-value primitive into the rule language. Same reasoning for `fs_friction · ds` on inclined segments. The families `energy.work_friction_flat` / `energy.work_friction_inclined` are therefore correctly gated by the motion-direction tags — the tag availability is what indicates `fx_friction` / `fs_friction` exists in the state.

3. **`inclined_plane` exclude list does not drop any `energy.*` family — VERIFIED.** The exclude set is `{dynamics.weight_y, flat.fy_force_sum, flat.fy_equilibrium, kinematics.const_accel, kinematics.uniform}`. No `energy.*` family appears, so every energy family remains available on inclined segments. Mechanical-energy conservation on a smooth incline is correctly enabled via the `no_friction` tag that always co-occurs with `inclined_plane` on frictionless inclined segments.

**No further action.** The cross-checks pass; RQ-5 resolution is consistent with RQ-4 / OD-3.

---

## Cross-body Dynamics — Design Decisions (RESOLVED)

### CD-1: Multi-body coupling — BFS deadlock and fix

**Problem identified**: the numerical forward-propagation BFS deadlocks on coupled multi-body problems (contact, rope, rigid units). Per-body Newton equations cannot fire independently because each needs the other's interaction force as input. A concrete example: body A (m=3kg) pushes body B (m=2kg) with F=20N; the system of 3 equations (Newton A, Newton B, same_ax linking) has 3 unknowns but no single equation can fire first.

**Root cause**: the BFS has no symbolic substitution. It only fires a rule when ALL inputs are known numbers.

**Decision**: two new generators in `interaction_rules.py`, both always-active (not tag-gated).

**Generator 1 — `newton_third_law_linking_rules`**
For each `NewtonThirdLawPair`, emits `F_a_axis = −F_b_axis` and reverse per shared axis. Enables transfer of known force values across bodies after the deadlock is broken. Enables cross-check paths (multiple paths reach the same contact force from different bodies).

**Generator 2 — `composite_system_newton_rules`**
Detects connected components of 2+ bodies linked by BOTH a `NewtonThirdLawPair` AND a `RelationSpec(kind=same_ax or same_as)` on the same segment. For each component emits: `Σ F_external_axis = (Σ m_i) · a_common` (+ solve-for-one-unknown inverses). This is the primary deadlock-breaker — it reduces the coupled system to a single equation with only known inputs.

**Why both are needed**: the composite produces `a_common` first. Then per-body Newton equations fire (ax is now known). Then N3 linking propagates individual force values across bodies.

**Why `same_ax` is required as second edge condition**: two bodies can share an N3 pair yet have different accelerations (one slides on top of the other). The composite applies only to rigid-unit motion, explicitly signalled by `same_ax`.

### CD-2: NewtonThirdLawPair spec

**Decision**: `NewtonThirdLawPair(segment, body_a, force_index_a, body_b, force_index_b)`. No sign or angle parameter — component-wise negation handles all contact angles implicitly. No `role` field on forces — interaction status implied by pair membership.

**Angular forces**: no angle parameter needed because the LLM already decomposes forces into axis components via `force_decomposition_rules`. The angle information lives in the components, not in the N3 pair.

**Cross-frame limitation**: inclined ↔ flat pairs raise `ConfigurationError`. Deferred to future work (rotation matrix between frames).

### CD-3: `same_ax` as LLM-emitted RelationSpec

**Decision**: `same_ax` and `same_as` are emitted directly by the LLM as `RelationSpec` objects (not derived from `InteractionSpec` by the mapper). Added to `RelationSpec.kind` enum. The mapper validates but does not transform them. The prompt includes explicit extraction rules ("κινούνται μαζί" → `same_ax`).

### CD-4: Force index convention for interaction forces

**Decision**: external forces get index 1 (`F1`, `fx1`); interaction/contact forces get index 2 (`F2`, `fx2`) when both exist on a body. If a body has ONLY an interaction force, it is index 1. Never index 0. Documented in `prompt_builder.py`.

### CD-5: Scope

v3.0 covers: collinear contact chains, rigid moving units, rope tension (collinear only). Out of scope: Atwood/pulley (direction change across pulley), spring-coupled systems, incline ↔ flat cross-frame interactions, **collision (κρούση) — momentum/impulse/COR physics is deferred to v3.x**. 3-body+ chains are automatically supported by the connected-components algorithm — no extra work.

**Collision-specific note**: the LLM is allowed (and expected) to emit `InteractionSpec(type="collision")` for genuine collision exercises so the system knows the exercise exists. The mapper drops the spec silently; Stage 3 emits `collision_out_of_scope_v3` (warning, not blocker); the outcome is `needs_review`. See OQ-2 for the full resolution and the cross-body limitations table for the planned v3.x path.

---

## Multi-goal exercises (multiple sub-questions per statement)

Greek high-school exercises typically carry 2–4 sub-questions in a single statement: «α) Βρείτε... β) Βρείτε... γ) Βρείτε...». A single LLM extraction produces a single `ParsedExercise` (one shared structure: bodies, phases, regimes, base `known`) with **`goals: list[GoalSpec]`** — one entry per sub-question. The orchestrator (`generate_path_trees`) then runs one BFS per goal and returns `dict[str, PathTree]` keyed by `goal_id`. This section consolidates the design rationale; concrete locations of every affected piece (schema, BFS contract, DTOs, Stage 3, fixtures, matcher contract) are referenced inline.

### Why one ParsedExercise with N goals (and not N ParsedExercises)

The shared structure is genuinely shared — bodies, phases, regimes, segment tags, and most `known` quantities are identical across all sub-questions of the same statement. The LLM's expensive work (Step 1 CoT + Step 2 structured extraction, ~5 sec per call, ~$0.05 each) should not be paid N times for what is structurally one exercise. v3 separates the **physics of the exercise** (one `ParsedExercise`) from the **questions asked about it** (the `goals` list).

The schema is therefore:

```python
class GoalSpec(BaseModel):
    id: str                          # "alpha", "q1", ... — lowercase ASCII identifier
    label: str                       # Greek summary text, free-form (UI only)
    quantity: str                    # QuantityRef.render() of the goal's target
    extra_known: dict[str, float] = {}    # per-goal additions/overrides (rare)

class ParsedExercise(BaseModel):
    body_timelines: list[BodyTimeline]
    known: dict[str, float]              # SHARED across all goals
    goals: list[GoalSpec]                # one entry per sub-question; non-empty
    interactions: list[InteractionSpec] = []
    relations: list[RelationSpec] = []
    newton_third_law_pairs: list[NewtonThirdLawPair] = []
```

### How the BFS handles N goals — independent runs from a shared base state

Each goal runs its own BFS from the same `(known ∪ goal.extra_known)` initial state, with the **same shared rule library** (`all_rules_for_exercise(exercise)` is computed **once** per exercise, not per goal). The `discover_paths` engine signature is unchanged — it still takes `(initial_state, goal: QuantityRef, rules, config)`. The orchestrator just calls it N times in a loop:

```python
def generate_path_trees(exercise, config):
    rules = all_rules_for_exercise(exercise)         # ← once
    base_state = _build_initial_state(exercise.known) # ← once
    trees = {}
    for goal in exercise.goals:
        goal_state = base_state.merge(goal.extra_known)
        goal_ref = QuantityRef.from_render(goal.quantity)
        trees[goal.id] = discover_paths(goal_state, goal_ref, rules, config)
    return trees
```

Full RQ-7 spec is below.

### Why NOT linear dependency between goals

A natural-looking but **wrong** design would chain goals: solve α first, treat its answer as a known input for β, etc. This breaks a core requirement of the system — finding **every valid path** a student could take. Concrete example:

> α) Find `vy` at impact.
> β) Find `Ek` at impact.

A correct student answering β has two legitimate strategies:
- **Path 1** (uses α): derive `vy` first, then `Ek = ½·m·vy²`.
- **Path 2** (independent): apply mechanical conservation `Em_drop = Em_impact` directly, no need for `vy`.

If we forced linear dependency, the matcher would only have Path 1 in its β-tree and would mark Path 2 students as off-track. The independent-BFS design preserves both paths in `path_trees["beta"]`.

### Path explosion is bounded per-goal — no combinatorial blowup

Each `path_trees[goal_id]` is bounded by `config.max_paths` (default 20_000 post-PR-BFS-1, counting unique contributing-cores). Total paths across all goals scales **linearly** with `len(goals)`, not exponentially. A 3-sub-question exercise has at most 3 × 20_000 = 60_000 cores cumulatively, distributed across 3 independent trees — but realistic exercises produce 1–16 cores per goal (Phase 0 baseline at HEAD). `paths_saturated` is per-tree (per-goal); a saturated α-tree does not affect the matcher's confidence in β-tree.

### When a sub-question introduces a parameter change — `extra_known`

Some sub-questions vary parameters explicitly:

> α) Αν μ = 0.3, βρείτε την επιτάχυνση.
> β) Αν μ = 0.5, βρείτε την επιτάχυνση.

The LLM emits two goals with different `extra_known`:

```python
goals=[
    GoalSpec(id="alpha", label="επιτάχυνση για μ=0.3", quantity="ax|...|b1",
             extra_known={"mu|b1": 0.3}),
    GoalSpec(id="beta",  label="επιτάχυνση για μ=0.5", quantity="ax|...|b1",
             extra_known={"mu|b1": 0.5}),
]
```

Each goal's BFS starts from `base_state ∪ goal.extra_known`. If `extra_known` keys collide with `exercise.known` (intentional override), Stage 2 emits the `goal_extra_known_overrides_known` warning so the operator can confirm the override is intended.

### When a sub-question introduces NEW physics — extend the structure, don't depend cross-goal

Some sub-questions extend the trajectory:

> α) Find `vy` at impact.
> β) After landing, the body slides on a rough surface with μ = 0.3. Find the stopping distance.

This is **not** a cross-goal dependency. It is a **new segment** in the same exercise. The LLM extracts the **full trajectory** (drop_0 → impact_1 → stop_2) with the post-landing rough segment in `body_timelines[0].segment_regimes`. Both sub-questions are then derivable from the same `ParsedExercise`:
- α's goal: `vy|impact_1|b1` (uses only the free-flight segment)
- β's goal: `dx|impact_1|stop_2|b1` (uses both segments — BFS chains naturally)

The structural model captures the whole story; goals just point at different quantities within it.

### Cross-references — every layer that participates in multi-goal

| Layer | Where to look |
|---|---|
| Schema (`GoalSpec`, `ParsedExercise.goals`, validators 5/10/11/12) | "Core Data Structures" section, around the `ParsedExercise` block |
| Force-index helpers (`_all_quantity_keys`, scope across all goals) | `dynamics_laws.py` section, "Symbol convention for forces" |
| BFS engine call (single-goal, called N times) | `path_discovery/engines/numerical_bfs/` — no change to engine |
| Orchestrator (`generate_path_trees` returns dict) | RQ-7 |
| `_build_initial_state` (shared base + per-goal overlay) | RQ-3 |
| Stage 2 catalogue (5 new error codes for goal validation) | "Stage 2 — Cross-reference validation" |
| Stage 3 (per-goal reachability + aggregate `_classify_outcome`) | "Stage 3 — Solve-time precondition check" |
| Stage 4 (`build_gap_report` returns `dict[str, GapReport]`) | "Stage 4 — Post-BFS gap diagnostic" |
| DTOs (`StatementGoalHint`, `path_trees`, contract version `v2`) | "Application layer — ingestion orchestrators" |
| RQ-11 fixture schema (`expected_paths.json` keyed by goal_id) | "RQ-11: Test strategy and fixtures" |
| Matcher contract (`TeacherOracle.path_trees`, per-goal classification) | "Teacher → Matcher Contract" |
| LLM prompt extraction (multi-goal extraction rule, examples) | `prompt_builder.py` — "New rules in v3 prompt" |

### Out-of-scope refinements (deferred)

- **Caching derived quantities between goals** (Option 4 in the design discussion): potentially shaves BFS time when many goals share intermediate computations. Not done in v3.0 — premature optimization. The cost saving is bounded (BFS is millisecond-scale per goal). If profiling shows it matters in v3.x, the change is local to `generate_path_trees`.
- **Cross-goal correctness propagation** (e.g. if α's answer is wrong, should β be auto-marked wrong-because-of-α?): pedagogical policy, not a matcher concern. Each goal classifies independently in v3.0; partial-credit aggregation is downstream.

---

## Teacher → Matcher Contract (forward-compat)

This section documents the contract between the v3.0 teacher-side pipeline (which produces `path_trees: dict[str, PathTree]` per exercise — one tree per sub-question goal) and the future student-side matcher (out of scope for v3.0; will be redesigned from scratch — see RQ-6). The contract is recorded **now**, not later, because two architectural decisions on the teacher side depend on it: what each PathTree carries (and what stays out), and which artefacts the teacher pipeline must persist or expose. Without this contract pinned down, the teacher side could ship a `path_trees` shape that locks the matcher into an impossible design, and the matcher cycle would have to either re-architect the teacher or carry a migration burden.

### Context — the "off-goal valid step" requirement

The system goal explicitly accepts student steps that are physically valid but do **not** advance toward the goal that the current sub-question is asking about: a student who applies a correct kinematic identity at an intermediate phase, even one that produces a quantity not on any goal-reaching path for `path_trees[goal_id]`, must not be marked wrong. Concretely: in a constant-acceleration exercise whose sub-question α asks for `dx`, a student who first writes `v = v₀ + a·dt` (deriving `v`, which `path_trees["alpha"]` does not need) is doing legitimate physics. The current `path_trees[goal_id]` is **goal-directed** for that specific goal — `discover_paths` records a path only when `state.has(goal_quantity)`. Side branches that fire valid rules but never reach the goal are pruned by `max_depth` / `max_paths` budget management. A tree-only matcher would therefore see the student's step as "not in any teacher path for this sub-question" and incorrectly flag it as off-path.

Three options were considered:

| Option | Verdict |
|---|---|
| **Goal-directed tree only** (current shape) | Rejected. Cannot validate physically valid off-goal moves — silently breaks the system's stated acceptance criterion. |
| **Full reachability tree** (BFS continues past goal hits, captures every reachable rule firing) | Rejected. Branching factor explodes — every state can fire dozens of rules — and `max_paths` / `max_queue_size` budgets become meaningless. The reachability tree is essentially the rule-firing closure of the initial state, which is not bounded by goal reachability and grows combinatorially with segment count. Memory and persistence costs are prohibitive. |
| **Hybrid** | **Adopted.** Tree stays goal-directed (cheap, bounded, already implemented). Matcher uses tree as a fast oracle for happy-path matching, then falls back to **single-rule on-demand validation** for steps that don't appear in the tree. The fallback is cheap (one rule fire), captures every valid off-goal move, and does not bloat the tree. |

### The TeacherOracle bundle

The matcher consumes **two** artefacts per exercise, not one:

```python
@dataclass(frozen=True)
class TeacherOracle:
    path_trees: dict[str, PathTree]        # one PathTree per goal_id; goal-directed; for fast happy-path matching
    rule_library: tuple[RuleVariant, ...]  # full rule set, shared across all goals; for off-tree single-rule validation
```

`path_trees` is keyed by `GoalSpec.id` — every key in this dict matches a `GoalSpec.id` from the corresponding `ParsedExercise.goals`. The matcher selects the right tree for the student's current sub-question by looking up `path_trees[goal_id]`. `rule_library` is shared across all goals (same physics regime → same rules); it is exactly the output of `all_rules_for_exercise(exercise)` — the same tuple that feeds every per-goal BFS run. No new generator, no separate computation, no parallel rule registry. The teacher-side promise is simply: "the matcher gets the same rule set the BFS got." Persistence policy below.

### Matcher algorithm (sketch — full design deferred to student-side cycle)

The student answers each sub-question separately; the matcher classifies each sub-question's answer **independently** against its own `path_trees[goal_id]`. Per parsed student step within a sub-question identified by `goal_id` (the recognizer has already produced a candidate `(variant_id, bindings, expected_value)` triple **plus** the `goal_id` it belongs to — recognizer contract is separate):

```
1. Tree match (in this goal's PathTree)
   tree = path_trees[goal_id]
   For each path P in tree.paths:
     For each PathStep S in P.steps:
       if S.variant_id == student.variant_id
          and S.produced_value ≈ student.expected_value (within tolerance):
         → MATCHED  (the student is on a known good path for this goal;
                    record P as the "closest" path and continue from S)

2. Off-tree fallback (only when no tree match found in this goal's tree,
   OR when tree.paths_saturated — see "Implications for v3.0")
   a. Build accumulated_state: SolverState by replaying this sub-question's
      preceding accepted student steps, starting from base_state ∪ goal.extra_known
      (each accepted step has a known variant_id whose produced QuantityRef and
      produced_value can be folded into state).
   b. Look up the candidate rule:  rule = next(r for r in rule_library if r.id == student.variant_id)
        miss → UNRECOGNIZED  (the recognizer matched something that isn't in the library —
                              recognizer bug, surfaces as a hard error to the recognizer cycle)
   c. Precondition check: rule.needs ⊆ accumulated_state
        miss → INAPPROPRIATE  (the formula does not apply at this point — the student
                               wrote a correct rule but its prerequisites are not yet derived)
   d. Numerical fire:  produced = rule.compute_fn(**student.bindings)
        produced is finite, value ≈ student.expected_value  → VALID_OFF_GOAL ✓
        produced is finite, value ≠ student.expected_value  → ARITHMETIC_ERROR
                                                              (right reasoning, wrong number)
        compute_fn raised, or produced non-finite           → INAPPROPRIATE
                                                              (rule fires but math degenerate —
                                                               typically division by an unknown
                                                               that bound to zero)
```

The fallback path is what carries the "off-goal valid step" semantics — and it is per-sub-question, since each sub-question has its own `goal_id` and its own accumulated_state replay. Every legitimate physics step a student writes corresponds to one rule fire (or, for student shortcuts, a future tagged shortcut rule — see "Forward-compat: student shortcuts" below). The matcher does not need to enumerate side-branch paths in advance; it validates them lazily, one rule at a time, only for steps the student actually wrote.

**Cross-goal classification (e.g. "the student answered β instead of α") is out of scope for v3.0** — neither the matcher contract nor the recognizer contract attempts to detect "wrong-sub-question" answers. The two cases that would require it ("student wrote nonsense" vs "student wrote a correct answer for a different sub-question") collapse into the same `INAPPROPRIATE` / fallback classification in v3.0. If a future cycle wants the distinction, it can layer a separate cross-goal check on top of the per-goal classification — the necessary inputs (per-goal `path_trees[goal_id]`, the recognizer's `goal_id` assignment) are already in the contract. No v3.0 spec change is needed to enable that future layer; what is excluded is the normative requirement that the matcher implement it.

### Persistence policy — `rule_library` is recomputed, not stored

Two persistence shapes were considered:

- **Persist rules**: store `rule_library` alongside `path_trees` in the database as a serialized blob. Pros: matcher reads atomically. Cons: doubles storage; rules become stale if a future deploy adds a new family (e.g. v3.1 ships a new energy rule), since persisted oracles still reflect the old rule set even though the `ParsedExercise` is unchanged. A migration job would have to re-run all stored exercises to refresh.
- **Recompute on demand**: store `ParsedExercise` (already persisted as the canonical exercise representation) and call `all_rules_for_exercise(exercise)` whenever the matcher needs the bundle. Pros: free; auto-refreshes when the family set evolves; no schema migration on rule changes. Cons: small CPU cost per matcher session.

**Decision: recompute on demand.** Rule generation is pure Python over a small `ParsedExercise` (no I/O, no LLM); the cost is dominated by Python overhead and is negligible against the matcher's other work. The staleness avoidance is a real benefit — when v3.x adds a new rule family, every existing exercise immediately participates without a backfill job. The matcher constructs the `TeacherOracle` lazily:

```python
def load_oracle(
    exercise: ParsedExercise,
    path_trees: dict[str, PathTree],
) -> TeacherOracle:
    return TeacherOracle(
        path_trees=path_trees,
        rule_library=all_rules_for_exercise(exercise),
    )
```

Cache lifetime is per-matcher-session — once a student starts working on an exercise, the same oracle instance is reused across their step submissions.

### Implications for v3.0 (teacher side) — what this contract pins down NOW

These follow directly from the contract; recording them keeps the teacher side honest and prevents silent drift:

1. **`PathTree` stays goal-directed.** No change to `discover_paths`. The BFS terminates per the existing `max_paths` / queue-empty / `max_depth` conditions; no extension to capture side branches, no second pass after goal hit. The rejection of the "full reachability tree" option above is binding for v3.0.

2. **`PathTree.paths_saturated` is load-bearing for matcher correctness, and is per-goal.** When `path_trees[goal_id].paths_saturated=True`, the matcher **must** run the off-tree fallback for **that specific goal** even on steps that appear to match its tree, because the tree is incomplete and a "matching" step might be in the unexplored remainder under a different (more correct) classification. Saturation in one goal's tree does **not** affect the matcher's confidence in another goal's tree (each is independently bounded by `max_paths`). A naive tree-only matcher would silently misclassify saturated cases. The flag is already specified in the `PathTree` dataclass (see `path_discovery/domain/` section); this contract pins down its operational semantics rather than leaving them to matcher implementer discretion.

3. **`PathStep.tags` propagation must be preserved engine-side, even though v3.0 emits no tags.** The forward-compat tagging field (see `RuleVariant.tags` in Core Data Structures and `PathStep.tags` in `path_discovery/domain/`) is the channel through which the future matcher classifies matches as `textbook_form`, `student_shortcut`, `skill:*`, etc. v3.0 emits `tags=()` from every generator, but the engine-level propagation contract (`PathStep` copies `RuleVariant.tags` verbatim, no transformation, no filtering) is mandatory now — retrofitting it later would touch every persisted PathTree. This contract makes the propagation requirement explicit instead of leaving it as an inferred property of the field's existence.

4. **`all_rules_for_exercise(exercise)` becomes public API.** It was previously documented as the BFS feeder; this contract elevates it to a stable public entry point consumed by both the BFS and the future matcher. Signature changes require a contract version bump. The function lives in `subject_modules/physics/domain/skill_rules.py` and is accessible via the package's public namespace.

5. **`families.md` is required for matcher feedback rendering, not optional.** The matcher classifies steps as `MATCHED` / `VALID_OFF_GOAL` / `INAPPROPRIATE` / `ARITHMETIC_ERROR` / `UNRECOGNIZED`, but rendering Greek feedback ("Δεν εφάρμοσες σωστά την οικογένεια Χ") requires the Greek family names. The `families.md` companion artifact (see §"Companion artifact: families.md" earlier in this doc) is a **hard dependency** of the matcher cycle. It is listed there as forward-compat infrastructure; this contract makes the dependency explicit so the operational artifact is not deprioritized.

### Forward-compat: student shortcuts

The atomic-decomposition principle (RQ-5) keeps the solver's rule library "honest" — no `Ek = ½·m·vy²` shortcut for free fall, no `n = w` shortcut for flat surfaces, no `dx = ½·a·t²` collapse when `v₀ = 0`. But students *do* write shortcuts, and a high-quality matcher must accept them. Three resolutions are possible, all matcher-side; listed here so v3.0 doesn't accidentally close the door on any:

- **Tagged shortcut rules**: the student-side phase adds rule variants tagged `student_shortcut` that collapse a multi-step atomic chain into a single rule fire. They are **not** added to `all_rules_for_exercise()` — the BFS's rule library stays atomic — but they are added to a parallel matcher-only library that the off-tree fallback consults *after* trying the atomic library. The `tags` field on `RuleVariant` is precisely the infrastructure that makes this clean.
- **Chain recognition**: the matcher detects that a student step corresponds to a *chain* of atomic rules in the existing library, fires them in sequence with a single binding, validates the cumulative result. More flexible (no shortcut maintenance), more complex (recognizer must produce chain-aware output).
- **Hybrid (recognizer-driven, planned direction)**: explicit shortcut rules for the common ~20 textbook forms, chain recognition for the long tail. **This is the working assumption for the student-side cycle**, but the detailed analysis (which 20 shortcuts? what does the recognizer hand off?) has not yet been done.

The detailed design is **deferred** to the student-side cycle. The teacher-side v3.0 contract is intentionally compatible with **all three** resolutions — choosing among them later does not require any teacher-side change. The next subsection makes the boundary explicit.

### Hybrid resolution — what's locked NOW vs what's still open

Decision-state for the recognizer/matcher cycle, frozen here so the teacher-side implementation can proceed without ambiguity about what it must satisfy:

**Locked NOW (the teacher-side guarantees these regardless of which hybrid mix is chosen later):**

| Pinned | Where in this doc |
|---|---|
| `PathTree` stays goal-directed (no full reachability tree) | §"Implications for v3.0" #1 |
| `PathTree` persists as JSON keyed by `variant_id` (B1) | §"PathTree persistence format" |
| `paths_saturated` flag is per-goal and operational for matcher correctness | §"Implications for v3.0" #2 |
| `PathStep.tags` propagation is engine-side, verbatim, even when empty | §"Implications for v3.0" #3 |
| `RuleVariant.id` is a deterministic pure function of `(family, scope, body, named-direction)` | §"PathTree persistence format" — `variant_id` stability contract |
| `all_rules_for_exercise(exercise)` is the public API, recompute-on-demand | §"Implications for v3.0" #4 + §"Persistence policy" |
| `families.md` is a hard dependency (Greek names, curriculum mapping) | §"Implications for v3.0" #5 |
| Matcher classifications are exactly: `MATCHED` / `VALID_OFF_GOAL` / `INAPPROPRIATE` / `ARITHMETIC_ERROR` / `UNRECOGNIZED` | §"Matcher algorithm (sketch)" |
| Per-goal independent classification (each sub-question's `path_trees[goal_id]` evaluated independently) | §"Matcher algorithm (sketch)" |
| Off-tree fallback fires single-rule validation with `accumulated_state` replay | §"Matcher algorithm (sketch)" step 2 |
| `TeacherOracle` bundle = `(path_trees, rule_library)` only — no other artefacts | §"The TeacherOracle bundle" |

**Open and deferred (depends on the eventual hybrid analysis — student-side cycle):**

| Open | Why it can wait |
|---|---|
| Which textbook shortcuts get encoded as tagged rules (the «common ~20») | Decided by reading real student answers; choosing without data over-fits |
| The shortcut rules' `compute_fn` shapes | Each rule is a single-PR addition; no cross-cutting implication |
| Chain-recognition algorithm for the long tail | Recognizer design dictates this; needs recognizer first |
| Recognizer's NLP / expression-parsing approach (LLM-based, regex/grammar, hybrid) | Independent problem with its own contract; teacher side does not depend on the choice |
| How the matcher chooses between tagged-shortcut, chain-recognition, atomic-library | Matcher implementation detail; the three lookup orders are interchangeable in correctness |
| Skill-tagging granularity (`skill:newton_2_x_axis` vs `skill:newton_law` vs `skill:dynamics`) | Curriculum-mapping decision; lives in `families.md` updates, not in code |

**Sufficiency claim**: the locked items above are jointly sufficient to support **any** of the three resolutions (tagged-only, chain-only, hybrid) without re-touching the teacher pipeline. Proof sketch: tagged-only adds rule variants to a separate matcher library (already pinned: separate library, recompute-on-demand); chain-only walks the atomic library by `variant_id` (already pinned: atomic library is the BFS feeder, accessible via `all_rules_for_exercise`); hybrid runs both lookup orders consecutively (no new infrastructure beyond what each individually needs). No locked item names a specific resolution; no open item could force a teacher-side change.

**What this means in practice for the v3.0 implementer**: build the teacher pipeline against the locked items; do not anticipate the hybrid mix; do not preemptively emit `student_shortcut` tags or chain-recognition hooks. When the student-side cycle starts, the first design exercise is a 1-page sketch of the recognizer contract and the «20 shortcuts» first cut — at that point the open items get their answers and the matcher implementation begins. The teacher-side does not move during that work.

### What is NOT in this contract

- The **recognizer** (Greek text → `(variant_id, bindings, expected_value)`) is a separate problem with its own contract; this section assumes it produces a candidate triple and treats `UNRECOGNIZED` as a recognizer-side concern. Recognizer architecture is part of the student-side cycle.
- **Feedback message generation** (Greek explanations of why a step is wrong, suggested corrections, hint laddering) is downstream of classification and depends on `families.md` plus per-classification message templates. Out of scope for this contract — defined when the matcher is built.
- **Multi-step "skill" classifications** (e.g. `skill:newton_2_x_axis` covering a 3-step chain that the curriculum treats as one taught skill) are encoded in `PathStep.tags` and consumed by graders, not by the matcher per se. The matcher passes tags through; graders interpret.
- **Partial-credit scoring** (how many steps wrong before the answer is "wrong overall", how to weight `VALID_OFF_GOAL` vs `MATCHED` in a final grade) is pedagogical policy, not a matcher concern.
- **v3.0 does not implement the matcher.** This section documents the contract the v3.0 teacher pipeline **must satisfy** so the matcher can be implemented later without re-architecting the teacher side.

---

## Physics Curriculum Roadmap

This roadmap pins the order in which physics chapters are added after v3.0's mechanics core ships. It exists to constrain present-day decisions about what to reserve in `KNOWN_REGIME_TAGS`, `PhysicsEvent`, and the canonical family list — every reserved slot in v3.0 must point to a real upcoming chapter, not speculative future scope.

### v3.0 — Mechanics core (current scope)

**Covered**: kinematics (1D, 2D projectile), Newton's laws on flat and inclined surfaces, friction (signed via motion-direction tags), energy (Ek, Ug, Em, conservation, work-energy theorem, work of all force types), multi-body coupling for collinear contact (N3 pairs + composite Newton + same_ax/same_as).

**Acceptance fixtures**: 7 (`free_fall_simple`, `multi_goal_simple`, `projectile_45deg`, `inclined_smooth`, `inclined_rough_up`, `multi_segment_friction`, `two_body_contact_flat`, `encounter_simple` — see RQ-11).

**Out of scope by design**: collisions/momentum (κρούσεις/ορμή), oscillations (ταλαντώσεις), rotation, springs, pulleys/Atwood, cross-frame interactions (incline ↔ flat). Each of these is **explicitly deferred** with a stub note in the relevant module (`linking_laws.py` reserved, `interaction_rules.py` cross-body limitations, OQ-2 collision out-of-scope warning).

### v3.x — Collisions and momentum (κρούσεις, ορμή)

**Why this is next**: collision physics (κρούση) is already partially scaffolded — `InteractionSpec.type="collision"` is a valid LLM emission per OQ-2, the mapper drops it silently for now, and Stage 3 emits a `collision_out_of_scope_v3` warning surfacing such exercises as `needs_review`. The teacher UI already knows how to handle this state. Lifting collisions to first-class support requires extending the rule library, not re-architecting the pipeline.

**Scope additions** (planned shape, subject to detailed design when the cycle starts):

- **New state quantity**: `p` (linear momentum, vector with `px` / `py` components — state, scoped per phase per body).
- **New rule families** in a dedicated `physics/domain/collision_laws.py`:
  - `momentum.definition` — `p = m·v` per axis (forward + 2 inverses), per phase, per body.
  - `momentum.conservation_collision` — Σ p[before] = Σ p[after] across the collision phase pair, per axis. Gated by collision-type tag.
  - `collision.elastic` — kinetic-energy conservation across collision in addition to momentum conservation.
  - `collision.perfectly_inelastic` — bodies share final velocity (`vm[after, body_i] = vm[after, body_j]`).
  - `collision.coefficient_of_restitution` — for partially elastic collisions, COR `e ∈ [0, 1]` relates relative velocities before and after.
- **New regime tags**: `collision_elastic`, `collision_inelastic`, `collision_perfect_inelastic` (mutually exclusive, applied to the segment representing the instantaneous collision interaction).
- **Mapper change**: `InteractionSpec(type="collision")` becomes a real conversion path instead of a silent drop — produces `RelationSpec(kind="momentum_conservation_axis", ...)` family or analogous.
- **Stage 3**: `collision_out_of_scope_v3` warning is removed; collision exercises become `ready` outcome.

**Backward compatibility**: existing v3.0 fixtures and exercises do not change — collision is purely additive. The `tags=()` propagation continues; collision rules can carry `student_shortcut`/`textbook_form` tags from the start (matcher cycle dependency).

### v3.y — Oscillations (ταλαντώσεις)

**Scope additions** (preliminary, full design when the cycle starts):

- **New state quantities**: `omega` (angular frequency, body constant), `T` (period, body constant), `phi_0` (phase offset, body constant), `A` (amplitude, body constant).
- **New rule families** in `physics/domain/oscillation_laws.py`:
  - `oscillation.simple_harmonic_definition` — `x(t) = A·cos(ω·t + φ_0)` and the corresponding `v(t)`, `a(t)` derivatives, plus all inverses.
  - `oscillation.energy_definition` — `E_total = ½·k·A² = ½·m·ω²·A²` linking spring-energy formulation to motion parameters.
  - `oscillation.spring_force` — `F_spring = -k·x` (Hooke's law as a force-position rule).
  - `oscillation.period_spring` — `T = 2π·sqrt(m/k)` for spring-mass systems.
- **New regime tag**: `simple_harmonic_motion` (mutually exclusive with `constant_acceleration` and `uniform_velocity` for that segment — SHM has time-varying `a`, can't be modelled with the const-accel rule pool).
- **Spring quantity** `k` (segment, body constant per spring) and the previously reserved `physics/domain/linking_laws.py` slot (currently empty per the v3.0 docstring) becomes the home for spring coupling rules.

**Note on order**: oscillations come *after* collisions because Greek HS curriculum sequences them this way (κρούσεις in Β' Λυκείου, ταλαντώσεις in Γ' Λυκείου for general track / continuing into university physics for the science track) — and because the spring-coupling infrastructure (`linking_laws.py` reserved file) remains conceptually clean to add once collisions are proven.

### Beyond v3.y — explicitly deferred without commitment

These are recorded so they are not silently re-discovered as "future scope" gaps; they are **not** roadmap commitments:

- **Rotation** (περιστροφική κίνηση): introduces a new axis frame (angular: `θ`, `ω`, `α_rot`) and torque (`τ`). Likely needs a new canonical domain `rotation.*` and new event names. Compatible with v3.0 architecture but a real design exercise — not slated.
- **Pulleys / Atwood machines**: rope tension across pulley changes force direction; needs `rope_constraint_rules` per `linking_laws.py` future scope. Out of v3.x; v3.y at earliest, depending on whether textbook coverage demands it.
- **Cross-frame interactions** (e.g. inclined body in contact with a flat-floor body): needs rotation matrix between frames per CD-2. No urgency.
- **Thermodynamics, electricity, optics, waves**: subject-level expansions. Each requires its own physics-module-level design (not a families-list extension). The architecture is ready in principle (the `subject_modules/physics/` directory could host `physics/thermodynamics/` if the rule shape generalizes); in practice each is a multi-week design decision, not a sprint.

### How the roadmap constrains v3.0 decisions

This roadmap exists because v3.0 must reserve forward-compat hooks **only** for chapters that are actually planned. Concrete v3.0 implications:

- **`KNOWN_REGIME_TAGS`** does not include collision-specific tags (`collision_elastic`, etc.) yet, but the `regime_rule_registry.py` file is structured to make adding them trivial — the v3.0 implementer must NOT introduce a different tag-system architecture that would block this.
- **`PhysicsEvent`** stays at `{APEX, GROUND_IMPACT, SAME_LEVEL}` for v3.0; collision is **not** modelled as a `PhysicsEvent` per OQ-2 (it is a cross-body interaction handled via `InteractionSpec`). This boundary holds for v3.x — collisions extend `InteractionSpec`, not `PhysicsEvent`.
- **`linking_laws.py`** is left empty in v3.0 as a reserved slot (per the existing docstring). v3.x collision laws live in `collision_laws.py` (new file), not `linking_laws.py` (which is reserved for spring/rope coupling — used in v3.y).
- **`families.md`** has `status: reserved | active | deprecated` — no v3.0 entry uses `reserved`, but the field exists so v3.x families that arrive ahead of their PR can be staged with `status: reserved`.
- **No `rotation.*` / `oscillation.*` / `momentum.*` domain** in the v3.0 family naming convention list. Adding any of these is a v3.x PR concern, not v3.0.

The roadmap is reviewed at the start of each minor-version cycle; if Greek curriculum changes shift collisions or oscillations earlier/later, the order updates and the v3.0 reservations stay intact (no v3.0 work depends on the order, only on the existence of the chapters as future scope).

---

## Deferred Features (post-v3.0)

Items recorded as conscious deferrals — not implementation gaps. Each has a clear future-work shape; none blocks v3.0 shipping. Listed here so they don't get re-discovered as "open questions" on every architecture re-read.

### DF-1: Stage 2 error message strings (×23)

**What**: per-error-code Greek/English `message` and `suggestion` templates for the `_SUGGESTION_TEMPLATES` dict in `physics/domain/parsed_exercise.py`. The **format** is contractually fixed (Stage 2 section, "Feedback bullet format"); the **content** — the actual phrasing for each of the 23 catalogue codes (`unknown_phase_in_event`, `timeline_gap`, `tag_coherence_*`, `frame_mismatch_in_relation`, etc.) — is open.

**Why deferred**: linguistic work, not architectural. Each template needs nuance (helpful without giving away the answer; bilingual where the LLM-facing text is English and student-facing text is Greek). Best done by someone who has read enough Stage 2 retry logs to know which phrasings actually unblock the LLM.

**Cost when picked up**: ~1 day for someone fluent in both the architecture and Greek physics terminology. ~46 strings (23 × 2).

**When to do**: after the first batch of Stage 2 retries hits production data. The retry logs will show which codes fire most often and which phrasings the LLM responds to best — without that data, templates written upfront are guesses.

### DF-2: Greek keyword → tag map for `_precompute_correction_key` (×50–80 entries)

**What**: exhaustive map of Greek surface phrases to regime tags, used by `_precompute_correction_key(statement)` to build the lookup key for the correction store (see RQ-15). The current map is partial (~10 entries, ends in `# ... etc.`).

**Why deferred**: SME work. The shape is decided (the map is `dict[str, str]`, value is one of 13 known regime tags), but the entries require physics-curriculum judgment: which Greek paraphrases of "rough surface" should match `rough_surface` (obvious: «τραχύ», «τριβή»; less obvious: «επιφάνεια με τριβή», «μη λεία»); which «ρίψη» variants are `projectile_launch` vs `free_flight` (context-dependent — handled by polysemy-tolerant entries that match both); whether implicit-direction phrases like «αφήνεται από ηρεμία στο κεκλιμένο» should infer `sliding_down` (judgment call: yes if precision matters, no if precision is left to the LLM in CoT).

**Cost when picked up**: ~1–2 days SME work. ~50–80 entries with judgment per entry.

**When to do**: after the first ~50 real-world exercises have been ingested. Real statements reveal which phrasings actually appear; a map written upfront over-fits to imagined statements.

**Risk if delayed**: the correction store accumulates auto-harvested entries but `query_by_text` (Jaccard fallback) is less precise than `query(exercise)` with a good keyword key. Concretely: corrections fire less often, the LLM repeats more mistakes, Stage 2 retry rate stays higher than necessary. Annoying, not blocking.

**Bootstrap map (~20 unambiguous entries) — ship now, expand on first real-world batch.** These are the Greek surface phrases whose mapping to a `KNOWN_REGIME_TAGS` value is unambiguous and not context-dependent. They cover the recurring vocabulary of the 7 acceptance fixtures (RQ-11) plus the most common Greek high-school motion descriptions; no judgment calls (polysemic and ambiguous phrases stay deferred per the «Why deferred» note above).

```python
# physics/ingestion/engine/regime_rule_registry.py — bootstrap entries
# (alphabetical by Greek key; lowercase Greek matched against `statement.lower()`)
_BOOTSTRAP_KEYWORD_TAGS: dict[str, str] = {
    # ── Surface and friction ──
    "λείο":               "no_friction",        # smooth (singular neuter)
    "λεία":               "no_friction",        # smooth (singular feminine)
    "χωρίς τριβές":       "no_friction",        # without friction
    "χωρίς τριβή":        "no_friction",        # without friction (sing.)
    "τραχύ":              "rough_surface",      # rough (singular neuter)
    "τραχιά":             "rough_surface",      # rough (singular feminine)
    "τριβή":              "rough_surface",      # friction (noun)
    "συντελεστή τριβής":  "rough_surface",      # coefficient of friction
    # ── Inclined plane ──
    "κεκλιμένο επίπεδο":  "inclined_plane",
    "κεκλιμένη επιφάνεια": "inclined_plane",
    "γωνία κλίσης":       "inclined_plane",     # angle of slope
    # ── Projectile / free flight ──
    "ελεύθερη πτώση":     "free_flight",
    "αφήνεται να πέσει":  "free_flight",        # released to fall
    "αφήνεται από ηρεμία": "free_flight",       # released from rest (motion downward; sliding direction left to LLM)
    "οριζόντια εκτόξευση": "projectile_launch", # horizontal projectile launch
    "πλάγια εκτόξευση":   "projectile_launch",  # oblique projectile launch
    "εκτοξεύεται με γωνία": "projectile_launch", # launched at an angle
    # ── Multi-body coupling ──
    "κινούνται μαζί":     "constant_acceleration_shared",  # move together
    "με κοινή επιτάχυνση": "constant_acceleration_shared",  # with common acceleration
    "σε επαφή χωρίς ολίσθηση": "constant_acceleration_shared",  # rigid contact, no slip
    # ── Motion type ──
    "ομαλή κίνηση":       "uniform_velocity",   # uniform (constant-velocity) motion
    "σταθερή ταχύτητα":   "uniform_velocity",   # constant speed
    "σταθερή επιτάχυνση": "constant_acceleration",  # constant acceleration
}
```

What is **deliberately omitted** from the bootstrap map (deferred to SME pass):

- `"ρίψη"` — polysemic (`projectile_launch` vs `free_flight` depending on whether a horizontal speed is given). Disambiguation belongs in CoT, not in surface keywords.
- `"εκτοξεύεται"` (bare verb) — same polysemy as «ρίψη»; the bootstrap entries above are only the qualified forms («εκτοξεύεται με γωνία», «οριζόντια εκτόξευση», «πλάγια εκτόξευση») where the qualifier resolves the ambiguity.
- `"ολίσθηση"` / `"ανηφορικά"` / `"κατηφορικά"` — direction inference (`sliding_down` vs `sliding_up`) is judgement-heavy and depends on whether the body's initial velocity is up or down the slope. Left to CoT extraction; the canonicalizer never infers these.
- `"σύγκρουση"` / `"κρούση"` — collision keywords. v3.0 maps these to `interaction_type="collision"` at the LLM extraction layer, not to a regime tag — the correction-store key uses regime tags only, and collision exercises are handled separately via `outcome_code="needs_review"` (OQ-2 / CD-5).
- `"νήμα"` / `"τάση νήματος"` — rope coupling is out of scope for v3.0 (`linking_laws.py` reserved). No regime tag exists yet; adding the keyword would map to nothing.

The bootstrap map covers the 7 acceptance fixtures' statements completely. Real-world expansion (the 50–80 estimated full-coverage size) follows the SME pass once production statements are available.

### DF-3: `corrections.json` future schema versioning policy

**What**: when the JSON schema of `corrections.json` evolves in a future v3.x (e.g. add a `confidence: float` field, rename `harvest_stage` → `harvested_in_stage`), how do existing entries migrate?

**Why deferred**: small strategic decision, not needed until the first schema change actually happens. Three options:

1. **Sequential `schema_version: int` + migrate-on-load**. Loader has a chain of small `_migrate_v1_to_v2`, `_migrate_v2_to_v3` functions. Atomic field-level transforms. Simple.
2. **Semver `schema_version: "1.2.0"`**. Major bump = breaking, minor = additive, patch = bug-fix. Heavier ceremony; useful if the schema branches (rare for an internal artifact).
3. **No version, soft migration**. Loader fills missing fields with defaults; renamed fields read both old and new names for one release. Lowest ceremony; silent migrations are risky if the SME doesn't realise their old corrections are now interpreted differently.

**Recommendation**: Option 1 (sequential + migrate-on-load) when first needed. Cheapest, most explicit, most reviewable in PRs.

**When to do**: at the moment of the first schema change, not before. Picking now is premature optimisation; the first schema change will reveal which option fits the actual delta best.

---
