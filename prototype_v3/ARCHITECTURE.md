# prototype_v3 — Architecture Plan

## Context

Το `prototype_v2` (branch: `codex/before-multy-body-refactor`) είναι physics-only.
Έχει τέσσερα βασικά προβλήματα:

1. **Solver coupling** — `RuleVariant`, `QuantityRef`, `State` είναι physics objects αλλά τα χρησιμοποιεί ο BFS solver → ο solver εξαρτάται από physics.
2. **Ένας μόνο solver** — `path_discovery/engine/` περιέχει μόνο BFS, δεν υπάρχει χώρος για symbolic solver.
3. **Mixed LLM infra** — `llm_ingestion/` ανακατεύει generic LLM infrastructure με physics-specific parsing.
4. **Hardcoded scenarios** — 7 projectile scenarios × (hardcoded phases + hardcoded constraints + hardcoded families). Η διαφορά μεταξύ τους είναι μόνο ποιο event συμβαίνει σε κάθε phase.

Στόχος: `prototype_v3` με multi-subject support (physics, math, ...), subject-agnostic solvers, και event-driven constraint inference που εξαλείφει τα hardcoded scenarios.

---

## Μέρος Α — Multi-Subject Αρχιτεκτονική

### Τι Μετακινείται στο shared_kernel

`RuleVariant`, `QuantityRef`, `SolverState` φεύγουν από physics → `shared_kernel/domain/`:

| v2 | v3 | Αλλαγή |
|---|---|---|
| `physics/domain/rule_models.py` → `RuleVariant` | `shared_kernel/domain/rule_variant.py` | Move + import fix |
| `physics/domain/quantity_ref.py` → `QuantityRef` | `shared_kernel/domain/quantity_ref.py` | Move only |
| `physics/domain/state.py` → `State` | `shared_kernel/domain/solver_state.py` → `SolverState` | Move + rename |

### Solver Split

| v2 | v3 |
|---|---|
| `path_discovery/engine/` (BFS μόνο) | `path_discovery/engines/numerical_bfs/` |
| — | `path_discovery/engines/symbolic/` (placeholder) |

Ο BFS solver αλλάζει μόνο imports — παίρνει `RuleVariant`/`SolverState` από `shared_kernel`.

### LLM Infra Split

| v2 | v3 |
|---|---|
| `llm_ingestion/engine/openai_adapter.py` | `llm_core/openai_adapter.py` (generic, no physics) |
| `llm_ingestion/engine/correction_store.py` | `llm_core/correction_store.py` (generic) |
| Υπόλοιπα `llm_ingestion/` | `subject_modules/physics/ingestion/` (physics-specific) |

### Dependency Graph

```
ΠΡΙΝ (v2):
  path_discovery/engine ──────► physics/domain  ✗ (coupling)
  llm_ingestion/ ─────────────► physics/domain  ✗ (mixed)

ΜΕΤΑ (v3):
  path_discovery/engines/* ───► shared_kernel   ✓ (subject-agnostic)
  llm_core ───────────────────► (nothing)        ✓ (pure infra)
  physics/ingestion ──────────► llm_core + physics/domain  ✓
  math/ (future) ─────────────► shared_kernel   ✓
```

---

## Μέρος Β — Event-Driven Scenario Architecture

### Το Πρόβλημα με τα 7 Projectile Scenarios

Όλα έχουν **ίδιο regime** (free flight) — διαφέρουν μόνο στα events στα checkpoints:

| Scenario | Phases | Constraints που προστίθενται |
|---|---|---|
| `PROJECTILE_SAME_LEVEL` | p0→p1→p2 | `dy_total=0` |
| `OBLIQUE_LAUNCH` | p0→p1→p2 | `vy_p1=0` (apex) |
| `OBLIQUE_AT_TIME` | p0→p1 | κανένα extra |
| `OBLIQUE_LOWER_LANDING` | p0→p1 | `y_p1=0` |
| `HORIZONTAL_LAUNCH` | p0→p1 | `vy_p0=0` + `y_p1=0` |
| `FREE_FALL` | p0→p1 | `vy_p0=0` + `y_p1=0` |
| `VERTICAL_THROW_TO_TOP` | p0→p1 | `vy_p1=0` (y-axis μόνο) |

