---
name: Sprint 3 methodology — lite application of `implementation-instructions.md`
description: Decision record for which review/process disciplines apply to PR-DAG-1 + PR-BFS-1
type: process
status: design
date: 2026-05-08
sprint: 3
companion: 2026-05-08-sprint3-execution-plan.md
---

# Sprint 3 — Methodology decision

> **Companion to** `2026-05-08-sprint3-execution-plan.md` (the *what*).
> This doc captures the *how* — which disciplines from `implementation-instructions.md` we honor for Sprint 3, which we skip, and why.

---

## §1 — Why this doc exists

`implementation-instructions.md` defines a 22-hour review overhead methodology calibrated for the original 12-16 week serial build (PR-00 → PR-25a). Post-v3.0 ship, we're now in a **post-implementation cleanup** phase (Sprints 1-4 from the unified plan), and the methodology must be re-calibrated:

- We don't open GitHub PRs (commits land directly on `travel-analysis`).
- Sprints don't map 1-1 to original M1-M7 milestones (those were phase boundaries; Sprints are findings-cleanup batches).
- Phase retros are speced for Phases 1, 2, 6 only — Sprint 3 is post-Phase 6, so no retro candidate.

**Goal**: keep the *valuable* discipline (spec-first, TDD, self-review checklist, calibration data capture). Drop the *misfit* discipline (milestone files, retros, weekly check-ins).

---

## §2 — Methodology summary (5 pillars from `implementation-instructions.md`)

| § | Pillar | Sprint 3 fit |
|---|---|---|
| §2 | **Per-PR sacred order**: spec → ARCHITECTURE.md anchors → key implementation notes → acceptance criteria → TDD → code → CI green → self-review → open PR | ★★★★ apply |
| §4 | **7 daily disciplines**: one PR=one reason, CI green pre-push, commit msgs cite PR-NN, escalate ambiguity, perf budget <60s, milestone-fail=STOP | ★★★ already de facto, codify |
| §5 | **3 review levels**: per-PR, milestone gate (M1-M7), phase retro (Phases 1/2/6 only) + lessons-learned | ★★ partial mismatch |
| §6 | **Templates**: §6.1 PR / §6.2 milestone / §6.3 retro / §6.4 (removed) | ★★★ §6.1 lite only |
| §7 | **Red flags table** (8 entries: calibration regression, PR overshoot, gameable acceptance, architecture drift, live LLM flakiness, fixture saturation, spec ambiguity, cost overrun) | ★★★ apply as watchlist |

---

## §3 — What we apply (Sprint 3 lite methodology)

### 3.1 — Spec-first re-read (§2 step 2)

**Rule**: Before editing any of the 3 critical Sprint 3 files, re-read them end-to-end. No edits from memory.

**Files**:
- `prototype_v3/path_discovery/domain/path_dag.py` — current `PathDAG` shape
- `prototype_v3/path_discovery/domain/path_tree.py` — `BFSStats` (was `states_saturated` already added in PR-A2?)
- `prototype_v3/path_discovery/engines/numerical_bfs/discovery_engine.py` — current BFS loop body (already touched in PR-A4 for `RuleSkipped`)

**When**: At the *start* of PR-DAG-1 Step 1 (~15 min). Skip is allowed only for files that have a fresh diff from a commit ≤24h old.

### 3.2 — TDD-ish (§2 step 5: tests **before** code)

**Rule**: For every new public surface in PR-DAG-1 / PR-BFS-1, write the test first. The test must fail (red) before the code is written.

**PR-DAG-1 TDD targets**:
- `ActivationContext` immutability + frozen-set semantics
- `RuleNode` activation-routes append behavior
- `merge_dags()` — disjunction merge, union of nodes, dedup of `consumes_from` routes
- `_dedupe_routes()` — drop subset routes
- Backward-compat: `PathDAG.rules` and `PathDAG.dependencies` properties survive

**PR-BFS-1 TDD targets**:
- At-finalization dedup: identical `frozenset(contributing_rules)` collapses to one core
- `unique_cores_count` field exists on `PathTree`
- Per-fixture acceptance: each ex-saturating fixture matches Phase 0 spike's `unique_cores` value (table from execution plan §5)

