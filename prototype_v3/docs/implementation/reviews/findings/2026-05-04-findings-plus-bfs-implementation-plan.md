---
status: design
date: 2026-05-04
author: Claude (Opus 4.7, 1M context)
scope: Unified implementation plan reconciling 21 valid §1–§3 findings + 7 §8 docs findings
       (from 2026-05-04-post-implementation-review.md) WITH the BFS path-explosion mitigation
       design (from 2026-05-04-bfs-path-explosion-mitigation.md). DESIGN EVOLVED 2026-05-05:
       Option A′+B replaced by Option A′-alone + Rich DAG model after critical review showed
       Stage 2 (B) does not add coverage when Stage 1 dedup is at-finalization with
       contributing_rules fingerprint.
branch: travel-analysis
HEAD: 24e98a3
prerequisites:
  - 2026-05-04-post-implementation-review.md (findings list, all 22 entries)
  - 2026-05-04-bfs-path-explosion-mitigation.md (Option A′+B design spec — to be amended
    with A′-alone correction; see §14 for the binding spec)
test_signal_at_baseline: 1670 passed, 2 skipped, 19 xfailed
estimated_total_effort: 7-9 working days across 4 sprints + 1 decision sprint
revisions:
  - 2026-05-05: BFS design evolved from A′+B to A′-alone + Rich DAG model.
                Rationale: B (Stage 2) only saves runtime, not coverage, once Stage 1 uses
                contributing_rules fingerprint. Runtime is not a criterion (cloud, cache-once).
                Ship-blocking design now A′-alone with cap=20_000 cloud-first. Rich DAG model
                added in same sprint to address poor dev inspector quality (semantic edges,
                relational activation contexts, disjunction-aware orphan routes).
                See §14 for full Rich DAG spec.
---

# Findings + BFS Implementation Plan — Unified Sprint Sequence

> **Purpose**: a single execution plan that closes all 21 valid findings from the post-implementation
> review AND ships the BFS path-explosion mitigation (now scoped as Option A′-alone + Rich DAG model)
> in the correct dependency order, so that no PR has to be reworked because a downstream change
> moved its substrate.

---

## §1. Executive summary

Two large change-sets converge on the same code paths:

1. **21 findings** from the post-implementation review (7 critical, 8 quality, 6 maintainability) plus
   **7 docs-level findings** (§8 of that review).
2. **BFS path-explosion mitigation** — design evolved from the original A′+B layered fallback
   (specified in `2026-05-04-bfs-path-explosion-mitigation.md`) to the current ship target:
   **Option A′-alone + Rich DAG model**. See §14 for the binding spec; see §1.A below for why.

### §1.A — Why the BFS design evolved (2026-05-05)

The original spot-check recommended A′+B (Stage 1 = A′ at-finalization dedup with orphan-union;
Stage 2 = B fallback that bans 100%-orphan rules and re-runs BFS). Critical review of that design
during this planning session surfaced a **fundamental redundancy**:

> When Stage 1 already deduplicates at finalization on `frozenset(contributing_rules)`, the **set
> of fingerprints** discoverable in Stage 1 equals the set discoverable in Stage 2. Banning orphan
> rules makes Stage 2 cheaper (smaller search tree) but does NOT surface any contributing core
> that Stage 1 missed — because the cap counts unique cores, not partial-path expansions.

In other words: the spot-check's claim that *"Stage 2 reaches cores that Stage 1 saturation hid"*
held only under the implicit assumption that Stage 1 dedup operates on `frozenset(variant_id)`
(partial-path level), not on `frozenset(contributing_rules)` (finalization level). With proper A′,
that assumption fails. **Stage 2 contributes runtime savings only.**

Since this project executes BFS offline (cloud, cache-once, runtime is not a criterion), runtime
savings have zero value. Therefore Stage 2 is dropped.

What replaces the dropped Stage 2 work-allowance: the **Rich DAG model** (§14), which addresses
a separate but real problem — the current `PathDAG` and Streamlit renderer express path topology
poorly (anonymous edges, no per-orphan activation context, no quantity-level provenance), making
the matcher contract ambiguous and the dev inspector hard to read.

A′ alone collapses the orphan permutation explosion by 4–5 orders of magnitude per core (a core
with 5 contributing steps and 10 orphans across 3 valid topological positions yields ~10⁴–10⁵
distinct `frozenset(variant_id)` paths today; all collapse to 1 fingerprint under A′). For the
4 currently-saturating fixtures, this is overwhelmingly likely to be sufficient. If any fixture
has genuine strategy diversity exceeding `max_paths`, raising the cap is a legitimate scaling
decision (cloud has the memory budget) — not a "can-kicker" Option D.

Naive sequencing (e.g. "fix all findings, then ship A′") fails because:

- **A′ depends on `PathDAG.contributing_rules` correctness**, which depends on
  `SolverState.implied_keys` semantics (finding 1.6) and on a clean exception model that
  separates "rule legitimately skipped" from "rule has a bug" (findings 3.1 + 3.2).
- **Findings 2.1 + 2.2** (BFS `paths_saturated` semantics, `max_total_states` silent truncation)
  become **obsolete** once A′ ships — the result-shape carries new fields (`unique_cores_count`,
  refined `paths_saturated`). Fixing them as standalone PRs is wasted work.
- **Finding 1.7** (slope-frame sign-convention defect) **must** close before the Phase 0 BFS
  diagnostic spike — otherwise the spike runs on incorrect physics and the collapse-factor
  measurements that confirm the A′ benefit hypothesis become meaningless.
- **Finding 1.3** (Stage 3 reachability stub) wraps a `_build_initial_state` call; the BFS API
  change in A′ means doing 1.3 after A′ saves rework.

This plan resolves the dependencies with a 5-phase sequence: Sprint 0 (decisions only, no code)
followed by Sprints 1–4 (executable PRs).

---

## §2. Dependency graph (must respect)

```
                 ┌─── PR-A1 (1.1, 1.2)         ── independent
                 │
                 ├─── PR-A2 (1.4, 1.5)         ── independent
                 │
   Sprint 1 ─────┼─── PR-A3 (1.6)               ── BLOCKS Sprint 3
                 │
                 ├─── PR-A4 (3.1, 3.2, 3.3)    ── BLOCKS Sprint 3
                 │
                 ├─── PR-A5 (docs sweep)        ── independent
                 │
                 └─── PR-A6 (1.7, 8.1)         ── BLOCKS Phase 0 spike
                              │
                              ▼
   Sprint 2 ─── Phase 0 BFS diagnostic spike    ── confirms A′ collapse-factor hypothesis
                              │                    closes finding 1.3
                              ├─── PR-B1 (1.3)
                              │
                              ▼
   Sprint 3 ─── PR-BFS-1 (A′-alone, ~340 LOC)  ──┐── auto-closes 2.1, 2.2
                              │                  │   (semantics subsumed by new shape)
                PR-DAG-1 (Rich DAG model,        │
                          ~370-470 LOC)         ─┘── enables matcher contract +
                              │                       quality dev inspector
                              ▼
   Sprint 4 ─── PR-C1 (Streamlit + adapter)     ── 2.6, 2.7, 2.8, 8.4
                PR-C2 (dead code + cosmetic)    ── 2.4, 2.5, 3.4, 3.5, 8.5
                PR-C3 (process gates)           ── 3.6, 3.7, 8.6, 8.7
```

PR-BFS-1 and PR-DAG-1 ship in the same Sprint 3 because PR-BFS-1's `merge_dags()` consumes
the Rich DAG semantics defined in PR-DAG-1 (specifically the `RuleNode.alternative_activations`
field, which receives multi-route activation contexts as duplicates merge into a fingerprint
group). Shipping in the same sprint avoids a refactor pass between them.

---

## §3. Sprint 0 — Decisions (1-2 days, zero code)

Five decisions must be sealed before any code lands. Each gets a spot-check note.

**Status as of 2026-05-07**: Decisions 0.A, 0.B, and 0.D sealed:
- 0.A — slope-frame convention (Option A; full audit in spot-check §6.A)
- 0.B — Phase 0 collapse-factor spike (validated; 181.8x min, 1818x headroom)
- 0.D — generic CorrectionStore deletion (Option b; full caller audit in spot-check §6)

Decisions 0.C and 0.E pending (0.C is recorded NO-for-v3.0; 0.E is
timing-flexible). Sprint 0 design phase is **effectively complete** — only
0.E (model ablation) can run in parallel with Sprint 2/3 work.

### Decision 0.A — Slope-frame sign convention (closes 1.7 design phase) — **SEALED 2026-05-06**

**Artifact** (written): `reviews/spot-checks/2026-05-04-slope-frame-convention.md`

**Question**: Option A (flip code formula `fs = fx·cos(φ) − fy·sin(φ)`, +s = down-slope, +n =
into-surface — one convention everywhere) vs Option B (keep code, flip `gs` semantic to
up-slope — touches gravity decomposition + every consumer).

