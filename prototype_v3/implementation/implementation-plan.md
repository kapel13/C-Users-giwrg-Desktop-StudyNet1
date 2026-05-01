# prototype_v3 — Implementation Plan

> **Reading order**:
> 1. This document — strategy, phases, PR list, milestones.
> 2. `PR_DETAILS.md` — per-PR scope, files, acceptance criteria.
> 3. `TESTING_AND_CI.md` — test strategy, architecture invariants, fixtures.
> 4. `MIGRATION_AND_RISKS.md` — v2 → v3 deltas, what to port/rewrite/discard, risks.
>
> **Source of truth**: `prototype_v3/ARCHITECTURE.md` (4520 lines). Every PR references the relevant sections by name.

---

## How to use this plan together with `ARCHITECTURE.md`

**Both documents are required reading during implementation.** The plan tells you *what to build, in what order, with what tests*. `ARCHITECTURE.md` tells you *the exact contracts, formulas, error codes, and pseudocode* the code must satisfy. They are complements, not alternatives.

**Per-PR workflow**:

1. Open `PR_DETAILS.md` → find the PR you're working on.
2. Read the PR's «ARCHITECTURE.md anchors» list (2–5 section references per PR).
3. Open `ARCHITECTURE.md` and read **only those sections** — typically 50–150 lines per PR, not the full 4520-line document.
4. Implement the files listed in the PR. Use v2 as reference only when explicitly told to (see `MIGRATION_AND_RISKS.md §3` for port/rewrite/discard guidance).
5. Write tests according to `TESTING_AND_CI.md §5` (per-module conventions).
6. Verify against the PR's acceptance criteria checklist.

**What's only in `ARCHITECTURE.md` (the plan defers to it for these)**:

- Exact `compute_fn` formulas for every rule (e.g. `gs = g·sin(phi)`, work-energy theorem, slope-frame decomposition).
- Full Stage 2 error code catalogue (~25 codes with field paths and suggestion templates).
- System prompt content (3–4K tokens with 9 worked examples).
- Pseudocode for `ingest_statement` retry loop, `_classify_outcome`, BFS engine internals.
- KNOWN_REGIME_TAGS + TAG_RULE_EFFECTS bootstrap maps and the DF-2 ~20-keyword Greek vocabulary.
- All RQ/IBD/OD/OQ/CD/B/C/DF/PS resolution rationales (the plan references them by code; ARCHITECTURE.md explains them).

**What's only in this plan (ARCHITECTURE.md doesn't cover these)**:

- PR sequencing, dependencies, milestones, critical path.
- File-level scope per PR, acceptance criteria, Definition of Done.
- Test directory layout, CI guard implementation details, fixture validator.
- v2→v3 import-path delta table, port/rewrite/discard matrix.
- Risk register, breaking changes catalogue, reviewer sanity-check questions.

**When the two disagree**: `ARCHITECTURE.md` wins until v3.0 ships. The plan was written from a single read of `ARCHITECTURE.md`; if a contradiction is discovered during implementation, treat it as a plan bug, fix the plan, and proceed against `ARCHITECTURE.md`.

---

## 0. Executive summary

`prototype_v3` is a **rewrite-on-skeleton**, not a v2 patch. The repository today contains:

- `prototype_v2/` — the working physics-only baseline (~22 K LOC, 135 .py files, full acceptance suite).
- `prototype_v3/` — 108 stub files (mostly docstring-only) plus the authoritative 4520-line `ARCHITECTURE.md` and 8 acceptance fixtures already authored under `tests/fixtures/acceptance/`.

The job is to fill the v3 skeleton with real code that satisfies the architecture spec. The architecture introduces six structural changes that v2 cannot express by patching:

| # | Change | Affected layer |
|---|---|---|
| 1 | **Subject-agnostic solver** — BFS sees only `SolverState` + `QuantityRef`, never `ParsedExercise` | `path_discovery/`, `shared_kernel/` |
| 2 | **Per-segment rule gating** — rule families activate per segment, not globally | `regime_rule_registry.py`, `skill_rules.py` |
| 3 | **Multi-goal `ParsedExercise`** — one statement → `list[GoalSpec]` → `dict[goal_id, PathTree]` | full pipeline |
| 4 | **New physics modules** — `inclined_plane_laws.py`, `energy_laws.py`, `interaction_rules.py` (none in v2) | `physics/domain/` |
| 5 | **Two-step LLM** — Step 1 CoT + Step 2 structured extraction; corrections injected at Step 1 | `physics/ingestion/` |
| 6 | **`|` separator in `QuantityRef.render()`** — breaking change; semantic phase names (`launch_0`, `apex_1`) need disambiguation | every persisted artifact |

