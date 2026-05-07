---
status: design
date: 2026-05-08
author: Claude (Opus 4.7, 1M context)
scope: Sprint 4 execution plan — UX-first ordering (PR-UI-1 + PR-C1 + 0.E + PR-A7
       + PR-C2 + PR-C3). Closes ~13 remaining valid findings + the user-requested
       Streamlit 3-window split. Companion to `2026-05-08-sprint3-execution-plan.md`
       (which closed Sprint 3 PR-DAG-1 + PR-BFS-1).
branch: travel-analysis
HEAD_at_planning: 01d1454  # PR-BFS-1 ship — Sprint 3 ✅ COMPLETE
prerequisites:
  - findings/2026-05-04-findings-plus-bfs-implementation-plan.md (master plan §7 PR-C1/C2/C3 + §7 PR-A7)
  - findings/2026-05-08-sprint3-execution-plan.md (Sprint 3 closeout reference)
  - findings/2026-05-08-sprint3-methodology.md (methodology lite — re-applied here)
  - Sprint 3 ✅ shipped (`a280911`, `86b0421`, `01d1454`)
total_estimated_effort: 14-17 working hours across 2-3 sessions
findings_closed_this_sprint: 2.4, 2.5, 2.6, 2.7, 2.8, 3.4, 3.5, 3.6, 3.7, 8.4, 8.5, 8.6 complete, 8.7
                             + 8.2 finalized (interim Sprint 1) = 13 findings
plus_user_request: PR-UI-1 (Streamlit 3-window split + DiscoveryConfig sliders)
plus_decision: 0.E (model ablation Opus vs Sonnet vs Haiku) + conditional PR-A7
---

# Sprint 4 Execution Plan — UX-first cleanup batch

> **Purpose**: persist the step-by-step execution plan for Sprint 4 as a standalone
> reference. Master plan §7 (PR-C1/C2/C3) + §7 PR-A7 contain the high-level specs;
> this document fixes **per-PR execution order, dependencies, validation gates, and
> recommended sessions split**. Use as the entry point when picking up Sprint 4 work.

---

## §1. Status snapshot at planning time

```
✅ Sprint 0: 4/5 sealed (0.A, 0.B, 0.C-no, 0.D | 0.E pending — addressed in this sprint)
✅ Sprint 1: 6/6 PRs (A1, A2, A3, A4, A5, A6)
✅ Sprint 2: 2/2 (Phase 0 spike + PR-B1)
✅ Sprint 3: 2/2 (PR-DAG-1 a280911 + 86b0421; PR-BFS-1 01d1454) — A′ ships
⏸️  Sprint 4: 0/3 — DESIGNED, READY TO EXECUTE
⏸️  PR-A7 (CONDITIONAL on 0.E)
⏸️  PR-UI-1 (user-requested 2026-05-08 — not master-plan-tracked)
```

**16 of 21 valid findings closed** + 6/7 §8 docs findings closed. Sprint 4 closes 13
more findings, finalizes 8.2, and clears the §8 docs backlog (8.4, 8.5, 8.6, 8.7).

**No blockers**: every prerequisite for every PR in this sprint has shipped.

**Algorithmic state**: BFS solver is feature-complete for v3.0. Sprint 4 work is
**100% non-algorithmic** (UX surface + cleanup + docs + cost optimization). The only
behavior change comes from `dynamics_laws.py` g-rule emission cleanup in PR-C2 —
expected to shift `_UNIQUE_CORES_BASELINE` for some fixtures (legitimate, not bug).

---

## §2. Sprint 4 = 6 PRs in dependency-aware sequence

### Ordering rationale

The user-requested Streamlit 3-window split (PR-UI-1) **shares scope with PR-C1**
(both touch Streamlit). Doing them separately means restructuring Streamlit twice.
Fix: ship PR-UI-1 first as the foundation (pages structure + DiscoveryConfig sliders),
then PR-C1 builds the Diagnostics panel inside the new structure.

0.E ablation has no PR dependencies and is timing-flexible — running it mid-sprint
keeps the cost decision fresh; PR-A7 (conditional 10-50 LOC switch) lands immediately
after if ablation says go.

