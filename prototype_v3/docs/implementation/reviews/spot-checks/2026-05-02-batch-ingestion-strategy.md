---
status: complete
date: 2026-05-02
reviewers: [user, claude-opus-4-7]
trigger: cost-optimization question surfaced during PR-15b implementation
outcome: architectural decision recorded, full batch path deferred to v3.x; cache-only MVP also deferred to v3.x but flagged as cheap immediate win
addenda:
  - 2026-05-05 — Addendum §A1: Model selection ablation (Opus 4.7 vs Sonnet 4.6) via Batch API.
                 Orthogonal one-shot research; reuses the Batch API analysis above.
                 See §A1 below.
---

# Batch ingestion strategy for school-onboarding workflow

## Trigger

During PR-15b implementation the user asked how Anthropic prompt caching would compose with batch ingestion for the school-onboarding workflow («σχολεία θα μας δίνουν τις ασκήσεις τους να τις περάσουμε στο σύστημα — πολλές μαζί»). The current ARCHITECTURE.md mentions prompt caching as a «cost-reduction lever» (§"Token / cost budget per exercise") and OQ-4 records the «pay once, store forever» rationale for two-step LLM calling, but neither documents how a bulk-import path differs from the live single-statement path that PR-19/PR-20 implement, nor how Anthropic's Message Batches API would integrate.

This spot-check records the architectural answer so the eventual v3.x implementer of the batch path is not re-deriving it from scratch.

## ARCHITECTURE.md status — what is ambiguous

- **No batch path designed**. `LLMAdapter` Protocol is sync-only (`parse_structured(messages, response_format) -> BaseModel`). `AnthropicAdapter` (PR-04) implements it via tool-use, also sync. `ingest_statement` and `generate_paths_from_live_statement` are single-statement orchestrators.
- **No prompt-caching markers**. The cost table in §"Token / cost budget" assumes uncached calls. PR-04's `AnthropicAdapter` does not pass any `cache_control` parameter on the system block.
- **OQ-4 framing is single-call**. «LLM is called once per exercise, by the teacher at upload time» — this is the correct framing for live mode but does not address bulk import. The «store permanently in the database» line implies sequential one-by-one uploads, which is one of two viable workflows but not the only one.

The ambiguity is **scope-level, not contradiction-level**: nothing in the spec is wrong, but the bulk path is unspecified. This spot-check fills the gap with a decision the v3.x implementer can adopt or revisit.

## Current state of the codebase

| Component | Sync path | Cache markers? | Batch endpoint? |
|---|---|---|---|
| `llm_core/llm_adapter.py` Protocol | ✅ shipped | ❌ no | ❌ no |
| `llm_core/anthropic_adapter.py` | ✅ shipped (PR-04) | ❌ no | ❌ no |
| `physics/ingestion/.../ingest_statement.py` | 🟡 stub (PR-19) | n/a | n/a |
| `physics/ingestion/.../generate_paths_from_live_statement.py` | 🟡 stub (PR-20) | n/a | n/a |

**Net**: zero batch path today. Adding it is purely additive — no current code changes, just new modules + opt-in adapter capability.

## Anthropic Batch API summary

| Capability | Detail |
|---|---|
| Endpoint | `POST /v1/messages/batches` |
| Max batch size | 100 000 requests / 256 MB payload |
| Pricing | **50 % discount on input + output tokens** (uniform across batch) |
| Latency | typically < 1 hour, max 24 h |
| Async model | `create()` returns `batch_id` immediately; `retrieve()` polls; `results()` streams JSONL |
| Cache compatibility | Native — `cache_control` markers work inside batched requests |
| Failure isolation | Per-request `succeeded` / `errored` / `canceled` / `expired` status; bad request does not poison batch |
| Cache TTL | 5 min default OR 1 h extended (`{"type": "ephemeral", "ttl": "1h"}`) — extended TTL costs slightly more per write but is correct for batches that span > 5 min |

Combined with prompt caching for our scenario:
- Cache writes: `0.5 × 1.25 × $15/M = $9.375/M` (one-time per batch, amortized)
- Cache reads: `0.5 × 0.10 × $15/M = $0.75/M`
- Output (uncached, batched): `0.5 × $75/M = $37.5/M`

## Cost math (the load-bearing numbers)

