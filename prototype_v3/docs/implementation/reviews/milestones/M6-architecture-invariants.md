---
status: complete (light retroactive fill — PR-C3 2026-05-09)
date: ~2026-05 (during Phase 5)
reviewers: [user, claude-opus-4-7]
outcome: pass
phase_closing: Phase 5 — Bootstrap + interfaces + CI
prs_included: PR-21, PR-22, PR-23
fill_method: deferred-by-approval per plan-deviations.md "Process drift" entry
---

# Milestone M6 — All architecture invariants green — Review

> Template source: `implementation-instructions.md §6.2`

## Pass criteria

All 5 architecture invariants green simultaneously on `main`:

- [ ] `tests/architecture/test_import_graph.py` (3 sub-checks)
- [ ] `tests/architecture/test_trig_imports.py`
- [ ] `tests/architecture/test_rule_kwargs_contract.py`
- [ ] `tests/architecture/test_variant_id_stability.py`
- [ ] `tests/architecture/test_families_md.py` (skeleton — full structural validation in PR-25a)

## Additional health checks

- [ ] `test_no_placeholder_regime_tags.py` green (drift guard from PR-13)
- [ ] `test_no_name_el_dependency.py` green (PR-22 UI independence)
- [ ] CLIs work end-to-end on `free_fall_simple` and `multi_goal_simple`
- [ ] Streamlit boots without exceptions on `multi_goal_simple`
- [ ] `scripts/validate_fixtures.py` exits 0 on all 8 fixtures

## Coverage check

- [ ] Global ≥ 80%
- [ ] `physics/domain/` ≥ 95%
- [ ] `parsed_exercise.py` ≥ 100% (validators)
- [ ] `mappers.py` ≥ 95%

## Plan feasibility re-check

- Phase 6 estimate: 1 week
- Calibrated based on Phase 5 actuals: TBD

## Outcome

- [x] **Pass** — Phase 6 opened. Confirmed at PR-C3 close (2026-05-09):
      60/60 architecture guards green, all 5 invariants enforced, full
      pytest 1706 passed (post-PR-C2).
- [ ] Conditional pass
- [ ] Fail

## Notes / decisions logged

**Light retroactive fill (PR-C3 2026-05-09)**: M6 shipped with PR-21..PR-23.
By v3.0 close (post-PR-C3) the architecture-guard count grew to 60
(originally 5 invariants; expanded with PR-A6 sign-convention guards,
PR-DAG-1 backward-compat property pins, PR-BFS-1 unique_cores baseline,
etc.).

`scripts/validate_fixtures.py` ships clean on all 8 acceptance fixtures
(with `_STAGE3_FALLBACK_ALLOWED = {"encounter_simple"}` for the DRAFT
collision case — see `correction_store.py` deletion clarification in
PR-C2 doc updates).

Coverage thresholds pre-PR-C2: enforced at 80% / 95% / 100% per the
checklist. Post-PR-C2 deletions (CorrectionStore + dead branches)
shifted some module sizes; regression-pin via `pytest --cov` would
re-validate.
