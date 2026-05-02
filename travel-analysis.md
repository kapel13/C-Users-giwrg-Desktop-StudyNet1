# Review: prototype_v3 — Implementation status

> Date: 2026-05-02
> Branch: `travel-analysis`
> Reviewer: Claude (Opus 4.7)
> Scope: full read of `prototype_v3/` — code, docs, retros, milestones

## TL;DR — Πού βρίσκεται το build

Έχουμε φτάσει **mid-Phase 3, post-PR-15a**. Ξεκάθαρα προχωράει καλά σε ποιότητα, αλλά απομένει αρκετό ingestion-side wiring πριν φτάσει το M4 (live ingestion).

| Φάση | Στόχος | Status |
|---|---|---|
| 0 | Tooling | ✅ shipped |
| 1 | Foundation (shared_kernel, BFS, llm_core) | ✅ M1 closed |
| 2 | Physics domain (8 modules, ~5K LOC) | ✅ functionally closed (M2/M3 milestone files ακόμα `pending`) |
| 3 | Ingestion pipeline | 🟡 PR-13/13b/c/d/e/e.1 + PR-14 + PR-15a shipped· **PR-15b/16/17/18/19/20 ακόμα stubs** |
| 4 | Application/orchestration | ⏸ blocked στο Phase 3 |
| 5 | Bootstrap/interfaces/CI | ⏸ stub-only |
| 6 | Acceptance suite + families.md | ⏸ |

**Ποσοτικά**: 24.5K LOC Python, 8K LOC docs, 1424 unit tests + 12 acceptance + 1 documented xfail (`encounter_simple.alpha` — out-of-scope v3.0). Architecture invariants 3/5 πράσινα (import_graph + trig).

---

## Τι πάει πραγματικά καλά

1. **Engineering maturity εξαιρετικού επιπέδου**. Το `lessons-learned.md` και το `plan-deviations.md` είναι ζωντανά και σοβαρά — όχι ceremony. Δεν υπάρχει ένα silent deviation. Π.χ. το PR-13e abort στο GREEN-tests phase με smart-givens replacement ήταν root-cause-thinking, όχι patch.
2. **Τα architecture invariants είναι ζωντανά από το Phase 1** (PR-04b), όχι στο τέλος. Με synthetic regression tests (φυτεύεις violation, ο guard το πιάνει) — αυτό είναι false-positive immunity που σπάνια βλέπεις σε prototype repo.
3. **Module-import-time invariants** σε critical points (`_validate_disjoint_sets()` στο `scoped_quantity_builder.py`) — drift κόβεται την ώρα του import, όχι σε runtime.
4. **TDD discipline + 100% coverage** σε όλα τα Phase 1/2 modules. Το LOC ratio είναι ~1.6× την εκτίμηση, που είναι αποδεκτό για heavy-docstring code.
5. **PathDAG / matcher contract** ταξινομήθηκε καθαρά ως producer-only για v3.0· ο matcher implementer (v3.x) κληρονομεί ένα fully-tested, frozen contract με `explicit_inputs/implied_inputs` split και `paths_saturated` flag.
6. **Smart-givens preloading** (`givens_preloader.py`) είναι το πιο ώριμο κομμάτι — η μίνι-DSL με `_Tokenizer` + recursive descent είναι καθαρή και επεκτάσιμη. Το `InvariantViolation` σε άγνωστο σύμβολο είναι σωστή στρατηγική (loud failure).

---

## Risks & friction points

### 1. Process drift — milestone files ακόμα `status: pending`

Το ίδιο το plan (§0 «Open process items») το flag-άρει:
- `M2-single-body-acceptance.md` → `pending` ενώ το M2 έκλεισε λειτουργικά
- `M3-inclined-energy.md` → `pending` αλλά λειτουργικά closed (12/13 PASS)
- `phase-2-physics-domain.md` retro → `pending` ενώ Phase 2 πέρασε

Αυτό είναι "social contract — όχι enforced", αλλά αν δεν κλείσουν πριν τελειώσει το Phase 3, η calibration δεδομένων χάνεται. Το plan λέει «30-min pass» — είναι real cost τώρα, debt αργότερα.

### 2. Stale stubs με wrong defaults

- `bootstrap/settings.py` ακόμα γράφει `llm_provider: str = "openai"` και `llm_model: str = "gpt-4o"`. Όμως PR-04 άλλαξε ρητά σε Anthropic-first με `claude-opus-4-7` και αυτό είναι documented στο `plan-deviations.md`. Ο επόμενος implementer του PR-21 πρέπει να ξέρει ότι **πρέπει να αγνοήσει το stub docstring**.
- `generate_paths_from_statement.py` docstring στη γραμμή 39-41 ακόμα αναφέρει `max_queue_size` — αυτό dropped στο PR-13c. Stale ref στο stub.
- `bootstrap/container.py` docstring αναφέρει `max_paths=50, max_queue_size=10_000` — αλλά το πραγματικό default (PR-13b) είναι `max_paths=400` χωρίς queue_size.

