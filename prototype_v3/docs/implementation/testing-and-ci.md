# Testing & CI strategy

> Companion to `IMPLEMENTATION_PLAN.md` and `PR_DETAILS.md`. Defines what gets tested, where it lives, how the architectural invariants are enforced, and how the 8 acceptance fixtures hook into the pipeline.

> Source of truth: `prototype_v3/ARCHITECTURE.md` §"Architecture invariants enforced by CI" (lines 3141–3208) and §RQ-11 (lines 3811–3875).

---

## 0. Table of contents

1. Test taxonomy and directory layout
2. Architecture invariants (5 CI guards)
3. Acceptance fixture format & runner
4. Stub LLM adapter pattern
5. Unit test conventions per module category
6. Fixture validator (`scripts/validate_fixtures.py`)
7. CI pipeline & local pre-commit
8. Coverage policy and exclusions
9. Failure-mode playbook (what to look at first)

---

## 1. Test taxonomy and directory layout

The architecture spec pre-decides four buckets (`§RQ-11 → "Pre-decided"`). They map 1:1 to `tests/` subdirectories:

```
prototype_v3/tests/
├── architecture/          ← AST scans, no runtime imports of physics modules
│   ├── test_import_graph.py
│   ├── test_trig_imports.py
│   ├── test_rule_kwargs_contract.py
│   ├── test_variant_id_stability.py
│   └── test_families_md.py
├── physics/               ← solver-only; handcrafted ParsedExercise, no LLM
│   ├── domain/
│   │   ├── test_core_laws.py
│   │   ├── test_dynamics_laws.py
│   │   ├── test_inclined_plane_laws.py
│   │   ├── test_energy_laws.py
│   │   ├── test_structural_laws.py
│   │   ├── test_events.py
│   │   ├── test_interaction_rules.py
│   │   ├── test_skill_rules.py
│   │   └── test_parsed_exercise_validators.py
│   └── path_discovery/
│       ├── test_discovery_engine.py
│       ├── test_path_tree_io.py
│       └── test_generate_path_trees.py
├── ingestion/             ← uses StubLLMAdapter; no live network
│   ├── test_regime_rule_registry.py
│   ├── test_scoped_quantity_builder.py
│   ├── test_prompt_builder.py
│   ├── test_mappers.py
│   ├── test_response_parser.py
│   ├── test_correction_store.py
│   └── test_ingest_statement.py
├── application/           ← integration: full pipeline w/ stub LLM
│   ├── test_generate_paths_from_statement.py
│   └── test_generate_paths_from_live_statement.py
├── fixtures/
│   └── acceptance/        ← 8 fixtures × 3 files each (already authored)
│       ├── free_fall_simple.{statement.txt,parsed_exercise.json,expected_paths.json}
│       ├── multi_goal_simple.{...}
│       ├── projectile_45deg.{...}
│       ├── inclined_smooth.{...}
│       ├── inclined_rough_up.{...}
│       ├── multi_segment_friction.{...}
│       ├── two_body_contact_flat.{...}
│       ├── encounter_simple.{...}
│       └── NOTES.md       ← author rationale, NOT runtime data
├── conftest.py            ← StubLLMAdapter, fixture loader, common assertions
└── test_acceptance.py     ← parametrized over the 8 fixtures
```

**Rule of placement**:
- A test that imports any `physics.*` module → never lives under `tests/architecture/`. Architecture tests must be runnable even on a partially-broken codebase (they check the import graph itself).
- A test that calls `LLMAdapter.complete()` directly → lives under `tests/ingestion/`. If it instead constructs a `ParsedExercise` from JSON and passes it to the solver, it lives under `tests/physics/`.
- The full statement → path_trees flow (LLM stub → ingest → mapper → BFS) is integration; lives under `tests/application/` or `test_acceptance.py`.

**No hidden integration tests inside `tests/physics/`.** The split exists precisely so a green `tests/physics/` run is sufficient evidence for "the solver works on a known-good `ParsedExercise`" without needing the ingestion stack to be done. PR-07 through PR-12 must ship green `tests/physics/domain/` even before any ingestion code exists.

---

## 2. Architecture invariants (5 CI guards)