Per-exercise cost on `claude-opus-4-7`, computed for the v3 two-step pipeline (Step 1 CoT ~500-2000 tokens output + Step 2 structured ~500-1800 tokens output, with ~4K-token system prompt and ~200-1000-token statement+CoT-replay context):

| Strategy | Per exercise | 1 000 exercises | 10 000 exercises | Savings vs naive |
|---|---|---|---|---|
| Naive sync, no optimization | $0.292 | $292 | $2 920 | baseline |
| Live sync + prompt caching | $0.184 | $184 | $1 840 | **−37 %** |
| Batch API (no caching) | $0.146 | $146 | $1 460 | **−50 %** |
| **Batch API + prompt caching** | **$0.093** | **$93** | **$930** | **−68 %** |

The batch + cache combination saves ~$2 000 per 10 000-exercise school onboarding. At 50 schools (a realistic year-2-3 target), the lifetime savings of building the batch path are ~$10 000+.

**Cost case for the cache-only MVP path** (separate from full batch):
- Building only `cache_control` support in the adapter is ~5 lines of code + tests (~1 hour total).
- Returns 37 % savings on every live-mode call from day one.
- 95 % of the value at 30 % of the effort vs full batch.
- No orchestration changes, no async polling, no new use cases.

This is the clear «MVP» path — ship cache-only quickly to capture savings now, defer full batch to when school onboarding actually starts.

## Two-step orchestration in batch context

The v3 ingestion pipeline is two-step: Step 1 CoT (free-form Greek/English reasoning) → Step 2 structured (JSON via tool-use). The CoT output of Step 1 becomes assistant context for Step 2. Anthropic batches submit ALL requests at once — they do not chain.

Three options were considered:

### Path 1 — Two batches in sequence (RECOMMENDED)

```
Submit Batch A (N CoT calls)
  → Wait for Batch A end
  → For each succeeded CoT: build extraction prompt with CoT-replay
Submit Batch B (N extraction calls)
  → Wait for Batch B end
  → Per-result Stage 2 validation
  → Failures: build retry prompts, submit Batch C
  → Per-result final composition
```

- **Pros**: Architecturally consistent with live mode. RQ-15 corrections still inject at Step 1. RQ-16 retry escalation still works (Batch C = attempt 2; if more retries needed, Batch D = attempt 3 with structural_feedback). Auto-harvest unchanged.
- **Cons**: 2× wall time vs single-step (typically 30-60 min total instead of 15-30). Doubles polling overhead.
- **Latency tolerance**: school onboarding is once-per-year-per-school, batch processing already implies async — 30 vs 60 min is irrelevant.

### Path 2 — Single-step batch (skip CoT, inject corrections in user message)

- **Pros**: 1× wall time. Simpler orchestration.
- **Cons**: Loses RQ-15 design intent (corrections injected at CoT phase, where the model interprets the statement). May trade ~3-5 % extraction quality for 50 % latency savings. Inconsistent with live mode — two parallel ingestion contracts to maintain.
- **Verdict**: rejected — quality trumps latency in a not-latency-sensitive workflow.

### Path 3 — Anthropic «extended thinking»

Use `thinking` parameter (Opus 4.7 supports it) for internal CoT before structured output. Single API call, internal CoT not visible to caller.

- **Pros**: Single batch, simplest orchestration.
- **Cons**: Loses correction injection point (RQ-15 needs CoT visibility). Loses RQ-16 retry escalation (no separable CoT to re-run with structural_feedback). Out of current spec.
- **Verdict**: rejected — breaks two existing architectural contracts (RQ-15, RQ-16).

**Decision**: **Path 1**. Architectural consistency wins; latency cost is acceptable for the workflow.

## Implementation plan — three v3.x PRs

### PR-BATCH-MVP (~250 LOC, immediate cost win)

**Goal**: ship `cache_control` support in `AnthropicAdapter` only — no batch endpoint, no new use cases. Returns 37 % savings on live-mode calls from day one.

**Files**:
- `llm_core/anthropic_adapter.py` — add `cache_system_prompt: bool = False` keyword arg to `parse_structured`. When True, wraps the system message text in `[{"type": "text", "text": ..., "cache_control": {"type": "ephemeral"}}]`. Default False keeps backward compat.
- `tests/llm_core/test_anthropic_adapter.py` — add tests for the cache-marker injection (mock client; assert the request payload carries cache_control on the system block when flag is True, omits it when False).
- `bootstrap/settings.py` — optional `enable_prompt_cache: bool = True` field on `BootstrapSettings`. Container threads it into adapter calls.
- `physics/ingestion/.../ingest_statement.py` (when PR-19 lands) — passes `cache_system_prompt=settings.enable_prompt_cache` to every `parse_structured` call.