**Σύσταση**: refresh pass στα stub docstrings πριν κάποιος implementer τα διαβάσει ως spec.

### 3. Ingestion chain blocking

Από `PR-15b → PR-20` υπάρχει serial dependency. Αυτή τη στιγμή 7 v3.0 PRs μένουν, και αυτά είναι το lion's share του scope μέχρι το M4. Συγκεκριμένα:
- `mappers.py` (PR-16) είναι 61 lines docstring — **κρίσιμο** για το InteractionSpec→RelationSpec conversion και collision drop
- `ingest_statement.py` (PR-19) — 68 lines docstring — orchestrator του two-step LLM
- `correction_store.py` physics wrapper — 149 lines docstring με αρκετή ψυχή να γραφεί

Ο critical path εδώ δεν parallelizes — `PR-15b → PR-19 → PR-20` είναι hard chain. **Πιθανός schedule risk**: αν το PR-19 πάρει >1.5× την εκτίμηση (πιθανό λόγω RQ-16 retry escalation), το M4 (live ingestion) μπορεί να κουνηθεί.

### 4. Schema versioning churn

PathTree JSON: v1 → v2 (PR-13c) → v3 (PR-13e). Cascade migration υπάρχει αλλά κάθε νέα version σημαίνει re-serialization fixtures. Προς το παρόν OK — αλλά αν προστεθεί **ακόμα μια** schema bump πριν το M7, αξίζει να σκεφτεί κανείς αν πρέπει να γίνει freeze ή να ξανασχεδιαστεί το schema as `$defs`-based.

### 5. ARCHITECTURE.md monolith

5088 γραμμές authoritative spec. Το plan λέει «διάβασε μόνο τα anchors» — ωραία ιδέα αλλά η maintenance cost είναι πραγματικός. Ήδη βλέπω drift εντοπισμένο σε retros (π.χ. §3186 `SOLVER_MODULES` λίστα stale). Σε κάποιο σημείο μπορεί να αξίζει split σε ενότητες ή index σε ξεχωριστό αρχείο.

### 6. Greek bootstrap keyword map ακόμα στο low end

`_BOOTSTRAP_KEYWORD_TAGS` έχει ~22 entries (target 20-30 για bootstrap, 50-80 με SME pass). Αυτό είναι documented deferred per DF-2, αλλά αξίζει να θυμηθεί κανείς ότι ο matcher cycle (v3.x) θα στενεύει χωρίς πλούσιο vocabulary — ίσως αξίζει pre-seed από τα live ingestions του M4 ως ad-hoc harvesting.

---

## Συστάσεις

**Άμεσα (πριν προχωρήσει το PR-15b)**:
1. Refresh τα milestone/retro files (M2, M3, Phase 2) — 30 λεπτά work, παρέχει calibration data
2. Update `bootstrap/settings.py` και `bootstrap/container.py` docstrings ώστε να αντανακλούν Anthropic-first + PR-13b/c/e defaults
3. Καθάρισε το stale `max_queue_size` reference στο `generate_paths_from_statement.py` docstring

**Στρατηγικά (πριν το M4)**:
4. Σκέψου να γράψεις PR-17 (correction_store wrapper) **παράλληλα** με PR-15b — δεν εξαρτώνται μεταξύ τους και αυτό μειώνει το critical path κατά 1 PR
5. Όταν γραφτεί το PR-19, ενεργοποίησε `LIVE_MODE_ACTIVE=true` στο GitHub workflow ώστε το weekly live regression να ξεκινήσει να συσσωρεύει spot-checks

**Long-term**:
6. Κάποια στιγμή μετά το M5, αξίζει spot-check για ARCHITECTURE.md split — 5K lines θα γίνουν 6K μέχρι το v3.x recognizer/matcher
7. Sketch το PR-25b (Greek families.md) **στο τέλος του v3.0** ακόμα και αν deferred — ώστε ο v3.x implementer να μη ξεκινήσει με ψυχικό "blank page"

---

## Τελικό verdict

Το prototype_v3 είναι **ώριμο, καλά τεκμηριωμένο rebuild** με σαφή engineering discipline. Τα strengths είναι structural (TDD, invariants, deviation log) και αυτά πληρώνουν τόκο μακροπρόθεσμα. Τα risks είναι κυρίως **process drift** (milestone files) και **ingestion chain serialization** — όχι αρχιτεκτονικά. Με τον τρέχοντα ρυθμό και την discipline, το v3.0 ship είναι εφικτό· κερδισμένο έδαφος αν κλείσουν τα παλιά milestones πριν προχωρήσει το PR-15b.

---

