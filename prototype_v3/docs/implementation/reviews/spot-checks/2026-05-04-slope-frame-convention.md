---
status: decision
date: 2026-05-04
decided: 2026-05-06
audited: 2026-05-06 (full consequence analysis — see §6.A)
decision: Option A — flip code formula to align with OD-2 (+s = down-slope) AND amend spec
reviewers: [user, claude-opus-4-7]
trigger: post-implementation review finding 1.7 (slope-frame force decomposition formula
         inconsistent with gravity decomposition); finding 8.1 (ARCHITECTURE.md:1626 spec
         self-contradiction)
unblocks:
  - PR-A6 (Sprint 1 of unified implementation plan)
  - Phase 0 BFS diagnostic spike (Sprint 2)
  - all subsequent Sprint 1 PRs that ship in parallel
risk_class: very_low (verified — 4 deterministic test value flips, zero acceptance fixture
            impact, zero downstream consumer test impact)
---

# Slope-frame sign convention — Decision 0.A spot-check

## §1. Problem statement

The post-implementation review (`findings/2026-05-04-post-implementation-review.md`)
surfaced two related defects on the same code surface:

- **Finding 1.7** — `subject_modules/physics/domain/inclined_plane_laws.py:687,700`:
  the `inclined_frame_force_decomposition_rules` family implements
  `fs = fx·cos(φ) + fy·sin(φ)` and `fn = fx·sin(φ) − fy·cos(φ)`, which projects forces
  onto a **+s = up-slope** axis convention.
- **Finding 8.1** — `ARCHITECTURE.md:1626`: the spec text claims this formula is
  "consistent with `gs = g·sin(φ)`", but `inclined_gravity_decomposition_rules`
  (`inclined_plane_laws.py:141`) computes `gs = g·sin(φ)` under a **+s = down-slope**
  axis convention (matching OD-2 at ARCH:1648). The two conventions cannot both be
  true; the parenthetical "consistent with gs" is mathematically false.

The defect is **latent** today (gravity goes through `inclined_gravity_decomposition_rules`,
arbitrary applied forces go through `inclined_frame_force_decomposition_rules`, and they
never compute the same physical quantity in isolation), but **manifests** in problems
involving an inclined body with a horizontal applied force, where the slope-axis Newton
equation `fns = m·as` combines `gs + Σfsi (+ fs_friction)`. Adding two terms with opposite
sign conventions yields wrong physics.

The convention split is also present in the spec itself, so this decision must amend
both code and spec in lock-step.

## §2. Math derivation — proof of contradiction

Under OD-2 (ARCH:1648), the incline tilts down toward +x. The +s direction (down-slope)
in world coordinates is the unit vector:

```
+s_hat = (cos(φ), -sin(φ))
```

(reading «displacing 1 unit down-slope moves +cos(φ) in x and −sin(φ) in y», since the
slope descends in y as it advances in +x).

Gravity in world coordinates is `(0, -g)` with `g > 0` (g is the positive scalar 9.81).

**Projection of gravity onto +s** (the OD-2-correct down-slope axis):
```
gs_correct = (0, -g) · (cos(φ), -sin(φ)) = 0·cos(φ) + (-g)·(-sin(φ)) = +g·sin(φ)
```
This matches `gs = g·sin(φ)` from `inclined_gravity_decomposition_rules` ✓.

**Projection of gravity using the spec/code formula** at ARCH:1626 / inclined_plane_laws.py:687:
```
fs(gravity) = fx·cos(φ) + fy·sin(φ)
            = 0·cos(φ) + (-g)·sin(φ)
            = -g·sin(φ)
```

So `fs(gravity) = -gs`. The two are **opposite-signed**. The spec text "consistent with
`gs = g·sin(φ)`" is false: the formula at ARCH:1626 projects onto the **up-slope** axis
(unit vector `(cos(φ), +sin(φ))`), not the down-slope axis.