Όλα τα παραπάνω παράγουν `ax=0`, `ay=-g` από το free-flight regime.
Η φλυαρία βρίσκεται στο `checkpoint_constraints.py` (250+ γραμμές, 12 functions).

### Δύο Ορθογώνιες Έννοιες

```
Phase ─────── Segment ─────── Phase ─────── Segment ─────── Phase
  ↑                              ↑                              ↑
Event                          Event                          Event
(τι ισχύει ΣΤΟ σημείο)         (τι ισχύει ΣΤΟ σημείο)

               ↑                              ↑
          segment_regime               segment_regime
          (τι φυσική ισχύει ΜΕΤΑΞΥ)
```

**Events** → point constraints (στιγμιαία αλήθεια σε μια phase):

| PhysicsEvent | Constraint |
|---|---|
| `APEX` | `vy_phase = 0` |
| `GROUND_IMPACT` | `y_phase = 0` |
| `SAME_LEVEL` | `dy_total = 0` |
| `HORIZ_LAUNCH` | `vy_launch = 0` |
| `FREE_FALL_DROP` | `vy_launch = 0` (χωρίς x-axis) |

**Segment regimes** → ποιες rule families ενεργοποιούνται μεταξύ δύο phases.
Υπάρχει ήδη στο v2 ως `TAG_RULE_EFFECTS` dict στο `regime_rule_registry.py` — **δεν αλλάζει**.
Στο v3 το `ScenarioDef` παίρνει `segment_regimes: dict[tuple[str,str], list[str]]` αντί για flat `allowed_rule_families`.

### Νέο ScenarioDef (data, όχι code)

```python
# ΠΡΙΝ — hardcoded phases + flat families list
OBLIQUE_LAUNCH = ScenarioDef(
    id="oblique_launch",
    phases=(PhaseIndex("p0"), PhaseIndex("p1"), PhaseIndex("p2")),
    allowed_rule_families=("projectile.velocity_update_y", ...),  # 15+ strings
)

# ΜΕΤΑ — semantic phases + events + per-segment regimes
OBLIQUE_LAUNCH = ScenarioDef(
    id="oblique_launch",
    phases=("launch_0", "apex_1", "impact_2"),
    body_count=1,
    phase_events={"apex_1": PhysicsEvent.APEX, "impact_2": PhysicsEvent.GROUND_IMPACT},
    segment_regimes={
        ("launch_0", "apex_1"):  ["free_flight", "constant_acceleration"],
        ("apex_1",   "impact_2"): ["free_flight", "constant_acceleration"],
    },
)
```

### Νέος skill_rules.py — 1 function αντί για 11

```python
# ΠΡΙΝ — 11 ξεχωριστές functions
def oblique_launch_rules(body): ...
def free_fall_rules(body): ...
def horizontal_launch_rules(body): ...
# ... x11

# ΜΕΤΑ — 1 generic
def rules_for_exercise(exercise: ParsedExercise, body: int) -> tuple[RuleVariant, ...]:
    seg_families = resolve_segment_rule_families(exercise.regime_segments)
    return (
        all_physics_rules(exercise.phases, body, seg_families)  # ήδη υπάρχει
        + infer_event_constraints(exercise.phase_events, body)  # καινούργιο
    )
```

---

## Μέρος Γ — ScenarioDef vs ParsedExercise (Separation of Concerns)

### Αρχιτεκτονική Απόφαση

Το `ScenarioDef` **δεν εμπλέκεται** στο extraction pipeline.
Είναι **organizational concept μόνο** — template library για teachers/curriculum.

```
LLM ingestion
    ↓
ParsedExercise(phases, phase_events, segment_regimes, known, unknown)
    ↓
rules_for_exercise()   ← δεν ξέρει ScenarioDef
    ↓
BFS solver

━━━━━━━━━━━━━━━━━━━━━ ξεχωριστό ━━━━━━━━━━━━━━━━━━━━━

ScenarioDef registry  ← curriculum / teacher UI μόνο
```

### Τι Σημαίνει για το LLM Output

