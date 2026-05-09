# Migration & risks

> Companion to `IMPLEMENTATION_PLAN.md`, `PR_DETAILS.md`, `TESTING_AND_CI.md`. Catalogues every v2 → v3 delta, classifies what to port verbatim / rewrite / discard, lists breaking changes, and tracks risks with concrete mitigations.

> Source of truth: `prototype_v3/ARCHITECTURE.md` §"v2 Reference Notes" (lines 3211+) and the per-module sections of the same document.

---

## 0. Table of contents

1. Mental model: why v3 is a rewrite, not a patch
2. Package & import-path delta table
3. Module-level migration matrix (port / rewrite / discard)
4. Breaking changes catalogue
5. v2 features explicitly NOT migrated (with rationales)
6. Risk register
7. Deferred items (forward-compat hooks already in v3)
8. Migration sequencing — why the PR order works

---

## 1. Mental model: why v3 is a rewrite, not a patch

`prototype_v3` is a skeleton, not a fork. The 108 stub files plus 4520-line `ARCHITECTURE.md` define the shape; v2 is reference material.

Six structural shifts make patching v2 the wrong strategy:

| # | Shift | Why patch fails |
|---|---|---|
| 1 | BFS engine sees only `SolverState` + `QuantityRef`, never `ParsedExercise` | v2 BFS imports physics families and does in-loop family filtering; the data flow is fused. Subject-agnosticism requires re-architecting the call graph, not adding a flag. |
| 2 | Rule families gate per-segment (`segment_regimes[i].tags` → `TAG_RULE_EFFECTS`) | v2 `resolve_rule_families_from_segments()` applies excludes globally; the bug is documented in v2's source. The fix changes the function's contract, not its body. |
| 3 | One statement → `list[GoalSpec]` → `dict[goal_id, PathTree]` | v2 has a single goal per exercise; multi-goal architecture changes types up the stack from `ParsedExercise` to the application DTO. |
| 4 | Three new rule modules (`inclined_plane_laws.py`, `energy_laws.py`, `interaction_rules.py`) | These don't exist in v2. ~2 K LOC of new code regardless of strategy. |
| 5 | Two-step LLM (CoT + structured) with corrections at Step 1, retry feedback at Step 2 | v2 is single-shot. Insert points and DTOs differ; the orchestrator is new code. |
| 6 | `\|` separator in `QuantityRef.render()` instead of `_` | Every persisted artifact (corrections, fixtures, golden files) using v2's render format is unreadable to v3 parsers. Auto-migration is possible but not worth it for a small dataset. |