PR-C2 includes a dynamics-rule emit cleanup that **may shift `_UNIQUE_CORES_BASELINE`
counts**. Running it after PR-C1 + 0.E + PR-A7 keeps the algorithmic surface stable
while UX/research stabilize.

PR-C3 is pure docs — saved for last (zero risk, zero algorithmic value, signals sprint
closeout).

### Order ≡ Option A (UX-first, dependency-aware)

| # | PR | Effort | Closes findings | Risk | Foundation for |
|---|---|---:|---|---|---|
| 1 | **PR-UI-1** | 2.5h | (user request) | Low (UI only) | PR-C1 |
| 2 | **PR-C1** | 3h | 2.6, 2.7, 2.8, 8.4 | Medium (live Streamlit verify) | — |
| 3 | **0.E ablation** | 2-3h | (Decision 0.E) | Low (read-only metrics) | PR-A7 |
| 4 | **PR-A7** | 30-60min | (Decision 0.E follow-up) | Low (env-var reversible) | — |
| 5 | **PR-C2** | 3-4h | 2.4, 2.5, 3.4, 3.5, 8.5 + 8.2 final | Medium (baseline shift expected) | — |
| 6 | **PR-C3** | 3-4h | 3.6, 3.7, 8.6 complete, 8.7 | Zero (pure docs) | — |

**Total**: 14-17h spread across 2-3 sessions (see §10).

---

## §3. Decisions sealed (do not re-litigate)

| Decision | Choice | Sealed in |
|---|---|---|
| Sprint 4 order: cleanup-first vs UX-first | **UX-first (Option A)** | This doc §2 |
| PR-UI-1 included in Sprint 4 (vs separate "PR-UI" sprint) | Bundled — Streamlit scope shared with PR-C1 | This doc §2 |
| Generic `CorrectionStore` deletion | Option b — delete | spot-checks/2026-05-05-correction-store-disposition.md §5 (Decision 0.D) |
| Finding 2.3 cosmetic skip | Skipped (structurally consistent naming) | Master plan §11 |
| Option B (Stage 2 banned-orphans fallback) | Dropped from v3.0 | Master plan §1.A |
| Option F (adaptive `max_paths`) | v3.x scope | Master plan §11 + Decision 0.C |
| 0.E timing | Mid-sprint (after PR-C1, before PR-C2) | This doc §2 |
| Methodology lite (§3.1–§3.5) | Re-applied per PR | sprint3-methodology.md (carries over) |

---

## §4. PR-UI-1 — Streamlit 3-window split (~2.5h)

**Goal**: split the single-page Streamlit app into 3 pages (Exercise, LLM, Teacher)
with DiscoveryConfig sliders and shared sidebar. Foundation for PR-C1's Diagnostics
panel.

**Spec source**: user request 2026-05-08 conversation (no master-plan entry).

### Files

| Path | Change |
|---|---|
| `prototype_v3/interfaces/streamlit/app.py` | Slim — landing page + global mode + state init only |
| `prototype_v3/interfaces/streamlit/pages/1_📋_Exercise.py` | NEW — statement input + parsed_exercise editor + DiscoveryConfig sliders + Run button |
| `prototype_v3/interfaces/streamlit/pages/2_🤖_LLM_Inspector.py` | NEW — moves `_render_llm.py` invocation |
| `prototype_v3/interfaces/streamlit/pages/3_🎓_Teacher_View.py` | NEW — moves `_render_teacher.py` invocation |
| `prototype_v3/interfaces/streamlit/_render_dag.py` | (unchanged — already PR-DAG-1 enriched) |
| `prototype_v3/interfaces/streamlit/_render_llm.py` | (unchanged — page imports it) |
| `prototype_v3/interfaces/streamlit/_render_teacher.py` | (unchanged — page imports it) |
| `prototype_v3/interfaces/streamlit/_render_usage_sidebar.py` | (unchanged — sidebar shared via app.py) |

### Step-by-step

1. **Create `pages/` directory** with `__init__.py` (empty). ~2min
2. **Move `result` + `discovery_config` to `st.session_state`** in app.py. Keys:
   `result`, `discovery_config`, `mode`, `statement_text`, `extraction_payload`. ~30min
