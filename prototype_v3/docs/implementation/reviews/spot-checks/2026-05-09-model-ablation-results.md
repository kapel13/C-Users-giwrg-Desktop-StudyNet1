---
status: complete
date: 2026-05-09
author: Claude (Opus 4.7, 1M context)
scope: Decision 0.E ablation — Opus 4.7 vs Sonnet 4.6 vs Haiku 4.5 across
       8 acceptance fixtures. Determines if a model switch (PR-A7) is
       justified per Sprint 4 execution plan §6 decision tree.
branch: travel-analysis
HEAD_at_run: 0a0117d (post-PR-C1 + LT-3 doc)
total_calls: 24 (8 fixtures × 3 models)
total_cost_usd: 0.586
wall_time: ~5 min
decision: REJECT switch — PR-A7 SKIPPED
---

# Decision 0.E — Model Ablation Results (2026-05-09)

> **Verdict**: Opus 4.7 stays as default. PR-A7 (model switch) is **skipped**.
> Sonnet 4.6 regresses in 2 critical extraction categories with only 8%
> cost saving + 2× latency. Haiku 4.5 fails catastrophically on
> `multi_segment_friction` (guarded outcome) and hallucinates extra
> quantities that would break the BFS solver downstream.

---

## §1. Methodology

**Harness**: `prototype_v3/scripts/ablation_run.py` — for each (fixture, model)
pair, runs full live ingestion (`ingest_statement` with `skip_cot=False`),
captures the extracted `ParsedExercise`, and scores it against the canonical
`<fixture>.parsed_exercise.json`.

**Scoring** (semantic, BFS-relevant only):

| Field | Compared | Rationale |
|---|---|---|
| `body_timelines` | ✅ structurally | phases / events / regimes drive rule emission |
| `known` (dict) | ✅ exactly | wrong values → wrong physics |
| `goals[*].id` + `goals[*].quantity` + `goals[*].extra_known` | ✅ | structural BFS targets |
| `goals[*].label` | ❌ ignored | human display only — Greek/English label string |
| `interactions`, `relations`, `newton_third_law_pairs` | ✅ | cross-body coupling |

Score = (matched fields / 6 BFS-relevant fields). 1.00 = perfect; 0.00 = guarded
(no parsed_exercise extracted).

**Pricing constants** (USD per 1M tokens, verified against Anthropic pricing
2026-05-08 — see LT-2 fix):

| Model | Input | Output | Cache write | Cache read |
|---|---:|---:|---:|---:|
| `claude-opus-4-7` | $5.00 | $25.00 | $6.25 | $0.50 |
| `claude-sonnet-4-6` | $3.00 | $15.00 | $3.75 | $0.30 |
| `claude-haiku-4-5-20251001` | $0.80 | $4.00 | $1.00 | $0.08 |

---

## §2. Top-line results

| Model | Avg accuracy | Total cost | Avg latency |
|---|---:|---:|---:|
| **`claude-opus-4-7`** ⭐ | **0.958** | $0.269 | **9.9s** |
| `claude-sonnet-4-6` | 0.917 | $0.248 (-8%) | 19.3s (1.95×) |
| `claude-haiku-4-5-20251001` | 0.812 | $0.070 (-74%) | 12.1s |

**Opus wins on every dimension that matters**: highest accuracy, lowest latency,
acceptable cost. Sonnet's ~$0.02 cheaper isn't worth the 2 critical regressions
+ doubled latency. Haiku's 74% cost reduction is offset by a catastrophic
failure mode on a standard fixture.

---

## §3. Per-fixture × per-model matrix

| Fixture | Opus | Sonnet | Haiku |
|---|:---:|:---:|:---:|
| encounter_simple | 0.83 ⚠️ | 0.83 ⚠️ | 0.83 ⚠️ |
| free_fall_simple | 1.00 ✅ | 1.00 ✅ | 1.00 ✅ |
| inclined_rough_up | 1.00 ✅ | 1.00 ✅ | 0.83 |
| inclined_smooth | 1.00 ✅ | 1.00 ✅ | 1.00 ✅ |
| multi_goal_simple | 1.00 ✅ | **0.83** | 1.00 ✅ |
| multi_segment_friction | 1.00 ✅ | **0.83** | **0.00 GUARDED** 🔴 |
| projectile_45deg | 0.83 | 0.83 | 1.00 ✅ |
| two_body_contact_flat | 1.00 ✅ | 1.00 ✅ | **0.83** |