**Consequence for migration approach**: implementers may *read* v2 freely (and they should — it's the operational reference for compute formulas, edge-case handling, and trig conventions), but no v2 file is moved into v3 by `git mv`. Every file is either re-keyed by hand into the v3 layout, ported verbatim into the corresponding v3 path, or left behind.

---

## 2. Package & import-path delta table

Top-level package structure. v2's monolithic ingestion + student stack splits into three packages in v3, with a clean `subject_modules/physics/` boundary.

| v2 path | v3 path | Status | PR |
|---|---|---|---|
| `prototype_v2.shared_kernel.domain.quantity_ref` | `prototype_v3.shared_kernel.domain.quantity_ref` | **Rewrite** (new `\|` separator + `from_render`) | PR-01 |
| `prototype_v2.shared_kernel.domain.rule_models` | `prototype_v3.shared_kernel.domain.rule_variant` | **Rewrite** (added `tags`, stable variant_id) | PR-01 |
| `prototype_v2.shared_kernel.domain.state` | `prototype_v3.shared_kernel.domain.solver_state` | **Rewrite** (added `merge`, immutable) | PR-01 |
| `prototype_v2.shared_kernel.domain.relation_spec` | `prototype_v3.shared_kernel.domain.relation_spec` | **Port** (interface unchanged) | PR-01 |
| `prototype_v2.shared_kernel.contracts.*` | (removed) | **Discard** (contracts folded into `llm_core/` Protocol classes) | — |
| `prototype_v2.subject_modules.physics.domain.quantity_ref` | (moved to `shared_kernel/domain/`) | **Move** | PR-01 |
| `prototype_v2.subject_modules.physics.domain.relation_spec` | (moved to `shared_kernel/domain/`) | **Move** | PR-01 |
| `prototype_v2.subject_modules.physics.domain.state` | (moved to `shared_kernel/domain/solver_state.py`) | **Move** | PR-01 |
| `prototype_v2.subject_modules.physics.domain.rule_models` | (moved to `shared_kernel/domain/rule_variant.py`) | **Move** | PR-01 |
| `prototype_v2.subject_modules.physics.domain.checkpoint_constraints` | (removed) | **Discard** (constraints follow from events in v3) | — |
| `prototype_v2.subject_modules.physics.domain.core_laws` | `prototype_v3.subject_modules.physics.domain.core_laws` | **Rewrite** (parametric phase ids, B4 family separation) | PR-07 |
| `prototype_v2.subject_modules.physics.domain.dynamics_laws` | `prototype_v3.subject_modules.physics.domain.dynamics_laws` | **Rewrite** (RQ-4 flat fy_force_sum + fy_equilibrium, motion-direction friction tags) | PR-08 |
| `prototype_v2.subject_modules.physics.domain.derived_shortcuts` | `prototype_v3.subject_modules.physics.domain.derived_shortcuts` | **Rewrite** (forward-only `vm`, signed inverses removed except at launch/impact) | PR-07 |
| `prototype_v2.subject_modules.physics.domain.encounter_rules` | `prototype_v3.subject_modules.physics.domain.encounter_rules` | **Rewrite** (cleanly split from `linking_laws`, see PR-11) | PR-11 |
| `prototype_v2.subject_modules.physics.domain.linking_laws` | `prototype_v3.subject_modules.physics.domain.linking_laws` | **Reserved** (file exists, body deferred — see §7) | PR-11 |
| (no v2 file) | `prototype_v3.subject_modules.physics.domain.inclined_plane_laws` | **New** | PR-09 |
| (no v2 file) | `prototype_v3.subject_modules.physics.domain.energy_laws` | **New** | PR-10 |
| (no v2 file) | `prototype_v3.subject_modules.physics.domain.interaction_rules` | **New** | PR-11 |
| (no v2 file) | `prototype_v3.subject_modules.physics.domain.events` | **New** (only `APEX`, `GROUND_IMPACT`, `SAME_LEVEL`) | PR-07 |
| (no v2 file) | `prototype_v3.subject_modules.physics.domain.parsed_exercise` | **New** (Pydantic models + Stage 1/2 validators) | PR-05 |
| `prototype_v2.subject_modules.physics.domain.skill_rules` | `prototype_v3.subject_modules.physics.domain.skill_rules` | **Rewrite** (lines 428–454 dead-code dropped per RQ-13; subject-agnostic dispatch) | PR-12 |
| `prototype_v2.subject_modules.physics.domain.structural_laws` | `prototype_v3.subject_modules.physics.domain.structural_laws` | **Rewrite** (renamed families: `structural.x_composition`, `structural.y_composition`, `structural.segment_composition`) | PR-08 |
| `prototype_v2.subject_modules.physics.domain.scenario` | `prototype_v3.subject_modules.physics.domain.scenario` | **Reserved** (organizational only, removed from teacher hot path; `PhaseIndex` removed) | — |
| `prototype_v2.subject_modules.physics.domain.policies` | `prototype_v3.subject_modules.physics.domain.policies` | **Port** (with v3-specific tag values) | PR-06 |
| `prototype_v2.subject_modules.physics.domain.quantities` | `prototype_v3.subject_modules.physics.domain.quantities` | **Port** (helpers, with `_trig` extraction) | PR-06 |
| (no v2 file) | `prototype_v3.subject_modules.physics.domain._trig` | **New** (degrees-at-boundary helpers) | PR-06 |
| `prototype_v2.subject_modules.physics.engine.*` | `prototype_v3.subject_modules.physics.engine.*` | **Reserved** (student-side, out of scope) | — |
| `prototype_v2.llm_ingestion.engine.regime_rule_registry` | `prototype_v3.subject_modules.physics.ingestion.engine.regime_rule_registry` | **Rewrite** (per-segment resolution, KNOWN_REGIME_TAGS, TAG_RULE_EFFECTS, DF-2 bootstrap) | PR-13 |
| `prototype_v2.llm_ingestion.engine.scoped_quantity_builder` | `prototype_v3.subject_modules.physics.ingestion.engine.scoped_quantity_builder` | **Rewrite** (three-tier canonicalization: CANONICAL_SET / SAFE_ALIASES / AMBIGUOUS_FORBIDDEN, scope binding) | PR-14 |
| `prototype_v2.llm_ingestion.engine.prompt_builder` | `prototype_v3.subject_modules.physics.ingestion.engine.prompt_builder` | **Rewrite** (two-step CoT+structured, multi-goal, RQ-15 corrections at Step 1, RQ-16 retry tiers) | PR-15a (core+3 examples) / PR-15b (6 more examples + full feedback templates) |
| `prototype_v2.llm_ingestion.engine.mappers` | `prototype_v3.subject_modules.physics.ingestion.engine.mappers` | **Rewrite** (InteractionSpec → RelationSpec, collision silent-drop per OQ-2) | PR-16 |
| `prototype_v2.llm_ingestion.engine.response_parser` | `prototype_v3.subject_modules.physics.ingestion.engine.response_parser` | **Port** (LLM JSON envelope → Pydantic, malformed recovery) | PR-16 |
| `prototype_v2.llm_ingestion.correction_store` | `prototype_v3.subject_modules.physics.ingestion.correction_store` | **Rewrite** (standalone; `corrections.json` starts empty). PR-C2 (Decision 0.D Option b) collapsed the planned llm_core/wrapper split — the wrapper was always standalone. | PR-17 + PR-C2 |
| (no v2 module) | `prototype_v3.llm_core.{llm_adapter,openai_adapter,anthropic_adapter}` | **New** (subject-agnostic LLM infra). The originally-planned `llm_core.correction_store` was deleted in PR-C2. | PR-04 |
| `prototype_v2.tests.path_discovery.discovery_engine` | `prototype_v3.path_discovery.engines.numerical_bfs.discovery_engine` | **Rewrite** (subject-agnostic signature, no in-loop family filter, lazy dedup) | PR-03 |
| `prototype_v2.tests.path_discovery.cycle_detection` | `prototype_v3.path_discovery.engines.numerical_bfs.cycle_detection` | **Port** (algorithmic core unchanged) | PR-03 |
| `prototype_v2.tests.path_discovery.path_tree_builder` | `prototype_v3.path_discovery.engines.numerical_bfs.path_tree_builder` | **Port + adapt** (added `paths_saturated` propagation) | PR-03 |
| `prototype_v2.path_discovery.domain.{path,path_step,path_tree}` (or wherever they live in v2) | `prototype_v3.path_discovery.domain.{path,path_step,path_tree}` | **Port** (with v3 additions: `PathStep.tags`, `PathTree.paths_saturated`) | PR-02 |
| `prototype_v2.student_input_parser.*` | (not in v3) | **Discard** (out of scope for v3.0) | — |
| `prototype_v2.submission_evaluation.*` | (not in v3) | **Discard** (out of scope for v3.0) | — |
| `prototype_v2.interfaces.cli.*` | `prototype_v3.interfaces.cli.*` | **Rewrite** (multi-goal aware, `--diagnostic-report` flag) | PR-22 |
| `prototype_v2.interfaces.streamlit.app` | `prototype_v3.interfaces.streamlit.app` | **Rewrite** (multi-goal UI, per-goal tree expansion) | PR-22 |
| `prototype_v2.exercise.fixtures.*` | `prototype_v3.tests.fixtures.acceptance.*` | **Replaced** (8 v3 fixtures already authored; v2 fixtures discarded) | (already shipped) |

---

## 3. Module-level migration matrix

Three categories per file: **Port verbatim**, **Rewrite (using v2 as reference)**, **Discard**. The list below is exhaustive within `physics/domain/` and for the v2 modules whose fate is non-obvious — the table in §2 covers the rest.

### 3.1 Port verbatim (small, safe, isomorphic)

These v2 files map to v3 files of the same name with no semantic change. The implementer reads the v2 file, copies it into the v3 path, updates imports, and runs tests. **<200 LOC delta total across all of them.**

- `physics/domain/policies.py` — tag-set helpers; v3 tag values change but the logic doesn't.
- `physics/domain/quantities.py` — symbol formatting, axis/component helpers (sans the trig functions which extract to `_trig.py`).
- `path_discovery/domain/path.py`, `path_step.py`, `path_tree.py` — Path / PathStep dataclasses; v3 adds `tags` to PathStep and `paths_saturated` to PathTree but keeps everything else.
- `path_discovery/engines/numerical_bfs/cycle_detection.py` — fingerprint hashing for visited-state pruning.
- `physics/ingestion/engine/response_parser.py` — JSON envelope parser, code-fence stripping, recovery from malformed model output.

### 3.2 Rewrite using v2 as reference (most physics generators)

The implementer's workflow on these:
1. Open the v2 file and the corresponding v3 stub side by side.
2. Identify which v2 helpers are still needed (most compute formulas survive — physics formulas don't change between architecture iterations).
3. Re-key into the v3 RuleVariant/QuantityRef shape: phase ids parametric not hardcoded, `\|`-separated `QuantityRef.render()`, `input_names`/`needs` matched, `tags` populated, family names updated where the v3 catalogue differs.
4. Drop any in-file family-filtering or globally-excluded-shortcut logic — those concerns moved to `regime_rule_registry.py` per RQ-2.

Files in this category:
- `physics/domain/core_laws.py` — kinematic primitives. v2's hardcoded `"p0"` / `"p1"` becomes parametric `phase_a`, `phase_b`. The 6-variant decomposition pattern (1 forward + 5 inverses per equation) survives verbatim. **B4 split**: v2 lumped const-accel and uniform under one family; v3 separates `kinematics.const_accel` and `kinematics.uniform`.
- `physics/domain/dynamics_laws.py` — flat-frame Newton's 2nd law. v2's `flat.newton_y` is **deleted** — RQ-4 replaces it with two named families (`flat.fy_force_sum` and `flat.fy_equilibrium`) so the BFS doesn't have to disambiguate "0 = ΣFy" from "ma_y = ΣFy" at variant-fingerprint time. Friction variants gain motion-direction tags (`moving_right` / `moving_left` / `stopped`).
- `physics/domain/derived_shortcuts.py` — `vm = sqrt(vx² + vy²)` and friends. **Forward-only**: v2's signed-inverse variants (`vx = ±sqrt(vm² - vy²)`) are gone except at the two contexts where the sign is unambiguous (launch decomposition with stated direction, GROUND_IMPACT fallback with downward `vy`).
- `physics/domain/structural_laws.py` — composition rules. Family renames: v2 `structural.x_composition_dx_to_dx_dx` etc. compress to clean `structural.x_composition` / `structural.y_composition` / `structural.segment_composition`. The math is identical; the variant_id surface area shrinks.
- `physics/domain/encounter_rules.py` — cross-body kinematics. v2 mixed encounter and contact-force rules; v3 splits encounter (kinematic, this file) from interaction (force-side, `interaction_rules.py`). Encounter-specific rules: `same_x`, `same_y`, `same_dt` cross-body relations consumed via `RelationSpec`.
- `physics/ingestion/engine/regime_rule_registry.py` — the per-segment resolver. v2 has `resolve_rule_families_from_segments()` that applies global excludes (a known bug, documented in v2's source). v3 has `resolve_segment_rule_families()` that returns `dict[segment_idx, set[family_id]]`. Same conceptual job, different signature. The KNOWN_REGIME_TAGS catalogue and TAG_RULE_EFFECTS table replace v2's regex-and-lookup scattered across multiple files.
- `physics/ingestion/engine/scoped_quantity_builder.py` — symbol → `QuantityRef` canonicalization. v2's two-tier (canonical + alias) becomes three-tier (CANONICAL_SET / SAFE_ALIASES / AMBIGUOUS_FORBIDDEN), with the third tier raising at Stage 2 instead of silently picking a canonical form (C5 resolution).
- `physics/ingestion/engine/prompt_builder.py` — full rewrite. v2 is single-shot; v3 is two-step (CoT then structured), with RQ-15 corrections injection at Step 1 and RQ-16 three-tier retry escalation at Step 2 → Step 1 → final-fail.
- `physics/ingestion/engine/mappers.py` — `InteractionSpec` → `RelationSpec`. v2 had encounter and contact mappers; v3 adds same_phi (with Stage 2 invariant), inclined-plane interactions (cross-body normal forces on slope), and the **collision silent-drop** behavior with `collision_out_of_scope_v3` warning.
- `physics/ingestion/correction_store.py` — standalone (canonical correction store v3.0; PR-C2 deleted the planned llm_core generic that this was supposed to wrap). Adds physics-specific lookup-key shaping (`(statement_normalized, regime_tags, phase_counts, phase_events)`) and the auto-harvest hook. **`corrections.json` starts empty** — no v2 entries are migrated.
- `path_discovery/engines/numerical_bfs/discovery_engine.py` — the BFS itself. v2 has subject-aware in-loop filtering; v3 takes a frozen `tuple[RuleVariant, ...]` and applies no domain filter. Lazy dedup (compute fingerprints only on candidate states that survived feasibility checks) is new.
- `path_discovery/application/use_cases/generate_path_trees.py` — multi-goal orchestrator. v2 returns a single tree; v3 returns `dict[goal_id, PathTree]` from one BFS per goal sharing the rule list and base state.
- `interfaces/cli/generate_path_trees.py` and `interfaces/streamlit/app.py` — adapt to multi-goal output, add `--diagnostic-report` for Stage 4 gap reports.
- `interfaces/cli/ingest_statement.py` — wraps `ingest_statement` use case; new flag for `--allow-live` and live-LLM mode.

### 3.3 Discard outright

| v2 path | Reason to discard | Reference |
|---|---|---|
| `physics/domain/checkpoint_constraints.py` (596 LOC) | v3 events provide the same closure conditions parametrically; constraint-per-checkpoint is replaced by a small set of event handlers in `events.py` | ARCHITECTURE.md §"Why no `checkpoint_constraints.py`" |
| `physics/domain/scenario.py` SCENARIOS dict and `scenario_id` lookups | The whole scenario-classification approach is removed; LLM describes the exercise directly into ParsedExercise | RQ-1, RQ-14 |
| `student_input_parser/` | Out of scope for v3.0 | OD-3 |
| `submission_evaluation/` | Out of scope for v3.0 | OD-3 |
| `physics/domain/skill_rules.py` lines 428–454 | Unreachable (after `return` on line 427) | RQ-13 |
| v2 `corrections.json` content | Coupled to `scenario_id` lookup keys and ambiguous symbol normalisation that no longer exists; v3 store starts empty and auto-harvests | RQ-1, RQ-13, OQ-5 |
| v2 `exercise/fixtures/*` | Replaced by 8 v3 acceptance fixtures already authored | (n/a) |
| `shared_kernel/contracts/*` | Folded into `llm_core/` Protocol classes; v3 doesn't carry contracts as a separate package | (n/a) |
| `physics/domain/rule_models.py::v2_rule_model_legacy` (if present) | Per RQ-13, v2 has dead code that should not be ported | RQ-13 |
| Any v2 logic that emits `rough_surface.constraint_normal_horizontal`, `rough_surface.constraint_horizontal_net_force`, `energy.gravity_conservation` | These are v2 shortcut families that are explicit `must_not_contain` in every flat fixture | All flat fixtures' `expected_paths.json` |
| v2 `PhysicsEvent.HORIZ_LAUNCH`, `PhysicsEvent.FREE_FALL_DROP` | Initial conditions go to `ParsedExercise.known` directly; events are reserved for closure conditions only | ARCHITECTURE.md §"Why HORIZ_LAUNCH and FREE_FALL_DROP are not in PhysicsEvent" |
| v2 `PhaseIndex` validator class | v3 phase ids are bare strings (`"apex_1"`, `"impact_2"`) — no wrapper | ARCHITECTURE.md §"Why phases are strings, not PhaseIndex objects" |
| v2 `projectile_launch_pair_laws` named function with hardcoded `"p0"` | Replaced by parametric `projectile_launch_decomposition_rules(launch_phase, body)` called from `all_physics_rules` | ARCHITECTURE.md §"Why projectile_launch_pair_laws no longer exists" |
| v2 `resolve_rule_families_from_segments()` (the buggy global-exclude version) | Replaced by `resolve_segment_rule_families()` with per-segment scope | ARCHITECTURE.md §"Why resolve_rule_families_from_segments() is not written" |

---

## 4. Breaking changes catalogue

Anything that produces or consumes data flowing across a process boundary (file, network, persisted artifact, public API) and whose format differs between v2 and v3.

### 4.1 `QuantityRef.render()` separator

**Before** (v2): `vx_p0_b1`, `dx_p0_p1_b1`, `m_b1`, `g`.
**After** (v3): `vx|launch_0|b1`, `dx|launch_0|impact_2|b1`, `m|b1`, `g`.

Why pipe: v3 phase ids are semantic (`launch_0`, `apex_1`, `impact_2`, `peak_1`) rather than positional (`p0`, `p1`). Underscore as separator collides with phase ids that contain underscores — `vx_apex_1_b1` is ambiguous (phase `apex` body 1 underscore 1, or phase `apex_1` body 1?). Pipe is unambiguous and rare in physics symbols.

`QuantityRef.from_render()` is the new constructor that accepts the pipe form and reconstructs the dataclass. Required for path_tree JSON load (PR-02).

**Migration impact**: every v2 persisted file (corrections, golden trees, debug dumps) is v3-illegible. Acceptable cost: v2 store is small, v3 store is empty at launch.

### 4.2 `ParsedExercise` shape — `goal` → `goals: list[GoalSpec]`

**Before** (v2): `ParsedExercise.goal: GoalSpec` (single goal).
**After** (v3): `ParsedExercise.goals: list[GoalSpec]` with `goal_id` field on each.

Downstream effect: `generate_path_trees(...)` returns `dict[str, PathTree]` keyed by `goal_id`, not a single `PathTree`. Every consumer (CLI, Streamlit, application DTOs) must iterate.

A single-goal exercise (~80% of stock exercises) has `len(goals) == 1` and the keys is conventionally `"alpha"` or the literal goal-id string from the LLM extraction.

### 4.3 `compute_fn` kwargs convention

**Before** (v2): rule `compute_fn` could be a closure capturing the variant's `needs` indirectly; multi-body rules sometimes used positional args.
**After** (v3): every `compute_fn` accepts `**kwargs` whose keys are exactly the strings in `RuleVariant.input_names` (matching `len(needs)` 1:1, in the same order). Multi-body rules generated by `composite_system_newton_rules` are the single allowlist exception (`input_names=()`, kwargs receive the unpacked `bodies` dict).

CI guard: `tests/architecture/test_rule_kwargs_contract.py`.

### 4.4 `PathTree.paths_saturated`

New field. Already in v3's `PathTree` dataclass (line 463 of ARCHITECTURE.md). Requires path_tree JSON loaders to default to `False` when absent (backward-compat for any pre-saturation fixtures, not that any exist).

### 4.5 `events.py` event roster

Only `APEX`, `GROUND_IMPACT`, `SAME_LEVEL` exist in v3. v2's `HORIZ_LAUNCH`, `FREE_FALL_DROP`, and any others are removed. Any v2 LLM prompt that mentions these events is wrong for v3 — the v3 prompt is rewritten from scratch (PR-15a).

### 4.6 Family naming changes

A non-exhaustive list of family ID renames; the full catalogue is `physics/domain/families.md` (PR-25a skeleton in v3.0; PR-25b fills Greek content in v3.x). These all show up in fixture `must_contain` / `must_not_contain` lists, so the rename is enforced by fixture validation.

| v2 family | v3 family |
|---|---|
| `kinematics.const_accel` (lumped) | `kinematics.const_accel` + `kinematics.uniform` (split — B4) |
| `flat.newton_y` (lumped) | `flat.fy_force_sum` + `flat.fy_equilibrium` (split — RQ-4) |
| `structural.x_composition_dx_to_dx_dx` etc. | `structural.x_composition` (collapsed) |
| `structural.y_composition_dy_to_dy_dy` etc. | `structural.y_composition` (collapsed) |
| `structural.segment_composition_*` | `structural.segment_composition` (collapsed) |
| `rough_surface.constraint_normal_horizontal` | (removed — v3 forbids this shortcut) |
| `rough_surface.constraint_horizontal_net_force` | (removed) |
| `energy.gravity_conservation` | (removed — replaced by `energy.mechanical_conservation` per RQ-5) |

### 4.7 LLM prompt schema

Two-step (CoT then structured) entirely replaces single-step. Step 1 produces a CoT reasoning string; Step 2 produces structured JSON. Corrections inject at Step 1 (RQ-15). Validation feedback injects at Step 2, escalating to Step 1 on retry-2, escalating to "structural feedback" on retry-3 (RQ-16).

`OpenAIAdapter` exposes a single `complete()` method — multi-step orchestration lives in `ingest_statement.py`, not in the adapter.

### 4.8 `corrections.json` schema

New shape (one JSON file, atomic write):

```json
[
  {
    "lookup_key": "<sha256 of (statement_normalized, regime_tags, phase_counts, phase_events)>",
    "statement": "...",
    "wrong_extraction": {...},
    "correct_extraction": {...},
    "source": "auto_harvest" | "manual",
    "harvest_stage": "stage_2_cross_reference" | null,
    "created_at": "<ISO timestamp>"
  }
]
```

v2 corrections (whatever shape they had) do not migrate — v3 `corrections.json` ships **empty**. The auto-harvest hook repopulates it organically.

---

## 5. v2 features explicitly NOT migrated

These are listed in `IMPLEMENTATION_PLAN.md §"Out of scope"`; the rationale per item:

| Feature | Reason | Reference |
|---|---|---|
| `student_input_parser/` | v3.0 covers teacher-side path generation only. Student parsing is a separate user journey with its own architectural needs. | OD-3 |
| `submission_evaluation/` | Same as above — student-side only. | OD-3 |
| `math/` subject module | The architecture supports it (Guards 1 and 2 keep solver and llm_core subject-agnostic), but no math rules ship in v3.0. | (design goal #1, deferred) |
| `path_discovery/engines/symbolic/` (sympy fallback) | Stub for forward-compat. BFS reporting `paths_found == 0` plus a Stage 4 deadlock could in future trigger this; v3.0 just reports the deadlock. | ARCHITECTURE.md line 564 |
| `linking_laws.py` body | File exists for forward-compat (cross-frame reasoning, e.g. relating slope-frame and lab-frame at a transition phase). v3.0 has no exercise that needs it. | ARCHITECTURE.md (linking_laws section reserved) |
| Collision physics (any `InteractionSpec.type="collision"`) | Mapper drops silently; warning code surfaces; teacher UI shows "v3.0 cannot solve collision exercises". | OQ-2, CD-5 |
| Cross-frame N3 (Newton's 3rd law between bodies in different reference frames) | v3.0 only supports same-frame contact pairs. Out of scope. | (out-of-scope list) |
| `weak` outcome (Stage 3 middle ground) | Reserved in the enum for forward-compat but not produced by any v3.0 path. With explicit per-goal reachability, every goal is `ready` or `fallback`. | ARCHITECTURE.md §"Stage 3 → Outcome code list" |
| v2 `corrections.json` content migration | Per-entry hand translation cost > letting auto-harvest repopulate organically. | RQ-13, OQ-5 |
| Live-mode CI runs | Cost + flakiness from API latency. Live-mode is developer-local nightly; CI runs stub mode only. | TESTING_AND_CI.md §3.4 |
| v2 acceptance fixtures | Replaced by 8 v3 fixtures with multi-goal architecture and inclined/energy/multi-body coverage. | (already shipped) |

---

## 6. Risk register

Eight risks ranked by P(occurrence) × cost-if-it-occurs. Each has a mitigation (something done by a specific PR) and an early-warning signal (something CI or manual review catches before the risk materializes).

### R1 — Subject coupling regression in BFS (HIGH P, HIGH cost)

**Risk**: a future PR adds a "small physics-aware optimization" inside `path_discovery/engines/numerical_bfs/discovery_engine.py` (e.g. dedup by physics-known equivalence rather than fingerprint hash). This silently makes the math module impossible without cleanup.

**Mitigation**: `tests/architecture/test_import_graph.py` Guard 1 (PR-23). Any `from prototype_v3.subject_modules.physics` import inside `path_discovery/` fails CI immediately.

**Early warning**: Guard 1's failure message prints the offending import chain. Reviewer sees it before merge.

### R2 — `compute_fn` closure-capture late-binding bug (HIGH P, HIGH cost)

**Risk**: a multi-body rule generator does `for body in bodies: variants.append(RuleVariant(compute_fn=lambda **kw: kw[f"m_{body.id}"]))`. All variants close over the last `body` in the loop. Variants compute correctly individually but produce wrong results when two fire in the same path. Silent at unit-test level if only one variant per body is exercised at a time.

**Mitigation**: `tests/architecture/test_rule_kwargs_contract.py` (PR-23). The contract that `len(input_names) == len(needs)` and `input_names != ()` (except in the allowlist) forces the developer to think about the binding explicitly. The allowlist is curated and reviewed.

**Early warning**: every rule generator gets a unit test that calls the generator with a 2-body exercise and asserts variant_ids and `compute_fn` outputs are distinct (`tests/physics/domain/test_<module>.py`).

### R3 — Per-segment rule gating drift (MEDIUM P, HIGH cost)

**Risk**: a future PR adds a `KNOWN_REGIME_TAGS` entry but forgets to add the corresponding entry in `TAG_RULE_EFFECTS`. The tag exists, the LLM emits it, the resolver returns no families for it — silent under-application of physics. Or the inverse — a `TAG_RULE_EFFECTS` entry references a tag not in `KNOWN_REGIME_TAGS` and the registry rejects valid LLM output.

**Mitigation**: `regime_rule_registry.py` ships with a module-level invariant assertion that the two sets are exactly disjoint: every tag in `KNOWN_REGIME_TAGS` has an entry in `TAG_RULE_EFFECTS` and vice versa (PR-13). Runs at import time.

**Early warning**: import-time assertion failure on first BFS run. Plus `test_families_md.py` (PR-23) catches the case where TAG_RULE_EFFECTS references a family not in `families.md`.

### R4 — Multi-goal correction-store key collision (MEDIUM P, MEDIUM cost)

**Risk**: two exercises with the same statement but different goals share a `lookup_key` and the correction for one bleeds into the other.

**Mitigation**: `lookup_key` is `sha256(statement_normalized | regime_tags | phase_counts | phase_events)` per OD-4. Goals don't enter the key but they don't *change* corrections either — corrections fix structural Stage 2 issues (phase declaration, force indices, regime tags), all of which are at the `ParsedExercise` level not the per-goal level. Two goals on the same statement share a parsed exercise and therefore share corrections legitimately.

**Early warning**: `test_correction_store.py::test_multi_goal_share_correction` (PR-17 acceptance criteria).

### R5 — `paths_saturated` semantics misimplementation (MEDIUM P, MEDIUM cost)

**Risk**: BFS sets `paths_saturated=True` on `len(paths) == max_paths` even when the queue is empty (i.e. complete enumeration that happens to land exactly at the cap). Matcher then runs unnecessary off-tree fallbacks; not a correctness bug but a performance and UX regression.

**Mitigation**: PR-03 acceptance criterion explicitly tests both cases (line 466 of ARCHITECTURE.md): saturated iff `len(paths) == max_paths AND queue_non_empty_at_exit`. Tests in `test_discovery_engine.py` cover both edges.

**Early warning**: `multi_segment_friction.expected_paths.json` is the fixture most likely to hit the cap at default `max_paths=200`. If it starts asserting `paths_saturated=true` and produces wrong matcher behavior, this is the regression.

### R6 — System prompt drift (LOW P, HIGH cost when it occurs)

**Risk**: a "small clarification" edit to `prompt_builder.py` changes Step 2 LLM behavior such that the LLM now extracts a different (still-Stage-2-valid) `ParsedExercise` for one of the acceptance fixtures. Stub-mode CI stays green (the stub returns the canned fixture); live-mode regresses silently.

**Mitigation**: golden-file test of the system prompt (`tests/golden/system_prompt.txt` scaffolded in PR-15a, regenerated in PR-15b, both referenced from `test_prompt_builder.py`). Any prompt edit must update the golden file in the same PR — review forces the editor to confirm intent. Plus the weekly scheduled live-mode workflow (`.github/workflows/live-mode-weekly.yml`) runs against real LLM and auto-logs results to `reviews/spot-checks/` for early drift detection.

**Early warning**: live-mode nightly run (manual, see TESTING_AND_CI §3.4). Failure on a previously-passing fixture is a high-priority signal.

### R7 — Inclined-plane sign-convention inconsistency (LOW P, MEDIUM cost)

**Risk**: `inclined_plane_laws.py` (PR-09) is **new code with no v2 reference**. Sign conventions for `gs` (gravity along slope, positive down-slope), `gn` (gravity normal to slope, positive into slope), and the friction force direction (depends on motion direction, may flip mid-segment) have no precedent. Easy to land an off-by-sign that passes for `phi=30°` and breaks at `phi=60°` because `sin/cos` are different.

**Mitigation**: PR-09 ships with hand-computed reference values in `test_inclined_plane_laws.py` for `phi ∈ {15°, 30°, 45°, 60°, 75°}` on every variant. The `inclined_smooth` and `inclined_rough_up` fixtures use 30° and 45° respectively, exercising both regimes.

**Early warning**: `expected_goal_value` mismatch in `inclined_smooth` or `inclined_rough_up`. The fixture provides a numerical pin (with sign).

### R8 — Acceptance fixture obsolescence (LOW P, MEDIUM cost)

**Risk**: the LLM model behind `OpenAIAdapter` is upgraded by the provider; the new model produces a slightly different `ParsedExercise` for one of the 8 fixtures (still correct physics, different phase naming or regime-tag wording). Live mode regresses, fixtures appear "wrong" but actually the model improved.

**Mitigation**: fixtures contain the *expected* `parsed_exercise.json`, which is the contract. If the LLM produces a different valid form, the fixture is updated (this is normal maintenance, not a code bug). Stub mode is unaffected — the stub returns whatever the fixture says, and the solver still works on it.

**Early warning**: live-mode failure that doesn't reproduce in stub mode is the signature.

---

## 7. Deferred items (forward-compat hooks already in v3)

These are stubs or reserved fields that exist in v3.0 but are not implemented. They are listed so that future implementers know where to plug in without breaking the architecture.

| Hook | Where | What happens in v3.0 | What needs to happen later |
|---|---|---|---|
| `path_discovery/engines/symbolic/` | folder, empty | (nothing) | Sympy-based solver invoked when BFS reports `paths_found == 0` and Stage 4 indicates an algebraic-substitution-resolvable deadlock |
| `linking_laws.py` body | file, docstring only | (nothing) | Cross-frame Newton's 3rd law for compound systems where bodies are in different reference frames at the same instant |
| `weak` Stage 3 outcome | enum value reserved | Never produced | Single-goal "warnings only" middle ground if v3.x ever re-introduces single-goal mode |
| `same_phi.phase_a/b/end_phase_a/b` fields on `RelationSpec` | dataclass fields exist with default `""` | Mapper normalizes to empty strings; encounter linking resolves at rule-generation time using each body's unique inclined segment | If compound inclined exercises enter scope (one body, two distinct inclines), promote these fields from "ignored" to "required" and rewrite the Stage 2 rule |
| `collision` `InteractionSpec.type` | accepted by Pydantic, dropped by mapper | Warning `collision_out_of_scope_v3`; outcome `needs_review` | Implement collision rule generators (cross-body momentum conservation, restitution coefficient, post-collision velocities) |
| Math subject module | `subject_modules/math/` does not exist | (nothing) | Drop in `subject_modules/math/domain/` mirroring physics; reuse `path_discovery/`, `llm_core/`, `shared_kernel/` unchanged. Guard 1 ensures this works. |
| Live-mode CI | `pytest -m live` works but is not in the workflow | Manual nightly | Add a scheduled GH Action with secret env var; track regressions in `LIVE_RUNS.md` |
| Mutation testing | not configured | (nothing) | `mutmut` against `physics/domain/` once the rule library stabilizes (post v3.1) |
| Property-based tests | not used | (nothing) | Hypothesis on `compute_fn` round-trips once unit-test coverage saturates |
| ScenarioDef teacher-UI tooling | `scenario.py` exists with reserved `tuple[str, ...]` phases shape | Organizational module, no teacher hot-path imports it (Guard 3) | Teacher UI work re-instantiates SCENARIOS dict with new entries (inclined, multi-body) when that work begins |

---

## 8. Migration sequencing — why the PR order works

The 25-PR sequence in `IMPLEMENTATION_PLAN.md` is not arbitrary. Three constraints determine it:

1. **Architecture invariants must be installable from PR-23 onward.** Earlier PRs land code that may temporarily violate Guard 3 (a teacher-hot-path module accidentally imports `scenario`); we don't want the import-graph guard rejecting work-in-progress. Hence Guards land **after** the modules they police, not before. Verifying retroactively is the right tradeoff: the cost is one PR's worth of cleanup if a violation is discovered, the benefit is not blocking incremental work.

2. **Rule generators (PR-07 … PR-12) ship before the LLM stack (PR-13 … PR-17).** Reason: the solver can be tested with handcrafted `ParsedExercise` JSON (the 8 fixtures provide them). The LLM stack cannot be tested without the solver — its purpose is to *produce* `ParsedExercise` objects, and verifying those means running them through the solver. Inverting the order means PR-13 ships dead code.

3. **Multi-goal application orchestration (PR-18) ships before the use-case wrappers (PR-19, PR-20).** PR-18 is the lowest-level orchestrator; PR-19 (`ingest_statement`) calls into it; PR-20 (`generate_paths_from_statement` / `generate_paths_from_live_statement`) calls into both. Standard inside-out construction.

A consequence: the **first end-to-end green run** happens at the end of **PR-20**. Up to that point, only handcrafted-fixture tests pass. PR-19's acceptance criterion includes "for each of the 8 fixtures, ingest_statement under StubLLMAdapter produces a `parsed_exercise.json` byte-equal to the fixture file" — that's the gate. If it doesn't pass, the LLM stack has a bug; if it does, PR-20 is mostly DTO plumbing and the path to PR-24 (full acceptance suite green) is a few short PRs.

The critical path through the dependency graph is **PR-01 → PR-07 → PR-08 → PR-09 → PR-10 → PR-12 → PR-19 → PR-20 → PR-22 → PR-24**. Anything off the critical path can be parallelized by multiple implementers; the milestones in `IMPLEMENTATION_PLAN.md §2` reflect this.

---

## 9. Final sanity-check questions for the reviewer pre-merge

These are the questions a senior reviewer would ask of any PR claiming "v3 migration complete". They're listed here as a self-check.

1. Does this PR add any `import math` line inside `physics/domain/`? (If yes → use `_trig.py`.)
2. Does this PR add any `from prototype_v3.subject_modules.physics` import inside `path_discovery/` or `llm_core/`? (If yes → architecture violation.)
3. Does any `compute_fn` declared in this PR have `input_names=()` outside the allowlist? (If yes → reject.)
4. Does any new family ID appear in code but not in `families.md`? (If yes → docs out of sync.)
5. Does any new family ID in `families.md` appear in zero acceptance fixtures? (If yes → either add a fixture or remove the family.)
6. Does any persisted artifact (correction file, golden tree, fixture) use the v2 `_`-separated `QuantityRef` render? (If yes → re-key with `\|`.)
7. Does any rule generator hardcode a phase id (`"p0"`, `"p1"`, …)? (If yes → make it parametric.)
8. Does any v2-shortcut family (`rough_surface.constraint_normal_horizontal`, `rough_surface.constraint_horizontal_net_force`, `energy.gravity_conservation`) appear anywhere in the new code? (If yes → it's regressing the architecture.)
9. Does any new code emit `PhysicsEvent.HORIZ_LAUNCH` or `PhysicsEvent.FREE_FALL_DROP`? (If yes → those events don't exist in v3; emit to `ParsedExercise.known` instead.)
10. Does this PR touch `prompt_builder.py` without updating `tests/golden/system_prompt.txt`? (If yes → review the prompt edit explicitly.)

A PR that passes all 10 questions and all 4 CI jobs is mergeable.
