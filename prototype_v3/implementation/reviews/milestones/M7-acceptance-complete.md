---
status: pending
date: TBD
reviewers: []
outcome: TBD
phase_closing: Phase 6 — Acceptance & polish
prs_included: PR-24, PR-25a
---

# Milestone M7 — Acceptance complete — Review (v3.0 SHIP GATE)

> Template source: `implementation-instructions.md §6.2`
>
> **This is the v3.0 ship gate.** Pass = v3.0 shipped. Fail = no shipping.

## Pass criteria — Definition of «v3.0 shipped» (from `implementation-instructions.md §9`)

- [ ] M1–M6 all passed (verify by checking each milestone file is `status: complete, outcome: pass`)
- [ ] All 8 acceptance fixtures pass via `generate_paths_from_statement` (cached) AND `generate_paths_from_live_statement` (live)
- [ ] No saturated trees in any fixture (`paths_saturated == False` for all goals)
- [ ] All 5 CI architecture invariants green simultaneously on `main`
- [ ] Coverage ≥ 80% global, ≥ 95% on `physics/domain/`, 100% on `parsed_exercise.py`
- [ ] `families.md` skeleton validates against runtime
- [ ] `tolerance: 0.001` field removed from all 8 fixture `expected_paths.json` files
- [ ] `ARCHITECTURE.md` gains «Implementation status: complete» note
- [ ] Live mode smoke test runs ≥ 3× consecutively without failure

## Final cost summary

- Total live LLM API spend during the build: TBD
- Per-fixture cost: TBD
- Per-fixture median cost (excluding outliers): TBD

## Final calibration data (for v3.x planning)

- Total LOC actual: TBD
- Total LOC estimated: ~14 K + ~4 K tests + ~120 LOC tooling + ~200 LOC families.md skeleton
- Ratio: TBD
- Total project duration actual: TBD
- Total project duration estimated: 12–16 weeks

## v3.x readiness assessment

- [ ] PR-25b clearly scoped (Greek content)
- [ ] Recognizer/matcher contract still locked correctly per `ARCHITECTURE.md §"Teacher → Matcher Contract"`
- [ ] No teacher-side rework needed for v3.x
- [ ] `lessons-learned.md` has been updated throughout this build (not crammed at the end)

## Outcome

- [ ] **Pass — v3.0 SHIPPED** 🎉
- [ ] **Conditional pass — fix list before declaring shipped**
- [ ] **Fail — root cause investigation, no v3.0 release**

## Notes / handover to v3.x cycle