The work splits into **7 phases / 31 v3.0 PRs** (PR-00 + PR-01..PR-04 + PR-04b + PR-05..PR-13 + PR-13b + PR-13c + PR-13d + PR-13e + PR-14 + PR-15a + PR-15b + PR-16..PR-25a; PR-13 retrofit-extended with PR-13b/c/d/e during the M2 acceptance push, PR-15 split for risk distribution, PR-25 split into 25a structural skeleton in v3.0 + 25b deferred to v3.x as recognizer/matcher prerequisite). Each PR is independently reviewable and ships with green CI.

**Current status (post-PR-15a, mid-Phase-3)**:
- Phases 0–2 complete, Phase 3 partial (PR-13 + PR-13b/c/d/e/e.1 + PR-14 + PR-15a shipped; PR-15b/16/17 pending).
- M2 acceptance gate at **12 PASS / 1 XFAIL** (the single XFAIL `encounter_simple.alpha` is permanent OOS v3.0 — simultaneous-equation system).
- 1424 unit tests + 12 acceptance + 1 documented xfail; all architecture invariants green; ruff check + ruff format clean on PR-15a-touched files.
- PR-14: three-tier canonicalization (`scoped_quantity_builder.py`) shipped with module-import-time disjoint-set invariant + 153 tests.
- PR-15a: `prompt_builder.py` core shipped — `SYSTEM_PROMPT` (3203 tokens, ~300 tokens of headroom under the 3.5K target measured via tiktoken cl100k_base) + `build_cot_prompt` + `build_extraction_prompt` + `get_response_format` (R9 < 30 KB schema-size assertion) + 3 worked examples (`free_fall_simple`, `projectile_45deg`, `inclined_smooth`) + golden-file drift detection.
- Next active work: **PR-15b** (6 more worked examples + RQ-15 corrections template + RQ-16 retry templates) per original plan.