**Why**: prevents "test passes after we tweak the test" drift (red flag §7 row 3 — *Acceptance gameable*).

### 3.3 — §6.1 PR review template **lite** (commit-msg form)

**Rule**: We don't open GitHub PRs (direct commits on `travel-analysis`), but each commit message follows a structured PR-description-like format:

```
PR-DAG-1 Step 4: merge_dags() + _dedupe_routes() helpers

Context:
  Sprint 3 execution plan §4 Step 4 (path_dag.py:NNN-NNN).
  Closes finding 14.2 (Rich DAG model — disjunction-aware activation).

Acceptance criteria from execution plan:
  ✅ merge_dags(a, b) returns PathDAG with union of nodes
  ✅ Routes that are subsets of other routes are dropped
  ✅ Backward-compat: .rules and .dependencies properties intact
  ✅ All 7 tests in tests/path_discovery/domain/test_path_dag.py green

Self-review:
  ✅ pytest -m "not live" prototype_v3/tests/ → 0 failures
  ✅ ruff check prototype_v3/ → 0 errors
  ✅ Architecture guards green: import_graph, trig_imports,
     rule_kwargs_contract, variant_id_stability, families_md
  ✅ No # TODO or pass-only bodies
  ✅ Commit cites Sprint 3 execution plan §4 Step 4

Assumptions:
  None (or: «Treated empty `consumes_from` as terminal node — see test_dag_terminal_node»)
```

**Why**: future-self reading `git log` in 6 months gets the *why*, not just the *what*. Closes the "missing PR description" gap from solo+AI workflow (we have no GitHub UI).

### 3.4 — Self-review checklist pre-push (§4 rule 2)

**Rule**: Before *every* push, run all 3:

```bash
pytest -m "not live" prototype_v3/tests/  # full suite, no live LLM
ruff check prototype_v3/                  # lint
pre-commit run --all-files                # if hooks configured
```

**Architecture guard subset (must pass after every PR)**:
- `tests/architecture/test_import_graph.py`
- `tests/architecture/test_trig_imports.py`
- `tests/architecture/test_rule_kwargs_contract.py`
- `tests/architecture/test_variant_id_stability.py`
- `tests/architecture/test_families_md.py`

**Why**: codifies §4 daily discipline rule 2 ("CI green πριν το push"). Cost = 30 sec; saves cycles when CI gate would have caught it anyway.

### 3.5 — Red flags watchlist (§7) for Sprint 3

| Red flag | Sprint 3 trigger | Action |
|---|---|---|
| **PR overshoot >50% LOC** | PR-DAG-1 actual >555 LOC (estimate 370) or PR-BFS-1 >510 LOC (estimate 340) | Stop, re-scope, or split |
| **Acceptance gameable** | A test passes only after we modify the test | Test wrong, not code — return to spec |
| **Architecture drift** | Any guard breaks | Investigate; do **not** silence guard |
| **Fixture saturates** | Any fixture's `paths_saturated=True` post-Sprint 3 | Means cap=20 000 was wrong → escalate to spot-check |
| **Spec ambiguity** | Sprint 3 step needs decision not in execution plan | Stop; add to execution plan §3 (sealed decisions) before continuing |

### 3.6 — Sprint 3 closeout doc (the one new artifact)

**At end of Sprint 3 ship**, create:

**File**: `prototype_v3/docs/implementation/reviews/findings/2026-05-NN-sprint3-closeout.md`

**Content** (~100 lines, 30 min effort):

```markdown
---
name: Sprint 3 closeout — actuals vs plan
status: complete
date: 2026-05-NN
---

## Effort
| PR | Estimated | Actual | Ratio |
|---|---|---|---|
| PR-DAG-1 | 5h / 370 LOC | <X>h / <Y> LOC | <ratio>× |
| PR-BFS-1 | 5h / 340 LOC | <X>h / <Y> LOC | <ratio>× |

## Per-fixture dedup ratios (PR-BFS-1)
| Fixture | Goal | Pre-dedup paths | unique_cores | Collapse |
|---|---|---|---|---|
| ... |

## Findings closed
| Finding | Status pre-Sprint | Status post-Sprint |
|---|---|---|
| 1.3 | open | ✅ closed (PR-B1, prior sprint) |
| 14.x | open | ✅ closed (PR-DAG-1) |
| BFS-* | open | ✅ closed (PR-BFS-1) |

## Architecture invariants (post-ship)
| Guard | Status |
|---|---|
| (5 invariants × pass/fail) |

## Calibration verdict
- Effort estimate accuracy: <±X%>
- Path-explosion mitigation working as Phase 0 spike predicted: yes/no
- LOC scale factor for Sprint 4: <factor>

## Lessons (if any non-trivial)
- ...
```