**Decision**: **Option A** sealed 2026-05-06 with full consequence audit (spot-check §6.A).
Audit verified very_low risk: 4 deterministic test flips (same class, mechanical), zero
acceptance fixture impact, zero downstream consumer edits. PR-A6 implementation table
finalized in spot-check §5.

**Status**: ✅ unblocks Sprint 1 PR-A6 + Phase 0 spike + Decision 0.E ablation prerequisites.

### Decision 0.B — Phase 0 BFS diagnostic spike — ✅ **SEALED 2026-05-07**

**Result**: empirical measurement on the 8-fixture acceptance set **overwhelmingly
validates** the A′-alone hypothesis. Min collapse factor (across 5 truly-saturated
goals): **181.8x**. Max `unique_cores` observed: **11** (vs proposed cap=20_000 → 0.055%
utilization → **1818x headroom**). Sprint 3 ships as planned.

Full spike output appended to `reviews/spot-checks/2026-05-04-bfs-path-explosion-mitigation.md`
§0.B. Throwaway script lives at `scripts/spike_collapse_factor.py` (delete after this
spot-check is reviewed).

#### Original methodology spec (preserved for audit trail) — confirms A′ collapse-factor hypothesis

**Required artifact**: spike output appended to
`reviews/spot-checks/2026-05-04-bfs-path-explosion-mitigation.md` as a Phase 0 amendment
(also documenting that the design has shifted from A′+B to A′-alone).

**When to run**: AFTER PR-A6 ships (slope-frame fix). Running before would measure
collapse factors on incorrect physics.

**Saturating fixtures inventory** (from BFS spot-check §1, explicit list):
1. `free_fall_simple` — 1 body, 2 phases, gravity event
2. `multi_goal_simple` — 1 body, 3 goals
3. `projectile_45deg` — 1 body, 3 goals (kinematics + energy strategies)
4. `two_body_contact_flat` — 2 bodies, 2 goals, contact interaction

**Methodology** (revised, ~15-20 min):
```python
SATURATING_FIXTURES = [
    "free_fall_simple",
    "multi_goal_simple",
    "projectile_45deg",
    "two_body_contact_flat",
]

for fixture in SATURATING_FIXTURES:
    paths = generate_path_trees(fixture, max_paths=2000)["alpha"].paths
    unique_cores = {frozenset(p.dag.contributing_rules) for p in paths}
    collapse_factor = len(paths) / max(len(unique_cores), 1)
    print(f"{fixture}: total={len(paths)}, unique_cores={len(unique_cores)}, "
          f"collapse_factor={collapse_factor:.1f}×")
```

**Decision tree**:
- collapse_factor > 10× → A′ dramatically reduces saturation. **Ship A′ as-is, cap=20_000.**
- collapse_factor 2–10× → A′ helps but some fixtures may still saturate at the unique-core level.
  **Ship A′ as-is, cap=20_000** (cloud has the budget); revisit if any fixture exceeds 20k cores.
- collapse_factor < 2× → genuine strategy diversity dominates. **Ship A′ + verify no fixture has
  > 20k unique cores.** This is the scenario where Option D (higher cap) becomes a legitimate
  scaling response, not a workaround.

The decision tree no longer has an A′+B branch. Stage 2 has been removed from scope per §1.A.

### Decision 0.C — Option F (adaptive `max_paths` calculator) go/no-go

**Question**: ship the per-exercise `estimate_max_paths(exercise) → (cap, tier)` calculator
as part of v3.0?

**Recommendation**: **NO for v3.0; defer to v3.x**. Reasoning:
- Current 8-fixture suite does not stress 5-digit-path territory once A′ is active.
- Calibration spike (~3 hrs) + ongoing recalibration overhead is unjustified at current scale.
- A′ alone (with static `max_paths=20_000`) handles the documented saturation set with very
  large headroom under the collapse-factor hypothesis.
- Adds operational ritual (`calibration.json` versioning) without immediate payback.

**Effort**: documented as future work in `pr-details.md` "v3.x scope" section. Zero code in v3.0.

### Decision 0.D — `llm_core/correction_store.py` generic class disposition (closes 3.4 + 8.2 design phase) — **SEALED 2026-05-06**

**Artifact** (written): `reviews/spot-checks/2026-05-05-correction-store-disposition.md`
(full ~530-line spot-check including caller audit + docs-lying-lines table).

**Question**: PR-C2 of Sprint 4 needs to either (a) wire the physics correction_store wrapper
to delegate to the generic `llm_core/correction_store.py` per ARCHITECTURE.md spec, or (b)
delete the generic class entirely and update the four documents that lie about delegation.

**Decision**: **Option (b) — delete** sealed 2026-05-06. Reasoning condensed in the spot-check:
- The two APIs are **fundamentally incompatible**: generic stores `(key, wrong: str, correct: str)`
  triples; physics needs rich `CorrectionExample` dataclasses with confidence math, JSON
  persistence, eviction, schema versioning. The generic class **cannot** express the physics
  semantics, so PR-17 silently abandoned the delegation at implementation time.
- Zero production callers (audited 2026-05-06 — only `llm_core/__init__.py:30` re-export and
  the dedicated test file reference the class).
- v3.0 single-subject means generic abstraction is YAGNI; v3.x re-introduction will be
  redesigned against real second-subject requirements, not speculative ones.

**PR-C2 work** (per spot-check §5): delete 47 LOC production file + 129 LOC test file
+ 1 re-export + amend 9 lines across 5 docs (`ARCHITECTURE.md` §2955, §3626, §3968-3984;
`migration-and-risks.md:79,125`; `pr-details.md:1354,1375`; physics correction_store
docstring; physics `__init__.py:31`). Risk class: very_low.

**Status**: ✅ unblocks Sprint 4 PR-C2 to land the deletion + doc truth-restoration cleanly.

### Decision 0.E — Model selection (Opus 4.7 vs Sonnet 4.6) ablation (gates conditional PR-A7)

**Required artifact**: ablation execution per `reviews/spot-checks/2026-05-02-batch-ingestion-strategy.md`
§A1 Addendum (added 2026-05-05). Output: `scripts/ablation/results/comparison_report.md`.

**Question**: should the `bootstrap/settings.py:44` default switch from `claude-opus-4-7` to
`claude-sonnet-4-6` for the teacher-side extraction path?

**Methodology**: stratified 50-statement sample × 2 models = 100 batch requests via Anthropic
Batch API. ~$4 cost, ~4-6 hrs total wall-time. See spot-check §A1 for full design.

**Prerequisite**: PR-A6 must ship FIRST (slope-frame fix) — inclined-plane category statements
otherwise produce confounded extractions.

**Outcome → PR mapping**: see PR-A7 entry in §7 Sprint 4. If outcome supports switch, PR-A7
ships in Sprint 4 (or later). If outcome rejects switch, no PR is filed; this decision is
recorded as «Sonnet rejected, stay Opus 4.7» in plan-deviations.

---

## §4. Sprint 1 — Foundations (2-3 days, ~150 LOC code + ~80 lines docs)

Each PR is independent of the others within Sprint 1 unless flagged. All are zero-to-low risk;
test suite stays green throughout.

### PR-A1 — Bootstrap hygiene (1.1 + 1.2 + plan-deviations amendment)

**Files**: `bootstrap/container.py`, `bootstrap/settings.py`, `plan-deviations.md`,
new `tests/bootstrap/test_container.py`

**Changes**:
1. `settings.py:42` → `llm_api_key: str = field(repr=False)` (1.2)
2. `container.py:50-58` → drop `or "deferred"`; add hard early-fail:
   ```python
   case "anthropic":
       if not settings.llm_api_key:
           raise RuntimeError(
               "LLM_API_KEY (or ANTHROPIC_API_KEY) env var is required "
               "for the anthropic provider"
           )
       adapter: LLMAdapter = AnthropicAdapter(api_key=settings.llm_api_key, ...)
   ```
3. `bootstrap/settings.py:11` docstring → "RuntimeError raised eagerly in `build_container` per
   finding 1.1" (no longer "defers to first LLM call").
4. `plan-deviations.md:658` (PR-21 entry) → amend with "shim replaced by hard early-fail per
   finding 1.1; deviation entry retired".

**New test**: `test_empty_api_key_raises_at_build` — pins `RuntimeError` on empty key.

**Risk**: zero. Existing tests pass `LLM_API_KEY` via fixture; offline path uses Cached mode and
never instantiates the live adapter.

### PR-A2 — events.py cleanup (1.4 + 1.5)

**Files**: `subject_modules/physics/domain/events.py`, `tests/physics/test_events.py`,
audit pass on `regime_rule_registry.py` for any lingering references to the dropped helpers.

**Changes**:
1. **Delete** `_apex_rules` (events.py:59-69) and `_same_level_rules` (events.py:106-116).
   ARCHITECTURE.md:597-601 explicitly mandates removal, not no-ops.