```python
# ΠΡΙΝ — LLM βγάζει scenario_id → registry lookup → phases + families
{"scenario_id": "oblique_launch", "givens": [...], "goal": {...}}

# ΜΕΤΑ — LLM βγάζει self-contained ParsedExercise
ParsedExercise(
    phases=("launch_0", "apex_1", "impact_2"),
    phase_events={"apex_1": "apex", "impact_2": "impact"},
    segment_regimes=[
        {"from_phase": "launch_0", "to_phase": "apex_1",
         "tags": ["free_flight", "constant_acceleration"]},
        ...
    ],
    known={...},
    unknown="dx_launch_0_impact_2_b1",
)
```

Δεν υπάρχει `scenario_id`. Η άσκηση εκφράζει τον εαυτό της πλήρως.

---

## Μέρος Δ — Extraction Pipeline Αλλαγές

### Τι Αλλάζει στο LLM Extraction

#### `prompt_builder.py` — 4 αλλαγές

1. **Αφαίρεση `scenario_id`** από το required JSON shape + όλα τα examples (9 examples ενημερώνονται)
2. **Semantic phase naming** — rule αλλάζει από `"Phase ids: p0, p1, p2"` σε `"{event}_{index}"`:
   ```
   ΠΡΙΝ: {"phase_id": "p1", "event": "apex"}
   ΜΕΤΑ: {"phase_id": "apex_1", "event": "apex"}
   ```
3. **Chain-of-thought scratchpad** πριν το JSON για complex exercises:
   ```
   Πριν βγάλεις JSON:
   1. Πόσα σώματα και τι κάνει το καθένα;
   2. Ποια events συμβαίνουν και σε ποια σειρά;
   3. Τι φυσική ισχύει μεταξύ κάθε ζεύγους phases;
   4. Τι δίνεται και τι ζητείται;
   ```
4. **Structured outputs** — αντί για "return JSON only", Pydantic schema στο API call:
   ```python
   response = client.beta.chat.completions.parse(
       model="gpt-4o",
       messages=[...],
       response_format=ParsedExercise,
   )
   ```

#### `regime_rule_registry.py` — 1 αλλαγή

- Αφαίρεση `build_dynamic_scenario_def()` — δεν χρειάζεται πια
- `TAG_RULE_EFFECTS`, `resolve_rule_families_from_tags()`, `resolve_segment_rule_families()` **παραμένουν unchanged**
- **Bug fix**: `resolve_rule_families_from_segments()` είχε γνωστό transitional bug (global excludes εφαρμόζονταν σε όλα τα segments). Στο v3 χρησιμοποιείται αποκλειστικά το `resolve_segment_rule_families()` (per-segment) → bug φτιάχνεται αυτόματα.

#### `mappers.py` — πλήρης αντικατάσταση

```python
# ΠΡΙΝ — ScenarioDef registry lookup
def to_exercise_context(extraction):
    if extraction.scenario_id in SCENARIOS:
        scenario = resolve_scenario(extraction.scenario_id)
        return ExerciseContext(scenario_id=scenario.id, ...)

# ΜΕΤΑ — απευθείας από extraction data
def to_parsed_exercise(extraction) -> ParsedExercise:
    return ParsedExercise(
        phases=phases_from_events(extraction.phase_events),
        phase_events={e.phase_id: e.event for e in extraction.phase_events},
        segment_regimes=resolve_segment_rule_families(extraction.regime_segments),
        known=build_known_refs(extraction.givens),
        unknown=build_goal_ref(extraction.goal),
    )
```

#### `correction_store.py` — 1 μικρή αλλαγή

Lookup γίνεται by `regime_tags` only — `scenario_id` πάντα `None`.

#### `scoped_quantity_builder.py` — UNCHANGED

Symbol canonicalization (`v0 → vm`, `theta → th`, κτλ.) + QuantityRef construction.
Δουλεύει αυτόματα με semantic phase naming (περνάει το phase string as-is).

#### `response_parser.py` — schema update

Αφαίρεση `scenario_id` field από το parsed schema.

---

## Μέρος Ε — Πλήρης Κατάλογος Αλλαγών

### ΔΙΑΓΡΑΦΟΝΤΑΙ

