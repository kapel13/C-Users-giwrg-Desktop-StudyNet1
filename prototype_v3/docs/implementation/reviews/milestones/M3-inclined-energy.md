---
status: pending
date: TBD
reviewers: []
outcome: TBD
phase_closing: Phase 2 (end) — Physics domain
prs_included: PR-09, PR-10, PR-11, PR-12
---

# Milestone M3 — Inclined + energy — Review

> Template source: `implementation-instructions.md §6.2`
>
> **This is the calibration milestone for `max_paths`.** Treat saturation diagnostics seriously here; once Phase 3 starts, raising the cap costs more.

## Pass criteria

- [ ] `inclined_smooth` fixture passes with handcrafted `ParsedExercise`
- [ ] `inclined_rough_up` fixture passes
- [ ] `projectile_45deg` fixture passes
- [ ] `multi_goal_simple` fixture passes (multi-goal: 3 GoalSpecs, 3 PathTrees)
- [ ] All 4 fixtures: `paths_saturated == False`

## Health checks

- [ ] No flat-frame leakage into inclined-frame rule emission
- [ ] Sign conventions correct on slope (test with φ ∈ {15, 30, 45, 60, 75}°)
- [ ] Atomic decomposition strict (no `Ek = ½·m·vy²` shortcut for free fall — chains through `vm`)
- [ ] Coverage ≥ 95% on `physics/domain/{inclined_plane_laws,energy_laws,interaction_rules}.py`
- [ ] IBD-2 Case 3 partition + tag-transition tests green

## `max_paths` calibration verdict

- Maximum path count observed across all 4 fixtures: TBD
- Ratio to current cap (200): TBD
- **If ratio > 0.7 → discuss**: raise cap to 500, OR investigate rule library branching
- **If ratio ≤ 0.7 → cap is healthy**, no action

## R9 early-warning check (Pydantic schema bloat)

- Measured `len(json.dumps(ParsedExercise.model_json_schema()))` at this point: TBD bytes
- **If > 25 KB** (close to OpenAI's 30 KB cap) → R9 mitigation triggers BEFORE PR-15a: schema refactor (factor out optional/repeated nested models, drop default values from schema, etc.). The full live-mode confirmation lives at M4, but catching the size problem here is much cheaper than catching it post-PR-15a/15b when ~1200 LOC of prompt depend on the schema shape.
- **If ≤ 25 KB** → continue to Phase 3 normally; M4 will confirm runtime acceptance.

## Plan feasibility re-check

- Phase 3 estimate: 3 weeks
- Calibrated based on Phase 2 actuals: TBD
- Cumulative LOC actual vs estimated: TBD

## Outcome

- [ ] **Pass** — Phase 3 (Ingestion) opens
- [ ] **Conditional pass** — calibration changes pending
- [ ] **Fail**

## Notes / decisions logged