## Παράρτημα A — Inventory shipped vs pending

### Shipped (production code, fully tested)

| PR | Module | LOC |
|---|---|---|
| PR-00 | tooling (`pyproject.toml`, `.ruff.toml`, `.pre-commit-config.yaml`) | ~190 |
| PR-01 | `shared_kernel/domain` (QuantityRef, RuleVariant, SolverState, exceptions, numeric, value_object) | 470 |
| PR-02 | `path_discovery/domain` (Path, PathStep, PathTree, PathDAG, path_tree_io) | 242 |
| PR-03 | `path_discovery/engines/numerical_bfs` (discovery_engine, cycle_detection, path_tree_builder) | 274 |
| PR-04 | `llm_core` (LLMAdapter, AnthropicAdapter, generic correction_store) | 343 |
| PR-04b | `tests/architecture/test_import_graph.py` (3 guards + synthetic regression) | 391 |
| PR-05 | `physics/domain/parsed_exercise.py` (Pydantic models + Stage 2/3 validators) | 868 |
| PR-06 | `physics/domain/{quantities,_trig,scenario}` + trig CI guard | 286 + 64 |
| PR-07 | `physics/domain/{core_laws,events,derived_shortcuts}` | 561 + 116 + 39 |
| PR-08 | `physics/domain/{dynamics_laws,structural_laws}` | 697 + 257 |
| PR-09 + 09b | `physics/domain/inclined_plane_laws` + shared compute_fn_factories | 864 |
| PR-10 | `physics/domain/energy_laws.py` | 737 |
| PR-11 | `physics/domain/{encounter_rules,interaction_rules,linking_laws}` | 155 + 440 + 56 |
| PR-12 | `physics/domain/skill_rules.py` (`rules_for_body`, `all_rules_for_exercise`) | 592 |
| PR-13 | `physics/ingestion/engine/regime_rule_registry.py` (TAG_RULE_EFFECTS, DF-2 keywords) | 357 |
| PR-13b | BFS calibration: `max_paths=400` | ~10 |
| PR-13c | Eager BFS dedup + PathDAG | ~600 |
| PR-13d | Goal-relevance pruning | ~30 |
| PR-13e + 13e.1 | Smart-givens preloading + level-Β evaluator | ~487 |
| PR-14 | `physics/ingestion/engine/scoped_quantity_builder.py` (three-tier canonicalization) | 396 |
| PR-15a | `physics/ingestion/engine/prompt_builder.py` (SYSTEM_PROMPT 3203 tokens + 3 examples + builders) | 355 |

### Pending (still docstring-only stubs)

| PR | Module | Current state |
|---|---|---|
| PR-15b | `prompt_builder.py` extension — 6 examples + RQ-15/16 templates | merged into 15a file but examples 4-9 not written |
| PR-16 | `mappers.py`, `response_parser.py` | 61-line + 27-line docstrings |
| PR-17 | `physics/ingestion/correction_store.py` | 149-line docstring |
| PR-18 | `path_discovery/application/use_cases/generate_path_trees.py` | 75-line docstring |
| PR-19 | `physics/ingestion/application/use_cases/ingest_statement.py` | 68-line docstring |
| PR-20 | `generate_paths_from_{,live_}statement.py` orchestrators | 116 + 126-line docstrings |
| PR-21 | `bootstrap/{settings,container}.py` (Anthropic defaults) | stale OpenAI-first docstrings |
| PR-22 | `interfaces/cli/*` + `interfaces/streamlit/app.py` | 1-line stubs |
| PR-23 | `tests/architecture/` final 3 guards + `scripts/validate_fixtures.py` | not started |
| PR-24 | full acceptance test suite | partial (12 fixtures pass with hand-built ParsedExercise) |
| PR-25a | `families.md` skeleton + structural CI gate | not started |
| PR-25b | DEFERRED to v3.x (matcher cycle) | — |

### Process artifacts

| File | Status |
|---|---|
| `reviews/milestones/M1-solver-alive.md` | ✅ complete (2026-04-30) |
| `reviews/milestones/M2-single-body-acceptance.md` | ⏳ pending (functionally closed) |
| `reviews/milestones/M3-inclined-energy.md` | ⏳ pending (functionally closed at 12/13) |
| `reviews/milestones/M4-live-ingestion.md` | ⏸ pending (blocked on PR-19) |
| `reviews/milestones/M5..M7` | ⏸ pending |
| `reviews/retrospectives/phase-1-foundation.md` | ✅ complete |
| `reviews/retrospectives/phase-2-physics-domain.md` | ⏳ pending |
| `reviews/retrospectives/phase-6-acceptance.md` | ⏸ pending |
| `reviews/lessons-learned.md` | 🟢 23 entries — actively maintained |
| `plan-deviations.md` | 🟢 24 entries — every deviation documented |
