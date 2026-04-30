# Plan deviations log

> Permanent record of every place where the implementation deviates from
> `pr-details.md` / `implementation-plan.md` / `ARCHITECTURE.md`.
>
> Each entry: PR number, what was changed, why, what (if anything) the spec
> says about implementer discretion, and any follow-up implication.
>
> **Rule**: a deviation here is OK only if (a) the spec explicitly leaves
> the choice to the implementer, OR (b) it is approved by the user via
> chat-level review. Silent deviations not recorded here are bugs.

---

## Format

```
## PR-NN — <one-line title>

**Spec source**: `pr-details.md` PR-NN §<note number>, or `ARCHITECTURE.md §X`
**What the spec says**: <quote or paraphrase>
**What we did**: <description>
**Why**: <rationale>
**Spec sanction**: explicit / implicit / approved-by-user
**Implications / follow-up**: <any downstream PR or doc that needs to know>
```

Categories:
- **explicit**: spec says "implementer's call" or "pick one, document the choice"
- **implicit**: spec is silent; we made a defensible choice
- **approved-by-user**: deviation discussed and approved in chat-level review

---

## Entries

<!-- Append new entries at the bottom. Oldest at top. -->

## PR-03 — Delete `goal_reaching.py` instead of keeping a one-line shim

**Spec source**: `pr-details.md` PR-03 §3 — «`goal_reaching.py` becomes a one-liner or is collapsed — implementer's call. Document in the file header.»
**What the spec says**: Implementer's call between (a) one-line shim wrapping `state.has(goal)` or (b) collapsing the file entirely.
**What we did**: Deleted the file. The BFS calls `state.has(goal)` inline.
**Why**: One of the four explicit RQ-2 changes is "Goal check is now `state.has(goal)`, not `goal_reached(state, exercise.goal)`." A 1-line shim that re-wraps a primitive method adds an indirection without value. Deletion makes the v2→v3 contract change visible at the import-graph level.
**Spec sanction**: explicit (spec offers both options as implementer's call)
**Implications / follow-up**: Documented in `path_discovery/engines/numerical_bfs/__init__.py` docstring.

## PR-03 — `numeric.py` ships in PR-03, not as a separate sub-PR or back-port to PR-01

**Spec source**: `pr-details.md` PR-03 §6 — «3-line addition to PR-01 (or a minimal follow-up file in this PR — implementer's call, document in PR description).»
**What the spec says**: Implementer's call between (a) back-porting to PR-01 or (b) shipping in PR-03.
**What we did**: Shipped in PR-03 as `shared_kernel/domain/numeric.py`. PR-01 stayed closed.
**Why**: PR-01 is already merged on the branch; reopening it would either break the «one PR per concern» rule (§4.1) or require force-pushing a merged commit. Shipping `numeric.py` alongside the BFS keeps both consumers (BFS engine + future matcher per §IBD-4) in one reviewable diff.
**Spec sanction**: explicit
**Implications / follow-up**: `numeric.py` exports `is_finite_number`, `quantities_equal`, `QUANTITY_REL_TOL`, `QUANTITY_ABS_TOL`. PR-24 uses `quantities_equal()` for fixture assertions per §IBD-4.

## PR-04 — Anthropic-first; `OpenAIAdapter` deferred

**Spec source**: `pr-details.md` PR-04 §1–4, `ARCHITECTURE.md §"llm_core/"`, §RQ-8.
**What the spec says**: PR-04 ships `OpenAIAdapter` first; Anthropic and Gemini adapters are listed as future alternatives implementing the same Protocol.
**What we did**: Implemented `AnthropicAdapter` instead. `openai_adapter.py` is deferred to a future v3.x PR.
**Why**: Production target is Anthropic Claude (Opus 4.7), not OpenAI. Building the OpenAI adapter first would mean writing throw-away code we wouldn't run. The `LLMAdapter` Protocol is unchanged — every caller stays provider-agnostic; the deferred OpenAI adapter (when needed) implements the same Protocol with no changes upstream.
**Spec sanction**: approved-by-user (chat-level review).
**Implications / follow-up**:
  - `BootstrapSettings.llm_provider` default = `"anthropic"` (was `"openai"` in §RQ-8). PR-21 honours this.
  - `BootstrapSettings.llm_model` default = `"claude-opus-4-7"` (was `"gpt-4o"`).
  - Anthropic SDK structured outputs use **tool-use mechanism** (not Pydantic-native): adapter internally builds a tool with `input_schema = PydanticModel.model_json_schema()`, calls `client.messages.create(..., tools=[tool], tool_choice={"type":"tool", "name":tool_name})`, extracts `response.content[0].input` and returns `PydanticModel.model_validate(input_dict)`. Pydantic round-trip is deterministic, identical observable behaviour to OpenAI's `client.beta.chat.completions.parse`.
  - Retry uses `anthropic.APIStatusError` instead of `httpx.HTTPStatusError`. Same retryable set: `{429, 500, 502, 503, 504}`.
  - Refusal handling: Anthropic returns `stop_reason="tool_use"` on success; if `stop_reason="refusal"` or no `tool_use` content block in response, raise `ValueError` with the refusal text.
  - **§RQ-8 cost table needs update**: Opus 4.7 pricing (~$15/$75 per 1M input/output) is ~6× gpt-4o. Per-exercise estimate jumps from ~$0.030–$0.075 to ~$0.18–$0.45. Will be patched in `ARCHITECTURE.md` inline as part of this PR.

## PR-04 — Backoff sequence Reading B (4 attempts, 3 retries)

**Spec source**: `pr-details.md` PR-04 §2 — «Includes one retry on transient `httpx.HTTPStatusError` 429/5xx with exponential backoff (1s, 2s, 4s — three attempts total).»
**What the spec says**: Ambiguous. «one retry» but «three attempts total» but 3 backoff values listed.
**What we did**: Reading B — **4 attempts total** (initial + 3 retries), backoff delays [1.0, 2.0, 4.0] all used in order between attempts.
**Why**: The 3-element exponential backoff sequence (2^n) is a strong signal. If only 2 backoffs were intended, the spec would have written «(1s, 2s — two attempts total)». The phrase «one retry» reads as «retry mechanism, singular» rather than retry count = 1. Reading B uses every backoff and matches the exponential intent literally.
**Spec sanction**: implicit (spec is ambiguous; chose canonical exponential interpretation).
**Implications / follow-up**: Total worst-case wait on persistent failure: 1 + 2 + 4 = 7 seconds before final exception. Acceptable for ingestion (not a tight loop).

## PR-04 — `time.sleep` injected via constructor parameter

**Spec source**: `pr-details.md` PR-04 §2 (no mention of testability).
**What the spec says**: Silent on test-time control of sleep.
**What we did**: Added `sleep_fn: Callable[[float], None] = time.sleep` to `AnthropicAdapter.__init__`. Tests inject a no-op (`lambda _: None`) to avoid actual waits.
**Why**: Standard Python testability pattern. Without it, retry tests would either (a) take 7+ seconds each, or (b) require monkeypatching the global `time.sleep`. Constructor injection is cleaner, explicit, and zero-cost in production.
**Spec sanction**: implicit (spec silent on testability mechanism).
**Implications / follow-up**: None. The default keeps production behaviour unchanged.

## PR-03 — `derivation_fingerprint` exposed as public function (no leading underscore)

**Spec source**: `ARCHITECTURE.md` §"Cycle detection — derivation fingerprint, not state signature" shows it as `_derivation_fingerprint` in v2.
**What the spec says**: Carried over from v2 verbatim. v2 named it with leading underscore (`_derivation_fingerprint`) suggesting module-private use.
**What we did**: Exposed as `derivation_fingerprint` (no underscore) and re-exported from the package `__init__.py`.
**Why**: The function is conceptually part of the BFS engine's stable contract — future tests (e.g. PR-04b architecture guard, future matcher) may want to assert fingerprint equivalence directly. Making it public via the package signals intentional reuse; keeping the leading underscore would force callers to import from the deep module path. v2's `_` was a habit, not a contract.
**Spec sanction**: implicit (spec is silent on naming convention)
**Implications / follow-up**: None expected. If a future PR finds it needs a private variant for some optimization, that's a local change.