2. Collapse the `event_constraints` dispatcher to handle GROUND_IMPACT only; APEX and SAME_LEVEL
   return `()` directly inside the dispatcher (no helper).
3. Remove the `if len(phases) < 2: raise ValueError(...)` trap (currently events.py:114-115).
4. Module docstring (events.py:7-9) → rewrite to reflect post-PR-26 reality: only
   `events.ground_impact::vy_signed` remains as an emission; APEX `vy=0`, SAME_LEVEL `dy=0`,
   GROUND_IMPACT `y=0` are all preloaded constants.
5. Update `test_events.py`: drop the asserts that pinned `_apex_rules`/`_same_level_rules` empty-tuple
   returns; replace with dispatcher-level assertions.

**Risk**: low. BFS does not depend on these helpers post-PR-13e (they were already no-ops). Tests
will catch any lingering call site.

### PR-A3 — solver_state.merge() fix (1.6) — ✅ **SHIPPED 2026-05-06** (commit pending push)

**Files changed**: `shared_kernel/domain/solver_state.py` (~10 LOC + docstring expansion),
`tests/shared_kernel/test_solver_state.py` (1 test upgraded from documenting-broken to
pinning-correct behaviour + 3 new tests).

**Implemented per spec**:
```python
def merge(self, extras: Mapping[str, float]) -> SolverState:
    new_qs = dict(self.quantities)
    overridden_keys: set[QuantityRef] = set()
    for render_key, value in extras.items():
        ref = QuantityRef.from_render(render_key)
        new_qs[ref] = value
        overridden_keys.add(ref)
    return SolverState(
        quantities=new_qs,
        implied_keys=self.implied_keys - overridden_keys,
    )
```

**Tests** (1677 → 1680, +3 net):
- `test_merge_strips_overridden_keys_from_implied_keys` — primary contract pin (was
  previously `test_merge_preserves_implied_keys_for_overlapping_extras` documenting
  the broken behaviour, upgraded in PR-A3 to pin the corrected behaviour)
- `test_merge_strips_only_overridden_keys_not_other_implied` — mixed case
- `test_merge_with_empty_implied_keys_works_normally` — sanity counterpart
- `test_merge_extras_with_no_overlap_does_not_touch_implied_keys` — defensive

**Verified**:
- All existing `TestMerge` tests pass unchanged (used explicit-only state, subtraction is no-op)
- All existing `TestImpliedKeys` tests pass unchanged
- Full suite: 1680 passed, 2 skipped, 19 xfailed

**Sprint 3 prerequisite** ✅ unblocked: PR-BFS-1's `merge_dags()` and `PathDAG.contributing_rules`
backward traversal can now rely on `SolverState.implied_keys` carrying clean
overridden-implied → explicit promotion semantics.

**plan-deviations.md** entry: «PR-A3 — `SolverState.merge()` strips overridden keys from
`implied_keys` (closes finding 1.6)» appended at end-of-file.

### PR-A4 — RuleSkipped exception + safe_div migration + QuantityRef pipe-invariant (3.1 + 3.2 + 3.3) — ✅ **SHIPPED 2026-05-07** (commit pending push)

**Files changed** (8 production + 4 test): `shared_kernel/domain/exceptions.py`,
`shared_kernel/domain/__init__.py`, `shared_kernel/domain/numeric.py`,
`shared_kernel/domain/quantity_ref.py`, all 4 `subject_modules/physics/domain/*_laws.py`
(core, dynamics, inclined_plane, energy), `subject_modules/physics/domain/events.py`,
`subject_modules/physics/domain/interaction_rules.py`,
`path_discovery/engines/numerical_bfs/discovery_engine.py`,
augmented `tests/shared_kernel/test_numeric.py`, augmented
`tests/shared_kernel/test_quantity_ref.py`, rewritten test in
`tests/path_discovery/test_discover_paths.py`.

**Changes**:
1. `shared_kernel/domain/exceptions.py` → add `class RuleSkipped(Exception)`. Docstring: "Raised
   by `compute_fn` callbacks (or numeric helpers) to signal that a rule cannot fire under the
   current state. Caught by the BFS engine and other discovery callers; never escapes the engine."
2. `numeric.py:62-74` (`safe_div`) → raise `RuleSkipped("division by zero")` instead of
   `ValueError`. Update docstring lines 65-68 accordingly.
3. `discovery_engine.py:193` → narrow `except (ArithmeticError, ValueError)` to
   `except (ArithmeticError, RuleSkipped)`. Catching `ValueError` masked typos and KeyErrors as
   "rule skipped".
4. **Zero-guard consolidation**: import `DIVISION_ZERO_GUARD` from `shared_kernel.domain.numeric`
   in every consumer; delete the four module-local `_ZERO_GUARD = 1e-12` declarations
   (`core_laws.py:49`, `dynamics_laws.py:61`, `inclined_plane_laws.py:79`, `events.py:28`); replace
   the four raw `1e-12` literals (`energy_laws.py:80,85`, `interaction_rules.py:295,321`).
5. `quantity_ref.py:46-54` (`__post_init__`) → add invariant checks:
   ```python
   for token, label in (
       (self.name, "name"),
       (self.phase, "phase"),
       (self.end_phase, "end_phase"),
   ):
       if token is not None and "|" in token:
           raise InvariantViolation(
               f"QuantityRef.{label} must not contain '|' separator: {token!r}"
           )
   ```

**Tests added** (1680 → 1688, +8 net):
- `tests/shared_kernel/test_numeric.py::TestSafeDivRaisesRuleSkipped` (3 new)
- `tests/shared_kernel/test_quantity_ref.py::TestConstructionInvariants` (4 new for pipe-invariant)
- `tests/path_discovery/test_discover_paths.py::TestNumericalGuards::test_rule_skipped_skips_step` (rewritten from `test_value_error_skips_step`) + new `test_native_value_error_propagates_as_bug`

**Implementation completed**:
1. ✅ `RuleSkipped(PrototypeV3Error, ValueError)` added (multi-inheritance preserves backward compat)
2. ✅ `safe_div` raises `RuleSkipped`
3. ✅ BFS engine catches `(ArithmeticError, RuleSkipped)`
4. ✅ All 39 `raise ValueError` in compute_fn closures across 6 modules → `raise RuleSkipped` (10 in core_laws + 8 in dynamics_laws + 15 in inclined_plane_laws + 1 in events.py:90 + 3 in energy_laws + 2 in interaction_rules)
5. ✅ Raw `1e-12` literals in energy_laws + interaction_rules → `DIVISION_ZERO_GUARD` import
6. ✅ `QuantityRef.__post_init__` rejects `|` in name/phase/end_phase
7. ❎ **DEFERRED** to backlog: rename of `_ZERO_GUARD` in `core_laws/dynamics_laws/inclined_plane_laws/events` — these serve mixed semantics (sign-tolerance + pre-division) and need careful per-occurrence audit. Documented in plan-deviations.md PR-A4 entry §"Deferred from this PR's scope".

**Verified**:
- 1680 → 1688 tests passing, 2 skipped, 19 xfailed, 0 failures
- All 8 acceptance fixtures unchanged (path tree counts identical)
- Architecture guards 8/8 green
- Backward compat: legacy tests using `pytest.raises(ValueError, ...)` continue to pass
- New guarantee: native `ValueError` (e.g. `math.sqrt(-1)`) from a buggy `compute_fn` now propagates instead of being silently absorbed (closes finding 3.2 root cause)

**Sprint 3 prerequisite** ✅ unblocked: PR-A3 closed the first prerequisite (implied_keys flow);
PR-A4 closes the second (clean orphan/contributing classification, no buggy-rule-vanish risk).
**Both Sprint 3 prerequisites are now done.**

### PR-A5 — Docs-only sweep (8.2, 8.3 + amendment to 1.7's docs)

**Files**: `migration-and-risks.md`, `testing-and-ci.md`.

**Changes**:
1. `migration-and-risks.md:79` → fix the false delegation claim about correction_store. Either
   "wraps generic" → "stand-alone reimplementation pending generic-class deletion" (interim)
   or remove the line (after PR-C2 lands).
2. `testing-and-ci.md:96` → narrow Guard 1 description per PR-18 (drop
   `path_discovery/application/use_cases/` from the scanned-paths list).

**Note**: do NOT update `discovery_engine.py:55-57` docstring (originally finding 2.1) — that
docstring is rewritten entirely in Sprint 3 (PR-BFS-1) when the result-shape changes. Including
it here would be wasted work.

**Risk**: zero. Pure docs.

### PR-A6 — Slope-frame sign-convention fix (1.7 + 8.1) — ✅ **SHIPPED 2026-05-07** (commit pending push)

**Pre-requisite**: Decision 0.A spot-check signed off (sealed 2026-05-06; full audit in §6.A
of that spot-check). Implementation followed the spot-check's §5 line-by-line.