Same argument for the perpendicular axis:
```
gn_correct = projection on +n (into-surface) = (0, -g) · (sin(φ), cos(φ)) = -g·cos(φ)
```
But `inclined_gravity_decomposition_rules` produces `gn = g·cos(φ)` (positive scalar).
So the convention there is `+n = away-from-surface`. Substituting gravity into the spec/code:
```
fn(gravity) = fx·sin(φ) − fy·cos(φ) = 0 − (-g)·cos(φ) = +g·cos(φ)
```
This matches `gn = g·cos(φ)` ✓ — but only because the perp-axis convention is
**away-from-surface positive** in BOTH formulas. The split is purely on the slope-axis.

**Conclusion**: the slope axis has a convention split: `gs` uses `+s = down-slope`, while
`fs` uses `+s = up-slope`. Spec and code agree on this split, but the parenthetical
claim of consistency at ARCH:1626 is wrong.

## §3. Options

### Option A (RECOMMENDED) — flip code AND spec to one convention everywhere

Adopt **OD-2 universally**: `+s = down-slope` for all slope-frame quantities. Flip the
implementation of `inclined_frame_force_decomposition_rules` and amend ARCH:1626.

**Code changes** (`subject_modules/physics/domain/inclined_plane_laws.py`):

```python
# Forward fs (line 687)
compute_fn=lambda *, fx, fy, phi: fx * cos_deg(phi) - fy * sin_deg(phi)
#                                                  ^ flipped from + to −

# Forward fn (line 700) — also flipped to keep +n = into-surface
compute_fn=lambda *, fx, fy, phi: -fx * sin_deg(phi) - fy * cos_deg(phi)
#                                  ^ flipped sign on the entire fx term
```

The four inverses (`_fxi_from_fsi`, `_fyi_from_fsi`, `_fxi_from_fni`, `_fyi_from_fni` at
lines 651-673) are derived from the corrected forwards via algebraic inversion. Each
inverse changes consistently — sign of one or more terms flips so that the inverse of
`fs = fx·cos(φ) − fy·sin(φ)` solves correctly for `fx` or `fy`.

**`formula_text` strings** (lines 682-686, 695-699) updated to display the corrected
formulas (`+ → −` for the slope component; `− → −` becomes consistent on the perp).

**Spec changes** (`docs/ARCHITECTURE.md`):
- Line 1626: rewrite to `fsi = fxi·cos(φ) − fyi·sin(φ); slope component, consistent with gs = g·sin(φ)` (now mathematically true)
- Line 1627: rewrite to `fni = −fxi·sin(φ) − fyi·cos(φ); perp/n-axis component, consistent with gn = g·cos(φ)`
- Lines 1630-1635: update the four inverses' formula bodies to match

**Plan-deviations entry**: new entry "PR-A6: slope-frame force decomposition formula
flipped to match OD-2 (+s = down-slope) consistently with gravity decomposition. Spec
amended at ARCH:1626/1627 in same PR. Closes findings 1.7 + 8.1."

**Pros**:
- One convention everywhere — no future reader has to reconcile a split
- Minimal blast radius: 6 RuleVariants in one function + ~10 lines of spec
- Mathematically clean: `+s = down-slope` is the natural geometric choice (matches
  the human intuition «going down the slope is positive displacement»)
- Aligns with `inclined_path_geometry_rules` OD-2 convention already documented at
  ARCH:1648 («ds > 0 when body moves down the incline»)
- Consumers (`slope_force_sum`, `inclined_newton_slope_rules`) that combine `gs + Σfs`
  will produce correct physics on first ship — no consumer-side audit needed

**Cons**:
- Breaks any test fixture or downstream consumer that relied on the current up-slope
  convention for `fs` specifically. Audit required (see §6).
- Requires a non-degenerate test fixture (φ ∉ {0°, 90°}) to lock in the convention —
  the existing test at `tests/physics/test_inclined_plane_laws.py:547-559` only covers
  degenerate angles where the bug is invisible.

