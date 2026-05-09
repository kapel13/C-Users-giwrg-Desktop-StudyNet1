---
status: complete (light retroactive fill — PR-C3 2026-05-09)
date: ~2026-05 (during Phase 2)
reviewers: [user, claude-opus-4-7]
outcome: conditional-pass (PR-A6 sign-convention follow-up shipped 2026-05-07)
phase_closing: Phase 2 (end) — Physics domain
prs_included: PR-09, PR-10, PR-11, PR-12 (+ PR-A6 follow-up post-review)
fill_method: deferred-by-approval per plan-deviations.md "Process drift" entry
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

- [ ] Pass
- [x] **Conditional pass** — sign-convention bug surfaced post-merge
      via 2026-05-04 post-implementation review. Closed by PR-A6
      (2026-05-07) which flipped 6 RuleVariants of
      `inclined_frame_force_decomposition_rules` to OD-2 + added 3
      non-degenerate-angle tests. See `phase-2-physics-domain.md`
      retrospective §"Sign convention bugs caught" for the full
      lessons-learned writeup.
- [ ] Fail

## Notes / decisions logged

**Light retroactive fill (PR-C3 2026-05-09)**: M3 shipped during Phase 2
with PR-09..PR-12. Pass criteria + health checks were verified at the
time but the formal review form was not filled — deferred-by-approval
per `plan-deviations.md` "Process drift". Empirical evidence:
`inclined_smooth`, `inclined_rough_up`, `projectile_45deg`,
`multi_goal_simple` all in `tests/physics/test_acceptance.py` at PR-12
ship-time.

The conditional-pass downgrade was retroactive (post-PR-A6 2026-05-07
when the slope-frame-convention bug was sealed). At original M3-time the
gap was latent (every M3 fixture exercised gravity-only motion which
routes through the correct `inclined_gravity_decomposition_rules`
family).

`max_paths` calibration verdict at M3-time: TBD (was 400 from PR-13b).
Final M3-and-onwards calibration: 20_000 cap post-PR-BFS-1
(2026-05-08), validated by Phase 0 spike + acceptance suite.

For cumulative findings at this milestone: see
`findings/2026-05-04-post-implementation-review.md` + `plan-deviations.md`.
