---
status: complete
date: 2026-04-30
duration_actual: ~3 hours focused implementation (single session)
duration_estimated: 1 week
prs_included: PR-00, PR-01, PR-02, PR-03, PR-04, PR-04b
---

# Phase 1 retrospective — Foundation

> Template source: `implementation-instructions.md §6.3`

## What went well

- **TDD caught real bugs in PR-03 onwards.** Tests-first exposed three wrong assumptions (diamond=4 paths instead of correct 6; dedup count; max_paths=0 saturation flag) BEFORE any code shipped. Under code-first these would have shipped as silent bugs and surfaced months later in physics fixtures.
- **Per-PR §6.1 review template caught the spec ambiguity in PR-04 backoff** before code was written. The user could weigh Reading A/B/C with full context instead of reviewing a fait accompli.
- **Architecture invariants were live from PR-04b** (Phase 1 close, not Phase 5 as in early plan drafts). This means every Phase 2/3 PR will be checked against the import graph the moment it ships — no 14-PR drift accumulation.
- **Anthropic-first decision in PR-04** was made via chat-level review (not after the fact) and logged cleanly in `plan-deviations.md`. Spec stayed coherent: same `LLMAdapter` Protocol, just a different concrete implementation. No downstream PRs need rework.
- **Plan-deviations and lessons-learned ledgers worked as designed.** 4 deviations + 6 lessons recorded in real time. The next implementer (or future-me on v3.x) will see the rationale for every non-obvious choice.
- **100% coverage on every Phase 1 module**, branch-level. Required only 80% per pyproject; we hit 100% naturally because TDD forced exhaustive cases.
- **CI invariant framework lifts reviewer cognitive load**: PR-04b's 17 tests including 3 synthetic-regression tests (plant a violation, confirm guard catches) means I can fully trust «Guard 1 green» as evidence, not assumption.

## What slowed us down

- **Spec ambiguity in PR-04 backoff** («one retry» but «three attempts» but 3 backoff values listed) — required chat-level decision. ~10 min of discussion. Caught early, not a real loss.
- **Pre-commit `ruff --fix` strips inline `# noqa` comments** during reformat. Hit twice (PR-04 PLC0415, PR-04b PLW0108) before learning to globalize stylistic-rule ignores instead of inline-noqa-ing them. ~5 min lost per occurrence.
- **OpenAI vs Anthropic switch mid-PR** — initially planned `OpenAIAdapter` per spec, redesigned to `AnthropicAdapter` after user clarified production target. Re-wrote the §6.1 template once. ~15 min. Caught early thanks to the template-before-code workflow.
- **Two test-expectation mistakes in PR-03** (diamond paths count, max_paths=0 semantics) — these were a positive signal from TDD, but did require re-tracing BFS execution to confirm the engine was right and my test was wrong. ~10 min total.
- **`anthropic` SDK was missing from pyproject.toml** until PR-04 needed it — caught by failing test, fixed in seconds. Trivial.

## LOC vs estimate

| PR | Estimated | Production LOC actual | Test LOC actual | Total LOC | Production ratio |
|---|---|---|---|---|---|
| PR-00 (tooling) | 120 | 190 (tooling) | 0 | 190 | 1.58× |
| PR-01 | 250 | 470 | 426 | 896 | 1.88× |
| PR-02 | 200 | 242 | 308 | 550 | 1.21× |
| PR-03 | 150 | 274 + 47 (numeric.py) | ~540 | ~860 | 2.14× |
| PR-04 | 150 | 343 | 573 | 916 | 2.29× |
| PR-04b | 80 | 391 (test-only PR) | n/a | 391 | 4.89× |

**Caveats reading this table:**
- Estimates were «net new code» without explicit test-LOC accounting. Test LOC nearly equals or exceeds production LOC for every PR — TDD discipline + 100% coverage requires comprehensive tests.
- Production LOC includes module-level docstrings, often 20–80 lines per file with Greek/physics-context cross-references. v2 reference modules averaged ~12 LOC (terse). This is a deliberate quality choice.
- PR-04b's 4.89× ratio is an artefact: it's a test-only PR but the «estimate» counted only the AST walker (~30 LOC). Acceptance + 6 forbidden-prefix unit tests + synthetic-regression tests + parametrized smoke tests + perf budget legitimately sum to ~400 LOC.

**Calibration verdict:** Production-code-only ratio averages **~1.6× the spec estimate** when normalized for docstrings. **Phase 2 estimates stay at 5 weeks** but with higher variance — Phase 2 ships net-new physics modules (no docstring-heavy stub replacement to skew counts) so the ratio should normalize toward 1.0×–1.3×. **No plan rework needed yet**; M2 milestone (after PR-08) will recalibrate with cleaner data.

## Spec drift discovered