| Αρχείο | Λόγος |
|---|---|
| `physics/domain/checkpoint_constraints.py` | Absorbed από event-driven inference (`events.py`) |
| `regime_rule_registry.py::build_dynamic_scenario_def()` | ScenarioDef φεύγει από extraction |
| `scenario_id` field παντού στο extraction | ScenarioDef → organization only |
| 10 per-scenario functions στο `skill_rules.py` | Αντικαθίστανται από 1 generic |
| `PhaseIndex` + constraint `startswith("p")` | Semantic naming το αντικαθιστά |

### ΠΡΟΣΤΙΘΕΝΤΑΙ

| Αρχείο | Περιεχόμενο |
|---|---|
| `physics/domain/events.py` | `PhysicsEvent` enum + `event_constraints(event, phase_id, body)` |
| `shared_kernel/domain/rule_variant.py` | `RuleVariant` (moved από physics) |
| `shared_kernel/domain/quantity_ref.py` | `QuantityRef` (moved από physics) |
| `shared_kernel/domain/solver_state.py` | `SolverState` (moved + renamed από `State`) |
| `llm_core/openai_adapter.py` | Generic OpenAI adapter (moved από llm_ingestion) |
| `llm_core/correction_store.py` | Correction store (moved από llm_ingestion) |
| `path_discovery/engines/numerical_bfs/` | BFS engine (moved + renamed) |
| `path_discovery/engines/symbolic/` | Placeholder για sympy |
| `subject_modules/physics/ingestion/` | Physics-specific LLM parsing (moved από llm_ingestion) |
| `subject_modules/math/` | Placeholder |

### ΑΛΛΑΖΟΥΝ

| Αρχείο | Τι αλλάζει |
|---|---|
| `physics/domain/scenario.py` | `ScenarioDef` χάνει `allowed_rule_families` + `PhaseIndex`, παίρνει `phase_events` + `segment_regimes` + semantic phase strings |
| `physics/domain/skill_rules.py` | 11 functions → 1 generic `rules_for_exercise()` |
| `physics/ingestion/engine/prompt_builder.py` | Αφαίρεση scenario_id, semantic phase naming, scratchpad, structured outputs |
| `physics/ingestion/engine/mappers.py` | `to_exercise_context()` → `to_parsed_exercise()`, χωρίς registry lookup |
| `physics/ingestion/engine/response_parser.py` | Schema: αφαίρεση scenario_id field |
| `physics/ingestion/engine/correction_store.py` | Lookup by regime_tags only |
| `path_discovery/engine/discovery_engine.py` | Imports από shared_kernel |
| `path_discovery/engine/goal_reaching.py` | Imports από shared_kernel |

### ΠΑΡΑΜΕΝΟΥΝ UNCHANGED

| Αρχείο | |
|---|---|
| `physics/domain/core_laws.py` | Όλοι οι κινηματικοί νόμοι |
| `physics/domain/dynamics_laws.py` | Newton, βαρύτητα, τριβή |
| `physics/domain/structural_laws.py` | Segment composition |
| `physics/domain/linking_laws.py` | State↔segment links |
| `physics/domain/encounter_rules.py` | Cross-body linking |
| `physics/domain/relation_spec.py` | RelationSpec |
| `physics/domain/quantities.py` | Helper builders |
| `physics/domain/policies.py` | Constants |
| `physics/domain/derived_shortcuts.py` | Shortcuts |
| `physics/ingestion/engine/scoped_quantity_builder.py` | Symbol canonicalization + QuantityRef build |
| `physics/ingestion/engine/regime_rule_registry.py` (κυρίως) | `TAG_RULE_EFFECTS`, `resolve_segment_rule_families()` |
| BFS αλγόριθμος | Ίδια λογική, μόνο import fix |
| Teacher path generation flow | Unchanged |
| Student evaluation flow | Unchanged |

---

## Τελική Δομή prototype_v3/

