---
status: pending
date: TBD
reviewers: []
outcome: TBD
phase_closing: Phase 4 — Application & orchestration
prs_included: PR-20
---

# Milestone M5 — Multi-body — Review

> Template source: `implementation-instructions.md §6.2`
>
> **The deadlock-breaker test.** If `composite_system_newton_rules` is wrong, every multi-body fixture from here on will silently fail.

## Pass criteria

- [ ] `two_body_contact_flat` passes end-to-end (cached + live)
  - α (find `ax`): BFS finds `ax = 4 m/s²` via composite Newton (single fire)
  - β (find contact force): BFS finds it via `newton_third_law_linking`
- [ ] `encounter_simple` passes end-to-end (cached + live)
  - Mapper produces `same_x` + `same_y` + `same_dt` (3 relations)
- [ ] 3-body chain test in `test_interaction_rules.py` passes (full transitive closure)
- [ ] 4-body disjoint partition test passes

## Health checks

- [ ] All shipped CI guards green
- [ ] No saturated trees in either fixture
- [ ] Stage 3 emits no warnings on either fixture (no `collision_out_of_scope_v3` triggered)
- [ ] `RelationSpec` round-trip validation passes for `same_ax`/`same_as`/`same_phi`

## TDD discipline calibration (PR-24 size signal)

- Estimate **remaining** test LOC needed for PR-24 (integration glue + edge cases): TBD
- **If > 1500 LOC remaining** → calibration warning: earlier PRs slacked-off TDD and tests piled up. Action: spend 1 day reviewing PR-05..PR-20 test coverage; if any module is < 80% covered for its scope, file a remediation sub-PR before PR-24 opens.
- **If ≤ 1500 LOC remaining** → TDD discipline held; PR-24 stays at its estimated 5-day scope.
- This is a **soft signal**, not a hard block. Goal: catch test-debt accumulation early enough that PR-24 doesn't balloon to 8+ days.

## Plan feasibility re-check

- Phase 5 estimate: 2.5 weeks
- Calibrated based on Phase 4 actuals: TBD

## Outcome

- [ ] **Pass** — Phase 5 (Bootstrap + interfaces + CI) opens
- [ ] **Conditional pass**
- [ ] **Fail** — likely composite_system_newton_rules connected-component bug

## Notes / decisions logged