**Plan-deviation entry needed**: PR-04 shipped without `cache_control` because the original spec did not specify it as part of `LLMAdapter`. PR-BATCH-MVP retroactively extends the adapter — this is a forward-compat addition, not a behavior change for callers that don't opt in.

**Acceptance**: live-mode acceptance fixtures all still pass. Mock-level test verifies the cache marker is in the outgoing request when flag is True. No live-LLM regression test required (caching is server-side and transparent — observable only as a billing line item).

**Effort**: ~1 hour. **Cost capture**: 37 % of every live-mode call onwards.

### PR-BATCH-1 (~150 LOC, adapter batch capability)

**Goal**: add batch endpoint methods to `AnthropicAdapter`. Still no orchestration use case yet — the adapter just gains the capability.

**Files**:
- `llm_core/llm_adapter.py` — add `BatchRequest`, `BatchResult`, `BatchStatus` dataclasses to the Protocol module. Provider-agnostic shapes (`custom_id: str`, `params: dict`, `result_type: Literal["succeeded", "errored", "canceled", "expired"]`). Add abstract `submit_batch`, `poll_batch`, `fetch_batch_results` methods to the Protocol.
- `llm_core/anthropic_adapter.py` — implement the three methods using `client.messages.batches.create / retrieve / results`. Use 1 h extended TTL (`{"type": "ephemeral", "ttl": "1h"}`) for cache markers in batch context.
- `tests/llm_core/test_anthropic_adapter_batch.py` — mock client; test submit/poll/fetch round-trip with synthetic batch.

**Acceptance**: round-trip via mock; the adapter can submit, poll, and stream results back as `BatchResult` instances.

**Effort**: ~3-4 hours.

### PR-BATCH-2 (~300 LOC, two-batch orchestration)

**Goal**: ship `ingest_statements_batch` use case at `physics/ingestion/application/use_cases/ingest_statements_batch.py`.

**Pseudocode**:
```python
def ingest_statements_batch(
    statements: list[tuple[str, str]],   # (exercise_id, statement_text)
    *,
    container: dict,
    poll_interval_seconds: int = 60,
    timeout_seconds: int = 86_400,
    max_validation_retries: int = 3,
) -> list[BatchedIngestionResult]:
    # Phase 1 — Step 1 CoT batch
    cot_requests = [
        BatchRequest(
            custom_id=f"{ex_id}::cot",
            params=_cot_params(stmt, corrections=correction_store.query_by_text(stmt)),
        )
        for ex_id, stmt in statements
    ]
    batch_a_id = adapter.submit_batch(cot_requests, cache_ttl="1h")
    _poll_until_ended(adapter, batch_a_id, poll_interval_seconds, timeout_seconds)
    cot_results = list(adapter.fetch_batch_results(batch_a_id))

    # Phase 2 — Step 2 extraction batch (one per successful CoT)
    extraction_requests = []
    for cot_res in cot_results:
        if cot_res.result_type == "succeeded":
            ex_id = cot_res.custom_id.split("::")[0]
            stmt = _statement_for(ex_id)
            extraction_requests.append(BatchRequest(
                custom_id=f"{ex_id}::ext::1",
                params=_extraction_params(stmt, cot_reasoning=cot_res.message_text),
            ))
    batch_b_id = adapter.submit_batch(extraction_requests, cache_ttl="1h")
    _poll_until_ended(adapter, batch_b_id, poll_interval_seconds, timeout_seconds)
    extraction_results = list(adapter.fetch_batch_results(batch_b_id))

    # Phase 3 — per-result Stage 2; failures into retry batch
    final_results, retry_queue = [], []
    for ext_res in extraction_results:
        if ext_res.result_type != "succeeded":
            final_results.append(_guarded_for(ext_res))
            continue
        parsed = to_parsed_exercise(StatementExtraction.model_validate_json(ext_res.message_text))
        errors = validate_parsed_exercise(parsed)
        if not errors:
            final_results.append(_compose_success(ext_res, parsed))
        else:
            retry_queue.append((ext_res, errors))

    # Phase 4 — Stage 2 retry batches (up to max_validation_retries - 1 more rounds)
    for attempt in range(2, max_validation_retries + 1):
        if not retry_queue:
            break
        retry_requests = [...]  # Build with validation_feedback (attempt 2) or
                                # structural_feedback (attempt 3, re-runs CoT)
        batch_c_id = adapter.submit_batch(retry_requests, cache_ttl="1h")
        _poll_until_ended(adapter, batch_c_id, ...)
        # Process retry_results, move successes to final_results, leave failures
        # in retry_queue for the next attempt or final guarded outcome.

    # Phase 5 — auto-harvest pairs from successful retries
    for ex_id, original_wrong, final_correct, reason in _collect_harvest_pairs(...):
        correction_store.harvest(...)

    return final_results
```