These run as part of regular `pytest`. They're cheap (AST walks, no execution) and they're the contract for "clean architecture rot" prevention. All five live in `tests/architecture/` and ship in PR-23.

### 2.1 `test_import_graph.py` — three import-direction guards

Implementation pattern: a `_collect_transitive_imports(module: str) -> set[str]` helper walks `import` and `from … import` AST nodes recursively (visited set prevents cycles). The three guards are then assertions over the disjointness of the transitive closure with a forbidden set.

| Guard | Entry points (sources) | Forbidden targets | Architectural reason |
|---|---|---|---|
| **Guard 1** — solver subject-agnostic | All modules under `path_discovery/engines/`, plus `path_discovery/domain/{path,path_step,path_tree}.py`. **`path_discovery/application/` is intentionally exempt** (per PR-18 — orchestrators legitimately import `subject_modules.physics` for `ParsedExercise`, smart-givens preloading, and rule resolution). | Any module starting with `prototype_v3.subject_modules.physics` | Future math module must drop in without solver edits. |
| **Guard 2** — `llm_core` reusable | `llm_core/{llm_adapter,openai_adapter,correction_store}.py` | Any module under `subject_modules.physics` | LLM infra stays generic across subjects. |
| **Guard 3** — teacher hot path lean | `physics/domain/{skill_rules, core_laws, dynamics_laws, inclined_plane_laws, energy_laws, structural_laws, encounter_rules, interaction_rules}.py` plus `physics/ingestion/engine/{mappers,regime_rule_registry,scoped_quantity_builder}.py` plus `physics/ingestion/application/use_cases/ingest_statement.py` | `physics/domain/scenario.py`, `physics/engine/rule_selector.py`, `physics/engine/target_resolution.py` | Prevents v2 `scenario` registry coupling from regrowing. |

Total LOC: ~120. Failure mode prints the offending import chain (`A → B → C → forbidden_module`).

### 2.2 `test_trig_imports.py` — degrees-at-boundary enforcement

AST scan of every `.py` file under `subject_modules/physics/domain/`. For each `Import` and `ImportFrom` node, fail if the imported name resolves to `math.sin`, `math.cos`, `math.tan`, `math.asin`, `math.acos`, `math.atan`, or `math.atan2`. The only allowed trig surface inside `physics/domain/` is `from ._trig import sin_deg, cos_deg, tan_deg, asin_deg, acos_deg, atan_deg, atan2_deg`. Allowlist: `_trig.py` itself imports `math` (one site, the conversion functions live there).

Why this matters: every angle in v3 is **degrees on input/output, radians inside**. A direct `math.sin(phi)` somewhere in `inclined_plane_laws.py` means someone forgot the conversion and produces a silent unit-mismatch bug — exactly the kind of bug that passes acceptance tests for slow incline angles (small-angle approximation hides the error) and breaks at 45°.

### 2.3 `test_rule_kwargs_contract.py` — input_names/needs match

For every `RuleVariant` in the global rule library (collected by importing `physics.domain.skill_rules:all_physics_rules` with a stub `ParsedExercise` shaped from one acceptance fixture):

- Either `len(input_names) == len(needs)` and `input_names != ()`, **or**
- `input_names == ()` and the variant's defining call site is in the explicit allowlist.

**Allowlist** (single entry, this is intentional):
```python
MULTI_BODY_GENERATORS_ALLOWLIST = {
    "physics.domain.interaction_rules.composite_system_newton_rules",
}
```