3. **Create page 1** with form + DiscoveryConfig sliders:
   ```python
   with st.expander("Discovery config", expanded=False):
       max_paths = st.slider("max_paths", 50, 20_000, 20_000, step=50,
           help="A′ cap. Counts UNIQUE cores post-PR-BFS-1.")
       max_depth = st.slider("max_depth", 3, 30, 10,
           help="BFS depth cap.")
       max_total_states_log10 = st.slider("max_total_states (log₁₀)", 4, 7, 6,
           help="Adversarial-input safety cap on visited-set size.")
   ```
   Wire to `DiscoveryConfig`, persist in `st.session_state`. ~30min
4. **Create page 2 + page 3** delegating to existing render helpers + reading from
   `st.session_state["result"]`. ~30min
5. **Slim `app.py`** to landing page + global state init + sidebar mount. ~15min
6. **Manual visual test** — 2 fixtures end-to-end (Exercise → LLM → Teacher),
   verify rendering + state persistence + slider effects. ~30min
7. **Self-review §3.4 checklist** + commit. ~15min

### Validation gates

- [ ] All 4 pages render without import errors
- [ ] State persists across page navigation (no re-run on click)
- [ ] DiscoveryConfig sliders actually affect path count (verify max_paths=10
      saturates `multi_goal_simple/gamma`)