**Acceptance criteria**:
- Mock adapter test: 5 statements → 5 successes, no retry — full pipeline returns 5 `BatchedIngestionResult` instances.
- Mock with 2 forced Stage-2 failures → retry batch fires; 1 recovers at attempt 2, 1 fails at attempt 3 with `outcome="guarded"`.
- Auto-harvest: retry success harvests (statement, original_wrong, correct) into correction_store with `source="auto_harvest"`.
- Failure isolation: 1 batch-level errored request among 100 → 99 successes, 1 guarded.

**Effort**: ~6-8 hours.

### PR-BATCH-3 (~200 LOC, CLI + flow orchestrator)

**Goal**: ship the user-facing CLI and the BFS-coupled flow orchestrator.

**Files**:
- `physics/ingestion/application/use_cases/generate_paths_from_statements_batch.py` — wraps `ingest_statements_batch` + per-result `generate_path_trees` (BFS stays sync, milliseconds per goal).
- `interfaces/cli/ingest_batch.py` — CLI: read JSONL of `{exercise_id, statement}` lines, submit batch, poll progress, write JSONL of `{exercise_id, outcome, path_trees}` lines.

**Effort**: ~3-4 hours.

## Recommendation timeline

```
v3.0 ship                                        ← unchanged
   │
v3.x cycle starts (recognizer/matcher PR-25b)
   │
   ├── PR-BATCH-MVP            ← ship FIRST in v3.x. Cheap win, immediate
   │   (~1 hour, 37 % cost)        cost reduction. No orchestration risk.
   │
   ├── (recognizer/matcher PRs continue in parallel; matcher does not
   │    depend on batch path so the timeline is not coupled)
   │
   ├── First school onboarding contract signed   ← TRIGGER for full batch
   │
   ├── PR-BATCH-1 (adapter batch capability)
   ├── PR-BATCH-2 (two-batch orchestration use case)
   └── PR-BATCH-3 (CLI + flow orchestrator)
```

Trigger for PR-BATCH-1/2/3 is **first school onboarding contract** — until then, the cost case for full batch is theoretical and the development risk (async polling, retry escalation in batch context, ~700 LOC of new code) is not amortized.

## Action items for v3.x implementer

1. **Read this spot-check first** before starting any batch work. The Path 1/2/3 decision is locked; do not re-litigate without surfacing new evidence.
2. **PR-BATCH-MVP first** — capture the 37 % savings ASAP, decoupled from full batch.
3. **One plan-deviations entry per PR** — track any spec drift from the v3.0 PR-04/PR-19/PR-20 contracts.
4. **Live A/B test required** before declaring batch path production-ready: run 10 same-statement ingestions through live (sync) and 10 through batch (Path 1), diff the resulting `ParsedExercise` objects, expect zero structural differences (numerics may vary if temperature > 0). Log results in this spot-check or a follow-up.
5. **1-hour TTL is the default for batch** — 5-min TTL is wrong for batches that span > 5 min, which is most of them.
6. **`custom_id` convention**: `<exercise_id>::<step>::<attempt>` (e.g. `ex_00042::cot`, `ex_00042::ext::1`, `ex_00042::ext::2`). Stable, parseable, retry-aware.
7. **Failure isolation tests are non-negotiable** — a 1-in-1000 batch-level error must not fail the whole ingestion run.

## Open questions for the v3.x implementer

These do not block any v3.0 work but should be answered before PR-BATCH-2 ships:

- **(BQ-1)** Should batch retries use 1-hour TTL too, or fall back to 5-min once the original cache expires? Probably 1-hour throughout — the cost difference is tiny and avoids cache-miss surprises.
- **(BQ-2)** Should the orchestrator parallelize Stage 1/2/3 BFS execution across cores via `concurrent.futures.ThreadPoolExecutor`? BFS is CPU-bound Python (no GIL release for compute); `ProcessPoolExecutor` would help but pickling cost may eat the savings on small exercises. Profile first.
- **(BQ-3)** What's the user-facing progress signal? Anthropic's `retrieve()` returns a count of completed-vs-pending. CLI should expose this so a teacher waiting on a 1 000-exercise import sees `Status: in_progress (745/1000 complete)` rather than a black box.
- **(BQ-4)** Should there be a `--dry-run` mode that estimates cost without submitting? Pre-submission token count × pricing table is straightforward; could prevent surprise bills.
- **(BQ-5)** Failure mode: what if `poll_batch` returns `canceled` mid-import (e.g. user cancelled, or Anthropic incident)? Partial results MAY be available — check `results()` even on `canceled`. Need to think through the recovery path.

## Cross-references

- ARCHITECTURE.md §"Token / cost budget per exercise" — original cost table (Anthropic Opus 4.7 pricing).
- ARCHITECTURE.md §OQ-4 — two-step LLM calling rationale (live single-call framing).
- plan-deviations.md PR-04 — Anthropic-first switch (the adapter is Anthropic, so Batch API is Anthropic's specifically).
- plan-deviations.md «PR-15b — System-prompt token cap re-baselined» — Step 4 shows JSON minification savings; relevant because batch + cache savings stack on top of prompt-size optimizations.
- pr-details.md PR-19 — `ingest_statement` use case (the sync sibling that batch parallels in shape).
- pr-details.md PR-20 — `generate_paths_from_live_statement` (the orchestrator that batch parallels in shape).
- (2026-05-05) `findings/2026-05-04-findings-plus-bfs-implementation-plan.md` — unified implementation
  plan that this addendum's ablation feeds (model-selection decision affects the eventual default
  in `bootstrap/settings.py:44`).

---

# Addendum §A1 — Model selection ablation via Batch API (2026-05-05)

> **Status**: design recorded; execution pending.
> **Trigger**: cost-optimization question — should the teacher-side extraction default switch
> from Opus 4.7 to Sonnet 4.6? Decision should be empirical, not theoretical.
> **Scope**: one-shot research experiment. NOT production code. Uses the Batch API mechanics
> documented above but bypasses the `LLMAdapter` Protocol — standalone script in `scripts/ablation/`.
> **Orthogonality**: independent of PR-BATCH-MVP/1/2/3 (production batch roadmap). Can run
> any time after PR-A6 of the unified plan ships (need correct physics in the BFS chain to
> validate downstream effects).

## §A1.1 — Why this is the right experiment

The main spot-check above answers «how do we run bulk ingestion at minimum cost?». This addendum
answers a different question: «which model should bulk ingestion call in the first place?».
The two are independent — model choice affects both the live-mode and batch paths uniformly.

Today the project hard-codes `claude-opus-4-7` (settings.py:44, plan-deviations.md PR-04 entry).
Sonnet 4.6 is ~5× cheaper input, ~5× cheaper output, ~2-3× faster, AND is optimized specifically
for tool-use + structured extraction — which is exactly what `prompt_builder.py` does. The
quality delta on Greek physics extraction is unknown without empirical measurement.

The experiment converts «Sonnet seems cheaper, ship it?» into a defensible answer with
per-category accuracy data.

## §A1.2 — Methodology

**Sample**: 50 statements drawn from real curriculum, stratified across 8 categories to give
per-category accuracy comparison rather than a single aggregate number.

| Category | # statements | Diagnostic value |
|---|---:|---|
| Single body, single phase, free fall | 5 | Baseline — must agree at 100% |
| Single body, multi-phase (projectile) | 8 | Phase decomposition |
| Single body με τριβή | 8 | Regime tag inference (subtle) |
| Single body inclined plane | 8 | Inclined-plane geometry |
| Multi-body με contact/separation | 8 | Multi-body interaction detection |
| Multi-goal exercises | 5 | Goal disambiguation |
| Edge cases — non-standard wording | 5 | Greek language nuance |
| Edge cases — implicit givens | 3 | Inference quality |
| **TOTAL** | **50** | |