```
prototype_v3/
├── shared_kernel/
│   ├── domain/
│   │   ├── value_object.py        # unchanged
│   │   ├── exceptions.py          # unchanged
│   │   ├── rule_variant.py        # ← MOVED από physics/domain/rule_models.py
│   │   ├── quantity_ref.py        # ← MOVED από physics/domain/quantity_ref.py
│   │   └── solver_state.py        # ← MOVED+RENAMED από physics/domain/state.py
│   └── contracts/                 # unchanged
│
├── path_discovery/
│   ├── domain/                    # unchanged (path, path_step, path_tree)
│   ├── engines/
│   │   ├── numerical_bfs/         # ← RENAMED από engine/ + import fix
│   │   └── symbolic/              # ← NEW placeholder
│   └── application/               # unchanged
│
├── llm_core/                      # ← NEW (generic only)
│   ├── openai_adapter.py          # ← MOVED από llm_ingestion/engine/
│   └── correction_store.py        # ← MOVED από llm_ingestion/engine/
│
├── subject_modules/
│   ├── physics/
│   │   ├── domain/
│   │   │   ├── events.py          # ← NEW: PhysicsEvent + event_constraints()
│   │   │   ├── scenario.py        # CHANGED: phase_events + segment_regimes
│   │   │   ├── skill_rules.py     # CHANGED: 11→1 function
│   │   │   ├── core_laws.py       # unchanged
│   │   │   ├── dynamics_laws.py   # unchanged
│   │   │   ├── structural_laws.py # unchanged
│   │   │   ├── linking_laws.py    # unchanged
│   │   │   ├── encounter_rules.py # unchanged
│   │   │   ├── relation_spec.py   # unchanged
│   │   │   ├── quantities.py      # unchanged
│   │   │   ├── derived_shortcuts.py # unchanged
│   │   │   └── policies.py        # unchanged
│   │   │   # checkpoint_constraints.py → DELETED
│   │   ├── engine/                # unchanged
│   │   └── ingestion/             # ← MOVED από llm_ingestion/
│   │       ├── engine/
│   │       │   ├── prompt_builder.py        # CHANGED (4 αλλαγές)
│   │       │   ├── response_parser.py       # CHANGED (schema)
│   │       │   ├── regime_rule_registry.py  # CHANGED (remove build_dynamic)
│   │       │   ├── scoped_quantity_builder.py # unchanged
│   │       │   └── mappers.py               # CHANGED (no registry lookup)
│   │       └── application/                 # MOVED
│   └── math/                      # ← NEW placeholder
│
├── exercise/
│   ├── domain/exercise.py         # import fix (shared_kernel)
│   └── fixtures/physics/          # REORGANISED
│
├── bootstrap/                     # unchanged
├── student_input_parser/          # import fix only
├── submission_evaluation/         # import fix only
└── interfaces/                    # import fix only
```

---

## Μέρος ΣΤ — Fixes στα Τριγωνομετρικά Laws

### Πρόβλημα 1 — Λείπουν Αντίστροφες Αποσυνθέσεις

Υπάρχουν `vx = vm·cos(θ)` και `vy = vm·sin(θ)` αλλά λείπουν οι αντίστροφες.
Αν ο solver έχει `vx + θ` ή `vy + θ` ή `vx/vy + vm`, δεν μπορεί να βρει `vm` ή `θ`.

**Fix** — 4 νέα RuleVariants στο `projectile_launch_decomposition_rules()` στο `core_laws.py`:

```python
RuleVariant(needs=(vx, th), produces=vm,
    compute_fn=lambda *, vx, th: vx / cos(radians(th)),  # guard: th ≠ 90°
)
RuleVariant(needs=(vy, th), produces=vm,
    compute_fn=lambda *, vy, th: vy / sin(radians(th)),  # guard: th ≠ 0°
)
RuleVariant(needs=(vx, vm), produces=th,
    compute_fn=lambda *, vx, vm: degrees(acos(vx / vm)),
)
RuleVariant(needs=(vy, vm), produces=th,
    compute_fn=lambda *, vy, vm: degrees(asin(vy / vm)),
)
```

### Πρόβλημα 2 — Hardcoded `"p0"` στο `projectile_launch_pair_laws`

```python
# ΠΡΙΝ — hardcoded start phase
def projectile_launch_pair_laws(end_phase: str, body: int = 1):
    projectile_launch_decomposition_rules("p0", body)  # ← πάντα p0

# ΜΕΤΑ — parametric
def projectile_launch_pair_laws(start_phase: str, end_phase: str, body: int = 1):
    projectile_launch_decomposition_rules(start_phase, body)
```

