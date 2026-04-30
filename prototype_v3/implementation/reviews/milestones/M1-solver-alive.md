---
status: pending
date: TBD
reviewers: []
outcome: TBD
phase_closing: Phase 1 — Foundation
prs_included: PR-00, PR-01, PR-02, PR-03, PR-04, PR-04b
---

# Milestone M1 — Solver alive — Review

> Template source: `implementation-instructions.md §6.2`

## Pass criteria (from `implementation-plan.md §"Milestone gates"`)

- [ ] `discover_paths` runs end-to-end on a hand-built `SolverState` + handful of `RuleVariant`s
- [ ] Returns a `PathTree` with at least one `Path`
- [ ] No physics-domain imports in `path_discovery/`

## Health checks

- [ ] `tests/architecture/test_import_graph.py` green on `main`
- [ ] Coverage threshold met for Phase 1 scope (≥ 80% on `shared_kernel/`, `path_discovery/`, `llm_core/`)
- [ ] No `# TODO` or `pass`-only bodies in production code
- [ ] No `# type: ignore` without justification

## Plan feasibility re-check

- Estimated effort for Phase 2: 5 weeks
- Calibrated effort based on Phase 1 actuals: TBD
- If actuals > 1.3 × estimated → revise Phase 2 plan before opening PR-05
- Any newly-discovered ARCHITECTURE.md drift:
  - (none yet — fill during review)

## Outcome

- [ ] **Pass** — Phase 2 opens
- [ ] **Conditional pass** — fix list with deadline
- [ ] **Fail** — Phase 1 reopens, root cause investigation

## Notes / decisions logged
