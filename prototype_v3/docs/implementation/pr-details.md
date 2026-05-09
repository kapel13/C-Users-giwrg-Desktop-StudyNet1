# PR Details — prototype_v3

> Companion to `IMPLEMENTATION_PLAN.md`. For each of the 28 v3.0 PRs (PR-00 + PR-01..PR-04 + PR-04b + PR-05..PR-14 + PR-15a + PR-15b + PR-16..PR-25a) + the v3.x deferred PR-25b: scope, files touched, ARCHITECTURE.md anchors, acceptance criteria, dependencies, and a concrete review checklist.
>
> **All ARCHITECTURE.md section names below refer to `prototype_v3/ARCHITECTURE.md` unless prefixed with `v2`.**

---

## Phase 0 — Project scaffolding (PR-00)

### PR-00 — Repo tooling: `pyproject.toml`, `pytest.ini`, `.pre-commit-config.yaml`, `.ruff.toml`

**Goal**: ship the build/test/lint scaffolding every subsequent PR depends on. No production code, no v3 logic — just the tooling skeleton so `pytest`, `ruff`, and `pre-commit` run cleanly from a fresh checkout.

**Files** (created):
```
prototype_v3/
├── pyproject.toml            (dependencies, build config, coverage config)
├── pytest.ini                (or [tool.pytest.ini_options] inside pyproject.toml — pick one, document)
├── .pre-commit-config.yaml   (ruff check, ruff format, pytest -m "not live")
└── .ruff.toml                (line length, target python, rule selections)
```

**Key implementation notes**:
1. **`pyproject.toml`** declares:
   - Python ≥ 3.11 (matches v2 baseline)
   - Runtime deps: `pydantic>=2.5`, `openai>=1.0`, `streamlit` (for PR-22), nothing else mandatory at this phase
   - Dev deps: `pytest>=7.4`, `pytest-cov`, `ruff`, `pre-commit`
   - `[tool.coverage.run]` source = `["prototype_v3"]`, omit student-side and UI per `testing-and-ci.md §6` exclusions
   - `[tool.coverage.report]` `fail_under = 80`
2. **`pytest.ini`** (or `[tool.pytest.ini_options]`):
   - `testpaths = ["prototype_v3/tests"]`
   - `markers = ["live: requires real LLM API key (manual / nightly)"]`
   - Default: `--strict-markers -m "not live"`
3. **`.pre-commit-config.yaml`**: `ruff check` + `ruff format` (auto-fix safe), `pytest -m "not live" --maxfail=1` (fast smoke). No mypy at PR-00 — added later only if value is shown.
4. **`.ruff.toml`**: line length 110, target `py311`, ignore `E501` only in `families.md`-adjacent generated docstrings if any.

**Acceptance criteria**:
- Fresh `pip install -e .[dev]` succeeds.
- `pre-commit run --all-files` passes on the empty/skeleton repo.
- `pytest` runs (zero tests collected is OK — exits 0 with `-p no:cacheprovider`-equivalent).
- `ruff check prototype_v3/` exits 0.

**Dep**: none. Lands first.

---

## Phase 1 — Foundation (PR-01 … PR-04)

### PR-01 — `shared_kernel/domain` — generic solver primitives

**Goal**: ship the 5 generic types every other module imports. No physics here.

**Files** (created/filled):
```
prototype_v3/shared_kernel/domain/
├── value_object.py       (port verbatim from v2)
├── exceptions.py         (port verbatim — InvariantViolation)
├── quantity_ref.py       (REWRITE — new render() format, new from_render() classmethod)
├── rule_variant.py       (NEW — moved from v2 physics/domain/rule_models.py + tags field)
├── solver_state.py       (REWRITE — renamed from v2's State, signature() carried over)
└── __init__.py           (re-exports)
```

**ARCHITECTURE.md anchors**:
- §"Core Data Structures" — full spec for QuantityRef, RuleVariant, SolverState
- §IBD-1 — `|` separator and `from_render()` parsing rules
- §RQ-1 — exact `from_render` algorithm (including `b`-prefix validation)
- §"compute_fn kwargs convention" — input_names contract
- §"Forward-compat: rule and step tagging" — `tags` field rationale