**Cardinality**: 50 statements × 2 models = **100 batch requests**, well within the 100 000 / 256 MB
limits documented in §"Anthropic Batch API summary" above.

**Per-statement metrics** (computed by post-processing the batch results):

1. Schema validity (Pydantic `ParsedExercise` parses cleanly)
2. Body count match between Opus and Sonnet outputs
3. Phase count match per body
4. Regime tag agreement per segment
5. Known quantities exact match
6. Goal set match
7. Interaction detection match
8. Field-level diff (count of fields where outputs differ)
9. Token usage (input + output) — for cost reality check vs §"Cost math" estimates
10. Downstream BFS reachability: feed each extraction into `_build_initial_state` and Stage 3
    reachability check (post PR-B1); record whether outcome_code matches between the two

For disagreements between Opus and Sonnet:
- **Automatic ground truth via downstream**: whichever extraction produces a valid PathTree
  (outcome_code != "fallback") is provisionally correct
- **Manual review for chaotic disagreements**: ~2-3 hrs to read the 50 statements + both
  extractions and adjudicate. Recorded in the report as `human_winner: "opus" | "sonnet" | "tie"`

## §A1.3 — Cost analysis (this experiment specifically)

Using the per-call token estimates from §"Cost math" of the parent spot-check (~4K input + ~1K
output per ParsedExercise extraction):

**Standard rate (no batch, no cache)**:
| Model | Per call | × 50 statements |
|---|---|---|
| Opus 4.7 | $0.135 | $6.75 |
| Sonnet 4.6 | $0.027 | $1.35 |
| **Combined** | | **~$8.10** |

**Batch API (50% off, no cache — Anthropic's batch endpoint does NOT honor `cache_control` markers
the same way as live; treat batch + cache as additive on Anthropic's spec but verify before relying
on it in production)**:
| Strategy | Combined cost |
|---|---|
| Standard (no batch, no cache) | ~$8.10 |
| Batch (50% off) | **~$4.05** |
| Standard + cache (cache hit on system prompt across 50 calls) | ~$3-4 |
| Batch + cache (if confirmed compatible) | ~$1.50-2.50 |

**Recommendation for THIS experiment**: use **Batch API without cache**. Reasoning:
- One-shot research, not production — operational simplicity matters
- Batch endpoint is the right tool semantically (50 statements, async OK, no real-time pressure)
- Cache savings of ~$2 are dwarfed by the value of clean methodology
- Cache + batch compatibility is documented as «native» in §"Anthropic Batch API summary" but
  has not been verified for THIS project's prompt shape — adding cache to the experiment
  introduces a confounder

**Total estimated cost**: ~$4. **Effort to set up**: 2-3 hours.

## §A1.4 — Implementation plan — standalone script

> **Critical decision**: this is a one-off research script, NOT a step toward production batch.
> It lives in `scripts/ablation/`, not in `physics/ingestion/`. It bypasses `LLMAdapter` entirely
> and calls `client.messages.batches.*` directly. This avoids polluting the production adapter
> with one-off experimental code AND avoids tempting the implementer to extract a "reusable"
> abstraction prematurely (PR-BATCH-1 of the production roadmap will do that properly when the
> use case justifies it).

**Files** (all new, all in `scripts/ablation/`):

- `scripts/ablation/run_batch_ablation.py` (~150 LOC)
  - Load `statements.jsonl` (50 stratified entries, each with `id`, `category`, `text`)
  - Build 100 `BatchRequest` dicts (each statement × each of 2 models)
  - `custom_id` convention: `{statement_id}::{model_short_name}` (e.g. `proj_45::opus`,
    `proj_45::sonnet`) — matches §"Action items" item 6 conventionally
  - Submit batch via `client.messages.batches.create`
  - Poll `client.messages.batches.retrieve(batch_id)` until `processing_status == "ended"`
  - Stream results via `client.messages.batches.results(batch_id)`
  - Persist raw results to `scripts/ablation/results/raw_{batch_id}.jsonl`

- `scripts/ablation/compare_extractions.py` (~120 LOC)
  - Read raw results
  - For each `(statement_id, opus_result, sonnet_result)` triple:
    - Validate each as `ParsedExercise` (Pydantic) — record schema_valid bool
    - Compute the 10 metrics from §A1.2
  - Aggregate per-category averages
  - Output `scripts/ablation/results/comparison_report.md` (markdown table per category +
    detailed disagreement listings)

