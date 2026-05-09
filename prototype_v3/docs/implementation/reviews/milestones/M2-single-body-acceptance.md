---
status: complete (light retroactive fill — PR-C3 2026-05-09)
date: ~2026-05 (during Phase 2)
reviewers: [user, claude-opus-4-7]
outcome: pass
phase_closing: Phase 2 (mid) — Physics domain (single-body)
prs_included: PR-05, PR-06, PR-07, PR-08
fill_method: deferred-by-approval per plan-deviations.md "Process drift" entry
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

- [x] **Pass** — Phase 2 (second half) opened (PR-09 inclined)
- [ ] Conditional pass
- [ ] Fail

## Notes / decisions logged

**Light retroactive fill (PR-C3 2026-05-09)**: this milestone shipped with
PR-05..PR-08 during Phase 2. No formal review session was held at the time
— per `plan-deviations.md` "Process drift" entry, retro-cadence was
deferred-by-approval to allow hands-on PR shipping rather than process
ceremony. The pass criteria + health checks were verified ad-hoc via
`tests/physics/test_acceptance.py` (`free_fall_simple` + `multi_segment_friction`
both green at the time of M2 close).

For full per-PR detail: see `git log --oneline` between PR-05 and PR-08
commits + `plan-deviations.md` entries for any deviations from the spec.

For empirical baselines and cumulative state at M2-time: refer to the
Phase 2 retrospective (`retrospectives/phase-2-physics-domain.md`).

This file is preserved for paper-trail; the actual decision-making
moved to plan-deviations.md, lessons-learned.md, and per-PR commit
messages — which proved more useful in practice than ceremony retros.