### Option B — keep code, flip spec semantic for `gs` to up-slope

Adopt **+s = up-slope universally**. Flip `inclined_gravity_decomposition_rules` to
produce `gs = -g·sin(φ)` (negative for a body sliding down a slope, since gravity points
down-slope-against-the-axis under up-slope-positive convention). Rewrite OD-2 to flip
the sign of `ds`.

**Code changes**:
- `inclined_gravity_decomposition_rules`: flip 8 variants (`gs_from_g_phi`, `gn_from_g_phi`,
  4 inverses, 2 cross). Sign flip on each.
- `inclined_path_geometry_rules`: flip the 6 variants of OD-2 (sign of `ds`).
- All consumers of `gs`, `gn`, `ds` in `slope_force_sum`, `slope_force_sum`,
  `inclined_newton_slope_rules`, `inclined_kinematics_const_accel_laws` (delegates to
  `core_laws._kinematics_1d_const_accel` with `disp="ds"`) need sign audit.
- Friction families `inclined_fs_friction_down_rules` / `inclined_fs_friction_up_rules`
  carry sign conventions tied to OD-2; those flip too.
- Velocity-sign families `inclined_velocity_sign_down_rules` / `inclined_velocity_sign_up_rules`
  flip in lock-step.

**Spec changes**:
- ARCH:1648 (OD-2) flipped: «ds > 0 when body moves UP the incline»
- ARCH:1652 (sign relation between dx and ds) flipped
- ARCH:1654-1660 (path geometry formula bodies) flipped
- ARCH:1626 left untouched — already up-slope-positive, only the parenthetical needs
  correction to read «consistent with gs = -g·sin(φ)»
- All §«inclined_*» sub-sections of ARCHITECTURE.md need a sign audit

**Pros**:
- Zero changes to `inclined_frame_force_decomposition_rules` (the file the original
  finding flagged as the «defective» one) — the fix happens in the gravity / geometry
  files instead
- Pedagogically: «up the slope is positive» is also a defensible convention, used in
  some textbooks

**Cons**:
- Touches 4× more code than Option A (gravity 8 variants + geometry 6 variants +
  friction 4 variants + velocity-sign 2 variants + consumers ≈ 20+ rule variants)
- Requires sign audit on every consumer of `gs`, `gn`, `ds`, `vs` — high regression risk
- Acceptance fixtures will shift values (`ds` flips sign on every fixture)
- Breaks the «moving down the slope is positive ds» intuition that ARCH:1648 already
  documents and the existing fixtures already encode
- The convention «down-slope = positive» is more common in introductory physics
  curricula — flipping to up-slope is pedagogically less natural

## §4. Decision: Option A

**Rationale**:
1. **Smaller blast radius** — 6 RuleVariants in one function + 2 spec lines vs ~20 rule
   variants spread across 4 functions + extensive spec rewrite
2. **OD-2 already shipped with down-slope-positive convention** — fixtures, tests, the
   path geometry family, and all student-facing pedagogy already assume `ds > 0 means
   moving down`. Reversing this is more disruptive than fixing the one outlier.
3. **One convention everywhere** is the actual goal; Option A reaches it via the
   shorter path.
4. **Consumer audit unnecessary** — `slope_force_sum` and Newton's slope-axis equation
   become correct on first ship since `gs` (already correct) and `fs` (newly flipped)
   now share the down-slope axis.

## §5. Implementation work for PR-A6

### Code changes (~6 lambda flips + 4 inverse refactors)

**File**: `subject_modules/physics/domain/inclined_plane_laws.py`

