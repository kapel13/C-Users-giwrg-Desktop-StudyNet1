---
status: pending
date: TBD
reviewers: []
outcome: TBD
phase_closing: Phase 5 — Bootstrap + interfaces + CI
prs_included: PR-21, PR-22, PR-23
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

- [ ] **Pass** — Phase 6 (final acceptance & polish) opens
- [ ] **Conditional pass**
- [ ] **Fail**

## Notes / decisions logged