**Why**: closes finding 3.7 (*process drift: M2/M3/Phase-2 milestone files still pending*) **partially** — we add a sprint-level closeout that's 1-1 with our actual work cadence, instead of trying to retrofit M-style milestones onto post-ship cleanup.

---

## §4 — What we **skip** (and why)

| Skipped | Reason |
|---|---|
| **§5.2 Milestone gate review** for Sprint 3 | M1-M7 = original phase boundaries. Sprint 3 doesn't map to one. Closeout doc (§3.6) replaces it for cleanup-phase work. |
| **§5.3 Phase retrospective** | Plan limits retros to Phases 1, 2, 6. Sprint 3 is post-Phase 6. No retro candidate. |
| **§5.4 Weekly check-in** | Already removed for solo+AI workflow (see `implementation-instructions.md` §6.4). |
| **§6.1 cross-PR reviewer checklist** | No peer reviewer in solo setup. AI assist is reviewer-of-record but doesn't run "Cross-PR review checklist" against itself. |
| **GitHub PR description** template | We don't open GitHub PRs. The commit-msg form (§3.3) replaces it. |

---

## §5 — Pre-flight checklist for Sprint 3 (apply this doc)

Before invoking PR-DAG-1 Step 1:

- [ ] Re-read `path_dag.py` — current `PathDAG` shape, what fields exist
- [ ] Re-read `path_tree.py` — confirm `states_saturated` is in `BFSStats` (PR-A2)
- [ ] Re-read `discovery_engine.py` — current at-finalization loop (PR-A4 caught `RuleSkipped`)
- [ ] Confirm execution plan §3 sealed decisions still hold (no new info contradicting them)
- [ ] Confirm Phase 0 spike numbers (`unique_cores` per fixture/goal) still match expected post-PR-B1 state

Before each commit:

- [ ] Tests written first, run red, then code makes them green
- [ ] Self-review checklist (§3.4) all pass
- [ ] Commit msg follows §3.3 lite format
- [ ] Cited execution plan step is what was actually done

Before Sprint 3 ship is declared:

- [ ] PR-DAG-1 + PR-BFS-1 both green on their own AND together
- [ ] All 5 architecture guards green
- [ ] No fixture saturating
- [ ] No `paths_saturated=True` in any cached run
- [ ] Closeout doc written (§3.6 template)

---

## §6 — Decision rationale (TL;DR for future-self)

**Why lite, not full?**
- Full methodology = 22 hours review overhead in original 12-16 week build.
- Sprint 3 = 10 hours work. Full methodology overhead would be 2.2 hours = 22% — disproportionate.
- Lite methodology = ~1 hour overhead = 10% — appropriate.

**Why these specific 6 elements (§3.1-3.6)?**
- §3.1 spec-first → highest ROI; prevents memory-based edits that miss recent diffs
- §3.2 TDD → catches gameable acceptance (red flag §7)
- §3.3 commit-msg-as-PR-desc → no GitHub PR means commit log IS the documentation
- §3.4 self-review checklist → catches obvious regressions before push
- §3.5 red flags → cheap watchlist, no overhead unless triggered
- §3.6 closeout doc → calibration data capture; partial fix to finding 3.7

**Why drop the others?**
- Milestone gate / phase retro: misfit with Sprint cadence (Sprints ≠ Phases)
- Weekly check-in: already dropped for solo+AI
- Cross-review: solo, no peer

**Future application — does this become the new norm?**
- For **Sprint 4** (cleanup PR-C1/C2/C3): YES, copy this doc as `2026-05-NN-sprint4-methodology.md` (or just reference this).
- For **future v3.x recognizer/matcher cycle** (PR-25b+): re-evaluate. New phase = new methodology calibration.