| Line | Current | New |
|---|---|---|
| 687 (forward fs) | `fx * cos_deg(phi) + fy * sin_deg(phi)` | `fx * cos_deg(phi) - fy * sin_deg(phi)` |
| 700 (forward fn) | `fx * sin_deg(phi) - fy * cos_deg(phi)` | `-fx * sin_deg(phi) - fy * cos_deg(phi)` |
| 651-655 (`_fxi_from_fsi`) | `(fs - fy*sin_deg(phi)) / c` | `(fs + fy*sin_deg(phi)) / c` |
| 657-661 (`_fyi_from_fsi`) | `(fs - fx*cos_deg(phi)) / s` | `(fx*cos_deg(phi) - fs) / s` |
| 663-667 (`_fxi_from_fni`) | `(fn + fy*cos_deg(phi)) / s` | `(-fn - fy*cos_deg(phi)) / s` |
| 669-673 (`_fyi_from_fni`) | `(fx*sin_deg(phi) - fn) / c` | `(-fn - fx*sin_deg(phi)) / c` |

`formula_text` strings on lines 682-686, 695-699, and the inverse blocks need matching
sign updates.

### Code-level docstring update (anti-regression hint)

**File**: `subject_modules/physics/domain/inclined_plane_laws.py:636` — the function
docstring of `inclined_frame_force_decomposition_rules` should explicitly call out the
OD-2 convention so a future contributor cannot copy-paste a textbook 2D rotation
without re-deriving under OD-2:

```python
def inclined_frame_force_decomposition_rules(...) -> tuple[RuleVariant, ...]:
    """Rotate force i between (fxi, fyi) and (fsi, fni) under OD-2 convention.

    OD-2: +s = down-slope (matches `inclined_path_geometry_rules` ds > 0
    means moving down the incline) AND `inclined_gravity_decomposition_rules`
    (gs = +g·sin(phi) is positive, since gravity pulls body down the slope).
    +n = into-surface (gn = +g·cos(phi) is positive).

    Verification: substituting gravity (fx=0, fy=-g) into the formulas below
    MUST produce fs = +g·sin(phi) (== gs) and fn = +g·cos(phi) (== gn). The
    test `test_inclined_force_decomposition_phi_30_gravity_consistency` pins
    this invariant.

    Forwards:
      fsi = fxi·cos(phi) − fyi·sin(phi)
      fni = −fxi·sin(phi) − fyi·cos(phi)
    Inverses (4 total) — guards as documented per case.
    """
```

This is a 10-line docstring expansion. Without it, the same copy-paste bug could
be reintroduced by a future PR that thinks the «standard 2D rotation matrix» is
the right form.

### Spec changes

**File**: `docs/ARCHITECTURE.md`

- Line 1626: `(fsi = fxi·cos(phi) + fyi·sin(phi); ...)` → `(fsi = fxi·cos(phi) − fyi·sin(phi); ...)`
- Line 1627: `(fni = fxi·sin(phi) − fyi·cos(phi); ...)` → `(fni = −fxi·sin(phi) − fyi·cos(phi); ...)`
- Lines 1630-1635: rewrite the four inverses with corrected signs
- Add a new sentence at end of the family description: «All slope-frame quantities
  (`gs`, `gn`, `fsi`, `fni`, `ds`, `vs`, `as`) consistently use OD-2: +s = down-slope,
  +n = into-surface.»

### New non-degenerate test (the bug-locking fixture)

**File**: `tests/physics/test_inclined_plane_laws.py`

