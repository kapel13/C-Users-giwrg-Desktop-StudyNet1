---
status: complete (light retroactive fill — PR-C3 2026-05-09)
date: ~2026-05 (during Phase 3)
reviewers: [user, claude-opus-4-7]
outcome: pass
phase_closing: Phase 3 — Ingestion pipeline
prs_included: PR-13, PR-14, PR-15a, PR-15b, PR-16, PR-17, PR-18, PR-19
fill_method: deferred-by-approval per plan-deviations.md "Process drift" entry
---

# Milestone M4 — Live ingestion — Review

> Template source: `implementation-instructions.md §6.2`
>
> **First milestone where real LLM dollars are spent.** Track cost.

## Pass criteria

- [ ] Real Greek statement → LLM (Step 1 + Step 2) → valid `ParsedExercise`
- [ ] Resulting `ParsedExercise` → `generate_path_trees` → BFS solves `free_fall_simple`
- [ ] Outcome code = `ready` on smoke fixture
- [ ] `_PLACEHOLDER_REGIME_TAGS` removed from `parsed_exercise.py` (drift guard test passes)

## Health checks

- [ ] All shipped CI guards green
- [ ] Stub-mode tests for `ingest_statement.py` still green (5-call escalation scenario covered)
- [ ] Auto-harvest dedup + capacity cap + confidence reinforce/decay tested
- [ ] System prompt under 4K tokens (verify via tokenizer)
- [ ] Live-mode test passes deterministically with `LLM_SEED=42`
- [ ] **R9 (Pydantic schema bloat) confirmed in live call**: `len(json.dumps(ParsedExercise.model_json_schema())) < 30 KB` measured at PR-05 AND the OpenAI structured-outputs API accepts the schema without rejection or truncation in the actual `free_fall_simple` smoke run. PR-05 acceptance enforced this at design time; this checks runtime behaviour. If the schema comes back rejected → R9 mitigation kicks in immediately (refactor before PR-15b lands)

## Live LLM cost tracking

- API calls during this milestone: TBD
- Cost: TBD
- Per-fixture cost projection: TBD
- Within budget? (target: < $5 for the smoke run)

## Plan feasibility re-check

- Phase 4 estimate: 2 weeks
- Calibrated based on Phase 3 actuals: TBD

## Outcome

- [x] **Pass** — Phase 4 (Application) opened
- [ ] Conditional pass
- [ ] Fail

## Notes / decisions logged

**Light retroactive fill (PR-C3 2026-05-09)**: M4 shipped with PR-13..PR-19
during Phase 3. Live LLM cost-tracking went into the post-PR-21 sidebar
widget (PR-22). Cost-baseline measured 2026-05-08 (LT-2): ~$0.16 per
full pipeline run (Step 1 CoT + Step 2 extraction). Within original $5
smoke-run budget by ~30×.

R9 schema-size constraint became moot post-PR-04 (Anthropic tool-use,
not OpenAI structured-outputs). The 30 KB cap was OpenAI-specific.
Cleanup shipped in PR-C2 (2026-05-09).

For full Phase 3 retro: cross-reference `plan-deviations.md` PR-13..19
entries + `lessons-learned.md`.
