---
status: pending
date: TBD
reviewers: []
outcome: TBD
phase_closing: Phase 2 (mid) — Physics domain (single-body)
prs_included: PR-05, PR-06, PR-07, PR-08
---

# Milestone M2 — Single-body acceptance — Review

> Template source: `implementation-instructions.md §6.2`

## Pass criteria

- [ ] `free_fall_simple` fixture passes with handcrafted `ParsedExercise` (no LLM)
- [ ] `multi_segment_friction` fixture passes with handcrafted `ParsedExercise`
- [ ] BFS produces ≥ 1 path for every goal in both fixtures
- [ ] Numerical pin: `vy|impact_1|b1 = -24.494…` reachable in `free_fall_simple`

## Health checks

- [ ] All shipped CI guards green (`test_import_graph.py`, `test_trig_imports.py`)
- [ ] Coverage ≥ 80% on Phase 2 modules so far; ≥ 95% on `physics/domain/core_laws.py`
- [ ] No saturated trees in either fixture
- [ ] `_PLACEHOLDER_REGIME_TAGS` still in place (will be removed in PR-13)

## Plan feasibility re-check

- Phase 2 remaining effort estimate: ~3 weeks
- Calibrated based on PR-05..PR-08 actuals: TBD
- ARCHITECTURE.md drift discovered:
  - (fill during review)

## Outcome

- [ ] **Pass** — Phase 2 (second half) opens (PR-09 inclined)
- [ ] **Conditional pass**
- [ ] **Fail** — root cause analysis

## Notes / decisions logged