**Open process items** (not blocking, but flagged so they don't slip):
- M2 + M3 milestone gate review files in `reviews/milestones/` are still `status: pending`. Phase 2 is functionally closed (per the bullet above) but the formal milestone write-ups have not been filled in. Per `reviews/README.md` this is social-contract-only (no CI guard), but it's worth a 30-min pass to update each before Phase 3 closes.

**Matcher status — explicitly post-v3.0** (per §"What is explicitly out of scope for v3.0"):
The student-side matcher (Layer 4-5) consumes `PathTree` + student step sequence and emits four-tier feedback (correct / redundant_step / ordering_error / invalid_step). v3.0 ships the **matcher contract** but **NOT** the matcher implementation:
- The contract is fully specified: `PathDAG` (PR-13c) + `explicit_inputs/implied_inputs` split (PR-13e) + `paths_saturated` truncation flag + four-tier feedback table (ARCHITECTURE.md §"Four-tier matcher feedback contract").
- Every `Path` produced by `discover_paths` is matcher-ready: `path.dag.contributing_rules`, `path.dag.orphan_rules`, `path.dag.dependencies`, `path.dag.explicit_inputs`, `path.dag.implied_inputs` all populated.
- The matcher implementation lives in `prototype_v3/student_side/matcher/` (not yet created) and is delivered as the **first PR of the v3.x cycle**, alongside `PR-25b` (Greek `families.md` content) and the recognizer.
- v3.0's job is «produce matcher-ready PathTrees from any acceptance fixture»; the matcher build-out is its own scoped milestone.

---

## 1. Architecture principles (non-negotiable, enforced by CI)

These four rules must hold at every commit on `main`. They are the dependency-graph contract from `ARCHITECTURE.md §"Dependency Graph"` and are tested by `tests/architecture/test_import_graph.py` (PR-23).

1. **Nothing in `path_discovery/` imports from `subject_modules/physics/`.** The BFS engine is subject-agnostic; a future math module must be droppable in without touching the solver.
2. **Nothing in `llm_core/` imports from `subject_modules/physics/`.** Generic LLM infra stays generic.
3. **Teacher-side hot path never imports `physics/domain/scenario.py`, `physics/engine/rule_selector.py`, or `physics/engine/target_resolution.py`.** These are organizational/student-side modules; coupling them to the solve pipeline regresses to the v2 scenario-registry trap.
4. **No direct `math.sin/cos/tan/asin/acos/atan/atan2` inside `subject_modules/physics/domain/`.** All trig goes through `physics/domain/_trig.py` which enforces the **degrees-at-data-boundary, radians-inside-compute_fn** convention (`ARCHITECTURE.md §IBD-3`). Tested by `tests/architecture/test_trig_imports.py`.

A fifth rule covers the multi-body kwargs convention (`ARCHITECTURE.md §"compute_fn kwargs convention"`):

5. **Every `RuleVariant` declares `input_names` matching `len(needs)`, OR is in the explicit allowlist of multi-body generators.** Tested by `tests/architecture/test_rule_kwargs_contract.py`. Catches the late-binding closure-capture bug class before runtime.

---

## 2. Phase overview & milestones

```
Phase 0 — Project scaffolding            (PR-00)            Dep: none.        pyproject/pytest/ruff/pre-commit. Lands first.
Phase 1 — Foundation                     (PR-01 … PR-04 + PR-04b)  Dep: PR-00. Sets the core types every other PR imports; PR-04b ships the import-graph CI guard.
Phase 2 — Physics domain (laws)          (PR-05 … PR-12)    Dep: Phase 1.     New rule families + ported v2 generators.
Phase 3 — Ingestion pipeline             (PR-13 … PR-17)    Dep: Phase 2.     LLM prompt, mappers, canonicalizer, corrections.
Phase 4 — Application & orchestration    (PR-18 … PR-20)    Dep: Phase 2+3.   Use cases, DTOs, two-step LLM orchestrator.
Phase 5 — Bootstrap / interfaces / CI    (PR-21 … PR-23)    Dep: Phase 1–4.   DI container, CLIs, architecture invariants.
Phase 6 — Acceptance & polish            (PR-24 … PR-25a)   Dep: all prior.   Full acceptance suite + families.md skeleton catalogue. PR-25b ships at the start of v3.x.
```

### Phase-level Definitions of Done

A phase is closed only when **both** the per-PR Definitions of Done (§5) hold for every PR in the phase **and** the corresponding milestone gate below has passed:

| Phase | Closes on milestone | Operational check |
|---|---|---|
| Phase 0 | (no milestone) | PR-00 lands; `pre-commit run --all-files` and `pytest -m "not live"` exit 0 on empty repo |
| Phase 1 | M1 (Solver alive) | `discover_paths` runs end-to-end; `tests/architecture/test_import_graph.py` green |
| Phase 2 | M3 (Inclined + energy) | All 4 single-body acceptance fixtures pass with handcrafted `ParsedExercise` |
| Phase 3 | M4 (Live ingestion) | `free_fall_simple` solves end-to-end from a real Greek statement via live LLM |
| Phase 4 | M5 (Multi-body) | `two_body_contact_flat` + `encounter_simple` pass end-to-end (cached + live) |
| Phase 5 | M6 (All architecture invariants) | All 5 CI guards green simultaneously on `main` |
| Phase 6 | M7 (Acceptance complete) | All 8 fixtures pass via cached and live; `families.md` validates |

### Milestone gates

| Milestone | When | What must pass |
|---|---|---|
| **M1 — Solver alive** | end of Phase 1 | `discover_paths` runs end-to-end on a hand-built `SolverState` + handful of `RuleVariant`s; returns a `PathTree` with at least one `Path`. No physics-domain imports. |
| **M2 — Single-body acceptance** | mid-Phase 2 (after PR-08) | `free_fall_simple` and `multi_segment_friction` fixtures pass with handcrafted `ParsedExercise` (no LLM). |
| **M3 — Inclined + energy** | end of Phase 2 (after PR-12) — **but** full closure required PR-13c+13d+13e (BFS engine work + smart-givens) | `inclined_smooth`, `inclined_rough_up`, `projectile_45deg.{α,β,γ}`, `multi_goal_simple.{α,β,γ}`, `multi_segment_friction.alpha`, `two_body_contact_flat.{α,β}` pass with handcrafted `ParsedExercise`. **Status: CLOSED post-PR-13e** at 12 PASS + 1 permanent XFAIL (`encounter_simple` — simultaneous-equation system, OOS v3.0). |
| **M4 — Live ingestion** | end of Phase 3 | A real Greek statement → LLM → `ParsedExercise` → BFS for `free_fall_simple` (the canonical smoke). |
| **M5 — Multi-body** | mid-Phase 4 | `two_body_contact_flat` + `encounter_simple` pass end-to-end (handcrafted + live). |
| **M6 — All architecture invariants green** | end of Phase 5 | All 5 CI guard tests in `tests/architecture/` pass. |
| **M7 — Acceptance complete** | end of Phase 6 | All 8 fixtures pass via both `generate_paths_from_statement` (cached) and `generate_paths_from_live_statement` (live). `families.md` validates against runtime. |

---

## 3. PR list (master table)

> `LOC` is a rough estimate of net new code (porting reuses logic but rewrites imports & signatures, so it counts as ~50% of v2 size). Numbers are guidance, not contracts.

| PR | Title | Phase | Dep | LOC est | ARCHITECTURE.md anchor |
|---|---|---|---|---|---|
| PR-00 | Repo tooling — `pyproject.toml`, `pytest.ini`, `.pre-commit-config.yaml`, `.ruff.toml` | 0 | — | ~120 | (no anchor — meta) |
| PR-01 | `shared_kernel/domain` — generic solver primitives | 1 | PR-00 | ~250 | §"Core Data Structures" → QuantityRef / RuleVariant / SolverState; §IBD-1; §RQ-1 |
| PR-02 | `path_discovery/domain` — Path, PathStep, PathTree, path_tree_io | 1 | PR-01 | ~200 | §"PathStep / Path / PathTree"; §"PathTree persistence format" |
| PR-03 | `path_discovery/engines/numerical_bfs` — subject-agnostic BFS | 1 | PR-01, PR-02 | ~150 | §"path_discovery/engines/numerical_bfs/"; §RQ-2; §RQ-12 |
| PR-04 | `llm_core` — LLMAdapter Protocol, OpenAIAdapter, generic correction store | 1 | — | ~150 | §"llm_core/"; §OD-4 (generic half) |
| PR-04b | `tests/architecture/test_import_graph.py` — early CI guard #1 | 1 | PR-01..PR-04 | ~80 | §"Architecture invariants enforced by CI" |
| PR-05 | `physics/domain/parsed_exercise.py` — Pydantic models + Stage 2/3 validators | 2 | PR-01 | ~600 | §"Core Data Structures" → ParsedExercise; §"Validation strategy" Stages 1–3; §"Multi-goal exercises" |
| PR-06 | `physics/domain/{quantities,_trig,scenario}.py` — helpers, degree-aware trig, ScenarioDef + `test_trig_imports.py` (CI guard #2) | 2 | PR-01 | ~280 | §"events.py"; §"scenario.py"; §IBD-3; §"Architecture invariants enforced by CI" |
| PR-07 | `physics/domain/{core_laws,events,derived_shortcuts}.py` — kinematic primitives + events | 2 | PR-06 | ~700 | §"core_laws.py"; §"events.py"; §"derived_shortcuts.py"; §OQ-1 |
| PR-08 | `physics/domain/{dynamics_laws,structural_laws}.py` — flat-frame forces (RQ-4) + composition | 2 | PR-06, PR-07 | ~750 | §"dynamics_laws.py"; §"structural_laws.py"; §RQ-4 |
| PR-09 | `physics/domain/inclined_plane_laws.py` — slope frame (NEW, no v2) | 2 | PR-07, PR-08 | ~700 | §"inclined_plane_laws.py"; §OD-2/3/5/6 |
| PR-10 | `physics/domain/energy_laws.py` — Ek/Ug/Em + work + conservation (NEW, no v2) | 2 | PR-07, PR-08, PR-09 | ~600 | §"energy_laws.py"; §RQ-5; §PS-1 |
| PR-11 | `physics/domain/{encounter_rules,interaction_rules,linking_laws}.py` — cross-body | 2 | PR-08 | ~500 | §"encounter_rules.py"; §"interaction_rules.py"; §"linking_laws.py"; §CD-1..5 |
| PR-12 | `physics/domain/skill_rules.py` — `rules_for_body` + `all_rules_for_exercise` + IBD-2 cases | 2 | PR-07..PR-11 | ~450 | §"skill_rules.py"; §IBD-2; §RQ-9, RQ-10 |
| PR-13 | `physics/ingestion/engine/regime_rule_registry.py` — TAG_RULE_EFFECTS, resolve_segment_rule_families | 3 | PR-07..PR-11 | ~300 | §"regime_rule_registry.py"; §DF-2 (bootstrap map) |
| PR-13b | BFS calibration follow-up — raise `max_paths` default to 400 for multi-body coupling fixtures | 3 | PR-13 | ~10 | §"DiscoveryConfig" |
| PR-13c | Eager BFS dedup + `PathDAG` partial-order metadata + matcher contract | 3 | PR-03, PR-13 | ~600 | §"Eager dedup (post-PR-13c)"; §"PathDAG"; §"Matcher contract" |
| PR-13d | Goal-relevance pruning (BFS engine) — backward sweep filters rule library to goal-bound rules per goal | 3 | PR-13c | ~150 | §"Goal-relevance pruning (post-PR-13d)" |
| PR-13e | Smart-givens preloading — regime constants (`free_flight ax=0, ay=-g`; etc.) + phase-event constants (`apex vy=0`, `same_level Δy=0`) move from BFS-fired steps into segment initial state. `PathDAG.initial_inputs` splits into `explicit_inputs` + `implied_inputs`. Schema v2 → v3. **Closes M2 acceptance gate at 12/13** | 3 | PR-13c, PR-13d | ~1700 | §"Smart-givens preloading (post-PR-13e)"; §"PathDAG" extended; §"PathTree persistence format" v3 |
| PR-14 | `physics/ingestion/engine/scoped_quantity_builder.py` — three-tier canonicalization | 3 | PR-05 | ~300 | §"scoped_quantity_builder.py — v3 changes"; §"Canonicalization policy (C5)" |
| PR-15a | `prompt_builder.py` core — system prompt + 3 baseline examples + builder shells | 3 | PR-13, PR-14 | ~600 | §"prompt_builder.py"; §RQ-15 (signature only); §RQ-16 (signature only) |
| PR-15b | `prompt_builder.py` extension — 6 more examples + RQ-15/16 full templates | 3 | PR-15a | ~600 | §"prompt_builder.py"; §RQ-15; §RQ-16 |
| PR-16 | `physics/ingestion/engine/{mappers,response_parser}.py` — InteractionSpec→RelationSpec | 3 | PR-05, PR-14 | ~250 | §"mappers.py"; §"response_parser.py"; §OQ-2 (collision) |
| PR-17 | `physics/ingestion/correction_store.py` + `corrections.json` — physics wrapper | 3 | PR-04 | ~200 | §"correction_store.py" (under physics/ingestion); §OD-4; §DF-3 |
| PR-18 | `path_discovery/application/use_cases/generate_path_trees.py` + DTOs | 4 | PR-03, PR-12 | ~150 | §RQ-7 |
| PR-19 | `physics/ingestion/application/use_cases/ingest_statement.py` — two-step + retry + harvest | 4 | PR-15b, PR-16, PR-17 | ~300 | §"ingest_statement use case"; §RQ-16 |
| PR-20 | `physics/ingestion/application/use_cases/generate_paths_from_{,live_}statement.py` + DTOs | 4 | PR-18, PR-19 | ~350 | §"Application layer — ingestion orchestrators" |
| PR-21 | `bootstrap/{settings,container}.py` — BootstrapSettings + provider matching | 5 | PR-04, PR-19 | ~120 | §RQ-8 |
| PR-22 | `interfaces/cli/*` + `interfaces/streamlit/app.py` | 5 | PR-20, PR-21 | ~250 | §"interfaces" (implicit via v2 ports) |
| PR-23 | `tests/architecture/*` — final 3 invariant guards (rule_kwargs, variant_id, families_md skeleton) + scripts/validate_fixtures.py | 5 | all prior | ~220 | §"Architecture invariants enforced by CI"; §"Offline fixture validator" |
| PR-24 | Acceptance, unit, integration tests — physics + ingestion + path_discovery + evaluation | 6 | PR-22 | ~3500 | §RQ-11 + every fixture's `NOTES.md` entry |
| PR-25a | `physics/domain/families.md` skeleton + structural CI gate `test_families_md` (TBD content) | 6 | PR-12 | ~200 (md) | §"Companion artifact: families.md" |
| PR-25b | `families.md` Greek content + curriculum mapping — **DEFERRED to v3.x (matcher cycle prerequisite)** | v3.x | PR-25a | ~400 (md) | §"Companion artifact: families.md"; §"Teacher → Matcher Contract" #5 |

**Total estimated net new code (v3.0 only, excluding deferred PR-25b):** ~14 K LOC code + ~4 K LOC tests + ~120 LOC tooling (PR-00) + ~200 lines of `families.md` skeleton. PR-25b (~400 lines of Greek/curriculum content) ships as the first PR of the v3.x matcher cycle. Estimates revised upward from a first-pass count — `prompt_builder.py` reaches ~1200 LOC once the 4K-token system prompt and 9 worked examples are written out, and `tests/` reaches ~3500 LOC once every Stage-2 error code, every fixture × cached/live mode, and every rule-family unit test is enumerated. Numbers are guidance, not contracts.

**Timeline**: **12–16 weeks for one engineer working serially** through the critical path (PR-01 → PR-07 → PR-08 → PR-09 → PR-10 → PR-12 → PR-19 → PR-20 → PR-22 → PR-24). **8–10 weeks if Phase 2 (PR-05..PR-12) and Phase 3 (PR-13..PR-17) are parallelized across two engineers**, with PR-04 (llm_core) running in parallel with the entire physics-domain chain. The critical path itself stays 10 PRs regardless of parallelization. Calibrate after the first 3 PRs ship — if PR-01..PR-03 land in the expected band, the rest of the estimate is reliable; if they overshoot by >50%, treat the upper end of each range as the floor.

---

## 4. Hard dependencies inside the PR graph

```
PR-01 (shared_kernel) ──┬──► PR-02 (path_discovery domain) ──┐
                        │                                    ├──► PR-03 (BFS)
                        │                                    │
                        ├──► PR-05 (parsed_exercise) ────────┼──► PR-14 (canonicalizer)
                        │                                    │
                        ├──► PR-06 (quantities, _trig)  ─────┤
                        │                                    │
                        └──► PR-07 (core_laws/events) ───────┴──► PR-08 (dynamics + structural) ──► PR-09 (inclined)
                                                                                                        │
                                                                                                        ▼
                                                                                                    PR-10 (energy)
                                                                                                        │
                                                                                                        ▼
PR-04 (llm_core) ──► PR-17 (corrections) ──┐                                                      PR-11 (encounter, interaction)
                                            │                                                            │
PR-13 (regime registry) ──► PR-13b (max_paths=400) ──► PR-13c (eager dedup + PathDAG) ──► PR-13d (goal-relevance pruning) ──► PR-13e (smart-givens preloading; M2 closes)
   │                                                                                                                              │
   └──► PR-15a (prompt core) ──► PR-15b (prompt full) ──► PR-19 (ingest_statement) ──► PR-20 (orchestrators) ──► PR-12 (skill_rules)
PR-16 (mappers)         ────────────────────┘                                       │                    │
                                                                                    ▼                    │
                                                                            PR-18 (generate_path_trees) ─┘
                                                                                    │
                                                                                    ▼
                                                                            PR-21 (bootstrap) ──► PR-22 (interfaces)
                                                                                                        │
                                                                                                        ▼
                                                                                                  PR-23 (CI guards)
                                                                                                        │
                                                                                                        ▼
                                                                                                  PR-24 (test suite)
                                                                                                        │
                                                                                                        ▼
                                                                                                  PR-25a (families.md skeleton)
```

**Critical path** (longest dependency chain that gates M7): PR-01 → PR-07 → PR-08 → PR-09 → PR-10 → PR-12 → PR-19 → PR-20 → PR-22 → PR-24. Roughly 10 PRs.

**Parallelizable**: PR-04 (llm_core) is independent of the entire physics-domain chain and can ship in parallel with PR-05..PR-12. PR-25a (families.md skeleton) can be drafted as PR-12 lands and only needs the structural CI gate at the end.

---

## 5. Definitions of Done — applied to every PR

A PR is mergeable when **all** the following are true. Any single failure blocks the merge.

1. **Code matches `ARCHITECTURE.md`.** Reviewer cross-checks every ARCHITECTURE.md anchor in the PR description against the diff. Disagreement → ARCHITECTURE.md wins until v3.0 ships (per the «Authoritative source rule» in §"families.md").
2. **No CI invariant regresses.** All 5 CI guards pass: import graph, trig imports, rule kwargs, variant_id stability, families.md (where applicable).
3. **Per-PR acceptance criteria pass.** Listed in `PR_DETAILS.md` for each PR — typically a unit-test list and a fixture-pass list.
4. **No new entries in `must_not_contain_rule_families`** appear in any acceptance fixture's `expected_paths.json`. Specifically: the v2 shortcuts `rough_surface.constraint_normal_horizontal`, `rough_surface.constraint_horizontal_net_force`, and `energy.gravity_conservation` must not appear in any emitted PathTree. (See `NOTES.md` § "must_not_contain_rule_families is the v2-shortcut guard".)
5. **No `# TODO` or `pass`-only function bodies in production code.** A genuinely deferred module (e.g. `linking_laws.py`, `student_input_parser/*`) ships with a docstring stating «STATUS: Reserved/Deferred — see ARCHITECTURE.md §X» and zero callable functions, not a stub.
6. **Public symbols have type annotations.** Mypy strict on the diff (the rest of the codebase can stay loose during the migration; the new code shouldn't add to the debt).
7. **Greek text round-trips.** Any string handling user statements or labels reads/writes UTF-8; tests for the relevant module include at least one Greek-text case (typically lifted from one of the 8 acceptance fixtures' `statement.txt`).

---

## 6. Glossary — architecture spec references

These shorthand codes appear throughout `ARCHITECTURE.md` and in this plan. Implementers should know what each prefix means.

| Prefix | Meaning | Examples |
|---|---|---|
| **RQ-N** | Review Question — issue surfaced during the v2-vs-v3 review pass; resolution is now binding | RQ-1 (separator), RQ-7 (orchestrator), RQ-15 (correction injection) |
| **IBD-N** | Implementation-Blocking Decision — must be settled before code can be written | IBD-1 (`|` separator), IBD-2 (rule-emission edge cases), IBD-3 (degrees-at-boundary) |
| **OD-N** | Open Decision (later resolved) — design choices recorded after IBDs | OD-1 (dy naming), OD-3 (Newton on slope), OD-5 (kinematics gating) |
| **OQ-N** | Open Question (later resolved) | OQ-1 (vy sign at impact), OQ-2 (collision out of scope), OQ-4 (two-step LLM) |
| **CD-N** | Cross-body Dynamics design decisions | CD-1 (BFS deadlock + fix), CD-2 (NewtonThirdLawPair spec), CD-5 (scope) |
| **DF-N** | Deferred Feature with bootstrap content | DF-2 (Greek keyword map bootstrap), DF-3 (corrections schema versioning) |
| **PS-N** | Post-Scan finding | PS-1 (RQ-4/OD-3 × RQ-5 cross-checks) |
| **B4** | a one-off resolution about family separation (`kinematics.const_accel` vs `kinematics.uniform`) | called out in `core_laws.py` section |
| **C5** | Canonicalization policy | the three-tier set/aliases/forbidden split in `scoped_quantity_builder.py` |

When a PR description says e.g. *«Implements RQ-7 + RQ-3 per ARCHITECTURE.md §RQ-7»*, the reviewer pulls up that exact section as the contract.

---

## 7. What is explicitly **out of scope** for v3.0

Items that look like work but are deferred — implementers must not slip them into v3.0 PRs. Each has a stub docstring or a one-line note in the relevant module.

| Out-of-scope | Status | When | Where signposted |
|---|---|---|---|
| **`student_input_parser/*`** (recognizer, step splitter, skill recognizer) | Placeholder only | After teacher side validates | RQ-6; module docstrings rewritten in PR-01 follow-up |
| **`submission_evaluation/*`** (matching engine, trace analysis) | Placeholder only | Same as above | RQ-6 |
| **`subject_modules/math/`** | Empty namespace | Future subject expansion | OQ-5 |
| **`path_discovery/engines/symbolic/`** | Empty namespace | When BFS deadlocks need symbolic fallback | "Symbolic engine placeholder" |
| **`physics/domain/linking_laws.py`** | Reserved (zero functions) | When ropes/springs/Atwood enter scope | "linking_laws.py — RESERVED" |
| **Collision physics** (κρούσεις, ορμή) | LLM emits `interaction_type="collision"` → mapper drops → Stage 3 warns `collision_out_of_scope_v3` → `outcome_code=needs_review` | v3.x | OQ-2; CD-5; "Physics Curriculum Roadmap → v3.x" |
| **Cross-frame N3 pairs** (incline ↔ flat) | `ConfigurationError("cross-frame N3 pair not supported in v3.0")` | v3.y+ | "interaction_rules.py — Frame mismatch" |
| **`flat.newton_y` family** (vertical motion on flat surface) | Defined but not gated | When `vertical_motion` tag is added | "Flat-surface y-axis force balance — flat_newton_y_rules" |
| **Persisting `compute_fn` in PathTree JSON** | Recompute-on-load via `all_rules_for_exercise` | — | "PathTree persistence format" |
| **`v2 corrections.json` migration** | Discarded; v3 starts empty | Auto-harvest fills organically | "v2 corrections — discarded, not migrated" |
| **Caching derived quantities between sub-questions** | Each goal solves independently | If profiling proves it matters | "Multi-goal exercises → Out-of-scope refinements" |
| **Goal-directed PathTree augmentation for off-goal valid steps** | Tree stays goal-directed; matcher cycle uses the rule_library fallback | Student-side cycle | "Teacher → Matcher Contract" |
| **Full Greek keyword → tag map (~50–80 entries)** | Bootstrap ~20 entries ship in PR-13; SME pass deferred | After first 50 real-world ingestions | DF-2 |
| **`corrections.json` schema migration framework** | Field add-without-rename → no version bump; complex migrations later | First schema change | DF-3 |

If a PR turns out to need any of these, **stop and escalate** — it likely means the PR has slid out of v3.0 scope.

---

## 8. Risk register (top-level — full detail in `MIGRATION_AND_RISKS.md`)

| Risk | Probability | Impact | Mitigation |
|---|---|---|---|
| **Drift between `ARCHITECTURE.md` and code** as PRs land | high | high | CI gate `tests/architecture/test_families_md.py` (PR-23 skeleton + PR-25a structural) + reviewer mandate to cite exact section |
| **`max_paths` cap (200) too tight for compound exercises** | ~~medium~~ **TRIGGERED — RESOLVED** | medium | `paths_saturated` flag exposed (PR-02). Triggered during M2 push: PR-13b raised default to 400; PR-13c eager dedup + PR-13d goal-relevance pruning + PR-13e smart-givens preloading collapsed effective chain depth so default 400 now suffices for all v3.0 fixtures. M2 acceptance gate runs at 12 PASS + 1 OOS xfail. |
| **Cross-body BFS deadlock not fully unblocked** by `composite_system_newton_rules` | low | high | PR-11 includes targeted unit test for the worst-case (3kg/2kg push) before integration; M5 milestone gate |
| **`variant_id` accidentally non-deterministic** (set iteration, dict-hash randomization) | medium | high | CI gate `test_variant_id_stability.py` runs `all_rules_for_exercise` twice and compares (PR-23) |
| **LLM regresses to non-canonical symbols** (`v0`, `a`, `fx` without index) | high | low | Three-tier canonicalizer raises `AmbiguousSymbol`; Stage 2 retry loop catches; auto-harvest learns over time |
| **Stage 2 retry budget (3) insufficient** for tricky multi-body exercises | low | medium | RQ-16 escalation strategy: attempt 3 re-runs Step 1 with `structural_feedback`; full-fail surfaces `outcome_code=needs_review` |
| **OpenAI structured-output rate-limit on bulk import** | medium | low | Bootstrap supports retry/backoff in `OpenAIAdapter`; cost analysis ($30–$75 per 1K exercises) makes batch sizing affordable |
| **Greek text encoding regression** (BOM, smart-quote substitutions in fixtures) | low | medium | `corrections.json` writes with `ensure_ascii=False`; PR-24 test suite includes a UTF-8 round-trip case per fixture |
| **R9 — Pydantic v2 → JSON Schema bloat overflows OpenAI structured-output schema budget** (6 nested models in `ParsedExercise`: `BodyTimeline`, `SegmentRegime`, `InteractionSpec`, `RelationSpec`, `NewtonThirdLawPair`, `GoalSpec`; Pydantic-generated JSON Schema can exceed provider per-call schema-token limits) | medium | high | PR-05 measures `len(json.dumps(ParsedExercise.model_json_schema()))` in CI and asserts < 30 KB (current OpenAI cap is well above that, gives 2× headroom). If exceeded, factor `RelationSpec.kind` enum into a top-level `$defs` reference and inline rare optional fields. PR-15a's prompt-builder test calls the OpenAI structured-output mock with the real generated schema, not a stub, so a bloat regression surfaces immediately. M3 stub adds an early-warning measurement (>25 KB triggers refactor BEFORE PR-15a) and M4 stub confirms runtime acceptance against the real OpenAI API |
| **R10 — Live-mode test flakiness from non-deterministic LLM responses** (OpenAI structured outputs are deterministic only when `seed` parameter is set; an unseeded call may return slightly different JSON across runs even with `temperature=0`, causing flaky CI on the live-mode acceptance smoke) | medium | medium | PR-04 `OpenAIAdapter` accepts a `seed: int \| None = None` constructor argument and forwards it to every `chat.completions.create` call. PR-21 `BootstrapSettings` exposes `llm_seed: int \| None = 42` (default 42 for reproducibility, override via env `LLM_SEED`). PR-24 live-mode tests assert that two consecutive calls with the same seed produce identical Step 2 JSON (modulo the `Created-At` timestamp) |

---

## 9. How to use this plan day-to-day

**Reviewer workflow per PR**:
1. Open `PR_DETAILS.md`, find the PR's row.
2. Open `ARCHITECTURE.md`, navigate to every anchor cited.
3. Read the diff against those anchors; flag anything that contradicts the spec.
4. Run the local test command listed in the PR's «Acceptance criteria» row.
5. Verify the 5 CI invariants pass.

**Implementer workflow per PR**:
1. Read the relevant ARCHITECTURE.md sections fully — no skimming. The spec is dense because every paragraph encodes a decision someone tried to short-circuit and got wrong.
2. Look at the v2 reference file (if any) — `MIGRATION_AND_RISKS.md` lists which v2 file maps to which v3 file and whether it ports verbatim, ports with edits, or is rewritten.
3. Write the code; write the tests in the same PR.
4. Run `pytest prototype_v3/tests/architecture/` locally before pushing.

**When the spec is silent on an edge case**:
- First check `IBD-2`, `RQ-*`, `OD-*`, `OQ-*` lists — that's where most edge cases are pinned down.
- If still silent: the PR description records the assumption made, the reviewer either approves it or sends back a request to escalate to an architecture decision (which then gets written into `ARCHITECTURE.md` in the same PR or a follow-up).

---

## 10. Deliverables checklist (top-level)

By M7 (end of Phase 6), the following must exist in `prototype_v3/`:

- [ ] `pyproject.toml`, `pytest.ini`, `.pre-commit-config.yaml`, `.ruff.toml` — repo tooling (PR-00)
- [ ] `shared_kernel/domain/` — fully populated (5 files)
- [ ] `path_discovery/` — domain + engine + use cases (~10 files)
- [ ] `llm_core/` — adapter + correction store (3 files)
- [ ] `subject_modules/physics/domain/` — all 13 v3 files filled, including 3 net-new (`inclined_plane_laws.py`, `energy_laws.py`, `interaction_rules.py`); `linking_laws.py` reserved (docstring only)
- [ ] `subject_modules/physics/ingestion/` — engine (5 files) + correction_store + corrections.json (empty) + application/use_cases (3 files)
- [ ] `subject_modules/physics/engine/` — placeholder docstrings only (student-side)
- [ ] `bootstrap/` — settings + container (2 files)
- [ ] `interfaces/cli/` and `interfaces/streamlit/` — ported and wired
- [ ] `tests/architecture/` — 5 guards
- [ ] `tests/fixtures/acceptance/` — 8 fixtures (statement.txt + parsed_exercise.json + expected_paths.json each) [already present in repo; verify CI passes them]
- [ ] `tests/{physics,parsing,path_discovery,evaluation}/` — full v3 test suite
- [ ] `subject_modules/physics/domain/families.md` — runtime-validated **skeleton** catalogue (PR-25a; `name_el`/`curriculum_tag`/`example` filled by v3.x PR-25b before the matcher ships)
- [ ] `scripts/validate_fixtures.py` — offline fixture validator
- [ ] `prototype_v3/ARCHITECTURE.md` — gains a final «Implementation status: complete» note in the introduction; otherwise unchanged

When all boxes are checked and CI is green, v3.0 is the new baseline.
