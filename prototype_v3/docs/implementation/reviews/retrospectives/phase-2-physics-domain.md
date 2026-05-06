---
status: pending
date: TBD
duration_actual: TBD
duration_estimated: 5 weeks
prs_included: PR-05, PR-06, PR-07, PR-08, PR-09, PR-10, PR-11, PR-12
milestones_closed: M2, M3
---

# Phase 2 retrospective — Physics domain

> Template source: `implementation-instructions.md §6.3`
>
> **The largest phase.** 8 PRs, 5 weeks, two milestones. Calibration data here drives the rest of the project.

## What went well
-

## What slowed us down
-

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
- (list any rule that tried to ship a shortcut)

## Spec drift discovered
-

## Risk register updates
- R3 (multi-body deadlock): closed at PR-11? TBD
- R7 (incline sign): closed at PR-09? TBD
- New: —

## `max_paths` calibration verdict (from M3)
-

## Process improvements for Phase 3
-