**Key implementation notes**:
1. `QuantityRef.render()` uses `|` everywhere (breaking change vs v2's `_`). Output formats:
   - Global: `"g"`
   - Body constant: `"m|b1"`
   - State: `"vx|launch_0|b1"`
   - Segment: `"dx|launch_0|impact_2|b1"`
2. `QuantityRef.from_render(s)` is the **only** inverse-parser in the system. Validate `b`-prefix on the body field before `int(...)` — otherwise a malformed `"m|badphase"` raises `ValueError` instead of clean `InvariantViolation`. Spec example in §IBD-1.
3. `RuleVariant` gets a new optional `tags: tuple[str, ...] = ()` field for matcher forward-compat. v3.0 emits no tags; the field exists so future tagged rules don't force a whole-codebase migration.
4. `SolverState.signature()` returns the same string-based signature v2 used (cycle-detection key for state).
5. `SolverState.merge(extras: dict[str, float])` returns a new `SolverState` with extras layered on existing quantities (extras override on key collision). Used by `generate_path_trees` for per-goal `extra_known`.

**Acceptance criteria**:
- Unit tests in `tests/shared_kernel/test_quantity_ref.py`:
  - `from_render(render(ref)) == ref` for all four scope kinds (global, body_constant, state, segment)
  - Round-trips for indexed force names: `th_F1`, `fx2`, `W_F3`
  - Phase names with underscores: `launch_0`, `contact_start_1` round-trip cleanly
  - Malformed strings (`""`, `"m|badphase"`, `"x||b1"`, `"x|p1|b0"`) raise `InvariantViolation`
- `tests/shared_kernel/test_solver_state.py`: merge collision overrides, signature stability across permutations
- `tests/architecture/test_import_graph.py`: shared_kernel imports nothing from `prototype_v3.subject_modules` or `prototype_v3.path_discovery` or `prototype_v3.llm_core`.

**Dep**: none (foundation).

---

### PR-02 — `path_discovery/domain` — Path, PathStep, PathTree, path_tree_io

**Goal**: ship the data model the BFS produces and the JSON persistence layer.

**Files**:
```
prototype_v3/path_discovery/domain/
├── path_step.py          (PathStep with new tags field)
├── path.py               (Path with steps tuple, signature property)
├── path_tree.py          (PathTree with paths_saturated flag)
├── path_tree_io.py       (NEW — load_path_trees / dump_path_trees JSON)
└── __init__.py
```

**ARCHITECTURE.md anchors**:
- §"PathStep / Path / PathTree — path_discovery/domain/" — full dataclass specs with `tags` and `paths_saturated`
- §"PathTree persistence format" — JSON schema, `schema_version: 1`, what is/isn't persisted, loader sketch
- §"variant_id stability contract"

**Key implementation notes**:
1. `PathStep.tags` is propagated unchanged from `RuleVariant.tags` by the BFS. v3.0 emits `()` everywhere; do **not** introduce any tag generation in this PR.
2. `PathTree.paths_saturated` is `True` only when `len(paths) == config.max_paths` AND the queue was non-empty at exit. The flag is **set by the BFS** in PR-03; this PR just defines the field.
3. JSON wire schema (one file per exercise, `dict[goal_id, tree_blob]`):
   ```json
   { "schema_version": 1, "exercise_id": "...", "path_trees": { "alpha": { "paths": [...], "dedup_activated": false, "paths_saturated": false } } }
   ```
4. Persisted: `variant_id`, `family`, `produced` (render string), `produced_value`, `formula_text`, `tags`. **Not persisted**: `compute_fn`, `needs`, full `RuleVariant` (recompute via `all_rules_for_exercise`).
5. Loader takes `rule_library: tuple[RuleVariant, ...]` argument (built upstream). The `produced` field round-trips via `QuantityRef.from_render`.
6. `schema_version` follows DF-3: sequential `int`, migrate-on-load chain. Field add-without-rename → no version bump.

**Acceptance criteria**:
- `tests/path_discovery/test_path_tree_io.py`: dump/load round-trip preserves all fields including Greek `formula_text` (e.g. «έργο βάρους»). Loader correctly handles `schema_version: 1` with no migration.
- Loader rejects unknown `schema_version` with a clear error message.

**Dep**: PR-01.

---

### PR-03 — `path_discovery/engines/numerical_bfs` — subject-agnostic BFS

**Goal**: port v2's BFS algorithm to a subject-agnostic input contract.

**Files**:
```
prototype_v3/path_discovery/engines/numerical_bfs/
├── discovery_engine.py     (REWRITTEN — new signature, no family filter)
├── cycle_detection.py      (port verbatim — _derivation_fingerprint)
├── goal_reaching.py        (REPLACED with state.has(goal) primitive — see note)
├── path_tree_builder.py    (port v2; minimal — calls discover_paths)
└── __init__.py
```

**ARCHITECTURE.md anchors**:
- §"path_discovery/engines/numerical_bfs/" — algorithm, signature, lazy dedup
- §RQ-2 — subject-agnostic input contract (the two changes vs v2)
- §RQ-12 — `DiscoveryConfig` lives in `discovery_engine.py`
- §"Cycle detection — derivation fingerprint, not state signature"

**Key implementation notes**:
1. **New signature** (compare to v2):
   ```python
   def discover_paths(
       initial_state: SolverState,         # was: exercise: ExerciseDefinition
       goal: QuantityRef,                  # was: derived from exercise.goal
       rules: tuple[RuleVariant, ...],
       config: DiscoveryConfig | None = None,
   ) -> PathTree: ...
   ```
2. **Remove** the in-loop family filter (v2 lines 75–76):
   ```python
   # v2 — DELETE in v3:
   if active_rule_families and rule.family not in active_rule_families:
       continue
   ```
   Per-segment gating happens upstream in `regime_rule_registry.py` + `skill_rules.py`.
3. **Goal check** is now `state.has(goal)`, not `goal_reached(state, exercise.goal)`. The `goal_reaching.py` file becomes a one-liner or is collapsed — implementer's call. Document in the file header.
4. **`paths_saturated`**: at end of BFS, set the field to `True` iff `len(discovered) == config.max_paths and queue` (queue still has work). False if queue emptied or `max_depth` cut it off cleanly.
5. **Lazy dedup** — port v2 verbatim. The `visited: set[frozenset]` is None until `len(queue) > config.max_queue_size`, then seeded with all currently-queued fingerprints and stays active for the rest of the run.
6. **Numerical guards** — `try/except (ArithmeticError, ValueError)` + `is_finite_number(produced_value)` check. `is_finite_number` lives in `physics/engine/validators.py` in v2 — for v3 either move to `shared_kernel/` (small generic helper, ~3 lines: `math.isfinite(x) and not isnan(x)`) or duplicate in BFS engine. **Decision: move to `shared_kernel/domain/numeric.py`** so the solver isn't coupled to physics. This is a 3-line addition to PR-01 (or a minimal follow-up file in this PR — implementer's call, document in PR description). The same `numeric.py` ships `quantities_equal(a, b)` per **§IBD-4 (Numeric tolerance policy)** — `math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-9)` — used by fixture assertions and the future matcher. Constants `QUANTITY_REL_TOL` and `QUANTITY_ABS_TOL` are exported alongside.
7. **`DiscoveryConfig`** lives in `discovery_engine.py`, defaults: `max_depth=10`, `max_paths=200` (raised from v2's 80 — see RQ-8 note on calibration), `max_queue_size=500_000`.

**Acceptance criteria**:
- `tests/path_discovery/test_discover_paths.py`:
  - Trivial 2-rule chain (`a → b`, `b → c`) finds 1 path of length 2 from `state={a: 1.0}` with goal `c`.
  - Diamond (two paths to same goal) returns 2 paths.
  - Goal already in initial_state → returns 1 path with empty `steps`.
  - `max_depth=1` truncates correctly.
  - `max_paths=1` saturates: returns 1 path, `paths_saturated=True`.
  - Cycle: rule fires same id with new value → cycle dedup kicks in.
- `tests/architecture/test_import_graph.py`: BFS engine imports only from `shared_kernel`. **Critical: zero physics imports.**

**Dep**: PR-01, PR-02.

---

### PR-04 — `llm_core` — LLMAdapter Protocol, OpenAIAdapter, generic correction store

**Goal**: subject-agnostic LLM infrastructure. No physics imports.

**Files**:
```
prototype_v3/llm_core/
├── llm_adapter.py          (LLMAdapter Protocol — Pydantic response_format)
├── openai_adapter.py       (OpenAIAdapter — wraps openai.OpenAI client)
├── correction_store.py     (generic key→pairs lookup; opaque frozenset[str] keys)
└── __init__.py             (re-exports)
```

**ARCHITECTURE.md anchors**:
- §"llm_core/" — Protocol definition and OpenAI implementation contract
- §OD-4 — split policy (generic store here, physics wrapper in PR-17)
- §RQ-8 — provider selection at construction time

**Key implementation notes**:
1. `LLMAdapter` is a `typing.Protocol`:
   ```python
   class LLMAdapter(Protocol):
       def parse_structured(
           self,
           messages: list[dict],
           response_format: type[BaseModel],
       ) -> BaseModel: ...
   ```
   No `model: str` argument per call — the model is set at construction.
2. `OpenAIAdapter` constructor: `(api_key: str, model: str = "gpt-4o")`. Wraps OpenAI's structured-outputs API. Includes one retry on transient `httpx.HTTPStatusError` 429/5xx with exponential backoff (1s, 2s, 4s — three attempts total).
3. `correction_store.py` is a pure key→value store. Three methods:
   - `lookup(key: frozenset[str]) -> list[tuple[str, str]]` — returns `(wrong, correct)` pairs for exact key match
   - `store(key: frozenset[str], wrong: str, correct: str) -> None` — appends, deduplicates on `(wrong, correct)` exact match
   - `all_entries() -> list[tuple[frozenset[str], str, str]]` — for inspection (used by physics wrapper to do tag-only fallback)

   The store does **not** know about exercises, regimes, phases, or events — those are physics-specific concerns implemented in PR-17.
4. **Persistence**: the generic store is in-memory only; the physics wrapper (PR-17) handles the JSON file backing.

**Acceptance criteria**:
- `tests/llm_core/test_correction_store.py`: store/lookup/dedup.
- `tests/llm_core/test_openai_adapter.py`: monkeypatched `openai.OpenAI` returns a `BaseModel` instance; backoff on 429 verified; final failure raises a clean error.

**Dep**: none (parallel to PR-01..PR-03).

---

### PR-04b — `tests/architecture/test_import_graph.py` (early CI guard)

**Goal**: install the import-graph invariant **immediately after Phase 1** so subsequent code PRs cannot regress the dependency graph silently. The remaining four guards (trig, kwargs, variant_id, families.md) ship in PR-06 acceptance / PR-23 / PR-25a when the modules they validate exist.

**Files**:
```
prototype_v3/tests/architecture/
├── __init__.py
└── test_import_graph.py            (3 sub-checks; AST walker, ~80 LOC)
```

**ARCHITECTURE.md anchors**:
- §"Architecture invariants enforced by CI"
- §"Dependency Graph"
- §RQ-8 (Container layering exemption)

**Key implementation notes**:
1. **Three sub-checks** (each runs as a separate test function for granular failure messages):
   - **Guard 1**: nothing under `prototype_v3.path_discovery.*` imports from `prototype_v3.subject_modules.*`. The BFS engine stays subject-agnostic.
   - **Guard 2**: nothing under `prototype_v3.llm_core.*` imports from `prototype_v3.subject_modules.*`. Generic LLM infra stays generic.
   - **Guard 3**: nothing in the teacher-side hot path (`physics/ingestion/`, `physics/domain/{core_laws,events,derived_shortcuts,dynamics_laws,structural_laws,inclined_plane_laws,energy_laws,encounter_rules,interaction_rules,skill_rules,parsed_exercise,quantities,_trig}.py`) imports from `physics/domain/scenario.py`, `physics/engine/rule_selector.py`, or `physics/engine/target_resolution.py`. These are organizational/student-side modules; coupling them to the solve pipeline regresses to the v2 scenario-registry trap.
2. **Layering exemption**: `bootstrap/` is allowed to import from `subject_modules.physics.*` (specifically for `PhysicsCorrectionStore` per RQ-8). The guard explicitly skips `prototype_v3.bootstrap.*` modules. Tested by a positive-case assertion: `bootstrap/container.py` imports `PhysicsCorrectionStore` and the guard does NOT fail.
3. **AST-based scan, not import-time**: walk every `.py` file under the audited package, parse with `ast.parse`, find `ast.Import` / `ast.ImportFrom` nodes, check the module path against the forbidden-prefix list. Catches imports that are present syntactically but not necessarily executed (e.g. type-only imports under `if TYPE_CHECKING:` still violate the invariant).
4. **Empty-codebase tolerance**: at PR-04b time only Phase 1 modules exist. The guard is correct on that subset and grows naturally as Phase 2/3 PRs add files. No special-casing.
5. **Failure message format**: `"<file>:<line> imports <forbidden_path> — violates Guard <N>"`. Specific enough that a reviewer can fix without re-running the test.

**Acceptance criteria**:
- All three sub-checks pass against the post-PR-04 codebase.
- A synthetic regression test: write a temporary file `prototype_v3/path_discovery/_REGRESSION.py` with `from prototype_v3.subject_modules.physics.domain.scenario import ScenarioDef`; assert Guard 1 fails with the expected error message; remove the file. Confirms the guard actually catches violations rather than passing trivially.
- Positive-case: `bootstrap/container.py`'s import of `PhysicsCorrectionStore` does NOT trigger any guard.
- The guard runs in under 2 seconds on the full repo (AST walking is fast; the budget catches future scope creep that would tempt someone to switch to a slower implementation).

**Dep**: PR-01..PR-04 (so all Phase 1 modules exist to scan).

---

## Phase 2 — Physics domain (PR-05 … PR-12)

### PR-05 — `physics/domain/parsed_exercise.py` — Pydantic models + Stage 2/3 validators

**Goal**: ship the central data model the LLM produces and the BFS consumes, plus the validation pipeline (Stages 1 / 2 / 3).

**Files**:
```
prototype_v3/subject_modules/physics/domain/
├── parsed_exercise.py     (NEW — full Pydantic spec from ARCHITECTURE.md)
└── __init__.py            (export ParsedExercise, BodyTimeline, etc.)
```

**ARCHITECTURE.md anchors**:
- §"Core Data Structures" → ParsedExercise / BodyTimeline / SegmentRegime / InteractionSpec / RelationSpec / NewtonThirdLawPair / GoalSpec — full Pydantic spec
- §"RelationSpec.kind canonical list" — 7 kinds: same_x, same_y, same_dt, same_ax, same_as, same_vm, same_phi
- §"Stage 1 — Pydantic structural validation"
- §"Stage 2 — Cross-reference validation" — full error-code catalogue
- §"Stage 3 — Solve-time precondition check" — `PreconditionReport`, `_classify_outcome`
- §"Multi-goal exercises" — `goals: list[GoalSpec]`, `body_count` derived
- §IBD-2 Case 4 — empty `segment_regimes` with multiple phases is a Stage-1/Pydantic error

**Key implementation notes**:
1. **Pydantic v2** models. `ParsedExercise` is used as `response_format` in OpenAI structured outputs — every field must be a JSON-serializable type.
2. **Stage 1** runs inside `model_validate_json` / Pydantic itself: schema types, enum value membership (regime tags from `KNOWN_REGIME_TAGS` — coordinate import direction with PR-13; for now use a forward-string set in this file as a placeholder), range checks (`phi ∈ [0°, 90°]`, `m > 0`).
3. **Stage 2** lives in `validate_parsed_exercise(parsed: ParsedExercise) -> list[ValidationError]`. The full code catalogue (~25 codes) is enumerated in the ARCHITECTURE.md table — port every one. Each `ValidationError` is `(field, code, message, suggestion)`.
4. **Stage 3** lives in `check_solve_preconditions(parsed: ParsedExercise) -> PreconditionReport`. Produces a per-goal reachability map without running the BFS. The aggregate `outcome_code` is computed via `_classify_outcome(preconditions, warnings)` — see ARCHITECTURE.md for the truth table.
5. `body_count` is a `@computed_field` derived from `len(body_timelines)`. Never stored separately. Eliminates v2-style drift.
6. Multi-goal: `goals: list[GoalSpec]` is non-empty (validator rule 11). Single-question exercises still wrap in a 1-element list — per the fixtures' convention, the goal id is `"alpha"` by default.
7. `GoalSpec.id` regex: `^[a-z][a-z0-9_]*$` (lowercase ASCII identifier). Stage 2 rule `invalid_goal_id_format`.
8. `goal.extra_known` collisions with `exercise.known` raise the **warning** `goal_extra_known_overrides_known` (not an error). Intentional override is valid for parameter-variation sub-questions.
9. **`KNOWN_REGIME_TAGS` forward-reference pattern**: `KNOWN_REGIME_TAGS` lives in `regime_rule_registry.py` (PR-13), but `parsed_exercise.py` (this PR) needs it for `SegmentRegime.tags` membership validation. To avoid a circular import while preserving fail-fast Stage 1 validation:
   - In this PR define a private `_PLACEHOLDER_REGIME_TAGS: frozenset[str]` at module top, populated with the same set documented in ARCHITECTURE.md §"regime_rule_registry.py" (verbatim copy, ~13 entries).
   - `SegmentRegime` validator iterates `tags` and rejects entries not in `_PLACEHOLDER_REGIME_TAGS`.
   - **PR-13 cleanup is a HARD acceptance criterion of PR-13**: `_PLACEHOLDER_REGIME_TAGS` is deleted from this file, replaced with `from prototype_v3.subject_modules.physics.ingestion.engine.regime_rule_registry import KNOWN_REGIME_TAGS`. PR-13 acceptance also asserts `_PLACEHOLDER_REGIME_TAGS` no longer exists in `parsed_exercise.py` (drift guard).

**Acceptance criteria**:
- Every field of every model has a unit test: valid case + at least one invalid case for each Stage 2 error code.
- The 8 acceptance fixtures' `parsed_exercise.json` files all parse successfully (Stage 1 + 2 clean).
- An intentionally-broken fixture (handcrafted in test) raises the expected `ValidationError` with the correct `code`.
- Multi-goal: `multi_goal_simple.parsed_exercise.json` produces 3 `GoalSpec`s with distinct `id`s, all validate.

**Dep**: PR-01.

---

### PR-06 — `physics/domain/{quantities,_trig,scenario}.py` — helpers, degree-aware trig, ScenarioDef

**Goal**: ship the small support modules that the law modules depend on.

**Files**:
```
prototype_v3/subject_modules/physics/domain/
├── quantities.py         (state(), segment(), body_constant(), gravity(), kinetic_energy(), …)
├── _trig.py              (NEW — sin_deg/cos_deg/tan_deg/asin_deg/acos_deg/atan_deg/atan2_deg)
├── scenario.py           (port v2 ScenarioDef; PhaseIndex REMOVED, allowed_rule_families REMOVED)
└── policies.py           (port verbatim — small)
```

**ARCHITECTURE.md anchors**:
- §IBD-3 — degrees-at-data-boundary, radians-inside-compute_fn
- §"scenario.py — ScenarioDef (organizational only)"
- §RQ-14 — ScenarioDef stays organizational; SCENARIOS dict deferred

**Key implementation notes**:
1. `_trig.py` contains exactly 7 functions: `sin_deg`, `cos_deg`, `tan_deg`, `asin_deg`, `acos_deg`, `atan_deg`, `atan2_deg`. Internal: `math.radians()` then `math.sin()` etc. **No other module in `physics/domain/` may import `math.sin/cos/tan/...` directly** — enforced by `tests/architecture/test_trig_imports.py` shipped **as part of this PR's acceptance** (not deferred to PR-23). The guard belongs with the module it polices: anyone writing the first physics-domain rule generator will be tempted to write `math.sin(phi_rad)`, and the trig invariant must already be live to catch that on the same day.
2. `quantities.py` adds the energy/work helpers from `energy_laws.py` spec:
   ```python
   kinetic_energy(phase, body) -> QuantityRef    # Ek state
   gravitational_pe(phase, body) -> QuantityRef  # Ug state
   mechanical_energy(phase, body) -> QuantityRef # Em state
   work_gravity(start, end, body) -> QuantityRef # W_gravity segment
   work_friction(start, end, body) -> QuantityRef
   work_external(i, start, end, body) -> QuantityRef  # W_F<i>
   work_applied(start, end, body) -> QuantityRef
   work_net(start, end, body) -> QuantityRef
   ```
3. `quantities.py` also adds inclined-frame helpers: `slope_velocity(phase, body) -> QuantityRef` for `vs`, `slope_acceleration(start, end, body)` for `as`, `slope_displacement` for `ds`, `incline_angle(start, end, body)` for `phi`, plus the perp-axis quantities `gn`, `n` (already exists), `gs`, `fnn`, `fns`, `fs_friction`. The exact list is in ARCHITECTURE.md §"inclined_plane_laws.py — Symbol: phi" + "New quantities in quantities.py".
4. `scenario.py`: `ScenarioDef` ports from v2 minus `PhaseIndex` (replaced with plain `tuple[str, ...]`) and minus `allowed_rule_families` (derived at runtime via `resolve_segment_rule_families`). `SCENARIOS` dict and `resolve_scenario()` stay for teacher tooling. **Solve hot path never imports this file** — enforced by `test_import_graph.py` Guard 3.
5. `policies.py` is tiny in v2 (5 lines); port it verbatim if any code references it, otherwise drop.

**Acceptance criteria**:
- `tests/physics/test_trig.py`: every function returns degree-output for known angles (`sin_deg(30) == 0.5`, `asin_deg(0.5) == 30.0`).
- `tests/physics/test_quantities.py`: each helper produces the expected `QuantityRef` (correct scope, correct name).
- **`tests/architecture/test_trig_imports.py` ships green in this PR** (not as a skeleton — fully wired into CI). AST scan over every `.py` file under `prototype_v3/subject_modules/physics/domain/` rejects any direct import of `math.sin`, `math.cos`, `math.tan`, `math.asin`, `math.acos`, `math.atan`, `math.atan2`. `_trig.py` itself is exempt from the scan (whitelist by file path). Synthetic regression test: write a temp file `physics/domain/_REGRESSION.py` containing `from math import sin`; assert the guard fails with the expected error; remove the file. Confirms the guard is not passing trivially.

**Dep**: PR-01.

---

### PR-07 — `physics/domain/{core_laws,events,derived_shortcuts}.py` — kinematic primitives + events

**Goal**: ship the kinematic rule generators (1D/2D), the projectile decomposition, the `PhysicsEvent` enum + constraints, and the velocity-magnitude bridge.

**Files**:
```
prototype_v3/subject_modules/physics/domain/
├── core_laws.py            (REWRITTEN — parametric helpers, full 6-variant decomposition)
├── events.py               (NEW — only APEX, GROUND_IMPACT, SAME_LEVEL)
├── derived_shortcuts.py    (REWRITTEN — only kinematics.velocity_magnitude_2d, forward-only)
```

**ARCHITECTURE.md anchors**:
- §"core_laws.py — parametric kinematic primitives" — the `_kinematics_1d_const_accel` / `_kinematics_1d_uniform` private helpers
- §"events.py — PhysicsEvent enum" — three events, constraint table
- §"derived_shortcuts.py" — the `vm = sqrt(vx² + vy²)` rule, forward-only rationale
- §OQ-1 — `inverse_magnitude_vy` scope rule (launch only + GROUND_IMPACT fallback)
- §"v2 Reference Notes — Why HORIZ_LAUNCH and FREE_FALL_DROP are not in PhysicsEvent"
- §B4 — `kinematics.const_accel` and `kinematics.uniform` are SEPARATE families

**Key implementation notes**:
1. **Parametric refactor**. Both `_kinematics_1d_const_accel(start, end, body, vel, acc, disp, family)` and `_kinematics_1d_uniform(start, end, body, vel, disp, family)` are private helpers. Public callers:
   ```python
   def kinematics_1d_const_accel_core_laws(start, end, body):
       return _kinematics_1d_const_accel(start, end, body, vel="vx", acc="ax", disp="dx", family="kinematics.const_accel")
   def kinematics_1d_uniform_core_laws(start, end, body):
       return _kinematics_1d_uniform(start, end, body, vel="vx", disp="dx", family="kinematics.uniform")
   ```
   The same helpers are re-used by `inclined_plane_laws.py` (PR-09) with `vel="vs", acc="as", disp="ds", family="inclined_plane.kinematics_const_accel"`.
2. **`projectile_launch_decomposition_rules`** has all **6 variants** (forward + 4 inverses). v2 only had the 2 forwards. ARCHITECTURE.md §"core_laws.py" lists every variant with guards.
3. **`PhysicsEvent`**: only 3 values: `APEX`, `GROUND_IMPACT`, `SAME_LEVEL`. v2's `HORIZ_LAUNCH` and `FREE_FALL_DROP` are **removed** — initial conditions go into `ParsedExercise.known` directly (e.g. `vy|launch_0|b1 = 0`, see fixture `free_fall_simple`). The reasoning is in §"v2 Reference Notes" — implementer must read it before considering "should I keep these".
4. **`event_constraints(event, phase_id, body, phases)`**: returns a tuple of `RuleVariant`. For `GROUND_IMPACT`, includes the **signed fallback** `vy_impact = -sqrt(vm² - vx²)` (always negative) — this only fires when the kinematic chain fails to derive `vy_impact` (under-constrained exercise). Per OQ-1.
5. **`derived_shortcuts.py`** — single rule family `kinematics.velocity_magnitude_2d` with **forward only**: `vx, vy → vm`. The inverse direction is sign-ambiguous (`vy = ±sqrt(vm² − vx²)`). Signed `vy` comes from the kinematic chain (post-launch) or from the `GROUND_IMPACT` fallback. v2's `projectile_same_level_shortcuts` (`dt = 2·vy/g`) is **dropped** — atomic decomposition principle, see §"derived_shortcuts.py — v2 reference".
6. **Family attribution discipline**: `_kinematics_1d_uniform` always carries `family="kinematics.uniform"` (or `"inclined_plane.kinematics_uniform"` from the inclined caller); `_kinematics_1d_const_accel` always `family="kinematics.const_accel"`. Never collapse them — see B4 for the four reasons.

**Acceptance criteria**:
- `tests/physics/test_core_laws.py`: every emitted family produces ≥1 rule with the right `produces` quantity. Inverse rules guard correctly (e.g. `vx, th → vm` raises `ZeroDivisionError`-caught when `th=90°`, returns finite when `th=30°`).
- `tests/physics/test_events.py`: `event_constraints(APEX, "apex_1", 1, [...])` produces `vy|apex_1|b1 = 0`. `GROUND_IMPACT` produces 1 primary rule (`y=0`) + 1 fallback (signed-vy).
- `tests/physics/test_derived_shortcuts.py`: forward direction only, no inverse rule emitted.
- `free_fall_simple` fixture: with all rules from PR-07 + PR-08 + PR-12 wired up, BFS finds `vy|impact_1|b1 = -24.494…`.
- **Proof-of-life integration smoke test** (`tests/physics/test_pr07_smoke.py`, ~10 LOC): take `kinematics_1d_const_accel_rules("p0", "p1", body=1)` (forward variant only), build a hand-crafted `SolverState` with the relevant `known` values, call `discover_paths(state, goal=<expected>, rules=...)` and assert `len(tree.paths) >= 1`. **No fixture infrastructure, no LLM, no full physics library.** Single rule generator + BFS engine integration. De-risks the BFS↔rule-generator contract before PR-08 piles on top. Caught failure here = wrong `RuleVariant` shape, wrong `compute_fn` kwargs convention, or wrong `QuantityRef.render()` consumption — all cheap to fix at PR-07, expensive at PR-12.

**Dep**: PR-06.

---

### PR-08 — `physics/domain/{dynamics_laws,structural_laws}.py` — flat-frame forces + composition (RQ-4)

**Goal**: ship flat-surface dynamics with the **new** y-axis force-balance treatment (RQ-4), the signed-friction treatment with motion-direction tags, and within-body position/displacement composition.

**Files**:
```
prototype_v3/subject_modules/physics/domain/
├── dynamics_laws.py        (port v2 + add 5 new rule families; remove 2 v2 shortcuts)
├── structural_laws.py      (REWRITTEN — unifies v2's structural_laws + linking_laws content)
```

**ARCHITECTURE.md anchors**:
- §"dynamics_laws.py" — full spec: force_decomposition_rules (6 variants), collinear_force_sum_rules (extended with `has_friction`), flat_fy_force_sum_rules, flat_fy_equilibrium_rules, flat_newton_y_rules (deferred-gated), flat_fx_friction_moving_right_rules, flat_fx_friction_moving_left_rules
- §RQ-4 — full motivation and impact analysis
- §"structural_laws.py — within-body position/displacement composition" — three families: x_composition, y_composition, segment_composition (multi-axis additive)
- §"Cross-segment shared-quantity linking (generic helper)" — `constant_segment_quantity_linking_rules`

**Key implementation notes**:
1. **Drop** v2's `checkpoint_constraints.py` entirely. Its content (`horizontal_rough_surface_constraints`: `n=w`, `fnx=fx-f`) is replaced by the new families below. Don't port any of the file.
2. **New families in `dynamics_laws.py`**:
   - `dynamics.force_decomposition` — full 6 variants per force index (was 2 in v2)
   - `flat.fy_force_sum` — dynamic sum: `fny = n - w + Σ fyi` (replaces `n = w` shortcut)
   - `flat.fy_equilibrium` — `fny = 0` (zero-argument rule, gated by `contact` ∧ ¬`inclined_plane`)
   - `flat.newton_y` — defined but only emitted when a future `vertical_motion` tag exists (not in v3.0 acceptance)
   - `flat.fx_friction_moving_right` — `fx_friction = -f` (gated by `moving_right` tag)
   - `flat.fx_friction_moving_left` — `fx_friction = +f` (gated by `moving_left` tag)
3. **Extended `collinear_force_sum_rules`** signature: `(force_indices, start, end, body, has_friction)`. When `has_friction=True`, the sum is `fnx = fx_friction + fx1 + fx2 + …`. When false, no friction term. Caller (`skill_rules.all_physics_rules`, PR-12) sets the flag based on tag presence.
4. **Per-segment force indices**: `_segment_force_indices(exercise, body, start, end)` does **not** live here. Per the resolved RQ-9 placement (see ARCHITECTURE.md), it lives in `skill_rules.py` together with `_extract_force_indices` and the shared `_FORCE_IDX` regex / `_all_quantity_keys` helper. `dynamics_laws.py` does not import these helpers — `skill_rules.all_physics_rules()` (PR-12) computes the segment-level force indices and passes them into the law generators as parameters where needed. `dynamics_laws.py` callers therefore receive `force_indices` as a function argument, never via a helper call.
5. Both `_extract_force_indices(exercise, body)` (body-level, used by `collinear_force_sum_rules` and `flat_fy_force_sum_rules` callers in PR-12) and `_segment_force_indices(exercise, body, start, end)` (segment-level, used by energy callers in PR-12 for `energy.work_external_force_*` and `energy.mechanical_conservation` gating) live in `skill_rules.py` per RQ-9 — **don't put either here**.
6. **`structural_laws.py`** unifies what v2 split:
   - `structural_x_composition_rules(start, end, body)` — all-pairs `x_i, x_j → dx_ij = x_j - x_i` + 2 inverses, family `structural.x_composition`
   - `structural_y_composition_rules` — same on y, family `structural.y_composition`
   - `structural_segment_composition_rules(phase_ids, body, segment_rule_families)` — multi-axis additive `dt`/`dx`/`dy`/`ds` spanning > 1 segment; `ds` axis gated per-span via `_ds_span_is_inclined`
   - `constant_segment_quantity_linking_rules(qty_name, family_name, segments, body)` — generic linker, called by `skill_rules.py` per IBD-2 Case 3
7. **Family rename**: v2's `structural.state_segment_link_x` → v3's `structural.x_composition`; v2's three `structural.segment_d*_composition` → v3's single `structural.segment_composition`. Update v3 fixtures' `must_contain_rule_families` accordingly (verify in PR-24).

**Acceptance criteria**:
- `tests/physics/test_dynamics_laws.py`: `force_decomposition_rules(1, "p0", "p1", 1)` emits 6 variants. `collinear_force_sum_rules([1,2], "p0", "p1", 1, has_friction=True)` includes `fx_friction` term.
- `tests/physics/test_structural_laws.py`: `structural_x_composition_rules` for 3 phases emits 3 ordered pairs × 3 variants = 9 rules.
- Fixture `multi_segment_friction` BFS finds `vx_final` correctly using:
  1. Segment 1 (rough, moving_right): `flat.fx_friction_moving_right` + `dynamics.collinear_force_sum` (with friction) → ax₁
  2. Segment 2 (smooth): same families w/o friction → ax₂
  3. `kinematics.const_accel` per segment + `structural.segment_composition` → final velocity
- `must_not_contain_rule_families` checks: `rough_surface.constraint_normal_horizontal` and `rough_surface.constraint_horizontal_net_force` are **never** emitted (these v2 families don't exist in v3 at all — verify by absence).

**Dep**: PR-06, PR-07.

---

### PR-09 — `physics/domain/inclined_plane_laws.py` — slope frame (NEW, no v2 source)

**Goal**: implement the full inclined-plane physics — gravity decomposition, perp-axis force balance (mirrors RQ-4), slope-axis Newton, friction sign by motion-direction tag, slope-frame kinematics (re-using PR-07's parametric helpers), velocity magnitude bridge.

**Files**:
```
prototype_v3/subject_modules/physics/domain/
└── inclined_plane_laws.py    (NEW — entire file, no v2 reference to port)
```

**ARCHITECTURE.md anchors**:
- §"inclined_plane_laws.py" — full spec, every rule generator listed with formulas and variants
- §OD-2 — sign convention: positive = down the slope
- §OD-3 — Newton's 2nd law along the slope: introduces `fns`, `fnn`
- §OD-5 — kinematics gating by `constant_acceleration` / `uniform_velocity` tags
- §OD-6 — `inclined_frame_force_decomposition_rules`

**Key implementation notes**:
1. **Symbol convention** (must hold throughout this file):
   - `phi` — incline angle (segment quantity, degrees, `[0°, 90°]`)
   - `gs`, `gn` — gravity components along slope / perpendicular to slope (segment quantities)
   - `fns`, `fnn` — net force along slope / perpendicular to slope (segment, mirrors `fnx`/`fny`)
   - `fs_friction` — signed friction component along slope: `-f` (sliding_down), `+f` (sliding_up)
   - `vs`, `as`, `ds` — slope-frame kinematics (state, segment, segment)
   - `an_perp` — perp-axis acceleration (segment, optional, for future lift-off)
   - `fsi`, `fni` — slope-frame components of external force i (segment, indexed)
2. **Rule generators** (full spec for each in ARCHITECTURE.md):
   - `inclined_gravity_decomposition_rules(start, end, body)` — 8 variants (forward, inverse-from-gs, inverse-from-gn, cross gs/gn → phi/g, etc.)
   - `inclined_perp_force_sum_rules(force_indices, start, end, body)` — `fnn = gn - n + Σ fni`
   - `inclined_perp_equilibrium_rules(start, end, body)` — `fnn = 0`
   - `inclined_newton_perp_rules(start, end, body)` — `fnn = m·an_perp`
   - `inclined_newton_slope_rules(start, end, body)` — `fns = m·as`
   - `inclined_slope_force_sum_rules(force_indices, start, end, body, has_friction)` — `fns = gs [+ fs_friction] + Σ fsi`
   - `inclined_fs_friction_down_rules(start, end, body)` — `fs_friction = -f` (gated by `sliding_down`)
   - `inclined_fs_friction_up_rules(start, end, body)` — `fs_friction = +f` (gated by `sliding_up`)
   - `inclined_frame_force_decomposition_rules(i, start, end, body)` — 6 variants converting `(fxi, fyi, phi) ↔ (fsi, fni)` (per OD-6)
   - `inclined_path_geometry_rules(start, end, body)` — 6 variants linking `dy`, `dx`, `ds` via `phi` (signed; per OD-2 `dy = -ds·sin(phi)`)
   - `inclined_kinematics_const_accel_laws(start, end, body)` — delegates to `_kinematics_1d_const_accel(..., vel="vs", acc="as", disp="ds", family="inclined_plane.kinematics_const_accel")`
   - `inclined_kinematics_uniform_laws(start, end, body)` — delegates to `_kinematics_1d_uniform`
   - `inclined_velocity_magnitude_definition_rules(phase, body)` — `vm = sqrt(vs²)` forward (unconditional)
   - `inclined_velocity_sign_down_rules(phase, body)` — `vm → vs = +vm` (gated by `sliding_down`)
   - `inclined_velocity_sign_up_rules(phase, body)` — `vm → vs = -vm` (gated by `sliding_up`)
3. **Removed**: v2's `inclined_normal_force_rules` (`n = m·gn`) does **not** exist in v3 — `n` is now derived via `perp_force_sum + perp_equilibrium`.
4. **Velocity-magnitude bridge** is critical for energy chains: without it, inclined-plane energy exercises (`inclined_smooth`, `inclined_rough_up`) cannot reach `Ek` from `vs`. PS-1 has the cross-check.
5. All trig calls go through `_trig.py` — `gs = g · sin_deg(phi)`, etc. Direct `math.sin` is forbidden (CI test).

**Acceptance criteria**:
- `tests/physics/test_inclined_plane_laws.py`: each generator emits the right count and family.
- `inclined_smooth` fixture passes: BFS finds `vs|end|b1` via slope-frame kinematic chain AND via energy chain (`Em` conservation through `Ek → vm → vs`).
- `inclined_rough_up` fixture passes: BFS finds the stopping point using friction-up (`fs_friction = +f`) and work-energy theorem.
- Cross-frame N3 pair (constructed in test): `newton_third_law_linking_rules` raises `ConfigurationError("cross-frame N3 pair not supported in v3.0")`.

**Dep**: PR-07, PR-08.

---

### PR-10 — `physics/domain/energy_laws.py` — Ek/Ug/Em + work + conservation (NEW, no v2 source for v3 spec)

**Goal**: ship the full v3 energy module. v2 had a single monolithic `projectile_gravity_energy_laws` (one family, two variants, formula `½m·vm² + m·g·y` conserved). v3 decomposes into 11 rule families.

**Files**:
```
prototype_v3/subject_modules/physics/domain/
└── energy_laws.py             (NEW)
```

**ARCHITECTURE.md anchors**:
- §"energy_laws.py — NEW file (not in v2)" — every family listed with formulas, variants, gating rules
- §RQ-5 — full design rationale (atomic decomposition, no shortcuts)
- §PS-1 — cross-checks vs RQ-4 (signed friction quantities) and OD-3 (inclined work)

**Key implementation notes**:
1. **Atomic decomposition principle** (RQ-5): no `Ek = ½·m·vy²` shortcut for free-fall. The chain is `vx=0 → vm² = vx² + vy² → vm → Ek` (5 steps). Don't add convenience shortcuts that bake assumptions.
2. **11 rule families**:
   - `energy.kinetic_definition` (3 variants) — `Ek = ½·m·vm²` per phase, **unconditional**
   - `energy.gravitational_pe_definition` (4 variants) — `Ug = m·g·y` per phase, **unconditional**
   - `energy.mechanical_definition` (3 variants) — `Em = Ek + Ug` per phase, **unconditional**
   - `energy.mechanical_conservation` (2 variants per phase pair) — `Em_start = Em_end`, **gated** per conservative run (see point 4)
   - `energy.work_energy_theorem` (3 variants) — `W_net = ΔEk` per segment, **unconditional** (always valid)
   - `energy.work_gravity` (5 + 4 dy-direct variants) — `W_gravity = m·g·(y_start - y_end) = -m·g·dy`, per segment, **unconditional**
   - `energy.work_friction_flat` (3 variants) — `W_friction = fx_friction · dx`, gated by `moving_right`/`moving_left`
   - `energy.work_friction_inclined` (3 variants) — `W_friction = fs_friction · ds`, gated by `sliding_down`/`sliding_up`
   - `energy.work_external_force_flat` — `W_Fi = fxi · dx` per indexed force, dynamic per `_segment_force_indices`
   - `energy.work_external_force_inclined` — `W_Fi = fsi · ds` per indexed force, dynamic
   - `energy.work_applied` — `W_applied = Σ W_Fi` (term-list sum, dynamic; degenerate if 0 forces, identity if 1, sum otherwise)
   - `energy.work_net_sum` — `W_net = W_gravity + W_friction(?) + W_applied` (term-list sum; gating per segment)
3. **Mechanical conservation gating** (RQ-5 point c): `energy.mechanical_conservation` fires only when ALL of:
   - the segment(s) carry tag `no_friction` OR `free_flight`
   - `_segment_force_indices(exercise, body, start, end) == set()` (no external forces)
   - if spanning multiple segments, every intermediate segment satisfies both conditions
   `constant_acceleration` does NOT unconditionally enable conservation (a rough segment with const_accel is dissipative). `inclined_plane` does NOT enable it (the `no_friction` tag must also be present).
4. **`W_applied` rule emission**:
   - 0 indexed forces in segment → rule NOT emitted (W_applied trivially 0; emitting would create dead state)
   - 1 indexed force → identity `W_applied = W_F1` (useful so the LLM can output W_applied as goal)
   - 2+ → full sum `W_applied = W_F1 + W_F2 + …` + solve-for-one-unknown variants
5. **Sign discipline**:
   - `W_gravity = m·g·(y_start - y_end) = -m·g·dy` — both forms emitted (the second avoids requiring absolute heights)
   - `W_friction` uses signed `fx_friction`/`fs_friction` so the product `fx_friction · dx` is automatically negative in both motion directions (no `abs()` needed)

**Acceptance criteria**:
- `tests/physics/test_energy_laws.py`: every family emits the right variants for a hand-built segment.
- `free_fall_simple` fixture passes via the **energy path**: chain `vx=0 → vm_drop=0 → Ek_drop=0 → Ug_drop=600 → Em_drop=600 → Em_impact=600 (conservation) → Ek_impact=600 → vm_impact=√600 → vy_impact=-√600 (events.ground_impact signed fallback)`.
- `inclined_smooth` fixture passes via energy path through the slope-velocity bridge.
- `inclined_rough_up` fixture passes via work-energy theorem (conservation NOT applicable — rough segment).
- **Negative-gate test for `energy.mechanical_conservation`** (RQ-5 point c gate is the easiest to break): build a hand-crafted single-segment exercise tagged `["rough_surface", "moving_right"]` with `_segment_force_indices == set()`. Run `all_physics_rules` and assert that no `RuleVariant` with `family == "energy.mechanical_conservation"` is emitted. Repeat for a segment tagged `["no_friction"]` but with `fx1` in `exercise.known` (external force present): conservation must again be absent. Repeat once more with `["no_friction", "constant_acceleration"]` and zero external forces: conservation MUST be emitted. The triple covers all three legs of the gate (friction tag, force-presence, intermediate-segment chain).
- **Multi-segment conservation chain test**: 3-phase exercise with all segments `["no_friction"]` and zero external forces — assert that conservation rules are emitted for **every** non-trivial pair `(phases[i], phases[j])` with `i < j` (3 pairs total: (p0,p1), (p1,p2), (p0,p2)). Verifies the spanning logic in §"Mechanical conservation gating" point 2.

**Dep**: PR-07, PR-08, PR-09.

---

### PR-11 — `physics/domain/{encounter_rules,interaction_rules,linking_laws}.py` — cross-body

**Goal**: ship cross-body equality rules, Newton 3rd law linking, and the composite-system Newton equation that breaks the multi-body BFS deadlock.

**Files**:
```
prototype_v3/subject_modules/physics/domain/
├── encounter_rules.py        (REWRITTEN — 7-kind RelationSpec dispatch)
├── interaction_rules.py      (NEW — N3 linking + composite system Newton)
└── linking_laws.py           (RESERVED — docstring only, no functions)
```

**ARCHITECTURE.md anchors**:
- §"encounter_rules.py — cross-body equality rules" — 7 kinds, family table
- §"interaction_rules.py — Newton 3rd law + composite system Newton" — full spec, deadlock analysis
- §"linking_laws.py — RESERVED" — docstring contract
- §CD-1..5 — full design

**Key implementation notes**:
1. **`encounter_linking_rules(relations)`** dispatches on `RelationSpec.kind`:
   | kind | rule produced (forward + reverse) | family |
   |---|---|---|
   | `same_x` | `x[a, phase_a] ↔ x[b, phase_b]` | `cross_body.encounter_linking` |
   | `same_y` | similar on y | `cross_body.encounter_linking` |
   | `same_dt` | `dt[a, phase_a→end_a] ↔ dt[b, ...]` | `cross_body.encounter_linking` |
   | `same_ax` | `ax[...] ↔ ax[...]` | `cross_body.shared_acceleration` |
   | `same_as` | `as[...] ↔ as[...]` | `cross_body.shared_acceleration` |
   | `same_vm` | `vm[a, phase] ↔ vm[b, phase]` | `cross_body.shared_speed` |
   | `same_phi` | `phi[a, segment] ↔ phi[b, segment]` (each body's unique inclined segment) | `cross_body.shared_incline` |
2. **Bidirectional**: each kind emits 2 `RuleVariant`s (forward + reverse) with `compute_fn=lambda *, v: v` for value-copy and `compute_fn=lambda *, v: -v` is **NOT** used here — N3 sign-flip lives in `interaction_rules.py`.
3. **`same_phi` segment resolution**: `phi` is segment-scoped. The generator looks up each body's `BodyTimeline.segment_regimes` for the single segment with `inclined_plane` tag and uses its `(from_phase, to_phase)` to construct the QuantityRef. Stage 2 has already enforced uniqueness (`same_phi_requires_unique_incline`).
4. **`newton_third_law_linking_rules(pairs, exercise)`** — for each `NewtonThirdLawPair`:
   - Determine shared axes (flat→`("x","y")`, inclined→`("s","n")`) from segment regime tags.
   - Emit forward + reverse per axis: `F_a_axis = -F_b_axis` (compute_fn `lambda *, v: -v`).
   - Family: `cross_body.newton_third_law`. **Unconditional** — no tag gate.
   - Cross-frame pair (one body flat, other inclined): raise `ConfigurationError("cross-frame N3 pair not supported in v3.0")`.
5. **`composite_system_newton_rules(exercise)`** — the deadlock-breaker:
   - Iterate over the set of `(start, end)` segment tuples that appear in `exercise.newton_third_law_pairs[*].segment`.
   - For each segment, find connected components where bodies share BOTH an N3 pair AND a `same_ax`/`same_as` `RelationSpec`.
   - Emit `Σ F_external_axis = (Σ m_i) · a_common` per component, plus solve-for-one-unknown inverses.
   - Family: `cross_body.composite_system_newton`.
   - **`input_names=()` is REQUIRED** for these rules (multi-body, same symbol from different bodies); the BFS uses `QuantityRef.render()` strings as kwargs keys per the fallback in §"compute_fn kwargs convention".
   - Add this generator to the explicit allowlist in `tests/architecture/test_rule_kwargs_contract.py` (PR-23).
   - **Connected-component sketch** (full spec in ARCHITECTURE.md §"interaction_rules.py"):
     ```
     for segment in {p.segment for p in exercise.newton_third_law_pairs}:
         # Build undirected graph: nodes = body indices appearing in this segment
         edges = set()
         for n3 in exercise.newton_third_law_pairs:
             if n3.segment == segment:
                 # require ALSO a same_ax / same_as relation between the two bodies
                 if has_shared_accel_relation(exercise.relations, n3.body_a, n3.body_b, segment):
                     edges.add(frozenset({n3.body_a, n3.body_b}))
         # Union-find (or DFS) over edges → components: list[frozenset[int]]
         components = connected_components(edges)
         for comp in components:
             if len(comp) >= 2:
                 emit composite_newton_rule(comp, segment, exercise)
     ```
     Use union-find (cleaner) or DFS — implementer's call. Test cases pin both the 3-body chain (full transitive closure) and the 4-body disjoint-pair partition.
6. **`linking_laws.py`** — module docstring only, no functions, no imports of this module from elsewhere. The slot is reserved for v3.y rope/spring/Atwood per the curriculum roadmap.

**Acceptance criteria**:
- `tests/physics/test_encounter_rules.py`: each `RelationSpec.kind` produces the right number of rules (2 — forward + reverse).
- `tests/physics/test_interaction_rules.py`:
  - 2-body push (3kg / 2kg / 20N) with N3 + same_ax: `composite_system_newton_rules` emits the rule that lets BFS derive `ax = 4 m/s²` in one fire.
  - Cross-frame pair raises `ConfigurationError`.
- **3-body chain test** (CD-5 promises «3-body+ chains automatically supported» — exercises the connected-component scan): construct a synthetic `ParsedExercise` with three bodies (1 kg / 2 kg / 3 kg) on a flat surface, an external force F=12N applied to body 1, two N3 pairs (1↔2 and 2↔3) and three `same_ax` relations linking all three bodies on the same segment. Assert `composite_system_newton_rules` emits a rule with the form `Σ F_external_x = (m1 + m2 + m3) · a_common` for the full 3-body component (not 2-body sub-systems). Then assert BFS derives `ax = 12/(1+2+3) = 2 m/s²` from this rule alone (single fire). Catches: connected-component scan that incorrectly partitions the chain into 2-body groups, or fails to add masses transitively.
- **Component partitioning test**: 4-body exercise with two disjoint connected components — bodies (1, 2) linked by N3 + same_ax, bodies (3, 4) linked separately. Assert `composite_system_newton_rules` emits TWO rules (one per component), not one super-component spanning all 4 bodies.
- `two_body_contact_flat` fixture passes:
  - α (find `ax`): BFS finds `ax = 4 m/s²` via composite Newton.
  - β (find contact force): BFS finds it via `newton_third_law_linking` after per-body Newton fires.

**Dep**: PR-08 (force conventions, segment-scoped helpers).

---

### PR-12 — `physics/domain/skill_rules.py` — `rules_for_body` + `all_rules_for_exercise` + IBD-2 cases

**Goal**: ship the top-level rule-assembly entry points and the per-segment rule activation per IBD-2.

**Files**:
```
prototype_v3/subject_modules/physics/domain/
└── skill_rules.py            (REWRITTEN — two-level structure, per-segment gating)
```

**ARCHITECTURE.md anchors**:
- §"skill_rules.py — two-level rule assembly" — full code skeleton
- §IBD-2 — 4 edge cases (single-segment timeline, multi-segment timeline, constant_acceleration_shared partitioning, empty regimes)
- §RQ-9 — `_extract_force_indices` placement
- §RQ-10 — `infer_event_constraints` spec

**Key implementation notes**:
1. **Two-level structure**:
   ```python
   def rules_for_body(exercise, body) -> tuple[RuleVariant, ...]:
       timeline = exercise.body_timelines[body-1]
       seg_families = resolve_segment_rule_families(timeline.segment_regimes)
       return (
           all_physics_rules(exercise, timeline.phases, body, seg_families)
           + infer_event_constraints(timeline.phase_events, body, timeline.phases)
       )

   def all_rules_for_exercise(exercise) -> tuple[RuleVariant, ...]:
       per_body = tuple(chain.from_iterable(
           rules_for_body(exercise, b) for b in range(1, exercise.body_count + 1)
       ))
       cross_body = (
           encounter_linking_rules(tuple(exercise.relations))
           + newton_third_law_linking_rules(tuple(exercise.newton_third_law_pairs), exercise)
           + composite_system_newton_rules(exercise)
       )
       return per_body + cross_body
   ```
2. **`all_physics_rules(exercise, phase_ids, body, segment_rule_families)`** — iterates over phase pairs and dispatches per-segment families. The full code with all dispatches is in ARCHITECTURE.md §"Integration with all_physics_rules()" (twice — once for inclined plane, once for energy). Implementer assembles them into one function.
3. **IBD-2 Case 1** (single-segment timeline): straightforward — one segment, one set of families.
4. **IBD-2 Case 2** (multi-segment): each segment gets its own `families` set; rules emitted per segment.
5. **IBD-2 Case 3** (`constant_acceleration_shared` partitioning): partition segments by frame:
   - `flat_shared` = segments with tag `constant_acceleration_shared` AND NOT `inclined_plane`
   - `inclined_shared` = segments with both tags
   Emit linking rules **only when `len(group) >= 2`** within a frame — single-segment shared-acceleration tag is a no-op. Cross-frame linking (flat ↔ inclined) is **never emitted** in v3.0 (would require trig mediation).
6. **IBD-2 Case 4** (empty `segment_regimes` with multiple phases): fail in Stage 2/Pydantic, not here. This function never sees that input.
7. **Launch decomposition gating** (§"skill_rules.py" "Launch decomposition gating"):
   ```python
   first_seg_families = segment_rule_families.get((phase_ids[0], phase_ids[1]), set())
   if "kinematics.projectile_launch_decomposition" in first_seg_families:
       rules += projectile_launch_decomposition_rules(phase_ids[0], body)
   ```
8. **Force-index helpers** — both live here, not in `dynamics_laws.py` / `energy_laws.py`, per RQ-9:
   - `_FORCE_IDX = re.compile(r"^f[xy](\d+)\||^F(\d+)\||^th_F(\d+)\|")` and `_all_quantity_keys(exercise)` — shared private helpers.
   - `_extract_force_indices(exercise, body) -> set[int]` — body-level. Scans `_all_quantity_keys(exercise)` for force tokens with `|b{body}` suffix. Computed once per body for the whole exercise; the rule library is shared across goals' BFS runs.
   - `_segment_force_indices(exercise, body, start, end) -> set[int]` — segment-level. Same regex, but filters on the full `|{start}|{end}|b{body}` suffix. Computed once per `(body, segment)` at rule-generation time inside `all_physics_rules()` and passed by parameter into the law generators that consume it (`energy.work_external_force_*`, `energy.work_net_sum`, the `energy.mechanical_conservation` gate). Friction tokens (`f`, `fx_friction`, `fs_friction`) are intentionally excluded from `_FORCE_IDX` — friction enters the rule library through motion-direction tags, not the indexed-force path. See ARCHITECTURE.md §"_segment_force_indices" for the full property list.
9. **`infer_event_constraints(phase_events, body, phases)`** — simple loop, calls `event_constraints` per `(phase_id, event_name)` pair. Unknown event names raise `ValueError` (fail-fast). Per RQ-10.

**Acceptance criteria**:
- `tests/physics/test_skill_rules.py`:
  - `multi_segment_friction` fixture: rules emitted per segment have segment-specific `(start, end)` scopes; segment 1's friction rule does NOT pollute segment 2.
  - Empty `relations` and `newton_third_law_pairs` → cross-body rule list is empty tuple.
  - `_extract_force_indices` returns `{1, 2}` when `exercise.known` has `fx1|p0|p1|b1` and `goal.quantity` is `F2|p0|p1|b1`.
  - `_segment_force_indices` returns `{1}` for segment `(p0, p1)` and `set()` for segment `(p1, p2)` when only `fx1|p0|p1|b1` is in `exercise.known` (verifies per-segment scoping vs body-level union).
  - Friction tokens are excluded: an exercise with `fx_friction|p0|p1|b1` in `exercise.known` produces `_extract_force_indices == set()` and `_segment_force_indices(..., p0, p1) == set()` (proves friction never enters the indexed-force path).
  - **IBD-2 Case 3 — partition + tag-transition**: 3-segment timeline tagged `[constant_acceleration_shared, constant_acceleration_shared, constant_acceleration_shared]` with `inclined_plane` on segment 2 only. Partition must yield `flat_shared = {seg1, seg3}` (NOT contiguous!) and `inclined_shared = {seg2}`. Assert NO cross-frame linking rule is emitted (flat ↔ inclined never linked) AND that `flat_shared` does NOT emit linking rules either, because the two flat segments are not consecutive (linking shared-accel across a non-shared segment is meaningless). This pins the contract: partition is by frame-tag, but linking-rule emission ALSO requires segment contiguity within the partition.
  - **IBD-2 Case 3 — single-segment no-op**: 1-segment timeline tagged `[constant_acceleration_shared]` (no other segment to link with) → zero linking rules emitted. Tag is silently inert.
- All 8 acceptance fixtures: BFS produces ≥ 1 path for every goal.

**Dep**: PR-07, PR-08, PR-09, PR-10, PR-11.

---

## Phase 3 — Ingestion (PR-13 … PR-17)

### PR-13 — `physics/ingestion/engine/regime_rule_registry.py`

**Goal**: ship the `KNOWN_REGIME_TAGS` set, the `TAG_RULE_EFFECTS` table, the `resolve_segment_rule_families` function, and the bootstrap Greek keyword → tag map.

**Files**:
```
prototype_v3/subject_modules/physics/ingestion/engine/
└── regime_rule_registry.py
```

**ARCHITECTURE.md anchors**:
- §"regime_rule_registry.py" — extended `contact` tag, slimmed `rough_surface`, new `moving_right`/`moving_left`, new `sliding_down`/`sliding_up`, extended `no_friction` for energy conservation, new `inclined_plane.*` family includes
- §DF-2 — bootstrap keyword map (~20 entries)

**Key implementation notes**:
1. `KNOWN_REGIME_TAGS` — flat set, e.g.:
   ```python
   KNOWN_REGIME_TAGS = frozenset({
       "free_flight", "constant_acceleration", "uniform_velocity",
       "constant_acceleration_shared",
       "contact", "no_friction", "rough_surface",
       "moving_right", "moving_left",          # flat-frame motion direction
       "inclined_plane", "sliding_down", "sliding_up",  # inclined-frame
       "projectile_launch",
   })
   ```
2. `TagRuleEffect` dataclass: `(includes: frozenset[str], excludes: frozenset[str] = frozenset())`.
3. `TAG_RULE_EFFECTS: dict[str, TagRuleEffect]` — full table from ARCHITECTURE.md. Notable entries:
   - `contact.includes = {dynamics.weight_y, flat.fy_force_sum, flat.fy_equilibrium, ...}`
   - `rough_surface.includes = {dynamics.friction}` only (v2's `rough_surface.constraint_*` REMOVED)
   - `moving_right.includes = {flat.fx_friction_moving_right, energy.work_friction_flat}`
   - `no_friction.includes` extended with `energy.mechanical_conservation`
   - `inclined_plane.includes` covers gravity decomposition, perp axis, slope axis families; `excludes` covers flat-frame conflicts (`dynamics.weight_y`, `flat.fy_*`, `kinematics.{const_accel, uniform}` — flat-frame variants only)
4. `resolve_segment_rule_families(segment_regimes)` returns `dict[(start, end), frozenset[str]]`. For each segment: union the `includes` of all its tags, then subtract the union of `excludes`. **No global excludes** — per-segment only (this is the v2-bug fix).
5. **`_BOOTSTRAP_KEYWORD_TAGS`** — DF-2 bootstrap, ~20 entries from the document. Surface-level keywords used by `_precompute_correction_key(statement)` (which lives in PR-15a's `prompt_builder.py` or a small helper in PR-19's `ingest_statement.py` — pick one, document the choice).

**Acceptance criteria**:
- `tests/physics/test_regime_rule_registry.py`:
  - Every value in `_BOOTSTRAP_KEYWORD_TAGS` is in `KNOWN_REGIME_TAGS`.
  - `resolve_segment_rule_families` correctly partitions a 2-segment exercise: segment 1 (`["rough_surface", "moving_right"]`) gets friction families; segment 2 (`["no_friction"]`) does NOT (the v2 bug would have).
  - `inclined_plane` segment correctly excludes `dynamics.weight_y` and `kinematics.const_accel` (flat-frame).
- `tests/architecture/test_families_md.py` (set up here, gated in PR-25a): every family in any `TagRuleEffect.includes` will need a `families.md` entry by PR-25a.
- **Placeholder cleanup (drift guard for PR-05)**: this PR removes `_PLACEHOLDER_REGIME_TAGS` from `physics/domain/parsed_exercise.py` and replaces the validator's reference with `from regime_rule_registry import KNOWN_REGIME_TAGS`. Add `tests/physics/test_no_placeholder_regime_tags.py`: AST scan asserts the symbol `_PLACEHOLDER_REGIME_TAGS` does not appear in any file under `prototype_v3/subject_modules/physics/domain/`. The test exists as a permanent regression guard.

**Dep**: PR-07..PR-11 (need to know the family names that exist).

---

### PR-13c — Eager BFS dedup + `PathDAG` partial-order metadata + matcher contract

**Goal**: close the Phase 2 M2 gate by eliminating BFS path-explosion on multi-segment / multi-body fixtures, and ship the `PathDAG` data model that the future student-side matcher (Layer 4-5) consumes for four-tier feedback.

**Motivation**: PR-13's M2 gate run found 4 fixtures hanging (`multi_segment_friction.alpha`, `projectile_45deg.{α,β,γ}`) under `max_paths=400`. Root cause is v2's lazy-dedup-on-overflow policy: `derivation_fingerprint` dedup only activates when the queue exceeds `max_queue_size` (default 500K), but on complex fixtures the queue accumulates millions of ordering permutations of the same rule subsets before that threshold and never recovers. Eager dedup (check fingerprint on every fire, not on overflow) bounds the queue to one entry per unique rule subset and removes the explosion entirely without changing any path semantic.

In parallel, the matcher layer needs partial-order metadata it can use to grade student submissions on a four-tier scale (correct / redundant_step / ordering_error / invalid_step). This PR adds `PathDAG` to every `Path` so the matcher can:
1. Accept any topologically-valid ordering of a path's rules (rule X may appear before or after rule Y if neither depends on the other).
2. Distinguish *contributing* steps (on a chain that produces the goal) from *orphan* steps (valid intermediate algebra that didn't end up feeding the goal). The LLM is specified to emit every physically-valid rule per segment, so orphan-augmented variants of a strategy are common and intentional.
3. Distinguish "student wrote a redundant but valid step" (mild correction) from "student wrote a step that doesn't fit this exercise" (hard error).

**Files**:
```
prototype_v3/path_discovery/
├── domain/
│   ├── path_dag.py             (NEW — PathDAG dataclass + _build_dag helper)
│   ├── path_step.py            (extend: + rule_needs field)
│   ├── path.py                 (extend: + dag field, + from_steps classmethod)
│   ├── path_tree.py            (drop dedup_activated field)
│   └── path_tree_io.py         (schema bump v1 → v2; persist dag + rule_needs;
│                                drop dedup_activated; v1 forward-migration path)
└── engines/numerical_bfs/
    ├── discovery_engine.py     (eager dedup; pass initial_state + goal to
                                  Path.from_steps; drop max_queue_size from
                                  DiscoveryConfig; raise default max_paths to 400)
    └── cycle_detection.py      (unchanged — derivation_fingerprint unchanged)
```

**ARCHITECTURE.md anchors**:
- §"path_discovery/engines/numerical_bfs/" — Algorithm, Eager dedup, DiscoveryConfig (all updated in PR-13c documentation phase).
- §"PathStep / Path / PathTree" — extended with rule_needs and dag fields.
- §"PathDAG" — NEW section, full data model + four-tier matcher contract.
- §"PathTree persistence format" — schema v2 with dag + rule_needs fields.
- §RQ-2 — output-shape clarification (DAG is matcher contract).

**Key implementation notes**:
1. **Eager dedup**: in `discover_paths`, replace the lazy block with:
   ```python
   visited: set[frozenset[str]] = {frozenset()}  # seed with empty path
   while queue and len(discovered) < cfg.max_paths:
       state, steps = queue.popleft()
       if state.has(goal):
           discovered.append(Path.from_steps(steps, initial_state, goal))
           continue
       if len(steps) >= cfg.max_depth:
           continue
       for rule in rules:
           if state.has(rule.produces) or not state.has_all(rule.needs):
               continue
           ...
           next_steps = (*steps, next_step)
           fp = derivation_fingerprint(next_steps)
           if fp in visited:
               continue
           visited.add(fp)
           queue.append((next_state, next_steps))
   ```
   Drop the `dedup_active` toggle and the seed-from-queue logic. The `dedup_activated` flag in PathTree is dropped (always True post-PR-13c, no longer informative).

2. **`PathStep.rule_needs`**: new field, defaults to `()` for backward compat. BFS engine populates it when constructing successor steps (note: the PathStep field is `produced` — `RuleVariant.produces` resolves to the produced QuantityRef):
   ```python
   next_step = PathStep(
       variant_id=rule.id,
       family=rule.family,
       produced=rule.produces,                # PathStep.produced ← RuleVariant.produces
       produced_value=produced_value,
       formula_text=rule.formula_text,
       tags=rule.tags,
       rule_needs=rule.needs,                  # ← NEW PR-13c
   )
   ```

3. **`Path.from_steps(steps, initial_state, goal)`** classmethod is the canonical constructor used by the BFS. Direct `Path(steps=...)` instantiation (used only by older unit tests of unrelated machinery) leaves `dag=None` and is deprecated for production callers.

4. **`PathDAG` algorithm** (in `path_dag.py`): three passes — `produced_by` index, dependency-edge construction (matching `step.rule_needs` against `produced_by`), and contributing-rules backward traversal from the goal. Full pseudocode in ARCHITECTURE.md §"Construction algorithm".

5. **Schema v2 migration**: `path_tree_io.py` reads both v1 and v2 blobs. v1 → v2 forward migration recomputes `rule_needs` and `dag` after rule-library lookup. The legacy `dedup_activated` field, if present in a v1 blob, is dropped silently. v3.0 always writes v2.

6. **DiscoveryConfig**: drop `max_queue_size` field. Raise default `max_paths` from 200 to 400 (already done in PR-13b for two_body_contact_flat). Add a defensive `max_total_states: int = 1_000_000` field as a hard cap on the visited-set size — extreme adversarial input safety net; should never trigger in production.

**Acceptance criteria**:
- All 1126 existing unit tests pass post-implementation. Targeted test updates only where they peek at the dropped `dedup_activated` field (small handful expected).
- **M2 gate**: 12/13 acceptance fixture cases PASS (was 7/13). The 4 path-explosion xfails (`multi_segment_friction.alpha`, `projectile_45deg.{α,β,γ}`) flip to PASS. `encounter_simple.alpha` remains a permanent xfail (out-of-scope v3.0 — 2-unknown simultaneous system).
- New unit tests:
  - `tests/path_discovery/test_path_dag.py`: DAG construction over patterns (linear chain, branching, fan-in, no-deps-only, all-orphan-steps, contributing-vs-orphan separation).
  - `tests/path_discovery/test_eager_dedup.py`: BFS produces same `discovered` paths as a brute-force enumeration for small cases; queue stays bounded under stress.
  - `tests/path_discovery/test_path_tree_io_v2.py`: schema v2 round-trip with dag; v1 → v2 forward migration when given a legacy blob.
- `tests/physics/test_acceptance_fixtures.py`: `_KNOWN_M2_GAPS` shrinks to `{("encounter_simple", "alpha")}` only.
- 100% coverage on `path_dag.py` and the modified portions of `discovery_engine.py`, `path_tree_io.py`.
- Architecture invariants green (import_graph, trig_imports unchanged).

**Dep**: PR-03 (BFS engine + Path/PathStep/PathTree shape), PR-13 (M2 gate test infrastructure).

**Out of scope**:
- The matcher itself (Layer 4-5, future PR set). PR-13c ships the **contract** (PathDAG shape + four-tier feedback table in ARCHITECTURE.md), not the implementation.
- BFS performance optimizations beyond eager dedup (e.g. A*, iterative deepening). If eager dedup proves insufficient on a future fixture, a follow-up PR can revisit.
- `encounter_simple` solving — requires symbolic algebra layer, deferred to v3.x.

---

### PR-13d — Goal-relevance pruning (BFS engine)

**Goal**: close the remaining 2 M2 gate failures (`multi_segment_friction.alpha`, `projectile_45deg.alpha`) by adding a static, correctness-preserving rule-pruning pass before BFS that drops rules unreachable from the goal via backward chaining.

**Motivation**: PR-13c's eager dedup closed the BFS *path-explosion* failure mode (queue accumulating ordering permutations of the same rule subsets). Post-PR-13c the M2 gate runs cleanly to termination on every fixture, but two `alpha` goals — both requiring depth-14+ derivation chains — return 0 paths despite their full input chains being individually reachable. Diagnostic instrumentation in the PR-13d review pass showed: after 200K BFS expansions on `projectile_45deg.alpha`, max depth reached = 10 with 350K visited fingerprints and 150K queued — the BFS is drowning in *irrelevant* short-prefix rule subsets that consume search budget before depth 11+ can be reached.

The fix is structural, not heuristic: a one-time backward sweep from the goal computes the set of *goal-relevant rules* (rules whose `produces` is the goal, or transitively contributes to producing it). The BFS then only iterates over this filtered tuple. For the v3 acceptance fixtures the filtered count drops from ~190 → ~30–50 per goal, which collapses the branching factor at every depth and makes the depth-14+ chains trivially reachable.

The diagnosis was double-checked via direct inspection of the rule library: `kinematics.uniform::vel_end_equals_vel_start` (the velocity-preservation rule that seemed to be missing for `multi_segment_friction.alpha`) and `structural.segment_composition` (the cross-phase displacement aggregation rule for `projectile_45deg.alpha`) both already exist and emit correctly. Priming the BFS with the rule's needs as the initial state confirms the rules fire and produce the goal in 1 step. The blocker is purely BFS scalability.

**Files**:
```
prototype_v3/path_discovery/engines/numerical_bfs/
├── discovery_engine.py            (extend: add _compute_goal_relevant_rules; call
│                                   it once at entry of discover_paths to filter
│                                   `rules` before the BFS loop)
└── goal_relevance.py              (NEW — extract _compute_goal_relevant_rules
                                    if it grows past ~30 LOC; otherwise inline)
prototype_v3/tests/path_discovery/
└── test_goal_relevance.py         (NEW)
prototype_v3/tests/physics/
└── test_acceptance_fixtures.py    (shrink _KNOWN_M2_GAPS to encounter_simple only)
```

**ARCHITECTURE.md anchors**:
- §"path_discovery/engines/numerical_bfs/" — Algorithm preamble updated to enumerate the two-stage pipeline (pruning, then eager-dedup BFS).
- §"Goal-relevance pruning (post-PR-13d)" — NEW section, full algorithm + correctness invariant + performance analysis.
- §"DiscoveryConfig" — note that pruning adds no new config field (always-on, like eager dedup).

**Key implementation notes**:
1. **Algorithm** (canonical form, copied from ARCHITECTURE.md):
   ```python
   def _compute_goal_relevant_rules(
       rules: tuple[RuleVariant, ...], goal: QuantityRef
   ) -> tuple[RuleVariant, ...]:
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
2. **Wire site**: at the very top of `discover_paths`, after `cfg = config or DiscoveryConfig()`:
   ```python
   rules = _compute_goal_relevant_rules(rules, goal)
   ```
   The rest of the BFS is unchanged.
3. **Static, not state-dependent**: the sweep ignores `initial_state` deliberately. A rule whose `needs` are not in the initial state but might be produced later by another goal-relevant rule is still kept. This preserves orphan-augmented paths (PR-13c §PathDAG semantics): the matcher needs to see paths that include valid intermediate algebra not on the goal-bound chain.
4. **Goal already in initial state**: if `goal in initial_state`, the BFS short-circuits at the first pop and returns a single empty path. Pruning yields an empty tuple in that case (no producer of `goal` is needed); BFS pops the empty path, sees `state.has(goal)` is True, accepts it, the queue empties, and returns `PathTree(paths=(empty_path,), paths_saturated=False)`. Behavior unchanged from PR-13c.
5. **Performance**: backward sweep is `O(R²)` worst case. For `R ≤ 200` and convergence in ≤8 rounds (measured on v3 acceptance fixtures), this is sub-millisecond. Runs once per goal.
6. **Subject-agnostic invariant**: pruning operates entirely on `RuleVariant` and `QuantityRef`, both shared-kernel types. CI-enforced by the existing `test_import_graph.py` Guard 1 — no new code path to verify.

**Acceptance criteria**:
- All 1148 existing unit tests pass post-implementation. No test changes expected outside `test_acceptance_fixtures.py`.
- **M2 gate**: 12/13 acceptance fixture cases PASS (was 10/13 post-PR-13c). The two reclassified failures (`multi_segment_friction.alpha`, `projectile_45deg.alpha`) flip to PASS. `encounter_simple.alpha` remains a permanent xfail (out-of-scope v3.0 — 2-unknown simultaneous system).
- M2 gate runtime drops substantially. PR-13c clocked 3 minutes for 13 cases (most of which spent BFS time on goal-irrelevant rule subsets up to queue exhaustion); PR-13d expected sub-30-second total.
- New unit tests in `test_goal_relevance.py`:
  - Linear chain: backward sweep from goal yields all chained producers in order.
  - Branching: rule with two consumers — both retained if either consumer is goal-relevant.
  - Fan-in: rule whose `needs` include multiple unrelated quantities — only the relevant `needs` propagate.
  - Disconnected rules: rules emitting quantities that never appear in any goal-relevant chain are dropped.
  - Goal already in initial state: pruning returns empty tuple.
  - Goal unreachable: pruning returns empty tuple (no producer of `goal` exists).
  - No false pruning: every rule on a hand-constructed goal-bound chain is retained.
  - Convergence: fixed-point terminates within `R+1` iterations on a worst-case rule library.
- 100% coverage on the new code (whether inlined in `discovery_engine.py` or extracted to `goal_relevance.py`).
- Architecture invariants green (`test_import_graph.py`, `test_trig_imports.py` unchanged).
- `_KNOWN_M2_GAPS` shrinks to `{("encounter_simple", "alpha")}` only.

**Dep**: PR-03 (BFS engine), PR-13c (eager dedup — composes orthogonally with pruning; both must be present for the v3 acceptance fixtures to pass).

**Out of scope**:
- Heuristic search (A*, best-first). Goal-relevance pruning is exhaustive and correctness-preserving; no heuristic is needed for the current fixtures.
- State-dependent pruning (drop rules whose `needs` include a quantity that's neither in the initial state nor produced by any kept rule). Tempting but unsafe — would lose orphan-augmented paths the matcher relies on.
- Bidirectional BFS / iterative deepening. May become relevant if M3+ fixtures expose deeper chains; revisit then.
- `encounter_simple` solving — still requires symbolic algebra, deferred to v3.x.

---

### PR-13e — Smart-givens preloading (regime + phase-event constants → initial state)

**Goal**: close the residual M2 gap (`projectile_45deg.alpha`, βεληνεκές) by moving regime constants (e.g. `ax = 0` for `free_flight`) and phase-event constants (e.g. `vy = 0` at `apex`, `Δy = 0` across `same_level`) out of BFS-emitted steps and into the segment's initial state. A high-school student writes these once as auxiliary givens, never derives them; the BFS engine should treat them the same way.

**Motivation**: PR-13d closed the M2 gate at 11/13, with `projectile_45deg.alpha` remaining as a documented gap. Diagnostic of the one path that forward BFS does eventually find (under loose limits, ~6 min wall time, chain depth 17) showed the path is 16 contributing steps with 0 orphans. Of those 16, **seven are regime/event constants no student would write as derivation steps**: 4 free-flight constants (`ax = 0` and `ay = -g` per segment), 1 apex event (`vy_apex = 0`), 1 same_level event (`Δy_total = 0`), and 1 trivial `structural.segment_composition::solve_term_1` reference that is the algebraic consequence of the previous. Removing these from emission and preloading them into `SolverState.quantities` collapses the chain depth to ~9 and brings the case within reach of forward BFS at default limits. This is the architecturally-correct fix that the PR-13e backward DFS prototype (now deferred) was working around.

**Files**:
```
prototype_v3/subject_modules/physics/ingestion/engine/
├── regime_rule_registry.py         (extend TagRuleEffect with preloaded_constants
│                                     dict; add free_flight, uniform_velocity,
│                                     no_friction constants; remove obsolete
│                                     rule families from `includes`)
└── givens_preloader.py             (NEW — pure function ParsedExercise →
                                      dict[QuantityRef, float] of regime + event
                                      constants; subject-aware but in Layer 3)

prototype_v3/subject_modules/physics/domain/
├── core_laws.py                    (DROP projectile_free_flight_acceleration_rules
│                                     emitter — fully replaced by preloaded constants)
├── events.py                       (DROP events_apex_vy_zero_rules and
│                                     events_same_level_dy_zero_rules emitters;
│                                     add PHASE_EVENT_CONSTANTS dict consumed by
│                                     givens_preloader)
└── skill_rules.py                  (drop calls to removed emitters; verify tag coverage)

prototype_v3/path_discovery/domain/
├── path_dag.py                     (split initial_inputs into explicit_inputs +
│                                     implied_inputs; expose initial_inputs as a
│                                     derived property for backward compat)
├── path.py                         (Path.from_steps reads SolverState.implied_keys
│                                     to populate the split)
└── path_tree_io.py                 (schema bump v2 → v3; cascade migration
                                      _migrate_v1_to_v2 + _migrate_v2_to_v3)

prototype_v3/shared_kernel/domain/
└── solver_state.py                 (extend SolverState with implied_keys
                                      frozenset; with_quantity preserves
                                      implied_keys without adding new productions)

prototype_v3/subject_modules/physics/ingestion/application/use_cases/
└── (use case that builds initial_state) — call givens_preloader and pass
    quantities + implied_keys to the SolverState constructor

prototype_v3/tests/
├── physics/ingestion/test_givens_preloader.py  (NEW — unit tests per regime
│                                                 tag + per phase event)
├── path_discovery/test_path_dag.py             (extend: explicit_inputs vs
│                                                 implied_inputs split)
├── path_discovery/test_path_tree_io.py         (extend: schema v3 round-trip
│                                                 + v1→v3 cascade migration)
├── shared_kernel/test_solver_state.py          (extend: implied_keys field +
│                                                 with_quantity preserves)
└── physics/test_acceptance_fixtures.py         (shrink _KNOWN_M2_GAPS to
                                                  encounter_simple only)
```

**ARCHITECTURE.md anchors**:
- §"Algorithm" — preamble enumerates three optimizations (PR-13c, PR-13d, PR-13e).
- §"Smart-givens preloading (post-PR-13e)" — full algorithm + scope + value resolution + rule cleanup.
- §"PathDAG" — `explicit_inputs` and `implied_inputs` fields documented; `initial_inputs` becomes derived property.
- §"PathTree persistence format" — schema v3 with cascade migration (v1 → v2 → v3).
- §"SolverState" — `implied_keys` field added.

**Key design decisions** (locked by chat-level review):
1. **Registry extension (D1)**: `regime_rule_registry.TagRuleEffect` gains a `preloaded_constants: dict[str, ConstantSpec]` field. The same registry that maps tags to rule families now also maps tags to preloaded constants. Single source of truth.
2. **Scope (D2/D3)**: free_flight, uniform_velocity, no_friction (regime tags) + apex, same_level (phase events). Inclined-plane regime constants (`as = -g·sinθ`, `an = -g·cosθ`) deferred to a follow-up PR (require segment-specific θ and a richer expression evaluator).
3. **Expression evaluator (D5)**: minimal — three patterns: literal float (`"0"`, `"-9.81"`), symbol lookup (`"g"`, `"theta"`), symbol negation (`"-g"`). Anything else raises `InvariantViolation`. Multiplication / trig deferred to inclined-plane follow-up.
4. **Rule cleanup (D7)**: emitters whose entire output is now preloaded are **removed entirely**, not kept as no-ops. Specifically: `projectile_free_flight_acceleration_rules`, `events_apex_vy_zero_rules`, `events_same_level_dy_zero_rules`. Their unit tests are also removed. Two reasons: (a) two sources of truth for the same fact is a maintenance hazard; (b) BFS would otherwise iterate over rules that never fire (skipped via `state.has(rule.produces)`), inflating per-state inner-loop cost.
5. **PathDAG split (R5)**: `initial_inputs` is split into `explicit_inputs` (from `exercise.known`) and `implied_inputs` (from preloader). The matcher reads them separately so it can give differentiated feedback: omitting an explicit given is a student error, omitting an implied given is not (the student treats it as auxiliary background, exactly as intended). `initial_inputs` is preserved as a derived property (`explicit_inputs | implied_inputs`) for backward compatibility with any pre-PR-13e consumer.

**Constants table** (initial scope):

| Tag / Event | Constant | Expression | Scope |
|---|---|---|---|
| `free_flight` | `ax` | `"0"` | per segment |
| `free_flight` | `ay` | `"-g"` | per segment |
| `uniform_velocity` | `a` | `"0"` | per segment, on motion axis |
| `no_friction` | `mu` | `"0"` | per segment |
| `apex` event | `vy` | `"0"` | per phase carrying the event |
| `same_level` event | `dy` | `"0"` | per ordered phase pair (p_i, p_j) carrying the event |

**Acceptance criteria**:
1. **M2 gate**: 12/13 PASS + 1 XFAIL (`encounter_simple.alpha` permanent OOS). `projectile_45deg.alpha` PASSES via forward BFS with default `DiscoveryConfig`.
2. **Benchmark**: `projectile_45deg.alpha` runtime < 10s on developer hardware. M2 gate total runtime < 30s (was 2:33 post-PR-13d with the projectile case xfailed).
3. **No regression**: all 11 currently-passing fixtures + 1159 unit tests continue to pass. `multi_segment_friction.alpha` (closed by PR-13d) stays passing.
4. **Tests**: 100% line + branch coverage on `givens_preloader.py`. Property-based tests (hypothesis-style) for migration cascade correctness.
5. **Architecture invariants**: `test_import_graph.py` Guard 1 unchanged — no new physics imports cross into `path_discovery`.
6. **Ruff format/check**: clean.
7. **Schema migration**: v1 blob loaded with v1→v2→v3 cascade produces a PathTree with `dag.implied_inputs == frozenset()` (legacy data is conservatively all-explicit). v2 blob loaded with v2→v3 migration similarly. v3 blob round-trips byte-for-byte.

**Dep**: PR-03 (BFS engine + Path/PathDAG shape), PR-13 (`regime_rule_registry` + `TAG_RULE_EFFECTS`), PR-13c (PathDAG split here), PR-13d (goal-relevance pruning composes orthogonally).

**Out of scope**:
- **Inclined-plane regime constants** (`as = -g·sinθ`, `an = -g·cosθ`) — ~~tracked as PR-13e.1 follow-up~~ **shipped as PR-13e.1**, see entry below.
- **Energy / dynamics rule cleanup** for projectile-only-gravity scenarios (e.g. removing `flat.fy_force_sum` from `free_flight` segments). Orthogonal optimization; would shrink the rule library further but isn't required for the M2 gate. Considered a follow-up.
- **Encounter solving** (`encounter_simple`) — requires symbolic algebra, deferred to v3.x.
- **Collision dynamics** (body lifecycle, mass conservation when bodies merge) — PR-15+.

---

### PR-13e.1 — Inclined-plane smart-givens (extends PR-13e to level-Β evaluator)

**Goal**: extend smart-givens preloading to cover the `inclined_plane` regime, completing the cleanup of regime-constant emissions across all v3 acceptance fixtures. Level-Α expression DSL upgraded to level-Β (multiplication + trig).

**Motivation**: PR-13e shipped smart-givens for `free_flight`, `uniform_velocity`, `no_friction` (all literal-or-`-symbol` constants). The `inclined_plane` regime requires `gs = g·sin(φ)`, `gn = g·cos(φ)` — declarative facts a student writes once as auxiliary («αφού η κλίση είναι 30°…») rather than as derivation steps. The level-Α DSL couldn't express these because they need both multiplication and trig functions. The original PR-13e plan deferred this to a follow-up; PR-13e.1 closes that gap.

**Files**:
```
prototype_v3/subject_modules/physics/ingestion/engine/
├── regime_rule_registry.py         (extend inclined_plane TagRuleEffect with
│                                     preloaded_constants = (("gs", g*sin(phi)),
│                                     ("gn", g*cos(phi))))
└── givens_preloader.py             (rewrite _resolve_constant_value as a
                                      recursive-descent parser; add _SegmentContext
                                      for segment-scoped symbol lookup; level-Β
                                      grammar with mult + sin/cos)

prototype_v3/tests/physics/
└── test_givens_preloader.py        (extend: 11 new tests covering level-Β
                                      evaluator + inclined_plane regime)
```

**ARCHITECTURE.md anchors**:
- §"Smart-givens preloading (post-PR-13e)" — extended with inclined-plane bullet (item 3 in the constants list).
- §"Constant value resolution" — DSL table updated with level-Α / level-Β columns and grammar block; segment-scoped symbol lookup documented.

**Key implementation notes**:
1. **Level-Β grammar** (recursive descent): `expr := term ('*' term)*; term := unary | factor; unary := '-' factor; factor := number | call | symbol | '(' expr ')'; call := name '(' expr ')'`. Function names restricted to `{sin, cos}` (degrees, per IBD-3). Division, addition, `tan`, inverse trig all raise `InvariantViolation`.
2. **Segment-scoped symbol lookup**: `_lookup_symbol(name, known, segment)` tries `known[name]` first (global); falls back to `known[f"{name}|{from_phase}|{to_phase}|b{body}"]` if a `_SegmentContext` is supplied. This is how `phi` resolves correctly in `g*sin(phi)` even though `phi` is per-segment in `exercise.known`.
3. **Backward compat**: `_resolve_constant_value(spec, known)` (no segment context) still works for the level-Α use cases in `free_flight` / `uniform_velocity` / `no_friction`. The new `segment` keyword is optional.
4. **Registry update**: `inclined_plane` TagRuleEffect's `preloaded_constants` tuple gets `("gs", ConstantSpec("g*sin(phi)"))` and `("gn", ConstantSpec("g*cos(phi)"))`. The 8-variant `inclined_gravity_decomposition_rules` emitter is **kept as-is** — the 2 forward variants (`gs_from_g_phi`, `gn_from_g_phi`) become no-fire (skipped via `state.has(produces)`) but the 6 inverses are still emitted because they invert non-preloaded relationships and remain useful for some BFS chains.
5. **Trig consistency**: uses `cos_deg` and `sin_deg` from `physics/domain/_trig.py` per IBD-3. No new `math.sin/cos` imports introduced.

**Acceptance criteria**:
- M2 gate stays at 12 PASS / 1 XFAIL (no regression on `inclined_smooth` or `inclined_rough_up`). Verified: M2 runtime 2:51 (vs 2:53 pre-PR-13e.1, within noise).
- 1206 unit tests pass (was 1195 + 11 new for level-Β + inclined_plane).
- Architecture invariants green (no new physics imports cross into Layer 1).
- `test_givens_preloader.py::TestExpressionEvaluator` covers all 6 new patterns (mult, trig, combined, unsupported variants).
- `test_givens_preloader.py::TestInclinedPlaneRegime` covers 30°, 45°, missing-phi error.

**Dep**: PR-13e (smart-givens core), PR-09 (`inclined_plane_laws.py` + `_trig.py`).

**Out of scope**:
- Dropping the 2 forward variants from `inclined_gravity_decomposition_rules` emitter — minor optimization, deferred. Current state: forwards emit but don't fire (state.has(produces)=True from preload).
- Inclined-plane phase-event constants (none currently identified — apex/same_level are projectile-specific).
- Division and addition in the DSL — keep level Β minimal until a real need arises.

---

### PR-14 — `physics/ingestion/engine/scoped_quantity_builder.py` — three-tier canonicalization

**Goal**: replace the 69-line stub at `physics/ingestion/engine/scoped_quantity_builder.py` with a working implementation of the three-tier canonicalization policy (C5 — RESOLVED), the indexed-force regex matcher, and the scope-binding validator for energy/work/incline canonical symbols. The module is the **single source of truth** for «what counts as a valid physics symbol» in the v3 ingestion pipeline.

**Files**:
```
prototype_v3/subject_modules/physics/ingestion/engine/
└── scoped_quantity_builder.py     (REWRITTEN — replaces stub)

prototype_v3/shared_kernel/domain/
└── exceptions.py                  (extend: add ScopeMismatch alongside the
                                     existing AmbiguousSymbol / UnknownSymbol)

prototype_v3/tests/physics/
└── test_scoped_quantity_builder.py (NEW — ~50 cases)
```

**ARCHITECTURE.md anchors**:
- §"Symbol canonicalization — `scoped_quantity_builder.py`" (top-of-file overview)
- §"`scoped_quantity_builder.py` — v3 changes"
- §"Canonicalization policy (C5 — RESOLVED)" — full sets + grammar + import-time invariant + scope rules
- §IBD-1 — relies on `QuantityRef.from_render` from PR-01

**Key implementation notes**:
1. **Three disjoint sets**, full content in ARCHITECTURE.md §"Canonicalization policy":
   - `CANONICAL_SET` — ~36 named quantities including `gs`, `gn` (PR-13e.1 inclined-plane gravity components).
   - `SAFE_ALIASES` — ~22 entries (Unicode `θ/Θ → th`, `φ/Φ → phi`, `μ → mu`; energy short forms `K → Ek`, `U → Ug`, `E → Em`; Greek work forms `W_βάρους → W_gravity`, `W_τριβής → W_friction`, `W_ολ → W_net`, `W_F_ολ → W_applied`, etc.).
   - `AMBIGUOUS_FORBIDDEN` — 8 entries (`v`, `v0`, `u`, `a`, `fx`, `fy`, `F`, `W_F`).

2. **`canonicalize(symbol) -> str`** returns:
   - The symbol itself if in `CANONICAL_SET` (identity).
   - The mapped symbol if in `SAFE_ALIASES` (silent — no log).
   - Raises `AmbiguousSymbol` with a `_helpful_message` listing concrete alternatives (e.g. `v` → suggest `vx, vy, vm, vs`).
   - Returns identity if matches indexed-force regex `^(?:F\d+|f[xysn]\d+|th_F\d+|W_F\d+)$`.
   - Raises `UnknownSymbol` otherwise.

3. **`build_scoped_quantity(symbol, scope) -> QuantityRef`**: combines `canonicalize` with a scope-binding check. Scope kinds:
   - **state** (`<sym>|<phase>|b<i>`): `x`, `y`, `vx`, `vy`, `vm`, `vs`, `Ek`, `Ug`, `Em`, `th`.
   - **segment** (`<sym>|<from>|<to>|b<i>`): `dx`, `dy`, `ds`, `dt`, `ax`, `ay`, `as`, `an_perp`, `fnx`, `fny`, `fns`, `fnn`, `fx_friction`, `fs_friction`, `gs`, `gn`, `phi`, `n`, `w`, `f`, `W_gravity`, `W_friction`, `W_net`, `W_applied`, all indexed forms (`F<i>`, `fx<i>`, `fy<i>`, `fs<i>`, `fn<i>`, `th_F<i>`, `W_F<i>`).
   - **body_constant** (`<sym>|b<i>`): `m`, `mu`.
   - **global** (no suffix): `g`.
   Mismatches raise `ScopeMismatch("symbol Ek must be state-scoped, got segment")`.

4. **Module-import-time invariant** `_validate_disjoint_sets()`: runs at import; asserts (a) the three sets are pairwise disjoint, (b) every value in `SAFE_ALIASES` is in `CANONICAL_SET`. Failure raises `InvariantViolation` so drift surfaces immediately on `import`, not on first `canonicalize()` call.

5. **`_AMBIGUOUS_SUGGESTIONS`** map: literal dict from `AMBIGUOUS_FORBIDDEN` entries → list of correct canonical alternatives. Used by `_helpful_message` to give the LLM Stage 2 retry actionable feedback. Entries: `v→[vx,vy,vm,vs]`, `v0/u→[vx,vy,vm]`, `a/a0→[ax,ay,as]`, `fx→[fx1,fx2,...,fnx]`, `fy→[fy1,fy2,...,fny]`, `F→[F1,F2,...]`, `W_F→[W_F1,W_F2,...,W_applied]`.

6. **Strict input handling**: empty string and whitespace-padded inputs raise `UnknownSymbol`. The canonicalizer does NOT auto-strip — pre-cleaning is the caller's (Pydantic validator's) responsibility. This keeps the canonicalizer's behaviour predictable under property-based tests.

7. **No Pydantic plumbing in this PR**. Hooking `canonicalize` / `build_scoped_quantity` into `ParsedExercise.known` field validators is part of PR-15a (prompt + Stage 2 retry). PR-14 ships the canonicalizer as a standalone callable module that downstream PRs can wire in.

**Acceptance criteria**:
- All ~50 unit tests pass (~30 canonicalize, ~10 build_scoped_quantity, ~10 indexed-form regex, ~5 disjoint-set invariant, ~5 Greek alias UTF-8 round-trip).
- 100% line + branch coverage on `scoped_quantity_builder.py` and the new `ScopeMismatch` branch in `exceptions.py`.
- Module-import-time invariant fires correctly when given a synthetic conflicting set (test with monkeypatch).
- Bare `W_F` raises `AmbiguousSymbol`; `W_F1` returns identity.
- `Ek` + segment scope raises `ScopeMismatch`; `W_gravity` + state scope raises `ScopeMismatch`.
- 1219 existing tests still pass; M2 gate stable at 12/13 + 1 xfail.
- Architecture invariants pass (the canonicalizer is in physics layer; no path_discovery imports change).
- Ruff format/check clean.
- Greek alias UTF-8 round-trip verified for every Unicode key.

**Dep**: PR-01 (QuantityRef + InvariantViolation), PR-05 (ParsedExercise — though Pydantic hook deferred to PR-15a).

**Out of scope**:
- Pydantic field validators in `parsed_exercise.py` calling `canonicalize` — PR-15a.
- Persistence of canonicalization decisions in `corrections.json` — PR-17.
- AI-driven suggestion engine beyond the static `_AMBIGUOUS_SUGGESTIONS` map.
- Streamlit UI integration of error messages — PR-22.

---

### PR-15a — `prompt_builder.py` core: system prompt + 3 baseline examples + builders

**Goal**: ship the static system prompt (~3K-4K tokens), the two builder functions, and **3 worked examples covering distinct physics regimes**: `free_fall_simple`, `projectile_45deg`, `inclined_smooth`. After PR-15a merges, `free_fall_simple` runs end-to-end via live LLM (smoke test). Retry feedback templates and the remaining 6 examples ship in PR-15b.

**Files**:
```
prototype_v3/subject_modules/physics/ingestion/engine/
└── prompt_builder.py                  (~600 LOC: system prompt + 2 builders + 3 examples)
prototype_v3/tests/golden/
└── system_prompt.txt                  (snapshot for drift detection; PR-15b extends)
```

**ARCHITECTURE.md anchors**:
- §"prompt_builder.py" — system prompt content (sections 1–7, excluding worked-example archetypes 4–9 which land in 15b)
- §RQ-15 — corrections injection signature (mechanism in 15b)
- §RQ-16 — retry parameter signatures (templates in 15b)

**Key implementation notes**:
1. **Two prompts** with **full signatures shipped here, but feedback parameters accept-only-no-templates**:
   - `build_cot_prompt(statement_text, *, corrections=(), structural_feedback=None)` — accepts the params; in 15a the `corrections` and `structural_feedback` arguments are accepted but rendered minimally (just inserted as plain user messages without rich formatting). Full RQ-15/16 template logic lands in 15b.
   - `build_extraction_prompt(statement_text, cot_reasoning, *, validation_feedback=None)` — same: accepts param, minimal rendering in 15a, full template in 15b.
2. **System prompt — sections 1–7 only** (~3K-3.5K tokens):
   - Greek terminology table (canonical symbols + Greek names + alias examples)
   - Multi-goal extraction rules (α/β/γ pattern, `id` regex, `extra_known` semantics)
   - Force-index convention (`F1`, `th_F1`, `fx1`, never bare `F`/`fx`)
   - Inclined-plane section (`phi` segment quantity, `vs`/`as`/`ds`, motion-direction tags, world-frame `dy`)
   - Energy / work section (canonical symbols, scope rules, Greek aliases)
   - Multi-body section (independent timelines, `InteractionSpec`, N3 pairs)
   - Phase-naming + static-bodies conventions
3. **3 worked examples** (one per major regime archetype, chosen for max coverage diversity):
   - **`free_fall_simple`** — pure 1D kinematics + energy bridge (smoke fixture for M4)
   - **`projectile_45deg`** — 2D kinematics + projectile_launch_decomposition + multi-goal
   - **`inclined_smooth`** — slope-frame physics (`phi`, `vs`, `as`, `ds`) + perpendicular axis + path geometry bridge
   These three exercise **all 4 strategy buckets** (kinematic / energy / newton / structural) and the three frames (1D, 2D, slope) — sufficient signal for the live smoke test.
4. **Choreography** (final shape, 15a respects the same message-shape contract as 15b):
   ```
   build_cot_prompt(statement, *, corrections, structural_feedback=None) → messages =
       [ {role: system, content: SYSTEM_PROMPT},
         {role: user,   content: <corrections_block?>},        # only if corrections non-empty
         {role: user,   content: <structural_feedback?>},      # only on attempt-3 retry (minimal in 15a)
         {role: user,   content: f"Άσκηση:\n{statement}"} ]
   build_extraction_prompt(statement, cot_reasoning, *, validation_feedback=None) → messages =
       [ {role: system,    content: SYSTEM_PROMPT},
         {role: user,      content: f"Άσκηση:\n{statement}"},
         {role: assistant, content: cot_reasoning},
         {role: user,      content: <validation_feedback?>} ]  # minimal in 15a, full template in 15b
   ```
5. **Token budget**: static prompt < 4K tokens after 3 examples. PR-15b adding 6 more examples must not breach 4K — implementer monitors with the tokenizer at each example add.
6. **Golden file scaffold**: `tests/golden/system_prompt.txt` written once at PR-15a merge, exact bytes of the static prompt. PR-15b regenerates it with the additional 6 examples; any unintended drift on a future PR fails the golden test.
7. **`get_response_format() -> dict`** (R9 risk mitigation): generates the OpenAI `response_format` dict from `ParsedExercise.model_json_schema()` and asserts the serialized schema is < 30 KB. If the assertion fires (Pydantic upgrade adds bloat or a future schema field pushes us past the cap), refactor `RelationSpec.kind` enum into `$defs`. PR-23 will add a CI guard around this. PR-15a exposes the assertion in the public API.
8. **No live LLM call in PR-15a**. This PR ships only the prompt-construction module. Wiring the OpenAI calls into a use case happens in PR-19 (`ingest_statement.py`) which calls `build_cot_prompt` / `build_extraction_prompt` then invokes `llm_core.OpenAIAdapter`. The "Live smoke" acceptance is **manual** (run a script that calls PR-19 use case once `free_fall_simple.statement.txt` exists in cached form, verify ParsedExercise validates).

**Acceptance criteria**:
- `tests/ingestion/test_prompt_builder.py`:
  - Build a CoT prompt without corrections → exactly 2 messages (system + user).
  - Build with 2 corrections → exactly 3 messages (rendering minimal, just the corrections concatenated).
  - Build extraction prompt → 3 messages (system + user + assistant CoT replay).
  - System prompt token count < 3.5K (room for 15b additions).
  - Golden file `tests/golden/system_prompt.txt` matches exact bytes.
- **Live smoke (manual)**: `free_fall_simple` statement → live LLM Step 1 + Step 2 → valid `ParsedExercise` round-trips through Stage 2.
- M4 milestone uses this PR's output as the smoke target.

**Dep**: PR-13, PR-14.

---

### PR-15b — `prompt_builder.py` extension: 6 more examples + retry feedback templates (RQ-15/16 full)

**Goal**: complete the prompt builder. Add the remaining 6 worked examples (`inclined_rough_up`, `multi_segment_friction`, `two_body_contact_flat`, `encounter_simple`, `multi_goal_simple`, plus an energy-only exercise) and replace the minimal feedback rendering from 15a with the full RQ-15 corrections template and RQ-16 structural/validation feedback templates.

**Files**:
```
prototype_v3/subject_modules/physics/ingestion/engine/
└── prompt_builder.py                  (~600 LOC additions: 6 examples + 3 template renderers)
prototype_v3/tests/golden/
└── system_prompt.txt                  (regenerated to include 6 extra examples)
```

**ARCHITECTURE.md anchors**:
- §"prompt_builder.py" — full worked-example set (archetypes 4–9)
- §RQ-15 — corrections injection: full Greek format, top-3 by Jaccard, omit-if-empty
- §RQ-16 — Stage 2 retry escalation: `validation_feedback` (Step 2 attempt 2) + `structural_feedback` (Step 1 attempt 3)

**Key implementation notes**:
1. **6 additional worked examples** (in this order — each adds an independent capability the LLM must demonstrate):
   - `inclined_rough_up` — slope frame + motion-direction tags + signed friction
   - `multi_segment_friction` — multi-segment timeline + per-segment regime gating
   - `two_body_contact_flat` — N3 pairs + same_ax + composite-system Newton
   - `encounter_simple` — InteractionSpec → RelationSpec mapping + same_dt
   - `multi_goal_simple` — multi-goal extraction (3 goals, 2 with extra_known)
   - **Energy-only archetype** — exercise where the goal is reachable only via mechanical conservation (no kinematic alternative)
2. **Corrections injection — full template** (RQ-15):
   ```
   Διορθώσεις για παρόμοια προβλήματα:
   1. <statement excerpt> — λάθος: <wrong_output_excerpt>; σωστό: <correct_output_excerpt>
   2. ...
   ```
   Top-3 by `confidence * jaccard_similarity` (per `correction_store.query_by_text`). If 0 matches → omit the user message entirely (prompt has 2 messages instead of 3).
3. **`validation_feedback` template** (RQ-16, attempt 2 — Step 2 only):
   ```
   Στην προηγούμενη εξαγωγή σου εντοπίστηκαν τα ακόλουθα σφάλματα:
   - [<code>] <field>: <message>
     Suggested: <suggestion>
   Διόρθωσέ τα και ξανα-εξάγαγε.
   ```
4. **`structural_feedback` template** (RQ-16, attempt 3 — Step 1 re-run):
   ```
   Σε προηγούμενες προσπάθειες, η εξαγωγή απέτυχε δομικά. Σφάλματα:
   - [<code>] <field>: <message>
   Επανεξέτασε τη συλλογιστική σου από την αρχή και δώσε καθαρή ανάλυση body/phase/regime/known/goals.
   ```
5. **Token budget enforcement**: with all 9 examples shipped, system prompt must remain < 4K tokens. CI test asserts via tokenizer.
6. **Golden file regeneration**: `tests/golden/system_prompt.txt` regenerated to include all 9 examples. Any unintended future drift fails the golden test (R6 mitigation lives here).

**Acceptance criteria**:
- `tests/ingestion/test_prompt_builder.py`:
  - 9 worked examples present in system prompt (count via marker tokens).
  - Build with 2 corrections → exactly 3 messages, rendered with the **full Greek template** above (not the 15a minimal version).
  - Build with `structural_feedback=[...]` → 3 or 4 messages, contains the full Greek template.
  - Build extraction prompt with `validation_feedback=[...]` → 4 messages, contains the full Greek template.
  - System prompt total token count < 4K (asserted via tokenizer).
  - Golden file matches exact bytes (regression guard).
- **Live regression set**: each of the 6 newly-added archetypes runs successfully through live mode at least once before merge (developer-local; logged in PR description).

**Dep**: PR-15a.

---

### PR-16 — `physics/ingestion/engine/{mappers,response_parser}.py`

**Goal**: ship `to_parsed_exercise(extraction)` that converts `InteractionSpec` to `RelationSpec`s, plus the response parser.

**Files**:
```
prototype_v3/subject_modules/physics/ingestion/engine/
├── mappers.py
└── response_parser.py
```

**ARCHITECTURE.md anchors**:
- §"mappers.py" — full responsibilities list
- §"response_parser.py" — minimal with structured outputs
- §OQ-2 / §CD-5 — collision: silent drop, Stage 3 emits `collision_out_of_scope_v3`

**Key implementation notes**:
1. **`to_parsed_exercise(extraction: ParsedExercise) -> ParsedExercise`** does:
   - Convert each `InteractionSpec(type="encounter"|"overtake")` to one or more `RelationSpec`s per the table in `ARCHITECTURE.md §"mappers.py"`.
   - For `axes=["x"]` → one `same_x` RelationSpec; `axes=["y"]` → `same_y`; `axes=["x", "y"]` → both.
   - For `shared_time_from` set → additionally produce `same_dt` (with `phase_a/end_phase_a` set per the worked example in §"prompt_builder.py").
   - For `interaction_type="collision"` → silently drop (no relations produced). The `InteractionSpec` stays in `exercise.interactions` so Stage 3 can flag it.
   - Pass-through `same_ax`/`same_as`/`same_vm`/`same_phi` `RelationSpec`s (LLM-emitted directly), with validation that referenced bodies/phases exist.
   - Pass-through `newton_third_law_pairs` with validation (body indices exist, segment in both timelines).
   - Run `QuantityRef.from_render` on all `known` keys, all `goal.quantity`, all `goal.extra_known` keys — surface any `InvariantViolation` as a Stage 2-equivalent error.
2. **`response_parser.py`** is mostly trivial with structured outputs:
   ```python
   def parse_extraction(raw_json_str: str) -> ParsedExercise:
       return ParsedExercise.model_validate_json(raw_json_str)
   ```
   Stage 1 errors from Pydantic bubble up.
3. **No `scenario_id` lookup** anywhere in either file. v2's `build_dynamic_scenario_def` is gone.

**Acceptance criteria**:
- `tests/ingestion/test_mappers.py`:
  - Encounter with `axes=["x", "y"]` and `shared_time_from` → 3 `RelationSpec`s.
  - Collision → 0 relations produced; `exercise.interactions` retains the spec.
  - LLM-emitted `same_phi` referencing a body with 0 inclined segments → Stage 2 error `same_phi_requires_unique_incline`.
- `encounter_simple` fixture: mapper produces `same_x`, `same_y`, `same_dt` (3 relations).

**Dep**: PR-05, PR-14.

---

### PR-17 — `physics/ingestion/correction_store.py` + `corrections.json`

**Goal**: ship the physics-specific correction store. Includes the `CorrectionExample` schema, `build_lookup_key`, `query`, `query_by_text`, and the `harvest` hook.

**PR-C2 amendment 2026-05-09 (Decision 0.D Option b)**: this module was originally described as a «wrapper over the generic `llm_core.correction_store`», but in practice it never imported the generic — implementation was always standalone. PR-C2 deleted the unused generic and clarified this module as the canonical (sole) correction store in v3.0.

**Files**:
```
prototype_v3/subject_modules/physics/ingestion/
├── correction_store.py
└── corrections.json     (initial: {"corrections": []})
```

**ARCHITECTURE.md anchors**:
- §"correction_store.py" (under physics/ingestion section)
- §OD-4 — split policy
- §DF-3 — schema versioning policy (Option 1: sequential `int` + migrate-on-load)

**Key implementation notes**:
1. **`CorrectionExample` dataclass** — frozen, with `regime_tags: tuple[str, ...]`, `phase_counts: tuple[int, ...]`, `phase_events: tuple[str, ...]`, `source: "manual" | "auto_harvest"`, `harvest_stage: str | None`, **and the new data-quality fields** `confidence: float = 1.0` (default `0.6` for `auto_harvest`) and `harvested_at: str | None` (ISO-8601). Full field list in ARCHITECTURE.md §"correction_store.py" + §"Auto-harvest data quality controls".
2. **`build_lookup_key(exercise: ParsedExercise) -> frozenset[str]`** — combines:
   - All regime tags across all body timelines (flattened set)
   - Sorted phase counts per body, encoded as `phase_count:N` strings
   - All phase event names (sorted, dedup)
   Returns one opaque `frozenset[str]`.
3. **`query(exercise) -> list[CorrectionExample]`** — calls `build_lookup_key` then performs in-memory exact-key lookup against the loaded `corrections.json` entries (PR-C2: was originally `llm_core.correction_store.lookup(key)` per OD-4 split, now standalone after Decision 0.D collapsed the split). **Tags-only fallback** if exact-match returns 0 entries: build `frozenset(all_regime_tags)` only, retry.
4. **`query_by_text(statement_text, top_k=2) -> list[CorrectionExample]`** — Jaccard similarity ≥ 0.3, tokenize on whitespace + punctuation. Used by Step 1 (CoT) injection per RQ-15 (where no `ParsedExercise` exists yet — only the statement text).
5. **`harvest(statement_text, wrong_extraction, correct_extraction, *, reason, stage)`** — auto-harvest hook called by `ingest_statement` after a successful Stage 2 retry. Constructs a `CorrectionExample` with `source="auto_harvest"`, `confidence=0.6`, `harvested_at=datetime.now(timezone.utc).isoformat()`, computes the lookup key from the **correct** extraction, appends to `corrections.json`. Deduplicates: if `(statement, wrong_output, correct_output)` already exists, no-op.
6. **Capacity cap with LRU eviction** (§"Auto-harvest data quality controls"): `MAX_CORRECTIONS = 500`. When `len(corrections) >= MAX_CORRECTIONS` and a new auto-harvest entry arrives, evict the oldest entry whose `source == "auto_harvest"` (by `harvested_at`); `manual` entries are NEVER evicted. If all 500 entries are `manual`, raise `CorrectionStoreFull` rather than silently dropping (defensive — should not happen in practice, but explicit failure beats silent loss).
7. **Confidence reinforce/decay on key collision**: when `harvest` is called and `build_lookup_key(correct_extraction)` collides with an existing entry's key:
   - If existing entry's `correct_output == correct_extraction`: bump existing `confidence ← 1 - 0.5 * (1 - confidence)` (asymptotically toward 1.0). No new entry written.
   - If existing entry's `correct_output != correct_extraction`: both existing and new entries' `confidence ← confidence * 0.5` (decay). New entry written with `confidence = 0.6 * 0.5 = 0.3` so the contradiction propagates immediately.
8. **Confidence-weighted retrieval**:
   - `query(exercise)`: exact-key lookup, results sorted by `confidence` descending. Entries with `confidence < 0.2` are filtered out (kept in file for audit).
   - `query_by_text(statement_text, top_k=2)`: ranks by `confidence * jaccard_similarity` (not raw Jaccard), threshold the product at `≥ 0.3 * 0.6 = 0.18`. Top-`top_k` returned.
9. **Atomic JSON write**: write to `corrections.json.tmp`, then `os.replace`. UTF-8, 2-space indent, `ensure_ascii=False`.
10. **`corrections.json`** ships **empty**: `{"schema_version": 1, "corrections": []}`. v2 corrections are NOT migrated (per the discard decision in §"v2 corrections — discarded, not migrated").

**Acceptance criteria**:
- `tests/ingestion/test_correction_store.py`:
  - Store and query round-trip (Greek statement preserved).
  - Tags-only fallback fires when exact-match returns nothing.
  - Auto-harvest dedup: storing the same `(statement, wrong, correct)` twice → only 1 entry.
  - JSON file written atomically (mock `os.replace` to verify).
  - `query_by_text` Jaccard threshold filters correctly.
  - **Capacity cap**: pre-populate 500 auto-harvest entries; harvest a 501st → oldest `auto_harvest` entry evicted (by `harvested_at`); 1 `manual` entry pre-pinned at the start of the list survives.
  - **All-manual full store**: pre-populate 500 manual entries; harvest the 501st (auto) → raises `CorrectionStoreFull`. No silent drop.
  - **Confidence reinforce on agreement**: harvest twice with same `(key, correct_output)` but different `wrong_output` → 1 entry, confidence climbs from `0.6 → 0.8` (asymptotic formula).
  - **Confidence decay on contradiction**: harvest two entries with same lookup key but different `correct_output` → both entries' confidence drops by `0.5×` (existing: `0.6 → 0.3`; new: written with `0.3`).
  - **Confidence-weighted retrieval**: store one entry with `confidence=0.9` and one with `confidence=0.15` (below threshold); `query` returns only the 0.9 entry.
  - **`query_by_text` weighted ranking**: two entries with identical Jaccard similarity but different confidence (0.9 vs 0.5) → higher-confidence entry ranks first.

**Dep**: PR-04.

---

## Phase 4 — Application & orchestration (PR-18 … PR-20)

### PR-18 — `path_discovery/application/use_cases/generate_path_trees.py`

**Goal**: ship the multi-goal orchestrator that runs N independent BFS calls and returns `dict[goal_id, PathTree]`.

**Files**:
```
prototype_v3/path_discovery/application/use_cases/
├── generate_path_trees.py     (NEW signature, dict return)
└── (no `generate_path_tree` singular — does NOT exist in v3)
```

**ARCHITECTURE.md anchors**:
- §RQ-7 — exact orchestration code
- §RQ-3 — `_build_initial_state` from `exercise.known`
- §"Multi-goal exercises — How the BFS handles N goals — independent runs from a shared base state"

**Key implementation notes**:
1. **Signature**:
   ```python
   def generate_path_trees(
       exercise: ParsedExercise,
       config: DiscoveryConfig | None = None,
   ) -> dict[str, PathTree]: ...
   ```
   Caller passes a `ParsedExercise`, gets back a dict keyed by `GoalSpec.id`.
2. **Shared computation, per-goal exploration**:
   ```python
   rules = all_rules_for_exercise(exercise)               # ONCE
   base_state = _build_initial_state(exercise.known)      # ONCE
   trees = {}
   for goal in exercise.goals:
       goal_state = base_state.merge(goal.extra_known)    # per-goal overlay
       goal_ref = QuantityRef.from_render(goal.quantity)  # per-goal target
       trees[goal.id] = discover_paths(goal_state, goal_ref, rules, config)
   return trees
   ```
3. **`_build_initial_state(known: dict[str, float]) -> SolverState`** — converts each render-string key via `QuantityRef.from_render` and inserts the float value. Lives in this file (not in `physics/`) because it's pure conversion using shared_kernel types.
4. **No cross-goal dependency**. Each goal solves from base + extra_known only. Don't try to thread α's answer into β.

**Acceptance criteria**:
- `tests/path_discovery/test_generate_path_trees.py`:
  - Single-goal exercise: returns dict with 1 key matching `goals[0].id`.
  - `multi_goal_simple` fixture (3 goals): returns dict with 3 keys; each key's PathTree has ≥ 1 path.
  - Per-goal `extra_known` overlay works: same exercise with `extra_known={"mu|b1": 0.3}` for α and `{"mu|b1": 0.5}` for β produces different `expected_goal_value`s when stored in fixtures.

**Dep**: PR-03, PR-12.

---

### PR-19 — `physics/ingestion/application/use_cases/ingest_statement.py`

**Goal**: ship the two-step LLM orchestration with Stage 1/2 validation, retry loop (RQ-16 escalation), and auto-harvest.

**Files**:
```
prototype_v3/subject_modules/physics/ingestion/application/use_cases/
└── ingest_statement.py
```

**ARCHITECTURE.md anchors**:
- §"ingest_statement use case — orchestration" — full pseudocode
- §RQ-15 — corrections at Step 1
- §RQ-16 — three-tier retry: attempt 1 (Step 1 + Step 2), attempt 2 (Step 2 with validation_feedback), attempt 3 (Step 1 with structural_feedback + Step 2 with validation_feedback)

**Key implementation notes**:
1. **Signature**:
   ```python
   def ingest_statement(
       statement_text: str,
       extraction_payload: str | None = None,    # cached mode if set
       *,
       container: dict,
       skip_cot: bool = False,
       max_validation_retries: int = 3,
   ) -> TeacherStatementIngestionResult:
       ...
   ```
2. **Cached mode** (`extraction_payload` set): skip LLM, parse directly, run Stage 2/3, return.
3. **Live mode** (default): full retry loop per RQ-16. Track `original_wrong_payload` (attempt 1) for auto-harvest. On success after retry, call `correction_store.harvest`.
4. **Outcome codes**: `ready` (Stage 1+2+3 all clean), `needs_review` (Stage 1+2 clean, Stage 3 warnings or `collision_out_of_scope_v3`), `error` (any unrecoverable Stage 1 failure or all 3 retries failed).
5. **`_guarded_result(...)` helper**: produces `TeacherStatementIngestionResult` with `outcome_code="error"`, error list as `IngestionIssue(severity="error")`. Used on terminal failure.
6. **Retry-loop sketch** (full pseudocode in ARCHITECTURE.md §"ingest_statement use case — orchestration"):
   ```
   corrections = correction_store.query_by_text(statement, top_k=3)   # RQ-15
   structural_feedback = None
   validation_feedback = None
   step1_cache = None
   wrong_payload_attempt_1 = None

   for attempt in (1, 2, 3):
       if attempt in (1, 3):                               # tier-2 escalation re-runs Step 1
           step1_cache = llm.parse_structured(
               build_cot_prompt(statement, corrections=corrections,
                                structural_feedback=structural_feedback),
               CotReasoningModel)
       extraction = llm.parse_structured(
           build_extraction_prompt(statement, step1_cache,
                                   validation_feedback=validation_feedback),
           ParsedExercise)
       if attempt == 1: wrong_payload_attempt_1 = extraction.model_dump_json()
       errs = stage2_validate(extraction)
       if not errs:
           if attempt > 1:
               correction_store.harvest(statement, wrong_payload_attempt_1,
                                        extraction.model_dump_json(),
                                        reason=..., stage="stage_2_cross_reference")
           return success(extraction)
       if attempt == 1: validation_feedback = errs
       elif attempt == 2: structural_feedback = accumulate(prior_errs, errs)
   return _guarded_result(...)                             # all 3 attempts failed
   ```
   Counts: happy path = 2 calls; one retry = 3 calls; full escalation = 5 calls (Step 1 ×2 + Step 2 ×3).

**Acceptance criteria**:
- **Stub LLM adapter contract**: the stub adapter used by these tests (`RetryingStubLLMAdapter` in `tests/test_helpers.py`) tracks calls via an instance counter. The `LLMAdapter.parse_structured` Protocol takes only `(messages, response_format)` — there is no implicit stage tag in the call. The stub therefore distinguishes Step 1 (CoT) from Step 2 (extraction) by **message-shape introspection** (Step 2 prompts include the prior CoT as an `assistant` message; Step 1 prompts do not) AND/OR a per-instance call counter that yields different responses on the Nth call. Both options are valid; pick one and document in the test_helpers docstring. This is the canonical pattern for all retry-related tests below.
- `tests/ingestion/test_ingest_statement.py` (with stub LLM adapter from `tests/test_helpers.py`):
  - **Happy path**: stub returns valid extraction → 1 LLM call (Step 1) + 1 LLM call (Step 2) → `outcome_code=ready`.
  - **Stage 2 error → attempt-2 retry with `validation_feedback`** → success on attempt 2 (RQ-16 first-tier retry: only Step 2 re-runs, Step 1 CoT is cached and reused).
  - **Attempt-3 escalation (RQ-16 second-tier retry, the most novel piece)**: stub returns Stage 2 errors on attempt 1 AND attempt 2. On attempt 3, `ingest_statement` re-runs Step 1 with `structural_feedback` populated from the accumulated Stage 2 errors of the prior two attempts; stub then returns a valid extraction. Assertions: (a) `llm_adapter` was called 5 times total (Step 1 once + Step 2 attempts 1, 2 + Step 1 re-run + Step 2 attempt 3), (b) the Step 1 re-run prompt's user-message contains the Stage 2 error codes from attempts 1 and 2, (c) `outcome_code=ready`, (d) `correction_store.all_entries()` contains 1 new auto-harvest entry recording the original wrong payload (attempt 1) and the final correct payload.
  - **All retries fail** → `outcome_code=error` with error list; `llm_adapter` called exactly 5 times (3-tier attempts hit the cap), no auto-harvest entry.
  - **Cached mode**: no LLM calls; valid payload → success; invalid payload → error.
  - **Auto-harvest dedup**: success-after-retry on the SAME `(statement, wrong, correct)` triple twice → only 1 entry in `correction_store.all_entries()`.

**Dep**: PR-15b (full RQ-15/16 templates), PR-16, PR-17.

---

### PR-20 — `physics/ingestion/application/use_cases/generate_paths_from_*.py` + DTOs

**Goal**: ship the two top-level orchestrators (cached mode + live mode) and the application DTOs.

**Files**:
```
prototype_v3/subject_modules/physics/ingestion/application/
├── dto.py
└── use_cases/
    ├── generate_paths_from_statement.py        (cached / fixture mode)
    └── generate_paths_from_live_statement.py   (live LLM mode)
```

**ARCHITECTURE.md anchors**:
- §"Application layer — ingestion orchestrators" — both orchestrators
- §"Multi-goal exercises — Cross-references" — DTO `path_trees: dict[str, PathTree]`, contract version v2

**Key implementation notes**:
1. **Cached mode** (`generate_paths_from_statement(statement_text, extraction_payload, *, container)`):
   - Calls `ingest_statement(..., extraction_payload=...)` → `ParsedExercise`
   - Calls `generate_path_trees(parsed) → dict[goal_id, PathTree]`
   - Composes `TeacherStatementPathFlowResult` (DTO) with `path_trees`, `outcome_code`, `issues`, `goal_hints`.
2. **Live mode** (`generate_paths_from_live_statement(statement_text, *, container)`):
   - Same as cached, but `extraction_payload=None` so `ingest_statement` does the full two-step LLM flow.
3. **DTOs in `dto.py`** (~110 lines):
   - `IngestionIssue(code, severity, field, message)` — port from v2
   - `StatementGoalHint(id, label, quantity)` — NEW for multi-goal display in UI
   - `TeacherStatementIngestionResult(outcome_code, parsed_exercise, issues)` — minor port
   - `TeacherStatementPathFlowResult(outcome_code, parsed_exercise, path_trees, issues, goal_hints, contract_version="v2")` — major change: `path_trees: dict[str, PathTree]` (was `path_tree: PathTree | None` in v2)
   - `_flow_outcome_code(...)` and `_summary(...)` constructors — small helpers shared by both orchestrators
4. **`contract_version="v2"`** (NOT v3.0) — this is the application-DTO contract version, separate from the prototype version. v1 of the contract was the singular `path_tree`; v2 is the dict.

**Acceptance criteria**:
- `tests/ingestion/test_teacher_statement_flow.py`:
  - Cached mode with the 8 fixtures: each returns `outcome_code=ready` (or `needs_review` if it deliberately exercises a warning), `path_trees` non-empty, every `goal_id` from the fixture's `parsed_exercise.json` appears as a key.
  - DTO round-trip: `TeacherStatementPathFlowResult` is JSON-serializable (use the loader from PR-02 for `path_trees`).

**Dep**: PR-18, PR-19.

---

## Phase 5 — Bootstrap, interfaces, CI (PR-21 … PR-23)

### PR-21 — `bootstrap/{settings,container}.py`

**Goal**: simple DI wiring per RQ-8.

**Files**:
```
prototype_v3/bootstrap/
├── settings.py
└── container.py
```

**ARCHITECTURE.md anchors**:
- §RQ-8 — full code
- §RQ-12 — `DiscoveryConfig` lives in `discovery_engine.py` (NOT here)

**Key implementation notes**:
1. **`BootstrapSettings`** dataclass:
   ```python
   @dataclass
   class BootstrapSettings:
       openai_api_key: str
       llm_provider: str = "openai"
       llm_model: str = "gpt-4o"
       debug: bool = False
   ```
   Loaded from env vars, fallback to `.env` via `python-dotenv`. Missing key → `RuntimeError` on first LLM call (not at import).
2. **`Container` TypedDict** — defined in `bootstrap/container.py` (per ARCHITECTURE.md §RQ-8). Three required keys, no optional:
   ```python
   from typing import TypedDict
   from llm_core.llm_adapter import LLMAdapter
   from path_discovery.engines.numerical_bfs import DiscoveryConfig
   from subject_modules.physics.ingestion.correction_store import PhysicsCorrectionStore

   class Container(TypedDict):
       llm_adapter: LLMAdapter
       discovery_config: DiscoveryConfig
       correction_store: PhysicsCorrectionStore
   ```
   Re-exported from `bootstrap/__init__.py` so `ingest_statement`, `generate_paths_from_statement`, `generate_paths_from_live_statement` can type their `container: Container` parameter without a circular import.
3. **`build_container(settings) -> Container`** — match-statement on `llm_provider`:
   ```python
   def build_container(settings: BootstrapSettings) -> Container:
       match settings.llm_provider:
           case "openai":  adapter = OpenAIAdapter(...)
           case "anthropic":  adapter = AnthropicAdapter(...)   # NotImplementedError stub OK for v3.0
           case _:  raise ValueError(...)
       return {
           "llm_adapter": adapter,
           "discovery_config": DiscoveryConfig(),
           "correction_store": PhysicsCorrectionStore.from_file(
               "subject_modules/physics/ingestion/corrections.json"
           ),
       }
   ```
4. **No DI framework** — TypedDict + plain dict access. Static schema enforced by mypy strict on the diff; no runtime validator.
5. **Layering exemption**: `bootstrap/container.py` is the one place allowed to import from `subject_modules.physics` (for `PhysicsCorrectionStore`). The `tests/architecture/test_import_graph.py` guard exempts `bootstrap/` from the upstream-only-imports rule that applies to `path_discovery/`, `llm_core/`, and `shared_kernel/`.

**Acceptance criteria**:
- `tests/bootstrap/test_container.py`: builds container with mocked env vars; OpenAI adapter is selected by default; bad provider raises clean error.
- `tests/bootstrap/test_container.py` (typing): `reveal_type(build_container(settings))` is `Container`; mypy strict catches a synthetic regression where a key is dropped from the returned dict.
- `ingest_statement(..., container=container_with_missing_correction_store)` fails mypy strict at the call site (compile-time enforcement of the schema). Runtime test: dropping `correction_store` from a manually-built dict and calling `ingest_statement` raises `KeyError("correction_store")` immediately on the `container["correction_store"]` access at the top of the function — verifies the spec contract is honoured even when typing is bypassed.

**Dep**: PR-04, PR-19.

---

### PR-22 — `interfaces/cli/*` + `interfaces/streamlit/app.py`

**Goal**: port CLIs and Streamlit demo so v3 has the same end-user surfaces v2 had.

**Files**:
```
prototype_v3/interfaces/
├── cli/
│   ├── generate_path_trees.py     (renamed; supports multi-goal output)
│   └── evaluate_submission.py     (placeholder — student side deferred)
└── streamlit/
    └── app.py                     (port v2 with multi-goal UI)
```

**ARCHITECTURE.md anchors**:
- No dedicated section; ARCHITECTURE.md mentions `--diagnostic-report` flag (Stage 4) and the `path_trees` dict contract.

**Key implementation notes**:
1. **`generate_path_trees.py` CLI**:
   - Args: `--statement-file`, `--extraction-file` (cached mode), `--output-file`, `--diagnostic-report` (gate for Stage 4 GapReport rendering), `--config-max-paths N`.
   - Output: JSON file with the persisted `path_trees` blob (PR-02 schema).
2. **`evaluate_submission.py`** — port the v2 wrapper so the file exists, but include a runtime guard:
   ```python
   raise NotImplementedError("submission_evaluation is deferred in v3.0 — see ARCHITECTURE.md §RQ-6")
   ```
   so any caller learns immediately.
3. **Streamlit app** — multi-goal UI: per-question dropdown selects which goal's PathTree to render. PathTree visualization: list of paths, each path as ordered `PathStep` rows with formula text. Diagnostic mode shows GapReport when no path is found.
4. **No `name_el` dependency** (PR-25 split decision): the v3.0 streamlit/CLI **must NOT read `name_el` from `families.md`**. Display family names by `id` (English/dotted) or by `name_en` from the YAML frontmatter. The `name_el` field is `TBD` in the v3.0 skeleton and only filled by PR-25b before the matcher cycle. If a future v3.0 UI tweak wants Greek family names in display surfaces, it is responsible for promoting `name_el` for THE families it surfaces — not opening a v3.x dependency.

**Acceptance criteria**:
- `tests/interfaces/test_cli_generate_path_trees.py`: cached mode on `free_fall_simple` produces a JSON file with `path_trees.alpha.paths` non-empty.
- `tests/evaluation/test_streamlit_app_smoke.py`: app boots, renders the home page, no exceptions when fed `multi_goal_simple` fixture.
- **`name_el` independence**: `tests/architecture/test_no_name_el_dependency.py` (regex scan over every `.py` under `prototype_v3/interfaces/`) asserts no source file contains the string literal `"name_el"` and no code path reads that key from a parsed YAML object. ~10 LOC.

**Dep**: PR-20, PR-21.

---

### PR-23 — `tests/architecture/*` — final 3 invariant guards + scripts/validate_fixtures.py

**Goal**: lock the remaining architecture invariants into CI so future PRs cannot drift. The first two guards (`test_import_graph.py` and `test_trig_imports.py`) shipped earlier in PR-04b and PR-06 acceptance respectively — they police invariants that take effect the moment the code they protect exists, so deferring them to phase 5 would let bugs accumulate for 14+ PRs. This PR ships the three guards that depend on the full rule library and the families catalogue: `rule_kwargs_contract`, `variant_id_stability`, and the `families_md` skeleton.

**Files**:
```
prototype_v3/tests/architecture/
├── test_import_graph.py            (already shipped in PR-04b — not touched here)
├── test_trig_imports.py            (already shipped in PR-06 — not touched here)
├── test_rule_kwargs_contract.py    (NEW)
├── test_variant_id_stability.py    (NEW)
├── test_families_md.py             (NEW skeleton; structural validation in PR-25a, content gate in v3.x PR-25b)
└── (scripts/validate_fixtures.py — at repo root or scripts/)
```

**ARCHITECTURE.md anchors**:
- §"Architecture invariants enforced by CI"
- §"Offline fixture validator"
- §"variant_id stability contract" (under PathTree persistence)
- §"compute_fn kwargs convention" (input_names contract)

**Key implementation notes**:
1. **`test_rule_kwargs_contract.py`**: build full rule library on a representative `ParsedExercise` (use `multi_goal_simple` or a synthetic 2-body exercise that exercises `composite_system_newton_rules`). For each rule:
   - If `input_names` is non-empty → assert `len(input_names) == len(needs)`
   - If `input_names` is empty → assert the generator file path is in the explicit multi-body allowlist (`physics/domain/interaction_rules.py` only in v3.0). The allowlist lives in this test file as a module-level constant so future additions go through code review.
2. **`test_variant_id_stability.py`**: call `all_rules_for_exercise(exercise)` twice on the same `ParsedExercise` instance, with `random.seed(0)` and `PYTHONHASHSEED=0` left **unset** (deliberately) — the `variant_id` formatter must be deterministic without any process-level seeding. Compare the set of `rv.id` values; assert equality. Run on each of the 8 acceptance fixtures (parametrized). Catches: set-iteration leaks, dict-hash randomization escaping into the id, reliance on `id(obj)` or `hash(...)` of unstable objects in the formatter.
3. **`test_families_md.py`** (skeleton): asserts `subject_modules/physics/domain/families.md` exists and contains at least one valid YAML block. Full **structural** validation (every runtime family has a markdown entry; every active markdown entry has a `defined_in` resolving to an importable function; `name_en` non-empty) lands in PR-25a alongside the skeleton catalogue. **Content** gate (`name_el != "TBD"`, `curriculum_tag != "TBD"`, `example != "TBD"`) lands in v3.x PR-25b.
4. **`scripts/validate_fixtures.py`**: standalone script. For every fixture in `tests/fixtures/acceptance/*.parsed_exercise.json`:
   - Load with `ParsedExercise.model_validate_json` (Stage 1)
   - Run `validate_parsed_exercise(parsed)` (Stage 2)
   - Run `check_solve_preconditions(parsed)` (Stage 3)
   - Verify every `goal_id` has a matching key in `<fixture>.expected_paths.json`
   - Print joined error list and exit 1 on any failure
   Wrapped as a single pytest test in `tests/conftest.py` so CI runs it.

**Acceptance criteria**:
- All three new guards pass against the post-PR-22 codebase.
- The two earlier-shipped guards (`test_import_graph.py`, `test_trig_imports.py`) are still green; any regression surfaces here as a sanity check.
- `scripts/validate_fixtures.py` exits 0 on every shipped fixture.

**Dep**: every code-producing PR before it (PR-04b and PR-06 already shipped the first two guards).

---

## Phase 6 — Acceptance & polish (PR-24 … PR-25a; PR-25b deferred to v3.x)

### PR-24 — Full test suite (acceptance + unit + integration)

**Goal**: cover the 8 acceptance fixtures end-to-end + every module's unit tests + integration tests across the pipeline.

**Files**:
```
prototype_v3/tests/
├── conftest.py                  (add stub LLM adapter fixture, sample ParsedExercise factories)
├── physics/
│   ├── test_acceptance.py       (parametrized over 8 fixtures: cached + live modes)
│   ├── test_core_laws.py
│   ├── test_dynamics_laws.py
│   ├── test_inclined_plane_laws.py
│   ├── test_energy_laws.py
│   ├── test_structural_laws.py
│   ├── test_encounter_rules.py
│   ├── test_interaction_rules.py
│   ├── test_skill_rules.py
│   ├── test_events.py
│   ├── test_derived_shortcuts.py
│   └── test_quantities.py
├── ingestion/                  (mirrors subject_modules/physics/ingestion/ — see testing-and-ci.md §1)
│   ├── test_scoped_quantity_builder.py
│   ├── test_regime_rule_registry.py
│   ├── test_prompt_builder.py
│   ├── test_mappers.py
│   ├── test_ingest_statement.py
│   ├── test_correction_store.py
│   ├── test_teacher_statement_flow.py
│   └── test_live_llm_ingestion.py     (marked optional / requires API key)
├── path_discovery/
│   ├── test_quantity_ref.py
│   ├── test_solver_state.py
│   ├── test_path_tree_io.py
│   ├── test_discover_paths.py
│   └── test_generate_path_trees.py
├── evaluation/
│   ├── test_cli_generate_path_trees.py
│   └── test_streamlit_app_smoke.py
└── shared_kernel/
    └── test_value_object.py
```

**ARCHITECTURE.md anchors**:
- §RQ-11 — fixture spec, `min_paths_per_strategy` semantics, expected files
- Every fixture's `tests/fixtures/acceptance/NOTES.md` entry — exact path-counting and v2-shortcut guards

**Key implementation notes**:
1. **`test_acceptance.py`** is parametrized over the 8 fixtures. For each:
   ```python
   def test_fixture_cached(fixture_id):
       exercise = ParsedExercise.model_validate_json(load_fixture(fixture_id, "parsed_exercise"))
       expected = json.loads(load_fixture(fixture_id, "expected_paths"))
       trees = generate_path_trees(exercise)
       for goal_id, expected_goal in expected.items():
           tree = trees[goal_id]
           # 0. No saturation in v3.0 acceptance suite (calibration policy — see "Saturation guard" below)
           assert not tree.paths_saturated, (
               f"{fixture_id}/{goal_id}: tree saturated at max_paths={config.max_paths}; "
               f"either raise the cap or reduce rule-library branching"
           )
           # 1. Check goal value (uses §IBD-4 hybrid tolerance — math.isclose)
           goal_path = tree.paths[0]   # or any path
           assert quantities_equal(goal_path.steps[-1].produced_value, expected_goal["expected_goal_value"])
           # 2. Check must_contain_rule_families
           emitted_families = {step.family for path in tree.paths for step in path.steps}
           for fam in expected_goal["must_contain_rule_families"]:
               assert fam in emitted_families
           # 3. Check must_NOT_contain_rule_families
           for fam in expected_goal["must_not_contain_rule_families"]:
               assert fam not in emitted_families
           # 4. Check min_paths_per_strategy (semantic — implementer maps strategy names to family-set checks)
   ```
   **Saturation guard policy** (RQ-8 calibration): every v3.0 acceptance fixture MUST complete BFS without `paths_saturated=True`. A saturated tree means the matcher's oracle is incomplete — `paths_saturated=True` triggers off-tree fallback even on apparent matches (per "Implications for v3.0" #2), so saturation in acceptance fixtures defeats the test's purpose. If a fixture saturates, the resolution is either (a) raise `DiscoveryConfig.max_paths` and re-run, or (b) tighten the rule library to reduce branching. Both are explicit, traceable changes — neither hides path explosion.
   **Tolerance policy** (§IBD-4): comparisons use `quantities_equal(a, b)` from `shared_kernel/domain/numeric.py` — `math.isclose(rel_tol=1e-6, abs_tol=1e-9)`. The per-fixture `tolerance` field in `expected_paths.json` is **deprecated**: this PR removes it from all 8 fixtures and uses the global hybrid tolerance.
2. **Stub LLM adapter** in `tests/conftest.py`:
   ```python
   class StubLLMAdapter:
       def __init__(self, fixture_id):
           self._fixture_id = fixture_id
       def parse_structured(self, messages, response_format):
           return response_format.model_validate_json(load_fixture(self._fixture_id, "parsed_exercise"))
   ```
3. **Live mode tests** — gated by `pytest.mark.live_llm`, only runs with `--run-live` flag and `OPENAI_API_KEY` set. Smoke test: `free_fall_simple` end-to-end → `outcome_code=ready`.
4. **Greek text round-trip** — at least one test per fixture verifies `formula_text` and `goal.label` survive a JSON round-trip with Greek characters intact.

**Acceptance criteria**:
- All 8 fixtures pass cached mode.
- At least 1 fixture passes live mode (smoke).
- `pytest -q prototype_v3/` reports ≥ 90% coverage on the new code.
- All 5 architecture invariants (PR-23) green.
- **No saturation**: every fixture's `path_trees[goal_id].paths_saturated` is `False`. Saturated → block PR until cap raised or rule library tightened (per RQ-8 calibration policy).
- **Tolerance-field cleanup**: this PR removes the `"tolerance": 0.001` field from all 8 `expected_paths.json` files (currently present in 14 places per the fixture audit). Comparison logic uses `quantities_equal()` from `shared_kernel/domain/numeric.py` per §IBD-4. The fixture-loader rejects unknown keys — so the field must be removed, not just ignored.
- The `NOTES.md` reference at line 242 to `tolerance = 0.001` is also updated to cite §IBD-4 instead.

**Dep**: PR-22.

---

### PR-25a — `physics/domain/families.md` skeleton + structural CI gate

**Goal**: ship the structural CI gate that ensures **every emitted family has an entry**. Greek-language curriculum content is deferred to **PR-25b** (start of v3.x, when the recognizer/matcher cycle begins). The structural gate is what prevents drift; the content is what feeds matcher feedback rendering — and the matcher does not run in v3.0.

**Files**:
```
prototype_v3/subject_modules/physics/domain/
└── families.md                  (NEW — YAML-fronted Markdown catalogue, skeleton entries only)
prototype_v3/tests/architecture/
└── test_families_md.py          (full implementation, replaces PR-23 skeleton)
```

**Skeleton entry shape** (one per family emitted by any `TagRuleEffect.includes`):

```markdown
---
id: kinematics.const_accel
name_en: Constant-acceleration kinematics (1D)
name_el: TBD                       # ← filled by PR-25b
curriculum_tag: TBD                # ← filled by PR-25b
example: TBD                       # ← filled by PR-25b
---
```

**What this PR does NOT include**: Greek family names, curriculum-chapter mapping, worked examples, recognizer skill annotations. All marked `TBD`. **PR-25b** (a v3.x prerequisite for the matcher) replaces every `TBD` with real content.

**v3.0 streamlit UI does not consume `families.md`** — the CLI displays families by their `id` strings (English / dotted), and the streamlit app currently mirrors that. If a downstream change adds a UI surface that shows Greek family names before the matcher cycle starts, that change is responsible for promoting `name_el` from `TBD` to real content for the families it displays — not the whole catalogue, not retroactively. **This is verified during PR-22**: the streamlit/CLI smoke tests assert no code path reads `name_el` from `families.md`.

**ARCHITECTURE.md anchors**:
- §"Companion artifact: subject_modules/physics/domain/families.md" — schema, fields, authoritative-source rule

**Key implementation notes**:
1. **One YAML block per family** (~50–60 families total). Each entry:
   ```yaml
   ---
   - id: kinematics.const_accel
     name_en: Constant-acceleration kinematics (1D)
     name_el: TBD                  # ← PR-25b
     curriculum_tag: TBD            # ← PR-25b
     example: TBD                   # ← PR-25b
     status: active                # active | reserved | deprecated
     introduced_in: v3.0
     defined_in: physics/domain/core_laws.py::kinematics_1d_const_accel_core_laws
   ```
2. **CI test (`test_families_md.py`)** — **structural only in PR-25a**:
   - Build full rule library on the 8 acceptance fixtures, union all `family` strings.
   - Parse `families.md` YAML blocks.
   - Assert: every runtime family has a matching `id` entry with `status=active`.
   - Assert: every active entry's `defined_in` resolves to an importable function.
   - Assert: `name_en` is non-empty (English name is required at PR-25a — used as fallback display).
   - **NOT asserted in PR-25a**: `name_el != "TBD"`, `curriculum_tag != "TBD"`, `example != "TBD"`. These are PR-25b acceptance.
   - Assert: no orphan entries (active families that runtime never emits) — relax to a warning if the family is reserved for a different fixture set.
3. **Implementer's effort** for the skeleton markdown is mechanical: read the family ID off `regime_rule_registry.py` includes lists, look up the generator function, write `name_en` from the family's purpose (Constant-acceleration kinematics, Newton 2nd law on flat, etc.), leave the rest as `TBD`.

**Acceptance criteria**:
- `families.md` skeleton validates against runtime — CI green for the structural gate.
- `tests/architecture/test_families_md.py` enforces the structural invariants above.
- M7 milestone reached for v3.0: every family the BFS could emit has an entry; every entry points at code.

**Dep**: PR-12, PR-23.

---

### PR-25b — `families.md` Greek content + curriculum mapping (v3.x prerequisite, NOT in v3.0)

**Goal**: replace every `TBD` in `families.md` with `name_el` (Greek name), `curriculum_tag` (curriculum chapter), and `example` (one-sentence Greek student-facing description). Tightens the CI gate to reject `TBD` values.

**Why deferred to v3.x**: the matcher (which renders Greek feedback to students) is a v3.x deliverable. The Greek-name vocabulary will likely shift once recognizer/matcher contracts are concrete (e.g. a family may need to split into `skill:newton_2_x_axis` vs `skill:newton_2_y_axis` for granular feedback). Filling the content now over-fits to a contract that is not yet locked. The streamlit/CLI in v3.0 displays family `id` strings — no Greek surface in the v3.0 UX.

**Files** (modified):
- `families.md` — every `TBD` replaced.
- `tests/architecture/test_families_md.py` — gate tightened: `assert name_el != "TBD"` and analogous for the other content fields. Becomes the PR-25b acceptance signal.

**Trigger**: this PR lands as the first PR of the v3.x recognizer/matcher cycle, before any code that consumes `name_el`. It is a hard prerequisite of any matcher feedback-rendering PR.

**Dep**: PR-25a (skeleton), v3.x recognizer scope confirmed.

---

## Cross-PR review checklist (every PR)

A reviewer goes through this sequence:

1. ✅ PR description cites every relevant ARCHITECTURE.md section anchor.
2. ✅ Diff matches the cited sections (no silent deviation).
3. ✅ All 5 architecture invariants pass (`pytest tests/architecture/`).
4. ✅ Per-PR acceptance criteria pass (commands listed in this doc).
5. ✅ No new entries in any fixture's `must_not_contain_rule_families`.
6. ✅ No `# TODO` or `pass`-only function bodies in non-deferred modules.
7. ✅ Mypy strict on the diff (use `mypy --strict` on changed files).
8. ✅ Greek text in tests where relevant.
9. ✅ Fixtures still validate offline (`scripts/validate_fixtures.py`).
10. ✅ If the PR adds or renames a family: `families.md` is updated in the same PR.

**Out of scope to merge**: any code that touches `student_input_parser/`, `submission_evaluation/` execution paths, `subject_modules/math/`, or `engines/symbolic/`. These are all deferred; PRs touching them must escalate.