```python
def test_inclined_force_decomposition_phi_30_gravity_consistency() -> None:
    """Lock-in test: at φ=30° with gravity-shaped input (fx=0, fy=-9.81),
    the fs output of inclined_frame_force_decomposition_rules MUST equal
    the gs output of inclined_gravity_decomposition_rules (same down-slope
    convention).
    """
    rules = inclined_frame_force_decomposition_rules(
        i=1, start="launch_0", end="contact_1", body=1
    )
    fs_rule = next(r for r in rules if r.input_names == ("fx", "fy", "phi") and "fs" in r.id)
    fs_value = fs_rule.compute_fn(fx=0.0, fy=-9.81, phi=30.0)

    gravity_rules = inclined_gravity_decomposition_rules(
        start="launch_0", end="contact_1", body=1
    )
    gs_rule = next(r for r in gravity_rules if r.input_names == ("g", "phi") and "gs" in r.id)
    gs_value = gs_rule.compute_fn(g=9.81, phi=30.0)

    # Both should equal +g·sin(30°) ≈ +4.905 (down-slope-positive)
    assert math.isclose(fs_value, gs_value, abs_tol=1e-9)
    assert math.isclose(fs_value, 9.81 * math.sin(math.radians(30.0)), abs_tol=1e-9)
```

This test would have caught the original bug. The existing test at
`test_inclined_plane_laws.py:547-559` only checks φ=0° and φ=90° where both formulas
give the same value (the bug is degenerate at those angles).

### plan-deviations.md entry

```
**PR-A6 — Slope-frame sign convention unification (closes findings 1.7 + 8.1)**
Date: <PR-A6 ship date>

The `inclined_frame_force_decomposition_rules` formula and ARCHITECTURE.md:1626 spec
text both used a +s = up-slope axis convention while every other slope-frame quantity
(gs, gn, ds, vs, as) followed OD-2's +s = down-slope. The split was latent (no fixture
combined a non-trivial applied force with gravity on an incline) but a real correctness
bug for any future fixture that does. Resolution: flip the 6 RuleVariants of
inclined_frame_force_decomposition_rules to OD-2 convention; amend ARCH:1626/1627; add
a non-degenerate (φ=30°) consistency test. Sign convention is now uniformly
"+s = down-slope, +n = into-surface" across the entire slope frame.

Decision spot-check: reviews/spot-checks/2026-05-04-slope-frame-convention.md
(Option A — flip code + spec).
```

### Phase-2 retrospective

Fill the Phase-2 retrospective sign-convention section (closes finding 8.6 partially —
PR-C3 of Sprint 4 will complete the rest).

## §6. Pre-PR audit checklist

Before submitting PR-A6, verify:

- [x] **(audited 2026-05-06)** Grep for any test that asserts `fs` or `fn` values from
      `inclined_frame_force_decomposition_rules` directly. **Result**: 4 deterministic
      flips, all in the same test class. See §6.A for exact list.
- [x] **(audited 2026-05-06)** Grep for any consumer of the family in
      `subject_modules/physics/domain/*.py` that combines `fs` with `gs`, `fs_friction`,
      or `fns`. **Result**: 3 production consumers (`inclined_slope_force_sum_rules`,
      `inclined_perp_force_sum_rules`, `energy_work_external_force_inclined_rules`).
      None carries a manual sign-flip; they all add with `+1` coefficient. The fix
      restores correct physics; no over-compensation possible.
- [x] **(audited 2026-05-06)** Run the full acceptance suite. **Result**: zero
      acceptance fixture exercises non-trivial `fs_i` / `fn_i` values (no fixture
      combines an external decomposed force with an inclined surface). All inclined
      fixtures (`inclined_smooth`, `inclined_rough_up`) use only gravity / friction,
      both of which travel through the already-correct gravity / friction families.
      **No `expected_paths.json` regeneration needed.**
- [ ] Run live-LLM smoke test on `inclined_smooth` and `inclined_rough_up` fixtures
      after PR-A6 lands. Should produce identical extraction (no LLM involvement in
      this defect) and numerically-identical path trees (since the buggy formula
      never fires on these fixtures).
- [ ] Verify the new docstring (per §5 «Code-level docstring update») is in place
      so future contributors do not regress the convention.

## §6.A — Audit results (2026-05-06)

This section is the empirical record from the consequence audit done before PR-A6
implementation. It de-risks the PR by enumerating exactly what changes and what does
not.