- [ ] Sidebar usage widget shows on all pages
- [ ] Manual visual test on `free_fall_simple` + `multi_goal_simple`
- [ ] No new pytest failures (pages aren't unit-tested but architecture guards run)
- [ ] mypy --strict on touched files

### Commit message style

```
PR-UI-1: Streamlit 3-window split + DiscoveryConfig sliders

WHY: solo+AI workflow benefits from per-surface deep-dives (exercise input,
LLM inspector, teacher view); single-page tabs forced visual context-switch
within the same browser real estate. DiscoveryConfig sliders make BFS limit
behaviour debuggable from the UI without code edits.

WHAT: pages/ restructure (1_Exercise, 2_LLM_Inspector, 3_Teacher_View);
state moved to st.session_state; sliders for max_paths / max_depth /
max_total_states (log₁₀); sidebar usage widget shared.

NOT TIED TO any master-plan finding — per user request 2026-05-08.
```

---

## §5. PR-C1 — Streamlit Diagnostics panel + adapter hardening (~3h)

**Goal**: surface the PR-B1 reachability diagnostics (`blocking_fields`,
`warning_codes`, `issues`) in the Teacher tab, plus harden the cache+session
boundary and exception-catching surface.

**Spec source**: master plan §7 PR-C1.

**Closes findings**: 2.6 (`@st.cache_resource` per-session race), 2.7
(`_render_dag.py:78` overly-broad except), 2.8 (`_render_llm.py:120` JSON parse
failure silent), 8.4 (PhysicsCorrectionStore race fix in `app.py:41-44`).

### Files

| Path | Change |
|---|---|
| `interfaces/streamlit/app.py` | Cache vs session-state split; tighten suppressions |
| `interfaces/streamlit/_render_teacher.py` | NEW Diagnostics panel (the carry-over from PR-B1) |
| `interfaces/streamlit/_render_dag.py` | Narrow `except Exception` |
| `interfaces/streamlit/_render_llm.py` | Catch `json.JSONDecodeError` specifically |
| `llm_core/anthropic_adapter.py` | Add invariant assert on `system_msgs` |

### Step-by-step (per master plan §7 PR-C1)

1. **`app.py:41-44` cache split** — cached client/adapter (immutable) +
   `st.session_state["cumulative_usage"]` per session +
   `PhysicsCorrectionStore` per-session-or-`filelock`-protected. ~30min
2. **`app.py:106-107`** — narrow or drop `contextlib.suppress(Exception)` for
   sidebar (non-critical). ~10min
3. **`_render_dag.py:78`** — narrow to `(graphviz.ExecutableNotFound, ImportError)`.
   ~10min
4. **`_render_llm.py:120`** — catch `json.JSONDecodeError`; surface payload via
   `st.warning` instead of silent degradation. ~15min
5. **`anthropic_adapter.py:208-216`** — add `assert len(system_msgs) <= 1` or
   `ValueError`. ~15min
6. **NEW Diagnostics panel** in `_render_teacher.py` (the PR-C1 deliverable):
   - Collapsible "📋 Diagnostics" section above goal selector when
     `outcome_code != "ready"`
   - Per-goal `blocking_fields` (root blockers from PR-B1)
   - `warning_codes` (e.g. `collision_out_of_scope_v3`)
   - `issues` (Stage 1/2 ingestion issues)
   - Format: per-goal collapsible, code-styled blocker list, anchor to goal panel
   - UX: "Add the following to the exercise statement so the goal becomes
     reachable: \<list\>"
   - Hidden when `outcome_code == "ready"` (no diagnostic noise)
   ~60min
7. **Manual visual test** — load `encounter_simple` (DRAFT, has fallback +
   warning_codes); verify Diagnostics panel surfaces correctly. ~20min
8. **Self-review checklist + commit**. ~20min

### Validation gates

- [ ] All Streamlit pages render without errors
- [ ] Diagnostics panel hidden on `ready` outcomes; visible on `fallback`
- [ ] `blocking_fields` render readable (code-styled, copy-able)
- [ ] Manual test: `encounter_simple` shows `collision_out_of_scope_v3` warning
- [ ] mypy --strict on 5 changed files
- [ ] No new pytest failures (Streamlit not unit-tested; architecture guards run)
- [ ] PhysicsCorrectionStore concurrent-write test (write 2 corrections from
      simulated parallel sessions; verify no corruption — manual or
      unit-tested via `multiprocessing`)

---

## §6. Decision 0.E — Model ablation (~2-3h)

**Goal**: measure Opus 4.7 vs Sonnet 4.6 vs Haiku 4.5 on 8 acceptance fixtures.
Determine if a switch is justified (5× cost reduction with Sonnet, 25× with Haiku).

**Spec source**: master plan §A1.5 (Decision 0.E ablation surface) + §12 risk row
(0.E gated on PR-A6 ship — already shipped).

### Files

| Path | Change |
|---|---|
| `prototype_v3/scripts/ablation_run.py` | NEW — ablation harness, runs 3 models × 8 fixtures, compares accuracy + token usage |
| `prototype_v3/docs/implementation/reviews/spot-checks/2026-05-08-model-ablation-results.md` | NEW — report with per-category accuracy + cost breakdown + go/no-go recommendation |

### Step-by-step

1. **Write `ablation_run.py`** — for each fixture:
   - Run live extraction with each model
   - Compare extracted `parsed_exercise` to fixture's stored version
   - Track: extraction accuracy (Pydantic-equality + per-field diff), input
     tokens, output tokens, latency
   ~60min
2. **Run ablation** — 3 × 8 = 24 live calls. Account for ~0.5-1$ in costs.
   Log to ablation results dir. ~30min wall-time + ~30min curation
3. **Write report** — per-category table (kinematics, energy, multi-body,
   inclined, encounter), recommendation. Format:
   ```
   | Model | Accuracy | Avg input | Avg output | Cost/run | vs Opus |
   ```
   ~30min
4. **Decision artifact** — append to plan-deviations.md: "Decision 0.E sealed
   YYYY-MM-DD: Sonnet adopted / rejected because <reason>". ~10min

### Validation gates

- [ ] All 24 calls complete without exceptions
- [ ] Per-fixture accuracy ≥ 0.9 across categories where Opus is also ≥ 0.9
      (the bar for switching)
- [ ] Cost numbers sourced from `usage` (input + output tokens × per-token rate)
- [ ] Report includes go/no-go recommendation with rationale

### Outcomes

- **Sonnet matches ≥90% all categories** → ship PR-A7-simple (default switch)
- **Sonnet matches ≥90% in extraction but drops elsewhere** → ship PR-A7-hybrid
- **Sonnet drops below threshold in any critical category** → reject switch,
  record in plan-deviations, skip PR-A7 entirely

---

## §7. PR-A7 (CONDITIONAL) — Model selection finalize (~30-60min)

**Skip entirely** if 0.E rejects switch.

### Variant A: PR-A7-simple (~10 LOC)

```python
# bootstrap/settings.py:44
llm_model: str = "claude-sonnet-4-6"   # was "claude-opus-4-7"
```

Plus plan-deviations entry. **Reversible by env var** `LLM_MODEL=claude-opus-4-7`.

### Variant B: PR-A7-hybrid (~50 LOC)

```python
@dataclass(frozen=True)
class BootstrapSettings:
    llm_model_extraction: str = "claude-sonnet-4-6"
    llm_model_matching: str = "claude-opus-4-7"
    llm_model_correction: str = "claude-opus-4-7"
```

Container threads the right model to each adapter call site.

### Validation gates

- [ ] Container constructs correct adapter per model
- [ ] Live smoke test on 1 fixture confirms new default fires
- [ ] plan-deviations entry references the 0.E ablation report

---

## §8. PR-C2 — DRY + spec drift cleanup (~3-4h)

**Goal**: delete dead code, fix one rule-emit duplication, finalize finding 8.2.

**Spec source**: master plan §7 PR-C2.

**Closes findings**: 2.4 (`dynamics_laws.py:198-206` g-rule emission per body),
2.5 (`prompt_builder.get_response_format()` dead branch), 3.4 + 8.2 (Generic
CorrectionStore deletion per Decision 0.D), 3.5 (`generate_path_trees.py` CLI
exit code), 8.5 (`evaluate_submission.py` defer pattern).

### Files

11 files affected:
- Code: `prompt_builder.py`, `correction_store.py` (delete), `__init__.py`
  (remove re-export), CLI files, `dynamics_laws.py`
- Docs: `ARCHITECTURE.md` (3 sections), `migration-and-risks.md`, `pr-details.md`
- Tests: `test_correction_store.py` (delete)

### Step-by-step (per master plan §7 PR-C2)

1. **`prompt_builder.get_response_format()`** (lines 562-582) — delete or
   `raise NotImplementedError("OpenAI deferred to v3.x; Anthropic uses tool-use")`;
   remove from `__all__`. ~10min
2. **`dynamics_laws.py:198-206`** — emit g-rule **once per body** (first-segment
   id), not per segment. ~30min
   - **⚠️ Risk**: may shift `_UNIQUE_CORES_BASELINE` counts. Run acceptance suite
     after fix; update baseline with explicit accept + commit message rationale.
3. **Generic CorrectionStore deletion** (Decision 0.D Option b):
   - Delete `prototype_v3/llm_core/correction_store.py` (47 LOC)
   - Delete `prototype_v3/tests/llm_core/test_correction_store.py` (129 LOC)
   - Remove re-export from `prototype_v3/llm_core/__init__.py:30` + `__all__:35`
   - Amend 9 lines across 5 docs
   - Append plan-deviations entry per spot-check template (§5)
   ~60min
4. **`generate_path_trees.py`** — wrap orchestration in `try/except`,
   `sys.exit(3)` on uncaught. ~15min
5. **`evaluate_submission.py:7`** — convert module-level `raise NotImplementedError`
   to docstring-only deferral matching `openai_adapter.py` pattern. ~10min
6. **Update `_UNIQUE_CORES_BASELINE`** if step 2 shifted counts; document why
   in commit body. ~30min
7. **Self-review checklist + commit**. ~30min

### Validation gates

- [ ] All architecture import-graph guards green (CorrectionStore deletion may
      affect import topology)
- [ ] Acceptance suite passes (with baseline updated if step 2 shifted counts)
- [ ] CorrectionStore deletion: no `from prototype_v3.llm_core.correction_store`
      imports remain anywhere
- [ ] mypy --strict on touched files
- [ ] plan-deviations entry includes rationale for any baseline shifts

---

## §9. PR-C3 — Process gates + telemetry harvest (~3-4h)

**Goal**: complete the docs/process backlog. Pure markdown work.

**Spec source**: master plan §7 PR-C3.

**Closes findings**: 3.6 (families.md orphan tags), 3.7 (milestone files
M2-M7), 8.6 complete (Phase-2 + Phase-6 retrospectives), 8.7 (additional
milestone fills).

### Files

- `prototype_v3/subject_modules/physics/domain/families.md` — 11 orphan
  entries get `STATUS: reserved-for-v3.x`
- `prototype_v3/docs/implementation/reviews/milestones/M{2,3,4,5,6,7}.md` —
  fill cadence per `plan-deviations.md` "Process drift" entry
- `prototype_v3/docs/implementation/reviews/retrospectives/phase-2-physics-domain.md` —
  complete (sign-convention section already filled by PR-A6)
- `prototype_v3/docs/implementation/reviews/retrospectives/phase-6-*.md` — fill

### Step-by-step

1. **`families.md` orphan tagging** — for each of 11 orphan entries identified
   by the `test_orphan_entries_warning_only` test, add `STATUS: reserved-for-v3.x`
   line. ~30min
2. **Milestone files M2-M7** — walk each; fill or formally amend per
   plan-deviations "Process drift". Avoid re-litigating closed findings; just
   document what shipped. ~90min
3. **Retrospectives** — complete Phase-2 (rest of sections after sign-convention)
   and Phase-6 (fill from scratch using closed-PR list). ~60min
4. **Self-review + commit**. ~15min

### Validation gates

- [ ] `families.md` CI test still green (orphan list either consumed by fixtures
      or tagged with STATUS)
- [ ] All milestone files have non-placeholder content
- [ ] All retrospective files have non-placeholder content

---

## §10. Session breakdown options

The 14-17h budget can split as:

### Option A — three sessions (RECOMMENDED)

- **Session 1 (5.5h)**: PR-UI-1 + PR-C1 — Streamlit work bundled
- **Session 2 (3-4h)**: 0.E ablation + PR-A7 (if go) + PR-C2 start
- **Session 3 (4-5h)**: PR-C2 finish + PR-C3

Best for review cadence + each session ships something.

### Option B — two long sessions

- **Session 1 (8h)**: PR-UI-1 + PR-C1 + 0.E ablation
- **Session 2 (6-9h)**: PR-A7 + PR-C2 + PR-C3

Best for momentum; high cognitive fatigue near end of session 2.

### Option C — six small sessions (one PR each)

Most flexible scheduling but highest context-switch overhead.

---

## §11. First action when picking up Sprint 4

**Step 1 of PR-UI-1**: Create `prototype_v3/interfaces/streamlit/pages/`
directory with empty `__init__.py`. ~2 min.

After that, every step has its own §4 entry with file path, expected effort, and
validation action.

---

## §12. Risks + mitigations

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| PR-UI-1 page transitions lose `st.session_state` | Low | Medium | Pin state keys at app.py init; manual test all transitions |
| PR-C1 Diagnostics panel renders broken on `ready` outcomes | Medium | Low | Hide unless `outcome_code != "ready"`; manual test with `encounter_simple` (fallback) + `free_fall_simple` (ready) |
| PR-C1 PhysicsCorrectionStore concurrent-write race not actually fixed | Low | Medium | Test via 2-process `multiprocessing` write test; if no fix, fall back to per-session paths |
| 0.E ablation costs exceed budget | Very Low | Low | 24 calls ≈ $0.50-1; cap at 30 calls if any fixture loops |
| 0.E ablation shows confounded results (Sonnet drops in 1 category, OK in others) | Medium | Low | Decision tree spec'd in §6: simple vs hybrid vs reject |
| PR-A7 model switch shows quality regression in production | Low | Medium | Reversible by env var (`LLM_MODEL=claude-opus-4-7`); correction store catches schema-valid-but-poor extractions |
| PR-C2 dynamics fix shifts `_UNIQUE_CORES_BASELINE` | **High (expected)** | Low | Update baseline with explicit accept + rationale in commit; this is exactly the regression-pin's intended use |
| PR-C2 CorrectionStore deletion breaks import not yet caught | Low | Medium | Architecture guards + grep for `correction_store` references before/after; re-run full suite |
| PR-C3 milestone files invent fictional content | Low | Low | Strictly use closed-PR list + plan-deviations as source-of-truth |
| Sprint 4 reveals a missing finding from earlier review | Low | Low-Medium | Document in plan-deviations as new entry; do not re-open closed sprints |

---

## §13. Rollback plan

Sprint 4 is six distinct commits. Each can revert independently:

- **PR-UI-1 revert**: drop pages/ directory + revert app.py state moves. PR-C1
  becomes blocked until UI is restored OR redirected to single-page Diagnostics.
- **PR-C1 revert**: drop Diagnostics panel + revert adapter assert. UX regression
  only; logic unaffected.
- **0.E revert**: not applicable (read-only research). Report can be archived if
  superseded by future ablation.
- **PR-A7 revert**: env var override (`LLM_MODEL=claude-opus-4-7`); commit revert
  one-line.
- **PR-C2 revert**: dynamics fix may need to revert in lockstep with baseline
  update (otherwise tests fail). CorrectionStore deletion revert restores 47 LOC
  + 129 LOC tests + 9 doc lines.
- **PR-C3 revert**: pure docs; safe to amend or revert.

**Findings status under rollback**: closures stay attributed to the original
PR. If reverted, mark as "REOPENED in plan-deviations" with rationale.

---

## §14. Post-Sprint-4 status

Once all 6 PRs ship:

```
Findings closed: 21/21 valid (100%) + 7/7 §8 docs (100%)
  Sprint 1 (closed earlier): 1.1, 1.2, 1.4, 1.5, 1.6, 1.7
  Sprint 2 (closed earlier): 1.3
  Sprint 3 (closed earlier): 2.1, 2.2
  Sprint 4 (this sprint): 2.4, 2.5, 2.6, 2.7, 2.8, 3.4, 3.5, 3.6, 3.7,
                           8.4, 8.5, 8.6 complete, 8.7
  Plus 8.2 finalized; 8.6 partial (PR-A6) + complete (PR-C3)
  Plus 3.1 partial, 3.2, 3.3, 8.1, 8.3 (Sprint 1)

  Skipped: 2.3 (cosmetic, structurally consistent — noted)

Conditional:
  PR-A7: shipped or rejected per Decision 0.E

User-requested:
  PR-UI-1: shipped (Streamlit 3-window split + sliders)
```

**v3.0 is feature-complete** at this point. Remaining work is v3.x scope:
- Matcher implementation (consumer of `RuleNode.role` + disjunction routes)
- Local/cloud DiscoveryConfig split (rejected for v3.0)
- Persisted Phase 0 calibration cache
- Algebraic-equivalence orphan grouping
- Option F (adaptive `max_paths`)

---

## §15. Methodology lite (carries over from Sprint 3)

Per `findings/2026-05-08-sprint3-methodology.md`:

**Apply per PR**:
- §3.1 spec-first re-read of touched files before edit
- §3.2 TDD-ish for new public surfaces (e.g., Diagnostics panel contract)
- §3.3 commit-msg-as-PR-description format
- §3.4 self-review checklist pre-push (pytest + ruff + mypy + 60 architecture
  guards)
- §3.5 red flags watchlist (over-broad excepts, mutable defaults, etc.)

**Carry over from Sprint 3**:
- **Post-implementation review pattern**: launch independent agent for each
  non-trivial PR (PR-UI-1, PR-C1, PR-C2). Skip for trivial (PR-A7, PR-C3 docs-only).
- **Apply blocking fixes before commit**; defer non-blocking to next PR.

**Skip**:
- §3.6 Sprint 3 closeout doc — Sprint 4 closeout follows the same pattern; skip
  unless Sprint 5 is contemplated (none in v3.0 scope).

---

## §16. Cross-references

- Master plan: `findings/2026-05-04-findings-plus-bfs-implementation-plan.md`
  (§7 PR-C1/C2/C3 + §7 PR-A7 + §8 mapping table)
- Sprint 3 execution plan: `findings/2026-05-08-sprint3-execution-plan.md`
  (template + completed sister sprint)
- Methodology lite: `findings/2026-05-08-sprint3-methodology.md`
- Decision 0.D (CorrectionStore): `spot-checks/2026-05-05-correction-store-disposition.md`
- Decision 0.E spec (ablation): master plan §A1.5 + this doc §6
- Phase 0 spike (BFS empirical baseline): `spot-checks/2026-05-04-bfs-path-explosion-mitigation.md`

---

*End of Sprint 4 execution plan.*