**Files**: `subject_modules/physics/domain/inclined_plane_laws.py`, `ARCHITECTURE.md` (lines
1626-1627 + family description sentence), `tests/physics/test_inclined_plane_laws.py`,
`reviews/retrospectives/phase-2-physics-domain.md` (fill 8.6 sign-convention section in same PR).

**Changes** (Decision 0.A = Option A, sealed):
1. `inclined_plane_laws.py:687` — forward fs flip:
   `fx*cos(φ) + fy*sin(φ)` → `fx*cos(φ) − fy*sin(φ)`
2. `inclined_plane_laws.py:700` — forward fn flip:
   `fx*sin(φ) − fy*cos(φ)` → `−fx*sin(φ) − fy*cos(φ)`
3. `inclined_plane_laws.py:651-673` — 4 inverse functions sign-flipped consistently
4. `inclined_plane_laws.py:636` — function docstring expanded with OD-2 reference
   (anti-regression hint per spot-check §5 "Code-level docstring update")
5. `formula_text` strings on lines 682-686, 695-699 + inverse blocks updated to match
6. `ARCHITECTURE.md:1626-1627` rewrite to mathematically-true formulas; new sentence at
   end of family description: «All slope-frame quantities (`gs`, `gn`, `fsi`, `fni`,
   `ds`, `vs`, `as`) consistently use OD-2: +s = down-slope, +n = into-surface.»
7. **New non-degenerate test** `test_inclined_force_decomposition_phi_30_gravity_consistency`
   pinning the convention via gravity-shaped input
8. **4 existing tests get expected-value flips** (per spot-check §6.A.1, deterministic):
   - `test_forward_fsi_from_fxi_fyi_phi` line 553: `+1.0` → `-1.0`
   - `test_forward_fni_from_fxi_fyi_phi` line 559: `+1.0` → `-1.0`
   - `test_inverse_fyi_from_fsi_fxi_phi` line 589: `+1.0` → `-1.0`
   - `test_inverse_fxi_from_fni_fyi_phi` line 609: `+1.0` → `-1.0`
9. Phase-2 retrospective: fill sign-convention section
10. `plan-deviations.md` entry per spot-check template

**Risk**: **very_low** (audited 2026-05-06 in spot-check §6.A). Audit verified:
- 4 deterministic test value flips, all in the same class, mechanical edit
- **zero** acceptance fixture impact (no fixture combines external decomposed force with
  inclined surface; no `expected_paths.json` regeneration needed)
- **zero** downstream consumer code edits (all 3 consumers — `inclined_slope_force_sum_rules`,
  `inclined_perp_force_sum_rules`, `energy_work_external_force_inclined_rules` — add fs/fn
  with `+1` coefficient with no compensating sign-flip; the fix restores correct physics)
- **zero** structural test regression (variant_id stability, family naming, determinism)
- **zero** hidden hardcoded values (full grep performed across tests/ and fixtures/)

**Why this blocks Phase 0 spike**: the Phase 0 spike measures `unique_cores_count` and the
collapse factor on saturating fixtures. Two of those fixtures (`projectile_45deg`,
`two_body_contact_flat`) could be re-extended with external-force-on-incline scenarios in
the future; running the spike before PR-A6 risks measuring contributing-rules graphs that
would carry wrong sign in any such extension. Cleaner to seal the convention first.

---

## §5. Sprint 2 — Stage 3 wiring + Phase 0 spike (1 day)

### PR-B1 — Stage 3 reachability wiring (1.3)

**Pre-requisites**: PR-A3 (correct `implied_keys` semantics).

**Files**: `subject_modules/physics/domain/parsed_exercise.py:787-836`,
new `tests/physics/test_stage3_reachability.py`.

**Design** (per `plan-deviations.md` PR-05 entry): replace the stub at parsed_exercise.py:818-822
with a real BFS-frontier walk. For each goal:

```python
for goal in exercise.goals:
    initial = _build_initial_state(exercise)  # already exists in generate_path_trees.py
    rules = all_rules_for_exercise_resolved(exercise)
    known = set(initial.quantities)

    while True:
        added_any = False
        for rule in rules:
            if rule.produces in known:
                continue
            if all(need in known for need in rule.needs):
                known.add(rule.produces)
                added_any = True
        if not added_any:
            break

    goal_qty = QuantityRef.from_render(goal.id)  # or however goals are rendered
    if goal_qty in known:
        per_goal_outcome[goal.id] = "ready"
        blocking_fields[goal.id] = ()
    else:
        per_goal_outcome[goal.id] = "fallback"
        # populate blocking_fields with the unsatisfied prereqs of any rule producing goal_qty
        blocking_fields[goal.id] = tuple(sorted(_find_blockers(goal_qty, rules, known)))
```

**New tests**:
- `test_reachable_goal_marked_ready`
- `test_unreachable_goal_marked_fallback_with_blockers`
- `test_mixed_goals_per_goal_outcome` (multi-goal with one ready, one fallback)
- `test_zero_goals_returns_ok`

**Risk**: medium-high. Real risk: existing fixtures that had silent unreachability now flip from
`outcome_code="ready"` to `"fallback"`. Plan: run full acceptance suite; for any flip, verify it
is correct (the fixture genuinely has an unreachable goal) and add a `plan-deviations.md` entry
explaining the change.

**Blocker reporting strategy**: union of **root blockers** (recursive backward chain) — render
strings of the givens that are missing AND cannot be derived from any rule chain. Pseudocode:
`_find_root_blockers(target, rules, post_closure_known)` recurses on producer rules' needs;
returns target's render string only if `target ∉ known` AND no producer's needs are all
satisfiable. Strategy A from §4.A of design analysis (chosen over min-set / per-rule alternatives
because it preserves the existing `tuple[str, ...]` API contract AND surfaces **root cause** —
what the teacher needs to add — rather than proximate cause).

**UI surface deferred**: today the CLI already prints `blocking_fields` (per
`interfaces/cli/generate_path_trees.py:103-104`) but the **Streamlit teacher tab does NOT
surface them**. PR-B1 wires the diagnostic logic; the Streamlit surface (Diagnostics panel
showing `blocking_fields` + `warning_codes` + `issues` from `PreconditionReport`) is
**owned by PR-C1 of Sprint 4** — see §7 PR-C1 entry below.

### Phase 0 BFS diagnostic spike (Decision 0.B execution)

**Pre-requisites**: PR-A6 (correct physics).

**Effort**: 15-20 min. Output appended to the BFS spot-check as a Phase 0 amendment that also
documents the design shift A′+B → A′-alone.

**Outcome**: collapse-factor measurement per saturating fixture. With factor > 2× on at least
3 of 4 fixtures, A′-alone is confirmed sufficient and Sprint 3 ships as planned. With factor
< 2× on multiple fixtures, the spike output flags potential need for cap > 20_000 — still
ship A′-alone, just with cloud worker memory headroom validated.

---

## §6. Sprint 3 — BFS A′-alone + Rich DAG (12-16 hours, ~710-810 LOC)

Sprint 3 ships **two PRs in lockstep**: PR-BFS-1 (A′-alone BFS engine change) and PR-DAG-1
(Rich DAG model + renderer). PR-BFS-1's `merge_dags()` consumes the `RuleNode` /
`ActivationContext` data shapes defined in PR-DAG-1 — they merge cleanly only if shipped together.

### PR-BFS-1 (a.k.a. PR-27) — A′-alone (DAG-merge dedup at finalization) ✅ SHIPPED 2026-05-08

**Pre-requisites**: PR-A3 (correct `implied_keys`), PR-A4 (`RuleSkipped` exception model),
Phase 0 spike result, PR-DAG-1 (Rich DAG model — same sprint, shipped a280911 + 86b0421).

**Files**:
- `path_discovery/engines/numerical_bfs/discovery_engine.py` (~120 LOC, augmented
  `discover_paths` with at-finalization second-level dedup on `frozenset(contributing_rules)`)
- `path_discovery/engines/numerical_bfs/path_tree_builder.py` (~60 LOC, fingerprint-keyed
  `finalized` dict, orphan-union merge at duplicate-fingerprint event)
- `path_discovery/domain/path_dag.py` (~80 LOC, `merge_dags()` honoring Rich DAG semantics —
  see §14 for the spec)
- `path_discovery/domain/path_tree.py` (~10 LOC, new fields `unique_cores_count: int`,
  refined `paths_saturated: bool` semantic, new `total_path_permutations_collapsed: int`
  telemetry counter)
- `path_discovery/engines/numerical_bfs/discovery_engine.py` — `DiscoveryConfig.max_paths`
  default raised from 400 to **20_000** (cloud-first, single value, no local/cloud split)
- `subject_modules/physics/ingestion/application/use_cases/generate_paths_from_*.py` (~10 LOC,
  result-shape adjustment if any)