Απαραίτητο για v3 με semantic phase naming (`launch_0`, όχι `p0`).

### Πρόβλημα 3 — Sign του `vy` (event-driven)

Τώρα: `inverse_magnitude_vy` πάντα θετικό, `inverse_magnitude_vy_downward` πάντα αρνητικό.
Ο BFS δοκιμάζει και τα δύο — μπορεί να επιστρέψει λάθος πρόσημο.

**Fix** — το `GROUND_IMPACT` event εγχέει το signed variant απευθείας στο `events.py`:

```python
def event_constraints(event: PhysicsEvent, phase_id: str, body: int):
    if event == PhysicsEvent.GROUND_IMPACT:
        return (
            RuleVariant(needs=(), produces=y_phase,
                compute_fn=lambda: 0.0),                    # y = 0
            RuleVariant(needs=(vm, vx), produces=vy_phase,
                compute_fn=lambda *, vm, vx: -sqrt(vm²-vx²)),  # vy < 0 (descending)
        )
    if event == PhysicsEvent.APEX:
        return (
            RuleVariant(needs=(), produces=vy_phase,
                compute_fn=lambda: 0.0),                    # vy = 0
        )
    if event == PhysicsEvent.HORIZ_LAUNCH:
        return (
            RuleVariant(needs=(), produces=vy_phase,
                compute_fn=lambda: 0.0),                    # vy_launch = 0
        )
```

Το sign δεν αποφασίζεται τυχαία από τον BFS — είναι **δεδομένο από το event**.

### Πρόβλημα 4 — Hardcoded `"p0"` Διάσπαρτα στον Κώδικα

Τα hardcoded phases εμφανίζονται σε τρεις κατηγορίες:

**Κατηγορία Α — Εξαλείφονται αυτόματα στο v3 (no action needed)**

- `skill_rules.py` per-scenario functions (lines 176-237): φεύγουν με το 11→1 refactor
- `core_laws.py` convenience wrappers (`projectile_same_level_core_laws`, `projectile_launch_core_laws`, `vertical_throw_to_top_core_laws`): γίνονται dead code — δεν τα καλεί κανείς

**Κατηγορία Β — Ήδη στο plan (Πρόβλημα 2 παραπάνω)**

- `projectile_launch_pair_laws` → fix με `start_phase` parameter ✓

**Κατηγορία Γ — Νέα, δεν ήταν στο plan**

Μέσα στο `all_physics_rules()` (το function που χρησιμοποιεί το v3):

```python
# ΠΡΙΝ — check ενάντια σε hardcoded string
if start_phase == "p0" and "projectile.decomposition_horizontal" in allowed_families:
    launch_decomposition_enabled = True
...
local_rules.extend(projectile_launch_decomposition_rules("p0", body))

# ΜΕΤΑ — χρησιμοποιεί το πρώτο phase_id δυναμικά
if i == 0 and "projectile.decomposition_horizontal" in allowed_families:
    launch_decomposition_enabled = True
...
local_rules.extend(projectile_launch_decomposition_rules(phase_ids[0], body))
```

Και τα δύο ανήκουν στο `skill_rules.py` → `core_laws.py`.

### Αρχεία που Αφορούν τα Fixes

| Fix | Αρχείο |
|---|---|
| 4 inverse trig rules | `physics/domain/core_laws.py` |
| `start_phase` parameter σε `projectile_launch_pair_laws` | `physics/domain/core_laws.py` |
| Sign via event context | `physics/domain/events.py` |
| `if start_phase == "p0"` → `if i == 0` | `physics/domain/skill_rules.py` |
| `launch_decomposition_rules("p0")` → `(phase_ids[0])` | `physics/domain/skill_rules.py` |

---

## Verification

1. `pytest prototype_v3/tests/` — όλα τα tests πρέπει να περνάνε
2. `python -c "from prototype_v3.path_discovery.engines.numerical_bfs.discovery_engine import discover_paths"` — χωρίς physics import error
3. Ένα projectile exercise end-to-end: LLM → ParsedExercise (χωρίς scenario_id) → rules_for_exercise → BFS → paths
4. Streamlit app: `streamlit run prototype_v3/interfaces/streamlit/app.py`