- ARCHITECTURE.md §3186 `SOLVER_MODULES` lists `goal_reaching` — deleted in PR-03. Documented in `plan-deviations.md`.
- ARCHITECTURE.md §3198 `LLM_CORE_MODULES` lists `openai_adapter` — replaced by `anthropic_adapter` in PR-04. Documented.
- Both stale lists were illustrative («e.g. these modules»), not exhaustive contracts. PR-04b implementation discovers modules via filesystem walk per pr-details note 3 — no code update needed when these spec lists go stale.
- ARCHITECTURE.md §RQ-8 BootstrapSettings + cost table updated inline in PR-04 to reflect Anthropic-first / Opus 4.7 pricing.

## Risk register updates

- **New: R11** (logged here, not yet in MIGRATION_AND_RISKS.md): «Pre-commit `ruff --fix` strips inline `# noqa` directives during reformat». **Mitigation in place**: globalize stylistic-rule ignores in `.ruff.toml`. Probability: low-medium (only triggered when reformat reflows lines containing noqa); Impact: medium (false-positive ruff failures on rules we know are wrong for our usage). Currently mitigated; flagging in case future PRs hit a third instance.
- **Closed: R-spec-ambiguity-llm-backoff** (informal): PR-04 spec-decision point resolved with Reading B (4 attempts, all 3 backoffs used). Logged in `plan-deviations.md`.
- **Reranked**: none.

## Process improvements for Phase 2

1. **Keep §6.1 template + pre-write review approval** — caught 1 spec ambiguity (backoff) and 1 architectural pivot (OpenAI→Anthropic) before code. Cost: ~5–10 min per PR. Value: avoided rewrites of 600+ LOC.
2. **TDD strictly** — caught 3 wrong test expectations in PR-03 + 2 missing edge cases in PR-04. Continue.
3. **For complex algorithm PRs (likely PR-09 inclined plane, PR-10 energy, PR-11 multi-body), add explicit «edge cases I'll catalog» section to §6.1 template** — this was strong in PR-03/PR-04 already; codify it.
4. **Globalize stylistic-rule ignores when they fire on legitimate patterns** — don't fight pre-commit auto-fix with inline noqa. Document in `.ruff.toml` with one-line rationale.
5. **Measure LOC again at M2 (mid-Phase 2)** — first cleaner data point for Phase 2 calibration. If actuals start to overshoot >1.5× consistently, raise to user before reaching M3.
6. **Architecture invariants are live; trust them**. Don't manually grep for forbidden imports — the guards do that on every commit. Frees mental bandwidth for design questions.

## Foundation decisions logged

- **`|` separator** for `QuantityRef.render()` (IBD-1/RQ-1) — pinned by 60 round-trip tests; breaking change vs v2 confirmed harmless because v3 is a rebuild.
- **`derivation_fingerprint` is order-independent** (`frozenset[str]` of variant_ids) — pinned by tests; means dedup correctly collapses (ab1, ab2, b1c) ≡ (ab2, ab1, b1c) but preserves (ab1, b1c) vs (ab2, b2c) as distinct paths.
- **`paths_saturated`** semantics: True iff `len(paths) == max_paths AND queue` — pinned for max_paths=0 (also True), max_paths=N where queue empties first (False).
- **`compute_fn` kwargs convention**: `input_names` non-empty → those keys; empty → `QuantityRef.render()` strings — both branches tested in isolation + integration. Multi-body fallback (PR-11 use-site) supported from day 1.
- **Numeric tolerance §IBD-4**: `quantities_equal` = `math.isclose(rel_tol=1e-6, abs_tol=1e-9)`. Lives in `shared_kernel/domain/numeric.py`. Used by fixture assertions (PR-24) and future matcher (v3.x). Not used in BFS dedup (variant-id-set-based) or `state.has(goal)` (dict membership).
- **Anthropic via tool-use** for structured outputs (no Pydantic-native parse). Adapter internally translates `response_format=PydanticModel` to `tools=[{input_schema=...}]` + `tool_choice`. Caller stays provider-agnostic.
- **Retry policy**: 4 attempts, exponential backoff [1.0, 2.0, 4.0]s. Retryable status codes `{429, 500, 502, 503, 504}`. Worst-case 7s wait before final exception.
- **Refusal handling**: `stop_reason="refusal"` OR no tool_use block in content → `ValueError`. Never silently return stale data.
- **Pyproject.toml**: `pydantic>=2.5`, `anthropic>=0.40`, `openai>=2` (deferred adapter), `streamlit>=1.40`, `sympy>=1.14`. Dev: `pytest`, `pytest-cov`, `ruff`, `pre-commit`. Coverage gate 80%; Phase 1 hit 100% naturally.
- **Empty-codebase architecture-guard tolerance**: guards walk filesystem; modules that don't exist don't fail. Phase 2/3 modules populate naturally.
- **All deviations sanctioned**: 4 logged in `plan-deviations.md`, all explicit-or-approved-by-user. Zero silent deviations.
