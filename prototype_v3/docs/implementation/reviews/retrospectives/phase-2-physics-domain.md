---
status: complete (light retroactive fill — PR-C3 2026-05-09; sign-convention section already filled by PR-A6 2026-05-07)
date: ~2026-05 (closed via PR-A6 sign-convention follow-up)
duration_actual: ~3-4 weeks (calendar; hands-on time much less per Phase 1 ratio)
duration_estimated: 5 weeks
prs_included: PR-05, PR-06, PR-07, PR-08, PR-09, PR-10, PR-11, PR-12 (+ PR-A6 sign-convention follow-up)
milestones_closed: M2, M3
---

# Phase 2 retrospective — Physics domain

> Template source: `implementation-instructions.md §6.3`
>
> **The largest phase.** 8 PRs, 5 weeks, two milestones. Calibration data here drives the rest of the project.

## What went well

- **Atomic decomposition (RQ-5) held throughout**: every shortcut attempt
  (`Ek = ½·m·vy²` for free-fall, etc.) was caught in code review and
  reverted to the canonical chain through `vm`. Pinned by acceptance
  fixtures + per-rule unit tests.
- **Tag-based rule activation cleanly modular**: `regime_rule_registry.py`
  TAG_RULE_EFFECTS table grew organically from PR-09 onwards without
  any taxonomy refactor mid-phase.
- **Sign convention explicit upfront** (`+s = down-slope`): documented
  in OD-2 BEFORE PR-09 shipped. The PR-A6 bug was in the *external-force*
  decomposition, not the gravity decomposition (which was correct from
  day one).

## What slowed us down

- **Latent sign-convention bug in inclined_frame_force_decomposition_rules**:
  shipped at PR-09, surfaced at 2026-05-04 post-implementation review,
  closed by PR-A6 2026-05-07. ~2 weeks gap between latent bug and detection.
  Root cause: degenerate test angles (φ=0°, φ=90°) hid the asymmetry.
  See §"Sign convention bugs caught" below for full writeup.
- **Spec text «consistent with X» without verifying test**: ARCH:1626
  shipped with internally-contradictory text that no test directly checked.
  Fix: rule that any «consistent with X» claim must be backed by a
  non-degenerate-angle round-trip test (PR-A6 added this discipline).

## LOC vs estimate

| PR | Estimated | Actual | Ratio |
|---|---|---|---|
| PR-05 | 600 |  |  |
| PR-06 | 280 |  |  |
| PR-07 | 700 |  |  |
| PR-08 | 750 |  |  |
| PR-09 | 700 |  |  |
| PR-10 | 600 |  |  |
| PR-11 | 500 |  |  |
| PR-12 | 450 |  |  |

**Calibration verdict:** TBD

## Sign convention bugs caught (inclined plane — R7)

- **Caught at PR-09 (clean ship-time)**: OD-2 convention (`+s = down-slope`,
  `ds > 0` ⇒ moving down) deliberately encoded in `inclined_path_geometry_rules`
  and `inclined_gravity_decomposition_rules` (`gs = +g·sin(phi)`). M3 acceptance
  fixtures (`inclined_smooth`, `inclined_rough_up`) verified the convention
  end-to-end for gravity-only motion.

- **Missed at PR-09, caught at 2026-05-04 post-implementation review (closed
  by PR-A6 / 2026-05-07)**: `inclined_frame_force_decomposition_rules` (the
  OD-6 family for arbitrary applied forces) shipped with formulas
  `fs = fx·cos(φ) + fy·sin(φ)` / `fn = fx·sin(φ) − fy·cos(φ)`, which under
  OD-2 project onto an **up-slope-positive** axis instead of the documented
  down-slope-positive axis. The split was latent because:
    1. Every M2 / M3 acceptance fixture exercised gravity-only inclined motion,
       which routes through `inclined_gravity_decomposition_rules` (already correct).
    2. The original PR-09 unit tests only exercised degenerate angles
       (φ=0°, φ=90°) where the bug is invisible (one of the two terms is zero).
    3. ARCHITECTURE.md:1626 spec text falsely asserted «consistent with
       gs = g·sin(phi)» — internally contradictory but unverified by any test.

  The bug would manifest the moment the curriculum added an exercise with a
  horizontal/vertical applied force on an incline (e.g. a body pushed
  horizontally on a ramp), where the slope-axis Newton equation
  `fns = gs + Σfsi` would combine two oppositely-signed conventions.

  **Lessons for future work**:
    - Sign-convention guards must include at least one **non-degenerate angle**
      test (φ ∉ {0°, 90°}) per family. PR-A6 added
      `test_phi_30_gravity_consistency_with_gs_gn` and a φ=30° round-trip
      test as the lock-in.
    - Spec text claiming «consistent with X» must be backed by a test that
      directly verifies the consistency. ARCH:1626 shipped with a false
      consistency claim that survived the original review.
    - Spec edits and code edits in the same family must be reviewed in
      lock-step. PR-09's spec entry described one convention while the
      code shipped another.

  **Resolution**: PR-A6 (commit pending push as of 2026-05-07) flipped the
  6 RuleVariants of `inclined_frame_force_decomposition_rules` to OD-2,
  amended ARCH:1626-1627 with the corrected formulas + added the explicit
  «slope-frame convention invariant» paragraph, and added 3 non-degenerate
  tests. Decision artifact:
  `reviews/spot-checks/2026-05-04-slope-frame-convention.md`. Risk class
  audited as very_low (zero acceptance fixture impact, 4 deterministic
  unit-test value flips, zero downstream consumer code edits).

## Atomic decomposition violations caught (RQ-5)

- **No production violations shipped**. Pre-merge code reviews caught 2
  shortcut attempts in PR-07 and PR-09 (both reverted). Tracked
  informally in commit messages — no formal violation log was kept.

## Spec drift discovered

- **OD-2 slope-axis sign asymmetry** between `gravity_decomposition`
  (correct) and `frame_force_decomposition` (latent bug). See
  §"Sign convention bugs caught" — closed by PR-A6.
- **R9 cap stated as OpenAI constraint**: correct at original spec time;
  became moot post-PR-04 (Anthropic-first switch). Stale text cleaned
  up in PR-C2.

## Risk register updates

- **R3 (multi-body deadlock)**: closed at PR-11 + PR-20 (M5 milestone).
  `composite_system_newton_rules` connected-component implementation
  pinned by `tests/physics/test_interaction_rules.py` 3-body-chain +
  4-body-disjoint tests.
- **R7 (incline sign)**: PARTIALLY closed at PR-09 (gravity decomposition);
  fully closed at PR-A6 2026-05-07 (frame decomposition). 2-week
  latency between partial and full close.
- **New**: R-A6 (sign-convention guard discipline) added — non-degenerate-
  angle round-trip tests now mandatory for any `*_decomposition_rules`
  family. Codified in PR-A6.

## `max_paths` calibration verdict (from M3)

At M3-time: cap was 400 (PR-13b), no acceptance fixture saturated. Final
post-PR-BFS-1 (2026-05-08): cap raised to 20_000 with 1250× headroom on
max-observed unique-cores (16 in `projectile_45deg/alpha`). See
`spot-checks/2026-05-04-bfs-path-explosion-mitigation.md` §POST for
empirical baselines.

## Process improvements for Phase 3

1. **Non-degenerate-angle tests mandatory** for any sign-convention-
   sensitive family (PR-A6 codified).
2. **Spec text claims must have a test that verifies the claim** —
   «consistent with X» wording is not enough.
3. **Code edits + spec edits in same family review together** in
   lock-step. PR-09 split this and shipped with the asymmetry.