- `tests/path_discovery/` (~70 LOC: orphan-union correctness, finalization-dedup correctness,
  collapse-factor assertion, soundness preservation against legacy non-A′ baseline)
- `tests/physics/test_acceptance.py` (~10 LOC: drop `_SATURATION_XFAIL` markers from the 4
  saturating fixtures; assert `paths_saturated == False` post A′)

**Total LOC**: ~340.

**Design contract** (binding):
- Partial-path dedup unchanged (`frozenset(variant_id)`, eager during BFS expansion)
- **New**: at-finalization second-level dedup on `frozenset(contributing_rules)`. When a partial
  path reaches the goal, compute its `PathDAG`, extract `frozenset(contributing_rules)`, and:
  - If fingerprint not seen → store the new path's DAG keyed by fingerprint
  - If fingerprint seen → call `merge_dags(existing, new)` (Rich DAG merge per §14)
- `max_paths` counts **unique fingerprints**, not partial-path expansions
- No Stage 2, no banned-rules pass, no `provenance` flag

**Auto-closes findings**:
- **2.1** (`paths_saturated=True` for `max_paths=0`) — `paths_saturated` is redefined as
  "len(unique_fingerprints) == max_paths AND queue non-empty". Edge case for `max_paths=0`
  documented in the new docstring.
- **2.2** (`max_total_states` silent truncation) — `PathTree` adds `states_saturated: bool`
  surfacing the visited-set cap event.

**Matcher contract surfaces** (defined here, consumed in v3.x matcher):
- `RuleNode.role ∈ {"contributing", "orphan"}` (per §14)
- `RuleNode.activation: ActivationContext` + `alternative_activations: tuple[ActivationContext, ...]`
  (disjunction-aware activation routes — see §14)
- Matcher MUST evaluate activation as: rule activated iff ANY route's prereqs satisfied by
  earlier student steps (within-route conjunction, across-route disjunction)

**Docs updates** (in same PR):
- ARCHITECTURE.md §"DiscoveryConfig" — `max_paths` default 20_000, semantic clarification
  ("counts unique fingerprints, not partial paths")
- ARCHITECTURE.md §"PathDAG" — link to §14 of this plan as the binding Rich DAG spec; describe
  orphan-union semantics from finalization merges
- ARCHITECTURE.md new §"Matcher precedence" — disjunction-aware activation contract
- `plan-deviations.md` — new entry "PR-27: A′-alone with at-finalization fingerprint dedup;
  cap raised to 20_000 cloud-first; PathTree shape augmented (unique_cores_count, states_saturated)"
- `pr-details.md` — PR-27 description
- `families.md` — no change

**Risk**: low. Pure single-pass change; soundness theorem trivial (two paths with same
contributing core produce same matcher behavior, hence equivalent).

**Validation gate before merge**:
- Full test suite green (1670 + new ~70 BFS tests + ~50 Rich DAG tests from PR-DAG-1)
- All 8 acceptance fixtures converge with `paths_saturated == False` at the new cap=20_000
- Live-LLM smoke test green
- Architecture guards 8/8 green
- Phase 0 collapse-factor measurements appended to spot-check

### PR-DAG-1 — Rich DAG model + renderer ✅ SHIPPED 2026-05-08 (a280911 + 86b0421)

**Pre-requisites**: independent of PR-BFS-1's logic, but shipped same sprint so PR-BFS-1's
`merge_dags()` can consume the new shapes.

**Files**:
- `path_discovery/domain/path_dag.py` — new `ActivationContext` and `RuleNode` dataclasses;
  augmented `PathDAG` with `nodes: Mapping[str, RuleNode]` and
  `consumes_from: Mapping[str, Mapping[str, str]]` (quantity-level provenance edges).
  Backward compat properties for existing `rules` and `dependencies`. (~140 LOC)
- `path_discovery/domain/path_dag.py` — `_dedupe_routes()` + `_is_subset()` helpers for
  dominance pruning of `alternative_activations` during merge (~30 LOC)
- `path_discovery/domain/path_dag.py` — augmented `build_dag()` to compute per-rule
  `ActivationContext` and `consumes_from` map (~80 LOC)
- `path_discovery/domain/path_tree_io.py` — JSON serialization of the augmented shape (~40 LOC)
- `interfaces/streamlit/_render_dag.py` — rich renderer that reads the new fields:
  - Color-coded `role ∈ {contributing, orphan}` nodes
  - Per-edge labels using `consumes_from` (the quantity name being passed)
  - Per-orphan node "activates via" badge listing each `ActivationContext` route
  - `contributing_layer_min` shown as a hint badge (informational, not validation)
  (~80 LOC)
- Tests: orphan dedupe-routes correctness, multi-route activation, quantity-level edge
  generation, JSON round-trip (~80 LOC)

**Total LOC**: ~370–470 (range reflects renderer detail level — minimum viable renderer at 370,
fully polished at 470).

**Binding spec**: see §14.

**Auto-closes findings**: none directly, but unblocks cleaner matcher contract (downstream of
v3.x matcher work) and substantially improves the Streamlit dev inspector.

**Risk**: low-medium. The risk surface is in `merge_dags()` interaction with `_dedupe_routes`
when the same orphan rule appears in multiple merged paths with different `ActivationContext`s.
Tests must cover: (a) duplicate identical routes collapse, (b) one route subsumes the other and
is dropped, (c) two incomparable routes both retained.

**Validation gate before merge**:
- All `build_dag()` invariants hold pre/post change (rules, dependencies, contributing_rules
  unchanged in semantic; only enriched)
- Streamlit inspector renders the 8 acceptance fixtures cleanly
- JSON serialization round-trips without information loss

---

## §7. Sprint 4 — Cleanup (1-2 days, ~400 LOC + process work)

Three independent PRs; can ship in parallel.

### PR-C1 — Streamlit + adapter hardening (2.6 + 2.7 + 2.8 + 8.4 + PR-B1 UI surface)

**Files**: `interfaces/streamlit/app.py`, `interfaces/streamlit/_render_dag.py`,
`interfaces/streamlit/_render_llm.py`, `interfaces/streamlit/_render_teacher.py`,
`llm_core/anthropic_adapter.py`.

**Changes**:
1. `app.py:41-44` — split `@st.cache_resource` into:
   - cached client/adapter (immutable, shared across sessions)
   - `st.session_state["cumulative_usage"]` per session
   - per-session-or-locked `PhysicsCorrectionStore` (8.4 race fix; either session-scoped path or
     `filelock`-protected single path)
2. `app.py:106-107` — narrow `contextlib.suppress(Exception)` or drop entirely (usage sidebar is
   not critical-path).
3. `_render_dag.py:78` — narrow to `(graphviz.ExecutableNotFound, ImportError)`.
4. `_render_llm.py:120` — catch `json.JSONDecodeError` specifically; surface payload via
   `st.warning` for debugging instead of silent degradation.
5. `anthropic_adapter.py:208-216` — add `assert len(system_msgs) <= 1` (or raise `ValueError`)
   to prevent mixed-shape `system_blocks` accumulator.