---

## §7 — Cross-references

- **Companion**: `2026-05-08-sprint3-execution-plan.md` — *what* to build (steps, code stubs, validation)
- **Source**: `prototype_v3/docs/implementation/implementation-instructions.md` — full methodology
- **Findings closed (post-Sprint 3 expected)**: see execution plan §9
- **Process drift findings**: `2026-05-04-post-implementation-review.md` finding 3.7

---

**End of Sprint 3 methodology decision.**

Use this doc as the standing operating procedure for PR-DAG-1 + PR-BFS-1. If ambiguity surfaces during execution, default to the *spirit* of `implementation-instructions.md` §2 (sacred order) and §7 (red flags) — those two are non-negotiable.

---

## §8 — Operational checks (added PR-C3, post-LT-2 lesson)

Recurring verifications that aren't tied to a single PR but need a
calendar cadence to stay accurate:

### §8.A — Anthropic pricing constants verification — quarterly

**Trigger**: every 3 months, OR before any cost-driven decision (PR-A7-style
model switch, ablation, budget projection).

**Source of truth**: Anthropic's published pricing page (Console →
Settings → Plans & Billing → API Pricing).

**Files to update if drift detected**:
- `prototype_v3/interfaces/streamlit/_render_usage_sidebar.py:17-23`
  — 4 constants (`_INPUT_USD_PER_M`, `_OUTPUT_USD_PER_M`,
    `_CACHE_WRITE_USD_PER_M`, `_CACHE_READ_USD_PER_M`)
- `prototype_v3/scripts/ablation_run.py::_PRICING` — per-model dict
- `prototype_v3/docs/ARCHITECTURE.md:4309` — token-budget note

**Lesson source**: LT-2 (2026-05-08). ARCH:4309 documented Opus 4.7 at
$15/$75 per M tokens; verified empirically against Console as $5/$25 —
3× drift over ~1 month. Sidebar widget over-estimated cost by 3.06×
until corrected. Cost-monitoring is critical for solo+AI workflow
budget; stale constants undermine every cost decision downstream.

**Verification recipe** (~5 min):
1. Run any Live extraction once (any fixture)
2. Check Anthropic Console for the actual billed cost of that call
3. Compare to sidebar's «This session» cost
4. If discrepancy > 10% → inspect pricing constants vs current
   Anthropic page; update the 3 file sites if drift confirmed
5. If discrepancy ≤ 10% → fine, log next-check date

### §8.B — `_UNIQUE_CORES_BASELINE` regression-pin — on every rule library change

**Trigger**: any PR that touches `subject_modules/physics/domain/`
(rule library) OR `path_discovery/engines/` (BFS algorithm).

**Source of truth**: empirical run via the acceptance suite.

**File**: `prototype_v3/tests/physics/test_acceptance.py::_UNIQUE_CORES_BASELINE`
— per-fixture/goal exact unique_cores_count baseline.

**Behaviour**: pin should fail loudly on any rule-library evolution that
shifts core counts. Updating the baseline is the explicit-accept gate
— commit message MUST document why the shift is correct (added rules,
removed rules, dedup behaviour change, etc.). Silent pass = regression.

### §8.C — Live testing log review — opportunistic

**Trigger**: every time a real-world exercise is run through Live mode
during demos, debugging, or development.

**Source of truth**: user judgment — does the BFS produce expected paths
+ goal values? Does the LLM extraction look semantically right?

**Action on issue surfaced**: append LT-N entry to
`docs/live-testing-findings.md` with:
- Date observed
- Exercise context (statement gist)
- Observed failure (which goal didn't compute, etc.)
- Initial root-cause hypothesis (acknowledge if unsure)
- Severity (user impact, not bug class)
- Recommended fix or «investigate later» tag

**Lesson source**: LT-1 + LT-3 (2026-05-08). Both surfaced from real
user-supplied exercises during PR-DAG-1/PR-C1 visual tests. Curated
acceptance fixtures missed both gaps. The log gives v3.x a queue of
real-world failures to prioritize.