### §6.A.1 — Tests with deterministic value flips (4 of 12 in `TestInclinedFrameForceDecomposition`)

All four are in the same class in `tests/physics/test_inclined_plane_laws.py`. The
expected value in each must change from `+1.0` to `-1.0` to align with the corrected
formula. No other change needed in these tests.

| # | Test name | Line | Inputs | Old expected | New expected |
|---|---|---|---|---|---|
| 1 | `test_forward_fsi_from_fxi_fyi_phi` (assertion 2) | 553 | `fx=0, fy=1, phi=90°` | `+1.0` | **`-1.0`** |
| 2 | `test_forward_fni_from_fxi_fyi_phi` | 559 | `fx=1, fy=0, phi=90°` | `+1.0` | **`-1.0`** |
| 3 | `test_inverse_fyi_from_fsi_fxi_phi` | 589 | `fs=1, fx=0, phi=90°` | `+1.0` | **`-1.0`** |
| 4 | `test_inverse_fxi_from_fni_fyi_phi` | 609 | `fn=1, fy=0, phi=90°` | `+1.0` | **`-1.0`** |

Tests that pass unchanged (8 of 12 in same class):
- `test_six_variants` (count check)
- `test_family` (string check)
- `test_higher_index` (count + string check)
- `test_forward_fsi_from_fxi_fyi_phi` (assertion 1: `fy=0` makes the changing term zero)
- `test_inverse_fxi_from_fsi_fyi_phi` (`fy=0`)
- `test_inverse_fyi_from_fni_fxi_phi` (`fx=0`)
- 4 guard tests (only check `ValueError` raised, not value)

### §6.A.2 — Tests verified UNAFFECTED (false alarm risk eliminated)

Files / classes that reference `incline_fs` / `incline_fn` / `fs1` / `fn1` but do NOT
exercise computed values from the family being changed:

| File | Reference type | Why unaffected |
|---|---|---|
| `tests/physics/test_skill_rules.py:283-296,1031` | `fs1` as string token | Token recognition test, not value |
| `tests/physics/test_energy_laws.py:538-547` | `fs1` in produced set | Structural check, not value |
| `tests/physics/test_scoped_quantity_builder.py:184-186` | Symbol table strings | String presence |
| `tests/physics/test_quantities.py:206-213` | QuantityRef construction | Field-by-field equality, no formula |
| `tests/physics/test_regime_rule_registry.py` | None | No matches |
| `tests/path_discovery/test_path_dag.py` | None | No matches |
| `TestSlopePhysicalSanity::test_chain_gs_fs_friction_to_as` | Uses gs + fs_friction only | No fs_i value flows |
| `TestOD2SignConvention` | path_geometry only | Different family |
| `TestSlopeForceSum` (slope-sum tests) | gs, fs_friction only | No non-trivial fs_i |
| `TestPerpForceSum` (perp-sum tests) | gn, n only | No non-trivial fn_i |
| `TestFamilyNaming` / `TestVariantIdStability` / `TestDeterminism` | Structural | No formulas |

### §6.A.3 — Acceptance fixtures verified UNAFFECTED

All 8 acceptance fixtures examined for «exercise has external indexed force on incline»
(the only scenario where the buggy formula would fire):

| Fixture | External force? | Inclined? | Buggy formula fires? | `expected_paths.json` shifts? |
|---|---|---|---|---|
| `free_fall_simple` | No (gravity only) | No | No | **No** |
| `multi_goal_simple` | No | No | No | **No** |
| `projectile_45deg` | No (gravity + ballistic) | No | No | **No** |
| `inclined_smooth` | No (gravity only) | Yes | No | **No** |
| `inclined_rough_up` | No (gravity + friction) | Yes | No | **No** |
| `multi_segment_friction` | No | No | No | **No** |
| `two_body_contact_flat` | No (contact interaction only) | No | No | **No** |
| `encounter_simple` | No | No | No | **No** |