- `scripts/ablation/statements.jsonl` (input dataset)
  - Hand-curated 50 entries; categorized per §A1.2 distribution
  - Should NOT overlap with the 8 acceptance fixtures (those are already in test suite —
    avoid contaminating training-eval distinction)

- `scripts/ablation/results/.gitkeep` (output directory)
  - Comparison reports committed; raw results gitignored (large, regeneratable)

**Effort**: 2-3 hrs coding + 30 min batch wait + 1-2 hrs manual review of disagreements =
~4-6 hrs total wall-time.

**Files NOT touched**: zero changes to `llm_core/`, `bootstrap/`, `physics/`, `interfaces/`,
or `tests/`. Pure orthogonal addition.

## §A1.5 — Outcome → decision matrix

The ablation report's per-category accuracy table feeds a binary decision:

| Result pattern | Decision |
|---|---|
| Sonnet matches Opus ≥90% across ALL categories | **Switch default to Sonnet** (PR-A7 in unified plan: 1-line change to settings.py:44 + plan-deviations entry). 5× cost reduction on every extraction. |
| Sonnet matches Opus ≥90% in most categories but drops in 1-2 | **Hybrid configuration** (PR-A7-bis: ~50 LOC adding `llm_model_extraction` / `llm_model_matching` / `llm_model_correction` fields to BootstrapSettings). Sonnet for high-volume extraction, Opus for the problematic categories. |
| Sonnet matches Opus 75-90% with concentrated failure mode | **Stay Opus** for v3.0 ship, file v3.x ticket to retry when Sonnet has a follow-up generation. |
| Sonnet matches Opus <75% | **Stay Opus** indefinitely; Sonnet is unreliable for this domain. Re-evaluate only if a model-family-changing event happens. |
| Disagreements chaotic (no per-category pattern) | **Stay Opus**. Chaotic disagreement signals a fundamental capability gap, not a tunable issue. |

## §A1.6 — Cross-references and prerequisites

**Prerequisites**:
- PR-A6 of the unified plan must ship FIRST (slope-frame fix, finding 1.7) — otherwise the
  inclined-plane category produces extractions that the BFS rejects for the wrong reason and
  the ablation results are confounded.
- The 50-statement dataset must be curated separately from the 8 acceptance fixtures.

**Feeds into**:
- A potential **PR-A7** (or **PR-A7-bis** for the hybrid path) in the unified implementation
  plan, slotted into Sprint 4 cleanup. Conditional — only ships if the ablation supports a
  switch.

**Independent of**:
- PR-BATCH-MVP / PR-BATCH-1 / PR-BATCH-2 / PR-BATCH-3 (production batch roadmap above).
  Whatever model the ablation selects becomes the default that those production paths use;
  the production paths do not care which model is chosen.

## §A1.7 — Open questions for the ablation runner

These do not block running the experiment but should be considered when interpreting results:

- **(AQ-1)** Do we use `temperature=0` (deterministic) or default temperature? Default is
  recommended for a realistic production-mirror — production also runs with default. But
  this introduces minor sampling noise; treat <5% disagreement on a SINGLE category as noise,
  not signal.
- **(AQ-2)** Should the system prompt be the EXACT current `prompt_builder.SYSTEM_PROMPT` or
  a re-engineered version optimized for Sonnet? **Use exact current prompt.** The question is
  «can Sonnet do the existing job?», not «can Sonnet do a re-engineered job?». Re-engineering
  is a separate v3.x effort.
- **(AQ-3)** Should we run the ablation again after the rule library evolves (more rule families,
  changed extraction schema)? Yes if schema changes meaningfully; no if only minor additions.
  Snapshot the `ParsedExercise` schema hash in the report for traceability.
- **(AQ-4)** How do we handle a Sonnet output that is structurally valid but semantically
  poorer in a way the metrics don't catch (e.g. plausible-but-wrong regime tag)? This is
  exactly what the manual review pass exists for. Budget 2-3 hrs for it; the disagreements
  list will likely be 5-15 statements, not 50.
- **(AQ-5)** Should the comparison report include a third baseline (e.g. Haiku 4.5 — even
  cheaper than Sonnet)? **No for first run.** Adding a third model multiplies the manual
  review effort by 1.5×. Only add Haiku if Sonnet already disqualifies and we want the cheapest
  alternative that still works. Probably never reaches that point.