Why: composite-system Newton's-2nd-law variants need to fold an arbitrary number of bodies' masses into the LHS, so they cannot statically declare `input_names`. Every other rule must — the late-binding closure-capture bug class (where a `for body in bodies: variants.append(RuleVariant(compute_fn=lambda **kw: kw["m"]))` captures the last body's `m` symbol for all variants) is invisible at construction time and only fails when two variants both fire and one produces nonsense. The contract test catches it pre-runtime.

### 2.4 `test_variant_id_stability.py` — deterministic variant IDs

Calls `all_physics_rules(parsed)` twice on the same `ParsedExercise` and asserts that every `RuleVariant.variant_id` is identical between runs. Catches:
- Set/dict iteration order leaking into IDs.
- `id(self)` or `time.time()` accidentally folded into a fingerprint.
- Random sampling in rule generation.

Run on three fixtures (`free_fall_simple`, `inclined_rough_up`, `two_body_contact_flat`) for coverage.

### 2.5 `test_families_md.py` — runtime ↔ documentation bijection

Reads `physics/domain/families.md` (a YAML-fenced catalogue), extracts all family IDs (`kinematics.const_accel`, `inclined_plane.fs_friction_up`, …), and compares against the set of family IDs that actually appear on `RuleVariant.family` across all 8 acceptance fixtures' generated rules.

Two assertions:
1. Every family appearing at runtime exists in `families.md` (no undocumented families ship).
2. Every family in `families.md` is reachable from at least one fixture (no zombie documentation).

Failure mode is verbose: prints both deltas with file:line pointers into `families.md`.

---

## 3. Acceptance fixture format & runner

### 3.1 Per-fixture file triplet

Each fixture is **three flat files** in `tests/fixtures/acceptance/` (not a subdirectory — the flat layout is what's already authored):

```
<fixture_id>.statement.txt          ← Greek problem statement, verbatim
<fixture_id>.parsed_exercise.json   ← expected Step 2 LLM output
<fixture_id>.expected_paths.json    ← per-goal assertions, keyed by goal_id
```

Plus a **shared** `NOTES.md` (one file, not per-fixture) with author rationale. `NOTES.md` is documentation only; the test runner ignores it.

### 3.2 `<id>.expected_paths.json` schema

Top-level keys are `goal_id` strings (from `parsed_exercise.json`'s `goals[*].goal_id`). The fixture validator enforces 1:1 correspondence: every goal in `parsed_exercise.json` has a matching key here, and vice versa.

Per-goal entry:

```json
{
  "min_paths_per_strategy": {"kinematic": 1, "energy": 1},
  "must_contain_rule_families": ["energy.mechanical_conservation"],
  "must_not_contain_rule_families": ["rough_surface.constraint_normal_horizontal"],
  "expected_goal_value": -24.494897427831779
}
```

> **No `tolerance` field.** Per `ARCHITECTURE.md §IBD-4` (numeric tolerance policy), comparison uses the global hybrid `quantities_equal(a, b)` helper from `shared_kernel/domain/numeric.py` — `math.isclose(rel_tol=1e-6, abs_tol=1e-9)`. The schema rejects unknown keys; older fixtures with a `tolerance` field fail Stage 1 validation. PR-24 acceptance enforces the cleanup.

**Strategy buckets** (`§RQ-11`):
- `kinematics.*` → `"kinematic"`
- `energy.*` → `"energy"`
- `dynamics.*` ∪ `flat.*` ∪ `inclined_plane.*` → `"newton"`
- `cross_body.*` → `"cross_body"`
- Pure `structural.*` paths → bucketed as `"kinematic"` (composition is the position skeleton kinematic reasoning rests on)
- Event-family steps (`events.py` outputs: `APEX`, `GROUND_IMPACT`, `SAME_LEVEL`) **do not bucket** the path — they're transparent. A path that closes via `GROUND_IMPACT` after deriving `vm` from energy is an *energy* path, not an event path.

A path that touches multiple buckets counts in **each** of them. So `min_paths_per_strategy={"kinematic": 1, "energy": 1}` is satisfied either by two distinct paths (one per bucket) or by one hybrid path that touches both — both behaviors are valid solutions and the fixture should not over-constrain.

### 3.3 `test_acceptance.py` — parametrized runner

```python
@pytest.mark.parametrize("fixture_id", _list_fixture_ids())
def test_acceptance(fixture_id: str, stub_llm: LLMAdapter):
    statement = _load_statement(fixture_id)
    expected_parsed = _load_parsed_exercise(fixture_id)
    expected_paths = _load_expected_paths(fixture_id)

    # Stage 1 — ingestion (statement → ParsedExercise) via StubLLMAdapter
    result = generate_paths_from_live_statement(
        statement_text=statement,
        llm=stub_llm,
        # …other DI from container
    )
    assert result.outcome in ("ready", "fallback")

    # Per-goal assertions
    for goal_id, expectations in expected_paths.items():
        tree = result.path_trees[goal_id]
        _assert_min_paths_per_strategy(tree, expectations["min_paths_per_strategy"])
        _assert_must_contain(tree, expectations["must_contain_rule_families"])
        _assert_must_not_contain(tree, expectations["must_not_contain_rule_families"])
        _assert_goal_value(tree, expectations["expected_goal_value"])  # uses quantities_equal per §IBD-4
```

Three helper assertions live in `conftest.py`. Each prints diagnostic info on failure: the rule-family histogram of the actual tree, the min/max produced values, and the path count breakdown.

### 3.4 Live-mode opt-in

`test_acceptance.py` is parametrized over the StubLLMAdapter by default. A second marker `@pytest.mark.live` runs the same fixture set against the real `OpenAIAdapter` — gated by `pytest -m live` and an env var `STUDYNET_OPENAI_API_KEY`. This is **not run on CI**; it's a developer-local nightly. Its purpose is to detect prompt-quality regressions (the LLM stops emitting the right phase decomposition because the system prompt drifted), not architectural correctness.

CI runs only the stub mode for **per-PR** workflows. Live mode is covered by a **scheduled** weekly GitHub Action (`.github/workflows/live-mode-weekly.yml`) that runs every Sunday 03:00 UTC against a rotating 2-fixture subset (cost ~$1–5/week). The action is **dormant until M4** — gated by repo variable `LIVE_MODE_ACTIVE=true`, which is set when PR-19 ships the live ingestion smoke. Each run auto-commits a spot-check entry under `prototype_v3/implementation/reviews/spot-checks/live-mode-YYYY-MM-DD.md`, so prompt drift (R6) surfaces in the review log without relying on developer discipline.

Manual `LIVE_RUNS.md` log is **deprecated** in favour of the auto-generated spot-check entries (single source of truth, grep-able).

---

## 4. Stub LLM adapter pattern

```python
# tests/conftest.py
class StubLLMAdapter:
    """Returns the fixture's parsed_exercise.json for a matching statement.txt.

    Step 1 (CoT) returns a canned hand-written reasoning string per fixture
    (lives in tests/fixtures/acceptance/<id>.cot.txt — optional; if missing,
    return a minimal placeholder).

    Step 2 (structured) returns the fixture's parsed_exercise.json verbatim,
    converted to the LLM's expected JSON envelope.
    """

    def __init__(self, fixtures_dir: Path):
        self._index = _build_statement_to_fixture_index(fixtures_dir)

    def complete(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_format: ResponseFormat,
    ) -> str:
        statement = _extract_statement_from_user_prompt(user_prompt)
        fixture_id = self._index.get(_normalize(statement))
        if fixture_id is None:
            raise StubLLMUnknownStatement(
                f"StubLLMAdapter has no fixture matching statement: {statement[:80]!r}. "
                "Either add a fixture or use OpenAIAdapter for this test."
            )
        if response_format == ResponseFormat.STRUCTURED_PARSED_EXERCISE:
            return _load_parsed_exercise_as_json_envelope(fixture_id)
        return _load_cot(fixture_id)
```

**Determinism**: identical inputs → identical outputs. No timestamps, no randomness, no caching that hides the source of an answer.

**Greedy matching**: the index normalizes (collapse whitespace, strip Greek punctuation) so a test that constructs the statement from string concatenation still matches. If an `ingest_statement` retry happens (validation_feedback in the user prompt), the index strips the feedback block before lookup — the underlying statement is still the key.

**Failure mode is loud**: an unknown statement raises a custom exception that the test runner reports as a setup error, not a test failure. This forces the developer to either author a fixture or explicitly mark the test as `@pytest.mark.live`.

**Retry simulation**: for testing the Stage 2 retry loop and auto-harvest hook, a `RetryingStubLLMAdapter` subclass returns a *deliberately wrong* parsed_exercise on the first call and the correct one on the second. Used by `test_ingest_statement.py::test_stage_2_retry_auto_harvest`.

---

## 5. Unit test conventions per module category

### 5.1 `physics/domain/` (rules and laws)

Each rule generator (`flat_newton_rules`, `mechanical_conservation`, `inclined_plane_kinematics_rules`, …) gets:
1. **Smoke test**: builds a minimal `ParsedExercise`, calls the generator, asserts the variant count is in the expected range (e.g. flat one-body smooth single-segment → 6 dynamics decomposition variants).
2. **`compute_fn` round-trip**: for each variant, supply known inputs, call `compute_fn`, assert the output matches a hand-computed value to 1e-9.
3. **Family-tag presence**: assert every variant has the expected `family` string and required `tags`.
4. **Determinism**: call twice, assert variant_ids are identical (also covered by `test_variant_id_stability.py`, but a per-module micro-version helps localize regressions).

Anti-pattern — do not test the BFS by going through `domain/` rule generators in `tests/physics/path_discovery/`. The BFS test owns BFS, the domain test owns rule generation. Mix and lose the ability to bisect a failure.

### 5.2 `physics/domain/parsed_exercise.py` validators (Stage 1 + Stage 2)

Stage 1 (Pydantic structural):
- Round-trip every acceptance fixture's `parsed_exercise.json` through `ParsedExercise.model_validate(...)`. Asserts the schema accepts known-good payloads.
- For each Stage 1 error code (~6 codes in the catalogue), one test that constructs a deliberately broken payload and asserts the specific `ValidationError` type.

Stage 2 (cross-reference, ~25 codes):
- One test per code. Each test builds a Pydantic-valid payload that fails one specific cross-reference rule (e.g. `phase_not_declared`, `same_phi_requires_unique_incline`, `force_index_not_in_force_indices`). Assert the error code and the suggestion-template output.
- A "green path" test per fixture that asserts Stage 2 passes on the real fixture.

### 5.3 `physics/path_discovery/` (BFS)

- `test_discovery_engine.py` — handcrafted minimal rule sets (3–5 variants), asserts BFS termination, dedup behavior, `paths_saturated` flag set/unset correctly, `max_depth` cutoff.
- `test_path_tree_io.py` — round-trip every fixture's `path_trees` blob through JSON dump → load, assert structural equality including `paths_saturated` preservation (line 553 of ARCHITECTURE.md).
- `test_generate_path_trees.py` — multi-goal orchestrator: handcrafted 2-goal `ParsedExercise`, assert two independent trees, assert per-tree `paths_saturated` independence (one saturated does not affect the other).

### 5.4 `physics/ingestion/` (LLM pipeline)

- `test_prompt_builder.py` — golden-file: assert system prompt is byte-stable across runs (catches accidental edits to a 3–4 K-token prompt going unreviewed). Stored at `tests/golden/system_prompt.txt`.
- `test_mappers.py` — for each `InteractionSpec.type` (encounter, contact, support, …), assert the produced `RelationSpec` set. **Collision** asserts the silent-drop behavior + `collision_out_of_scope_v3` warning, NOT an exception.
- `test_response_parser.py` — both happy-path JSON parse and the malformed-LLM-output recovery (truncated JSON, code fences in the response, etc.).
- `test_correction_store.py` — Jaccard similarity (threshold 0.3), atomic JSON write under a temp dir, auto-harvest dedup (identical (wrong, correct, statement) triple is a no-op).

### 5.5 Application layer

- `test_generate_paths_from_statement.py` — cached path: feeds a pre-baked `ParsedExercise` (skipping ingestion), asserts the orchestrator returns a `dict[goal_id, PathTree]` and the `contract_version="v2"` field on the DTO.
- `test_generate_paths_from_live_statement.py` — full pipeline with StubLLMAdapter, one happy-path test per acceptance fixture (these largely duplicate `test_acceptance.py`'s coverage but assert different things — DTO shape rather than tree contents).

---

## 6. Fixture validator (`scripts/validate_fixtures.py`)

CLI: `python scripts/validate_fixtures.py [<fixture_id>...]`. Exits 0 on success, non-zero with diagnostic output on failure. Run as part of CI under `tests/architecture/test_fixtures_valid.py` (a single test that shells out to the script — keeps the validator runnable both standalone for authors and inside pytest).

Checks per fixture:
1. All three files (`statement.txt`, `parsed_exercise.json`, `expected_paths.json`) exist and parse.
2. `parsed_exercise.json` round-trips through `ParsedExercise.model_validate` (Stage 1) without error.
3. Stage 2 cross-reference validation passes on the parsed exercise.
4. **Goal-id bijection**: every `goals[*].goal_id` in `parsed_exercise.json` has exactly one matching key in `expected_paths.json`, and every key in `expected_paths.json` matches a `goal_id` (no orphans on either side).
5. Every family ID appearing in `expected_paths.json[*].must_contain_rule_families` and `must_not_contain_rule_families` exists in `physics/domain/families.md`. Catches typos.
6. `expected_goal_value` is finite (not `null`, not `NaN`, not `Infinity`).
7. **No `tolerance` key present** — per §IBD-4, fixtures use the global `quantities_equal()` helper. A `tolerance` key in the JSON triggers a validation error: `tolerance_field_deprecated`. (PR-24 removes the field from all 8 fixtures before this rule activates.)
8. Strategy bucket names in `min_paths_per_strategy` are within the allowed set (`kinematic`, `energy`, `newton`, `cross_body`).

The script is also the entry point during fixture authoring: a developer hand-writing a new `expected_paths.json` runs it interactively to catch schema mistakes before pushing.

---

## 7. CI pipeline & local pre-commit

### 7.1 GitHub Actions (or equivalent)

Single workflow, four jobs that run in parallel after `pip install`:

```yaml
jobs:
  architecture:
    # tests/architecture/, fast (~2s), runs first as a smoke gate
    run: pytest tests/architecture/ -v
  unit:
    # tests/physics/, tests/ingestion/ — no LLM, no network
    run: pytest tests/physics/ tests/ingestion/ -v
  integration:
    # tests/application/, test_acceptance.py — uses StubLLMAdapter
    run: pytest tests/application/ tests/test_acceptance.py -v
  lint:
    run: |
      ruff check prototype_v3/
      ruff format --check prototype_v3/
      mypy prototype_v3/ --strict
```

Total wall-clock target: **under 90 seconds** with the four jobs in parallel. Architecture job is the gate — if import-graph guards fail, the others are likely broken too, and a 2-second failure is more useful than a 90-second one.

### 7.2 Pre-commit

A `.pre-commit-config.yaml` with:
- `ruff check --fix`
- `ruff format`
- `pytest tests/architecture/` (only — runs in <2s, catches import-graph drift before push)

The full suite is too slow for pre-commit; that's CI's job.

### 7.3 PR merge gate

A PR may not merge unless:
1. All 4 CI jobs green.
2. The PR's "Acceptance criteria" checklist (from `PR_DETAILS.md`) is checked off in the PR description.
3. If the PR touches `physics/domain/families.md` or any rule generator, the fixture validator passes (`tests/architecture/test_fixtures_valid.py` is the proxy — it's already in the architecture job).
4. If the PR touches a rule's `compute_fn`, the corresponding round-trip test in `tests/physics/domain/` includes a new or updated assertion (no silent compute changes).

---

## 8. Coverage policy and exclusions

**Target**: 80% line coverage on `prototype_v3/` overall, with these explicit exclusions (configured in `pyproject.toml`):

```toml
[tool.coverage.run]
source = ["prototype_v3"]
omit = [
    "prototype_v3/path_discovery/engines/symbolic/*",  # placeholder, out of scope
    "prototype_v3/subject_modules/physics/engine/*",   # student-side, out of scope
    "prototype_v3/student_input_parser/*",             # if it exists at all in v3
    "prototype_v3/submission_evaluation/*",            # ditto
    "prototype_v3/interfaces/streamlit/*",             # UI is integration-tested only
    "prototype_v3/**/__init__.py",
]
```

**Per-module floors** (more aggressive than the global target; checked in CI by a small post-pytest script):
- `physics/domain/` — 95% (rule generators are pure logic, easy to cover, regressions silent).
- `physics/ingestion/engine/mappers.py` — 95% (silent-drop semantics for collision must be exercised).
- `path_discovery/engines/numerical_bfs/` — 90%.
- `physics/domain/parsed_exercise.py` — 100% on validators (every error code has a test).

**What we don't chase**: 100% on `__init__.py`, on `interfaces/cli/` argument-parsing branches, or on bootstrap settings parsing. Diminishing returns.

---

## 9. Failure-mode playbook

When a CI run fails, the order of investigation matches the order of likelihood, and each item points at the doc you actually need:

| Failure | First check | Doc reference |
|---|---|---|
| `test_import_graph.py` fails | The import chain printed in the assertion message — usually a fresh module added an accidental `from physics.domain` line | `IMPLEMENTATION_PLAN.md §1` (architecture principles) |
| `test_trig_imports.py` fails | The flagged file — almost always `import math` followed by `math.sin(phi)` instead of `_trig.sin_deg(phi)` | `ARCHITECTURE.md §IBD-3` |
| `test_rule_kwargs_contract.py` fails | The variant's source: did it forget `input_names=("m", "g")`? Or is it a multi-body rule that needs allowlist? | `ARCHITECTURE.md §"compute_fn kwargs convention"` |
| `test_acceptance.py::<fixture>` fails on `min_paths_per_strategy` | The rule generators for that fixture's regimes — likely a family is gated wrong in `regime_rule_registry.py` | `PR_DETAILS.md` for the relevant PR (PR-08…PR-12) |
| `test_acceptance.py::<fixture>` fails on `must_not_contain_rule_families` | A v2 shortcut leaked back in — search the codebase for the family ID, it's almost always in a generator that wasn't ported with the `excludes` filter applied | `MIGRATION_AND_RISKS.md §"Discard list"` |
| `test_acceptance.py::<fixture>` fails on `expected_goal_value` | Sign convention or unit mismatch. Run with `--diagnostic-report` flag (PR-22 CLI) to dump the path with its `produced_value` chain | `ARCHITECTURE.md §"v2 Reference Notes — projectile_launch_pair_laws"` |
| `test_variant_id_stability.py` fails | Set/dict iteration in a generator, or `id()` in a hash | `PR_DETAILS.md` PR-01 (RuleVariant fingerprint) |
| `test_families_md.py` fails | Either undocumented family in code OR documented family with no fixture using it | `PR_DETAILS.md` PR-25a (structural) / PR-25b (content gate, v3.x) |
| Live mode (`pytest -m live`) regression but stub mode green | Prompt drift — Step 2 LLM produced a different `ParsedExercise` than the fixture. Diff the outputs; either the prompt regressed or the fixture is now obsolete | `ARCHITECTURE.md §RQ-15, §RQ-16` |
| `test_ingest_statement.py::test_stage_2_retry_auto_harvest` fails but other ingestion tests pass | Auto-harvest hook order — Stage 2 retry succeeded but `correction_store.harvest()` not called, or called with wrong stage tag | `ARCHITECTURE.md §"correction_store.harvest"` |

---

## 10. Open testing questions deferred to implementation

These are NOT blockers; they're decisions the implementer makes as they reach each PR. They're listed here so they don't get re-litigated.

1. **Snapshot tests for `PathTree` JSON**: golden-file comparison of full `path_trees` blob per fixture. Decided: defer until after first green run (`§RQ-11 → "Out-of-scope for pre-implementation"`). The 8 fixture-level assertions are sufficient for v3.0.
2. **Mutation testing** (`mutmut` on `physics/domain/`): defer until v3.1. Useful for hardening but expensive to run; not a v3.0 launch criterion.
3. **Property-based tests** (Hypothesis on `compute_fn` round-trips): defer. The handcrafted unit tests with concrete numerics are more readable for the reviewer set; Hypothesis adds value once the rule library stabilizes.
4. **Performance regression tests** (BFS time per fixture): not a CI job. The implementer manually runs `pytest -m perf` before each release; a 5× slowdown on `multi_segment_friction` blocks the release. Numbers logged in `PERF.md`.
5. **Coverage of error-suggestion templates**: every Stage 2 error has a `_SUGGESTION_TEMPLATES[code]` entry that produces a Greek/English fix hint. Coverage gate is "every code has a test that exercises the template" — this is implicit in the per-code Stage 2 unit tests, but if a template is added without a corresponding test, coverage falls below 100% on `parsed_exercise.py` and CI fails. Acceptable enforcement.