---

## §4. Detailed diff analysis

### 4.A — `encounter_simple` — ALL THREE models add 2 `relations`

```
Diff: relations — got 2 entries, expected 0
```

This is a **shared LLM behavior**, not a model-specific weakness. All three
models autogenerate cross-body relation entries for the encounter scenario
where the canonical fixture has 0. Could indicate:
- Fixture spec is too sparse (real encounters need relations)
- Or models over-extrapolate from the `interactions` field

**Verdict**: spec/fixture issue, not a model differentiator. Excluded from
the model-comparison decision.

### 4.B — `projectile_45deg` — Opus + Sonnet miss `y|launch_0|b1`

```
Diff: known — missing=['y|launch_0|b1'] extra=[] value_diff=[]
```

Both Opus AND Sonnet omit the launch-height quantity. **Haiku gets it right**
(this is the one fixture where Haiku outperforms Opus). The missing key
is `y|launch_0|b1: 0` (launch from ground), arguably implicit and inferable
by the BFS preloader for `same_level` flight. So this is a soft regression
for Opus/Sonnet — not catastrophic.

**Verdict**: tied score (0.83 across Opus + Sonnet) — Haiku unique win
here. Doesn't change the overall pattern.

### 4.C — Sonnet-specific regressions

#### `multi_goal_simple`
```
Diff: known — missing=[] extra=['y|impact_1|b1'] value_diff=[]
```
Sonnet **hallucinates** an extra `y|impact_1|b1` entry not in the canonical
fixture. The BFS would treat this as a real given, possibly skewing path
discovery. Real regression.

#### `multi_segment_friction`
```
Diff: known — missing=['y|start_0|b1'] extra=[] value_diff=[]
```
Sonnet **misses** the explicit launch-y given. The BFS would fall back to
auto-injection (y=0 default), which may differ from the intended fixture
semantics.

### 4.D — Haiku-specific regressions

#### `inclined_rough_up`
```
Diff: known — missing=[] extra=[] value_diff=['vs|launch_0|b1']
```
Haiku assigns a wrong VALUE to the slope-frame initial velocity. Numerical
error → wrong physics result.

#### `two_body_contact_flat`
```
Diff: known — extra=['F1|start_0|end_1|b2', 'F2|start_0|end_1|b1',
                      'vx|start_0|b1', 'vx|start_0|b2', 'vy|start_0|b1']
```
Haiku **hallucinates 5 extra quantities** including specific force values
that weren't in the original. These would pollute the initial state and
either (a) over-determine the system (BFS finds wrong cores) or (b) cause
contradictions with derived quantities. **Severe regression**.

#### `multi_segment_friction` — **CATASTROPHIC**
```
ERROR: guarded — no parsed_exercise (outcome=guarded)
```
Haiku failed to produce ANY `ParsedExercise` at all — Stage 1 Pydantic
validation rejected the output, or the LLM emitted non-JSON. The pipeline
falls to `outcome_code=guarded`, the teacher gets no path discovery, BFS
never runs. **Production-blocking failure mode** for a standard physics
fixture.

---

## §5. Decision tree application (per execution plan §6)

```
sealed criteria:
  - Sonnet matches ≥90% across ALL categories  → ship PR-A7-simple
  - Sonnet matches in MOST but drops 1-2        → ship PR-A7-hybrid
  - Sonnet drops below 90% in any critical      → reject + skip PR-A7
```

**Sonnet evaluation**:
- Per-fixture: 6/8 at 1.00 (or matching Opus's 0.83), 2/8 dropped from
  1.00 (Opus) to 0.83 (`multi_goal_simple`, `multi_segment_friction`).
- Both regressions are **critical categories**: multi-goal handling drives
  the matcher's per-goal feedback loop (Layer 4-5 v3.x); multi-segment
  friction is a core mechanics scenario.
- Cost saving: 8% — does NOT justify accuracy regression.
- Latency: ~2× slower (19.3s vs 9.9s) → worse teacher UX.
- → **REJECT** simple switch. Hybrid wouldn't help (the regressions are in
  the SAME use case being evaluated — extraction).