**Conclusion**: zero acceptance-fixture regeneration required. The CI acceptance gate
passes without expected-paths edits.

### §6.A.4 — Production consumers (no compensating sign-flip found)

Three production code paths consume `incline_fs` / `incline_fn` values:

1. **`inclined_slope_force_sum_rules`** (`inclined_plane_laws.py:492-550`) — formula is
   `fns = gs + fs_friction + Σ fs_i` with all `+1` coefficients. No compensating sign.
2. **`inclined_perp_force_sum_rules`** (`inclined_plane_laws.py:314-381`) — formula is
   `fnn = gn − n + Σ fn_i` with `+1` coefficient on `fn_i`. No compensating sign.
3. **`energy_work_external_force_inclined_rules`** (`energy_laws.py:553`) — formula is
   `W_F_i = fs_i · ds`. Direct multiplication, no compensating sign.

All three were silently wrong for any future external-force-on-incline exercise (the
same latent bug as the formula). The fix corrects them in lock-step — no consumer-side
edits needed.

### §6.A.5 — Risk summary

| Risk dimension | Assessment |
|---|---|
| Tests with deterministic flips | 4 (all same class, mechanical edit) |
| Tests with potential surprise flips | 0 (audited) |
| Acceptance fixtures shifting | 0 (audited) |
| Downstream consumer code edits | 0 (audited) |
| Architecture guards triggered | 0 (variant_id stable, family naming unchanged) |
| Live-LLM extraction differences | 0 (no LLM involvement in defect) |
| Hidden hardcoded values | 0 (full grep performed) |
| Spec lines edited | 2 (ARCH:1626-1627) |
| Pedagogical regression | None |

**Risk class**: very_low. The fix is mechanical and contained.

## §7. What this unblocks

Once PR-A6 ships:

- **Sprint 1 PRs A1–A5** that were already independent can ship fully (A6 was the
  only Sprint 1 PR with a Decision-0.A pre-requisite).
- **Phase 0 BFS diagnostic spike** can run with confidence — `unique_cores_count`
  measurements on inclined-plane saturating fixtures (`projectile_45deg`,
  `two_body_contact_flat`) will reflect correct physics.
- **Decision 0.E model ablation** can run — the inclined-plane category in the
  stratified 50-statement sample will produce extractions consumable by a
  correctly-physics BFS.

## §8. Open questions (none blocking)

- **(SQ-1)** Should the new test be a property test (sweep φ ∈ {15°, 30°, 45°, 60°, 75°})
  or a single fixture (φ=30° only)? Single fixture suffices for the bug-locking goal;
  property test is overkill but cheap. **Decision: single φ=30° fixture in PR-A6,
  optional property-test extension as backlog.**
- **(SQ-2)** Should we also add a test that verifies `fns = m·as` produces correct
  Newton equation on a synthetic «horizontal force on incline» problem? Yes — but
  that's a system-level integration test and belongs in `test_acceptance.py` as a
  9th fixture, not in `test_inclined_plane_laws.py`. **Decision: defer to v3.x as
  optional acceptance enrichment.**

## §9. Cross-references

- `findings/2026-05-04-post-implementation-review.md` §1.7 — original finding
- `findings/2026-05-04-post-implementation-review.md` §8.1 — spec self-contradiction
- `findings/2026-05-04-findings-plus-bfs-implementation-plan.md` §3 Decision 0.A — gating
- `findings/2026-05-04-findings-plus-bfs-implementation-plan.md` §4 PR-A6 — implementation slot
- `ARCHITECTURE.md:1626-1627` — spec lines being amended
- `ARCHITECTURE.md:1648` — OD-2 (the convention being unified to)
- `subject_modules/physics/domain/inclined_plane_laws.py:135-186` — gravity decomposition
  (already correct, the reference)
- `subject_modules/physics/domain/inclined_plane_laws.py:630-720` — frame force decomposition
  (the function being flipped)