6. **NEW: `_render_teacher.py` — Diagnostics panel** (carried over from PR-B1 — Sprint 2 wired
   the logic, Sprint 4 surfaces it in the UI). Add a collapsible «📋 Diagnostics» section above
   the goal selector when `outcome_code != "ready"`:
   - `blocking_fields[goal_id]` per goal (root blockers from PR-B1's reachability walk)
   - `warning_codes` (e.g. `collision_out_of_scope_v3`)
   - `issues` (Stage 1/2 ingestion issues) — already-shipped DTO fields surfaced for the
     first time in the teacher tab
   - Format: per-goal collapsible, each blocker as a code-styled list item, link/anchor to the
     corresponding goal panel below. UX cue: «Add the following to the exercise statement so
     the goal becomes reachable: \<list\>».
   - Shows nothing when `outcome_code == "ready"` (no diagnostic noise on healthy exercises).

**Risk**: medium. Test under live Streamlit before merge; verify no regression on the existing
single-teacher flow. The Diagnostics panel surfaces existing DTO fields; risk is purely UI
(layout, formatting), no logic change.

### PR-C2 — Dead code + cosmetic + spec drift (2.4 + 2.5 + 3.4 + 3.5 + 8.5)

**Files**: `subject_modules/physics/ingestion/engine/prompt_builder.py`, `llm_core/correction_store.py`,
`llm_core/__init__.py`, `interfaces/cli/generate_path_trees.py`, `interfaces/cli/evaluate_submission.py`,
ARCHITECTURE.md (§"correction_store.py"), `migration-and-risks.md:79`,
`subject_modules/physics/domain/dynamics_laws.py:198-206`.

**Changes**:
1. `prompt_builder.py::get_response_format()` (lines 562-582) — delete or replace body with
   `raise NotImplementedError("OpenAI deferred to v3.x; Anthropic uses tool-use")`; remove from
   `__all__`. (2.5)
2. `dynamics_laws.py:198-206` — emit the global `g`-producing rule once per body (first-segment
   id), not per segment. (2.4)
3. **Generic CorrectionStore deletion** (Decision 0.D sealed 2026-05-06 — Option b) per
   `reviews/spot-checks/2026-05-05-correction-store-disposition.md` §5:
   - Delete `prototype_v3/llm_core/correction_store.py` (47 LOC)
   - Delete `prototype_v3/tests/llm_core/test_correction_store.py` (129 LOC)
   - Remove re-export from `prototype_v3/llm_core/__init__.py:30` and `__all__:35`
   - Amend 9 lines across 5 docs: `ARCHITECTURE.md` (§2955, §3626 import-graph allowlist,
     §3968-3984 §OD-4 entire); `migration-and-risks.md:79,125`; `pr-details.md:1354,1375`;
     `physics/ingestion/correction_store.py:1-9` self-misdescription;
     `physics/ingestion/__init__.py:31` stale comment.
   - Add plan-deviations entry per spot-check template (§5)
   - (3.4 + 8.2)
4. `generate_path_trees.py` — wrap orchestration in `try/except`, `sys.exit(3)` on uncaught.
   (3.5)
5. `interfaces/cli/evaluate_submission.py:7` — convert from module-level
   `raise NotImplementedError` to docstring-only deferral matching `openai_adapter.py` pattern.
   (8.5)

**Skipped**: finding 2.3 (`dy_dy::` cosmetic) — naming convention is structurally consistent;
add a one-line note to the original review document explaining the skip.

**Risk**: low. Item 3 was previously gated on user sign-off; **now sealed by Decision 0.D**.

### PR-A7 (CONDITIONAL) — Model selection finalize (depends on Decision 0.E ablation outcome)

**Pre-requisites**: Decision 0.E ablation has run; results recorded; outcome supports a switch.
**Skip entirely** if ablation rejects the switch — record «Sonnet rejected» in plan-deviations
instead and move on.

**Files**: `bootstrap/settings.py`, `bootstrap/container.py` (if hybrid), `plan-deviations.md`,
`reviews/spot-checks/2026-05-05-model-ablation-results.md` (the report linked in §A1.5 of batch
spot-check).

**Two variants**:

#### PR-A7-simple (~10 LOC) — pure default switch
Triggers when ablation shows Sonnet matches Opus ≥90% **across all categories**.

```python
# bootstrap/settings.py:44
llm_model: str = "claude-sonnet-4-6"   # was "claude-opus-4-7"
```

Plus plan-deviations entry: «PR-A7: model default switched from `claude-opus-4-7` to
`claude-sonnet-4-6` per ablation report dated YYYY-MM-DD. 5× cost reduction; quality regression
within tolerance per per-category accuracy metrics».

#### PR-A7-hybrid (~50 LOC) — per-call routing
Triggers when ablation shows Sonnet matches in most categories but drops in 1-2.

```python
@dataclass(frozen=True)
class BootstrapSettings:
    llm_model_extraction: str = "claude-sonnet-4-6"   # high-volume teacher-side ingestion
    llm_model_matching: str = "claude-opus-4-7"       # v3.x scope; deeper reasoning
    llm_model_correction: str = "claude-opus-4-7"     # rare; needs nuance
```

Container threads the right model to the right adapter call site. Live-mode extraction uses
`llm_model_extraction`. v3.x matcher reads `llm_model_matching`.

**Tests**: ablation report itself is the validation; no new unit tests beyond ensuring
container wires the correct model.

**Risk**: Low. Switch is reversible by env var override (`LLM_MODEL=claude-opus-4-7`) at any time.

**Effort**: 30-60 min including plan-deviations entry and verification.

### PR-C3 — Process gates + telemetry harvest (3.6 + 3.7 + 8.6 + 8.7)

**Files**: `families.md`, all `reviews/milestones/M*.md`,
`reviews/retrospectives/phase-{2,6}-*.md`.

**Changes**:
1. `families.md` — for each of the 11 orphan entries, add `STATUS: reserved-for-v3.x`. (Note:
   the original "telemetry from Sprint 3 banned_orphans" feedback loop is no longer applicable
   since Stage 2 / orphan-banning was dropped — these entries get tagged from manual SME review
   rather than empirical banning data.) (3.6)
2. Walk M2/M3/M4/M5/M6/M7 milestone files — fill or formally amend cadence per
   `plan-deviations.md` "Process drift" entry. (3.7 + 8.7)
3. Phase-2 and Phase-6 retrospectives — fill (Phase-2 partially filled in PR-A6 with sign-convention
   section; complete the rest here). (8.6)

**Risk**: zero. Pure process work.

---

## §8. Mapping table — finding → PR

| Finding | PR | Sprint | Closes? |
|---|---|---|---|
| 1.1 | PR-A1 | 1 | ✅ **shipped 2026-05-06 (`7c69e8a`)** |
| 1.2 | PR-A1 | 1 | ✅ **shipped 2026-05-06 (`7c69e8a`)** |
| 1.3 | PR-B1 | 2 | ✅ **shipped 2026-05-07** |
| 1.4 | PR-A2 | 1 | ✅ **shipped 2026-05-07** |
| 1.5 | PR-A2 | 1 | ✅ **shipped 2026-05-07** |
| 1.6 | PR-A3 | 1 | ✅ **shipped 2026-05-06 (`a011e7c`)** |
| 1.7 | PR-A6 | 1 | ✅ **shipped 2026-05-07** |
| 2.1 | PR-BFS-1 | 3 | ✅ (docstring + new field semantics) |
| 2.2 | PR-BFS-1 | 3 | ✅ (`states_saturated` field added to PathTree) |
| 2.3 | (skipped — cosmetic, structurally consistent) | — | ⊘ noted in review doc |
| 2.4 | PR-C2 | 4 | ✅ |
| 2.5 | PR-C2 | 4 | ✅ |
| 2.6 | PR-C1 | 4 | ✅ |
| 2.7 | PR-C1 | 4 | ✅ |
| 2.8 | PR-C1 | 4 | ✅ |
| 3.1 | PR-A4 | 1 | ✅ **shipped 2026-05-07** (partial — `_ZERO_GUARD` rename deferred to backlog) |
| 3.2 | PR-A4 | 1 | ✅ **shipped 2026-05-07** |
| 3.3 | PR-A4 | 1 | ✅ **shipped 2026-05-07** |
| 3.4 | PR-C2 | 4 | ✅ |
| 3.5 | PR-C2 | 4 | ✅ |
| 3.6 | PR-C3 | 4 | ✅ |
| 3.7 | PR-C3 | 4 | ✅ |
| 8.1 | PR-A6 | 1 | ✅ **shipped 2026-05-07** (ARCH:1626-1627 amended + invariant paragraph added) |
| 8.2 | PR-A5 (interim) + PR-C2 (final) | 1 + 4 | ✅ |
| 8.3 | PR-A5 | 1 | ✅ **shipped 2026-05-07** (testing-and-ci.md Guard 1 description narrowed per PR-18) |
| 8.4 | PR-C1 | 4 | ✅ |
| 8.5 | PR-C2 | 4 | ✅ |
| 8.6 | PR-A6 (partial) + PR-C3 (complete) | 1 + 4 | ✅ **partial 2026-05-07** (Phase-2 retrospective sign-convention section filled; rest of retros owed by PR-C3) |
| 8.7 | PR-C3 | 4 | ✅ |

All 21 valid findings + 7 §8 docs findings closed. Finding 2.3 explicitly skipped (cosmetic,
structurally consistent naming).

**Conditional PRs** (not tied to findings; gated on Sprint 0 decisions):
- **PR-A7-simple** or **PR-A7-hybrid** — model default switch per Decision 0.E ablation outcome.
  Skipped entirely if ablation rejects switch. See §7 (Sprint 4) for spec.

---

## §9. Validation gates per PR

Every PR in this plan must satisfy:

1. `pytest` — full suite green (1670 + any new tests for the PR)
2. Architecture guards — 8/8 green (`tests/architecture/`)
3. `mypy --strict` (where applicable) — no new errors
4. `families.md` CI gate — green (orphan list updated when relevant)
5. For physics-changing PRs (PR-A6, PR-BFS-1): live-LLM smoke test on 3+ acceptance fixtures
6. Branch-protected merge — no `--no-verify`

PRs that change a documented contract (PR-A1, PR-A2, PR-A6, PR-BFS-1) must also:
- Add an entry to `plan-deviations.md`
- Update the relevant ARCHITECTURE.md section in the same PR

---

## §10. Total budget summary

| Sprint | Days | Code LOC | Doc lines | Findings closed |
|---|---|---|---|---|
| Sprint 0 (decisions) | 1-2 | 0 | ~250 (5 decision artifacts) | 0 directly |
| Sprint 1 (foundations) | 2-3 | ~150 | ~80 | 11 (1.1, 1.2, 1.4, 1.5, 1.6, 1.7, 3.1, 3.2, 3.3, 8.1, 8.3 + interim 8.2) |
| Sprint 2 (Stage 3 + spike) | 1 | ~80 | ~30 | 1 (1.3) |
| Sprint 3 (BFS A′-alone + Rich DAG) | 2-2.5 | ~710-810 | ~120 | 2 (2.1, 2.2) |
| Sprint 4 (cleanup) | 1-2 | ~400 | ~80 | 13 (2.4, 2.5, 2.6, 2.7, 2.8, 3.4, 3.5, 3.6, 3.7, 8.4, 8.5, 8.6, 8.7 + final 8.2) |
| **TOTAL** | **7-9** | **~1340-1440** | **~460** | **27 (21 valid findings + 7 §8 docs; finding 2.3 skipped as cosmetic-consistent; counts include partial-credit splits like 8.2/8.6 across two sprints)** |

---

## §11. What we explicitly defer

- **Option B (Stage 2 banned-orphans fallback)**: dropped from v3.0 scope after 2026-05-05
  critical review (see §1.A). Re-evaluate in v3.x ONLY if empirical data shows A′-alone insufficient
  AND the matcher genuinely needs the runtime savings (cloud cache-once execution model makes
  this unlikely).
- **Option F (adaptive `max_paths` calculator)**: documented as v3.x scope per Decision 0.C.
- **Matcher implementation** (the consumer of `RuleNode.role` and disjunction-aware activation
  routes): v3.x scope; only contract surfaces in v3.0 via §14.
- **Local/cloud DiscoveryConfig split** (`DEPLOYMENT_TIER` env var): rejected — single
  cap=20_000 default everywhere; Streamlit dev inspector paginates display, not data.
- **Algebraic-equivalence orphan grouping** (`RuleNode.alternative_routes` for symbolically
  equivalent algebraic paths): v3.x scope; v3.0 matcher does direct path matching only.
- **Persisted Phase 0 calibration cache** (per-fixture collapse-factor history): v3.x; defer
  until rule library evolves enough to justify recalibration cadence.
- **Finding 2.3** (`dy_dy::` cosmetic): noted in review doc as "skipped — structurally consistent
  naming convention".

---

## §12. Risks and mitigations

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| PR-A6 acceptance fixtures shift values after sign-convention flip | **Very Low (audited)** | Low | **Audit 2026-05-06 verified zero acceptance fixture impact**: no current fixture combines external decomposed force with inclined surface, so no `expected_paths.json` regeneration needed. 4 deterministic unit-test value flips (same class, mechanical). See spot-check §6.A. |
| PR-A4 narrowing `ValueError` catch unmasks a previously-hidden bug elsewhere | Low | Medium | Full test suite catches; `RuleSkipped` is explicit and greppable |
| PR-B1 (Stage 3) flips outcome_code on existing fixtures | Medium | Low-Medium | Run full acceptance pre-merge; document any flips in `plan-deviations.md` |
| PR-BFS-1 dedup bug — wrong fingerprint causes false-merge across distinct cores | Low | High | Soundness test: pre/post A′ same set of `frozenset(contributing_rules)` discovered (use legacy `frozenset(variant_id)` baseline as oracle source) |
| PR-DAG-1 `_dedupe_routes` drops non-redundant route by mistake | Low | Medium | Property-test: post-dedupe routes are pairwise incomparable; for every dropped route there exists a kept route that subsumes it |
| Phase 0 spike returns collapse-factor < 2× on multiple fixtures (genuine strategy diversity) | Low-Medium | Low | A′-alone still ships; cloud cap=20_000 is the response; if any fixture exceeds 20k unique cores, raise selectively |
| Streamlit rich renderer slow / unreadable on large DAGs | Medium | Low | Renderer is dev-only; production never sees DAGs; degraded inspector is not ship-blocking |
| User decides Option F is needed mid-implementation | Low | Medium | Decision 0.C has clear go/no-go gate; can be added in v3.x as orthogonal extension |
| Finding 2.3 cosmetic skip is later flagged as a real bug by another reviewer | Very low | Low | Add explicit skip note to the original review document with rationale |
| PR-A7 model switch (Sonnet) shows quality regression in production after ablation said OK | Low | Medium | Reversible by env var (`LLM_MODEL=claude-opus-4-7`); correction store catches schema-valid-but-semantically-poor extractions; monitor correction frequency post-switch |
| Decision 0.E ablation runs on confounded physics (PR-A6 not landed) | Low | High | Hard pre-requisite: Decision 0.E gated on PR-A6 ship; ablation script asserts current HEAD includes PR-A6 commit before submitting batch |

---

## §13. First action

**Sprint 0, Decision 0.A** ✅ **SEALED 2026-05-06**: spot-check at
`reviews/spot-checks/2026-05-04-slope-frame-convention.md` is written, signed off, and
includes a full consequence audit (§6.A) verifying very_low risk for PR-A6. Sprint 1
PR-A6 unblocked.

**Sprint 0, Decision 0.D** ✅ **SEALED 2026-05-06**: spot-check at
`reviews/spot-checks/2026-05-05-correction-store-disposition.md` is written and signed off.
Decision: delete the generic `llm_core/correction_store.py` (Option b); 9 doc edits across
5 files; physics-specific `PhysicsCorrectionStore` stays untouched. Sprint 4 PR-C2 unblocked.

**Sprint 0, Decision 0.E** (timing-flexible): the model ablation per batch ingestion spot-check §A1
can run any time AFTER PR-A6 lands. Optionally start the script scaffolding in `scripts/ablation/`
during Sprint 1 so the batch can submit immediately when PR-A6 ships.

**Already done** (no longer pending — completed during planning):
- BFS spot-check amendment with A′-alone correction → §0 added 2026-05-05
- Batch ingestion spot-check addendum §A1 (model ablation design) → added 2026-05-05
- Slope-frame convention spot-check → written + signed-off + audited 2026-05-06
- CorrectionStore disposition spot-check → written + signed-off + audited 2026-05-06

Sprint 0 design phase **complete except for Decision 0.E** (which can run during/after
Sprint 1). All Sprint 1 PRs (A1–A6) and Sprint 4 PR-C2 are now design-unblocked. Once A6
lands, Phase 0 spike runs and Sprint 2/3 unblock. Sprint 3's PR-BFS-1 and PR-DAG-1 ship
together. Sprint 4 PR-A7 ships only if Decision 0.E ablation results justify it.

---

## §14. Rich DAG model — binding specification

This is the **binding spec** for the data shapes introduced in PR-DAG-1 and consumed by PR-BFS-1.
All BFS-side and matcher-side code MUST conform to the semantics defined here.

### §14.A — `ActivationContext`

A relational description of what must be true for a rule to fire. **Does not encode topological
positions** — positions depend on dynamic ordering decisions made by the path consumer
(matcher) at evaluation time.

```python
@dataclass(frozen=True)
class ActivationContext:
    """Conditions required for a rule to fire at the moment it is consumed.
    
    All four prereq sets are conjunctive: ALL of contributing_prereqs,
    orphan_prereqs, explicit_inputs_needed, and implied_inputs_needed
    must be satisfied for this route to activate the rule.
    """
    
    # Contributing rule_ids that must have appeared in the consumer's earlier sequence.
    contributing_prereqs: frozenset[str]
    
    # Orphan rule_ids that must have appeared in the consumer's earlier sequence.
    # Captures orphan→orphan dependency chains.
    orphan_prereqs: frozenset[str]
    
    # Render strings of explicit givens (from exercise.known) that must exist.
    # Givens are positionless — always available — so this set is informational
    # for the matcher (e.g. to give "this rule needed an explicit given X" feedback).
    explicit_inputs_needed: frozenset[str]
    
    # Render strings of implied givens (from regime preloading) that must exist.
    # Same positionless semantic.
    implied_inputs_needed: frozenset[str]
    
    # Informational lower bound of the contributing-chain layer at which this rule
    # MAY become available. Computed as max(layer_index of each rule in
    # contributing_prereqs); 0 if contributing_prereqs is empty.
    # NOT used for validation — the actual earliest position depends on where the
    # student/consumer placed any orphan_prereqs. Used only by dev inspector for
    # human-readable hints.
    contributing_layer_min: int
```

### §14.B — `RuleNode`

A single rule firing within a `PathDAG`, with full semantic context.

```python
@dataclass(frozen=True)
class RuleNode:
    rule_id: str
    family: str
    formula_text: str
    role: Literal["contributing", "orphan"]
    
    produces: str                     # render string of produced quantity
    consumes: tuple[str, ...]         # render strings of input quantities (in needs order)
    
    # Activation routes — DISJUNCTION semantics. The rule activates iff ANY route's
    # prereqs are satisfied (within-route conjunction; across-route disjunction).
    activation: ActivationContext
    alternative_activations: tuple[ActivationContext, ...]
    # Invariant: routes are pairwise incomparable. If route_i's prereqs ⊆ route_j's
    # prereqs (component-wise across all four sets), route_j is redundant and is
    # dropped during _dedupe_routes(). Maintained by merge_dags() during A′ merge.
    
    # rule_ids in the same path that consume this rule's `produces` quantity.
    # Empty for terminal nodes (e.g. terminal orphans, or the final goal-producing rule).
    feeds_into: frozenset[str]
    
    @property
    def all_routes(self) -> tuple[ActivationContext, ...]:
        """Convenience: every activation route as one tuple."""
        return (self.activation,) + self.alternative_activations
```

### §14.C — `PathDAG` (augmented)

```python
@dataclass(frozen=True)
class PathDAG:
    """Partial-order rule graph for one Path, enriched with semantic context.
    
    Post A′ merge: a single PathDAG represents one fingerprint group
    (`frozenset(contributing_rules)`), with `nodes` containing the contributing
    core PLUS the union of orphans discovered across all merged paths in the group.
    Each orphan's RuleNode carries the activation routes from every merged path
    where it appeared (deduped via _dedupe_routes).
    """
    
    nodes: Mapping[str, RuleNode]                        # rule_id → RuleNode
    contributing_rules: frozenset[str]                   # invariant within fingerprint group
    
    # Quantity-level provenance: for each consumer rule, maps the rendered quantity
    # name it consumes to the rule_id that produced it (within this DAG).
    # Replaces the old `dependencies` rule_id-to-rule_id map with finer granularity:
    # the renderer can label every edge with the actual quantity flowing through it.
    consumes_from: Mapping[str, Mapping[str, str]]
    # Example: consumes_from["energy.kinetic::Em::launch_0::b1"]["v|launch_0|b1"]
    #          = "kinematics.const_accel::v_from_v0_a_t::launch_0::contact_1::b1"
    
    explicit_inputs: frozenset[str]                      # render strings from exercise.known
    implied_inputs: frozenset[str]                       # render strings from regime preloading
    
    # ---- Backward-compat properties (derived) ----
    @property
    def rules(self) -> frozenset[str]:
        return frozenset(self.nodes.keys())
    
    @property
    def dependencies(self) -> Mapping[str, frozenset[str]]:
        return {
            rid: frozenset(self.consumes_from.get(rid, {}).values())
            for rid in self.nodes
        }
```

### §14.D — Matcher contract (disjunction-aware activation evaluation)

The matcher (v3.x scope) MUST evaluate rule activation against student submissions per the
following pseudocode. Any matcher implementation that diverges from this is non-conformant.

```python
def is_activated(
    rule_node: RuleNode,
    student_step_idx: int,
    student_steps: list[StudentStep],
    explicit_inputs: frozenset[str],
    implied_inputs: frozenset[str],
) -> tuple[bool, ActivationContext | None]:
    """Returns (activated, the_satisfied_route) — or (False, None) if no route satisfied."""
    
    earlier_rule_ids: frozenset[str] = frozenset(
        s.rule_id for s in student_steps[:student_step_idx]
    )
    
    for route in rule_node.all_routes:
        all_satisfied = (
            route.contributing_prereqs <= earlier_rule_ids
            and route.orphan_prereqs <= earlier_rule_ids
            and route.explicit_inputs_needed <= explicit_inputs
            and route.implied_inputs_needed <= implied_inputs
        )
        if all_satisfied:
            return True, route
    
    return False, None
```

Feedback policy when activation fails (informative, not normative — matcher impl chooses):
- If exactly one route was "almost satisfied" (missing 1 prereq), suggest that prereq
- If multiple routes were "almost satisfied", surface the route with the fewest missing prereqs
- If the rule is `role == "orphan"` and not present in the student's submission, do NOT penalize
  — orphans are valid-but-ancillary and never required

### §14.E — `merge_dags()` semantics

When two `PathDAG`s A and B share a `frozenset(contributing_rules)` fingerprint, A′ calls
`merge_dags(A, B)` to produce a single enriched DAG.

```python
def merge_dags(existing: PathDAG, incoming: PathDAG) -> PathDAG:
    # contributing_rules invariant: equal by fingerprint precondition.
    
    merged_nodes: dict[str, RuleNode] = dict(existing.nodes)
    
    for rule_id, new_node in incoming.nodes.items():
        if rule_id not in merged_nodes:
            # Novel orphan from incoming — copy verbatim.
            merged_nodes[rule_id] = new_node
            continue
        
        old_node = merged_nodes[rule_id]
        # Same rule, possibly with different activation route.
        combined_routes = old_node.all_routes + new_node.all_routes
        deduped = _dedupe_routes(combined_routes)
        # Reassemble: head is primary, tail are alternatives.
        merged_nodes[rule_id] = replace(
            old_node,
            activation=deduped[0],
            alternative_activations=deduped[1:],
        )
    
    return PathDAG(
        nodes=merged_nodes,
        contributing_rules=existing.contributing_rules,
        consumes_from={**existing.consumes_from, **incoming.consumes_from},
        explicit_inputs=existing.explicit_inputs | incoming.explicit_inputs,
        implied_inputs=existing.implied_inputs | incoming.implied_inputs,
    )

def _dedupe_routes(routes: tuple[ActivationContext, ...]) -> tuple[ActivationContext, ...]:
    """Keep only pairwise-incomparable routes (drop dominated/duplicate)."""
    keep: list[ActivationContext] = []
    for r in routes:
        if any(_is_subset(k, r) for k in keep):
            # An already-kept route is a subset of r → r is dominated.
            continue
        # Drop any kept route that r dominates.
        keep = [k for k in keep if not _is_subset(r, k)]
        keep.append(r)
    return tuple(keep)

def _is_subset(a: ActivationContext, b: ActivationContext) -> bool:
    """a's prereqs ⊆ b's prereqs across all 4 sets (componentwise)."""
    return (
        a.contributing_prereqs <= b.contributing_prereqs
        and a.orphan_prereqs <= b.orphan_prereqs
        and a.explicit_inputs_needed <= b.explicit_inputs_needed
        and a.implied_inputs_needed <= b.implied_inputs_needed
    )
```

### §14.F — Worked example (matches user's terminology)

Example fixture: a goal-reaching path with two orphans.

**Orphan A: «activates after 2-3 contributing equations and 1 explicit given»**
```python
RuleNode(
    rule_id="energy.kinetic::Em_from_v_m::contact_1::b1",
    family="energy.kinetic",
    role="orphan",
    produces="Em|contact_1|b1",
    consumes=("m|b1", "v|contact_1|b1"),
    activation=ActivationContext(
        contributing_prereqs=frozenset({
            "kinematics.const_accel::v_from_v0_a_t::launch_0::contact_1::b1",
            "structural.x_composition::vx_from_v_phi::launch_0::b1",
            "kinematics.const_accel::t_from_v0_v_a::launch_0::contact_1::b1",
        }),
        orphan_prereqs=frozenset(),
        explicit_inputs_needed=frozenset({"m|b1"}),
        implied_inputs_needed=frozenset(),
        contributing_layer_min=3,
    ),
    alternative_activations=(),
    feeds_into=frozenset(),
)
```

**Orphan B: «activates after 1 implied given + 1 contributing equation»**
```python
RuleNode(
    rule_id="dynamics.weight_y::w_from_m_g::launch_0::contact_1::b1",
    family="dynamics.weight_y",
    role="orphan",
    produces="w|launch_0|contact_1|b1",
    consumes=("m|b1", "g"),
    activation=ActivationContext(
        contributing_prereqs=frozenset({
            "kinematics.const_accel::v_from_v0_a_t::launch_0::contact_1::b1",
        }),
        orphan_prereqs=frozenset(),
        explicit_inputs_needed=frozenset({"m|b1"}),
        implied_inputs_needed=frozenset({"g"}),
        contributing_layer_min=1,
    ),
    alternative_activations=(),
    feeds_into=frozenset(),
)
```

**Orphan with disjunctive activation: «activates from orphan_3 OR (orphan_4 + orphan_6)»**
```python
RuleNode(
    rule_id="orphan_X",
    role="orphan",
    activation=ActivationContext(
        contributing_prereqs=frozenset(),
        orphan_prereqs=frozenset({"orphan_3"}),
        explicit_inputs_needed=frozenset(),
        implied_inputs_needed=frozenset(),
        contributing_layer_min=0,
    ),
    alternative_activations=(
        ActivationContext(
            contributing_prereqs=frozenset(),
            orphan_prereqs=frozenset({"orphan_4", "orphan_6"}),
            explicit_inputs_needed=frozenset(),
            implied_inputs_needed=frozenset(),
            contributing_layer_min=0,
        ),
    ),
    # ...
)
```

The matcher checks: was orphan_3 written earlier? OR were both orphan_4 AND orphan_6 written
earlier? Either suffices.

---

*End of unified implementation plan.*