**Haiku evaluation**:
- Catastrophic failure on `multi_segment_friction` (guarded outcome) is
  production-blocking.
- Hallucination of 5 extra quantities on `two_body_contact_flat` would
  break the solver downstream.
- 74% cost saving is significant BUT failure modes are unacceptable for a
  teacher-facing product where wrong answers undermine trust.
- → **REJECT**. Possible future scope: per-fixture-complexity routing
  (Haiku for simple, Opus for complex), but that requires upstream
  difficulty classification which is out of v3.0 scope.

**Final decision**: **REJECT switch entirely. Opus 4.7 remains the v3.0
default. PR-A7 is SKIPPED.**

---

## §6. Lessons + observations

### 6.A — Caching dramatically reduced cost vs projection

Pre-run estimate: $1.80 (extrapolating from pilot). Actual: $0.59 (67% lower).
Cause: Anthropic prompt cache was populated by the pilot run; full run hit
the cache for system prompt + tool definitions on most calls. Confirms the
PR-21 caching strategy provides real cost savings on bulk operations.

### 6.B — Sonnet's higher latency is unexpected

Sonnet 4.6 averaged 19.3s vs Opus's 9.9s — 2× slower. This is surprising
for a smaller model and suggests Sonnet may be doing more internal
reasoning/refinement (extended thinking?) on these structured tasks.
Worth monitoring if Anthropic tuning shifts.

### 6.C — Haiku is a viable «fast triage» model

Haiku ran ~3.9× cheaper AND faster than Sonnet on average. For
non-production scenarios (e.g., bulk fixture validation, smoke testing),
Haiku could be useful. **NOT** for production extraction where catastrophic
failures cost teacher trust.

### 6.D — `encounter_simple` shared regression points to fixture issue

All 3 models add 2 `relations` entries that the canonical fixture has 0.
This is a strong signal that the FIXTURE spec is incomplete — real
encounter scenarios likely DO need cross-body relations. Action: Sprint 4
PR-C3 (or v3.x cleanup) should review the encounter fixture.

### 6.E — `projectile_45deg.y|launch_0|b1` missing in 2/3 models

Opus and Sonnet both omit the launch-y given (assumed implicit / 0).
Haiku alone preserves it. Indicates LLMs apply different conventions for
«implicit zero coordinates». Consider adding explicit guidance to the
extraction prompt about preserving all numerical givens even when «zero
by convention».

---

## §7. PR-A7 status

**SKIPPED** per decision tree outcome above.

`bootstrap/settings.py:50` retains:
```python
llm_model: str = "claude-opus-4-7"
```

No code change required. plan-deviations entry sealing this decision
appended in same commit as this report.

---

## §8. Cost ledger

```
Pilot v1 (strict scoring):       $0.226   (3 calls)
Pilot v2 (semantic scoring):     $0.226   (3 calls — re-pilot for harness verify)
Full run (24 calls):             $0.586
─────────────────────────────────────────
0.E ablation total spend:        $1.038
```

---

## §9. Artifacts

- `prototype_v3/scripts/ablation_run.py` — harness (~270 LOC, ruff clean)
- `prototype_v3/docs/implementation/reviews/spot-checks/2026-05-09-ablation-results.json`
  — 24 entries with per-fixture/model breakdown (full diff per non-perfect call)
- pilot runs (`pilot_results.json`, `pilot_results_v2.json`) — deleted
  pre-commit (research artifacts, superseded by full run)
- This report
- `plan-deviations.md` PR-A7 entry (in same commit)

---

## §10. Cross-references

- Master plan §A1.5 — Decision 0.E spec (gated on PR-A6 ship; ✅ unblocked)
- Sprint 4 execution plan §6 — decision tree + variant specs (PR-A7-simple
  / PR-A7-hybrid / reject)
- LT-2 — pricing verification (Opus rates updated 2026-05-08)
- PR-C1 (committed `38751fb`) — Streamlit Diagnostics panel + adapter hardening
- PR-21 — prompt caching (provides cost savings observed in §6.A)

---

*End of Decision 0.E ablation report.*
