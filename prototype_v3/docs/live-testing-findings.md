---
status: live-log
purpose: track issues found during real-world LLM extraction + solver runs
last_updated: 2026-08-22
maintained_by: anyone running live exercises through the Streamlit UI
related_docs:
  - implementation/reviews/findings/2026-05-04-findings-plus-bfs-implementation-plan.md (master plan)
  - implementation/reviews/findings/2026-05-08-sprint4-execution-plan.md (current sprint)
  - implementation/reviews/plan-deviations.md (running deviations log)
---

# Live Testing Findings

> **Purpose**: append-only log of issues surfaced when real LLM extractions
> hit the v3.0 solver on real exercises (vs the curated acceptance fixtures).
> Distinct from `reviews/findings/*` which are post-implementation code-review
> notes — this file captures **runtime / semantics gaps** that only emerge
> during live use.

## How to add an entry

1. Bump the next `LT-<N>` number
2. Date the entry (`YYYY-MM-DD`)
3. Brief exercise context (statement gist + what was being computed)
4. **Observed failure** (concrete: which goal didn't compute, paths_saturated, etc.)
5. **Root cause** (after triage — be specific about file:line or rule family)
6. **Severity** (critical / high / medium / low — based on user impact, not bug class)
7. **Recommended fix** (and optionally rough effort estimate)
8. **Status** (open / under-investigation / queued-PR-X / fixed-PR-Y / wontfix-with-rationale)
9. **Related PRs / findings** (cross-link to existing tracking)

Keep entries terse. The doc grows append-only — don't rewrite history.

---

## LT-1 — Vertical motion with non-gravity force can't derive `ay` / `dt` / `F`

**Date**: 2026-05-08
**Severity**: 🟠 **High** — common physics topic (κατακόρυφη κίνηση με αντίσταση αέρα or other applied force) silently fails on multi-goal exercises.

**Exercise**:
> «Από στρατιωτικό ελικόπτερο αφήνεται δέμα μάζας m=2 kg. Στο σημείο Α v=10 m/s, στο Β v=20 m/s, B 30 m κάτω από Α. Ο αέρας ασκεί δύναμη F αντίθετη στην ταχύτητα. g=10 m/s². Βρες (Δ2) έργο F από Α έως Β, (Δ3) μέτρο της F (constant), (Δ4) χρόνο Α→Β.»

Expected answers: W_F = -300 J, F = 10 N, dt = 2 s.

**Observed**:
- Δ2 (W_F): ✅ ready, BFS finds 2 paths, value = **-300.0 J** (correct via energy conservation)
- Δ3 (F): ❌ Stage 3 fallback, 0 paths, blocking_field = `F1|A_0|B_1|b1`
- Δ4 (dt): ❌ Stage 3 fallback, 0 paths, blocking_field = `dt|A_0|B_1|b1`

**Root cause** (verified empirically):

The LLM correctly chose `tags=["constant_acceleration"]` over `["free_flight"]` because air resistance + gravity ≠ pure free-fall. But the v3.0 rule library's `kinematics.const_accel` family **emits only x-axis rules** (`vx, ax, dx`):

```
dt_from_v0_v_a    needs: (vx_start, vx_end, ax)    ← X-axis only
dt_from_disp_v0_a needs: (dx, vx_start, ax)         ← X-axis only
acc_from_v0_v_disp needs: (vx_start, vx_end, dx)   ← X-axis only
```

Y-axis kinematic chain (`vy, ay, dy` linked) is emitted **only** by the `free_flight` tag, which **also preloads `ay = -g`** unconditionally — wrong physics for any vertical motion with non-gravity forces.

This is a **tag-taxonomy gap**: v3.0 has gravity-or-bust dichotomy on the y-axis. No tag means «vertical 1D kinematic chain WITHOUT gravity preload».

**The LLM did the semantically right thing** — it avoided wrong physics by choosing `constant_acceleration`. The rule library failed to support that choice.

**Recommended fix** (two PRs, orthogonal):

### PR α (priority) — Add `kinematics.vertical_const_accel` family

- New tag entry in `regime_rule_registry.py` `TAG_RULE_EFFECTS`: `"kinematics.vertical_const_accel"` → includes `{kinematics.vertical_const_accel}`, no preloads
- New helper `kinematics_1d_vertical_const_accel_core_laws(start, end, body)` mirroring the existing `kinematics_1d_const_accel_core_laws` but on `(vy, ay, dy)` instead of `(vx, ax, dx)` — same 13 rules
- Dispatcher hook in `skill_rules.py::_dispatch_flat_segment`: `if "kinematics.vertical_const_accel" in families: rules.extend(...)`
- LLM extraction prompt: teach when to add the new tag (vertical motion + non-gravity forces)

**Effort**: ~1.5-2h (~80 LOC + tests)
**Risk**: low — additive, no changes to existing fixtures
**Side effect**: may shift `_UNIQUE_CORES_BASELINE` for fixtures that gain new strategies — explicit accept per regression-pin contract

### PR β (deferred — architectural) — Decouple preloader from activation tags

> ⚠️ **NAME COLLISION — read before checking git log.** There are two
> unrelated «PR β» in this docs tree:
>
> | Name | What it is | Status |
> |---|---|---|
> | **PR β** (this section, LT-1) | Decouple preloader from activation tags | **NOT implemented** |
> | **PR-β** (`findings/2026-05-10-rule-library-completeness-plan.md` §5) | Dynamic per-force `W_F<i>` multi-segment composition | **Shipped** — commit `02ac541`, closed LT-5 |
>
> `git log --oneline | grep 'PR-β'` returns the *other* one. Do not
> conclude from it that this section is done. Same applies to «PR α»:
> the α/γ/β plan's **PR-α** (`ADDITIVE_SEGMENT_NAMES` extension, commit
> `1a096af`) is not this entry's PR α (`kinematics.vertical_const_accel`).

Split current bundled tags into orthogonal pairs:
- **Activation tags** (which rules emit): `kinematics.vertical_const_accel`, `kinematics.horizontal_const_accel`, `projectile_horizontal_motion`
- **Preload tags** (which constants get injected): `ay_eq_minus_g`, `ax_eq_zero`

Real free-fall composes BOTH; helicopter case uses only activation. Legacy `free_flight` becomes an alias mapping to the 4-tag composition for backward compat.

**Effort**: ~3-4h
**Risk**: medium — affects `regime_rule_registry.py` + `givens_preloader.py`; ~5 acceptance fixtures need re-tagging
**Trigger**: only if 1-2 more LT findings expose similar bundled-tag mismatches. Otherwise this stays as v3.x architectural cleanup.

**Status**: open — PR α queued, PR β deferred-pending-evidence
**Related PRs / findings**: none (genuinely new gap; not covered by master plan §6 or §7)

---

## LT-2 — Sidebar cost calculator 3× over-estimates Opus 4.7 pricing

**Date**: 2026-05-08
**Severity**: 🟡 **Medium** — UX confusion, not functional bug. Tracking
because cost-monitoring is critical for budget-conscious solo workflow + the
upcoming 0.E ablation will rely on these numbers.

**Observed**: Single Live LLM call (helicopter exercise — see LT-1) showed
$0.49 in Streamlit sidebar `cumulative_usage` widget but Anthropic Console
billed only $0.16 for the same call. Consistent **3.06× over-estimate**.

**Root cause**: `_render_usage_sidebar.py:18-21` constants used 2026-04
Opus 4.7 pricing ($15/M input, $75/M output) per ARCH:4309. Anthropic
reduced Opus 4.7 prices ~3× sometime between 2026-04 and 2026-05; current
rates verified by user against Anthropic pricing page: **$5/M input,
$25/M output**.

The cost calculation logic itself is correct (disjoint-set summation per
Anthropic's `usage` API contract). The data inputs (token counts) match
between sidebar and Console. Only the per-token-rate constants drifted
from reality.

**Fix applied 2026-05-08**:
  - `_render_usage_sidebar.py:17-23` — 4 constants updated: input $5,
    output $25, cache write $6.25 (1.25× input), cache read $0.50 (0.10× input)
  - `ARCHITECTURE.md:4309` — token-budget note updated to reflect new pricing
  - This entry in `live-testing-findings.md`

**Validation**: re-run any Live call post-fix; sidebar should match Console
within ±5% (rounding tolerance).

**Status**: ✅ fixed in this commit
**Related PRs / findings**: none — independent of master plan
**Lesson learned**: external pricing constants need a verification cadence
(quarterly?) since they drift independent of code changes. Consider
auto-fetch via Anthropic API if it becomes available, or document a
quarterly check in `methodology` doc.

---

## LT-3 — Cliff projectile (asymmetric multi-segment) goal δ unreachable

**Date**: 2026-05-08
**Severity**: 🟠 **High** — common physics topic (κατακόρυφη ρίψη από γκρεμό
με γωνία) silently produces 0 paths for the «οριζόντια απόσταση» (range)
goal, even though the rule library APPEARS to support it.

**Exercise** (LLM-extracted via Live mode, parsed_exercise OK):
> «Από την κορυφή κατακόρυφου γκρεμού ύψους H=80 m, εκτοξεύεται βλήμα
> m=2 kg με v₀=25 m/s υπό φ=37° πάνω από το οριζόντιο. Δίνεται g=10,
> ημ37°=0.6, συν37°=0.8. Να βρεθεί: α) χρόνος ανόδου, β) μέγιστο ύψος,
> γ) συνολικός χρόνος πτήσης, δ) οριζόντια απόσταση μέχρι πρόσκρουση,
> ε) ταχύτητα στην πρόσκρουση.»

3 phases: `launch_0` (y=80) → `apex_1` (apex event) → `impact_2`
(ground_impact event, y=0). Asymmetric flight (launch ≠ impact level).

**Observed** at default `max_paths=20_000`:

| Goal | Quantity | Result |
|---|---|---|
| α (χρόνος ανόδου) | `dt\|launch_0\|apex_1\|b1` | ✅ ready |
| β (μέγιστο ύψος) | `y\|apex_1\|b1` | ✅ ready |
| γ (συνολικός χρόνος) | `dt\|launch_0\|impact_2\|b1` | ✅ ready |
| **δ (οριζόντια απόσταση)** | `dx\|launch_0\|impact_2\|b1` | ❌ **fallback, 0 paths** |
| ε (ταχύτητα impact) | `vm\|impact_2\|b1` | ✅ ready |

Verified empirically with depth scan (test script run at HEAD):
```
depth=13: cores=0  -- FAIL NO PATH
depth=14: cores=0  -- FAIL NO PATH
depth=15: cores=0  -- FAIL NO PATH
```

→ **NOT a depth issue**.

**Initial wrong diagnosis** (corrected by user's sharp review):

First read suggested «missing linkage rules» (state ↔ segment + multi-segment
composition). User pushed back: *«these rules already exist in many
families»*. **They do.** Confirmed in:

- `subject_modules/physics/domain/structural_laws.py::structural_x_composition_rules`
  (3 variants: `dx = x_end - x_start`, `x_end = x_start + dx`, `x_start = x_end - dx`)
- `structural_y_composition_rules` (analogous for y axis)
- `structural_segment_composition_rules` (multi-segment additive composition
  for `dt`, `dx`, `dy`, `ds`)
- Called from `skill_rules.py:404-416` for ALL ordered phase pairs (i, j)
  with j > i — including the (launch_0, impact_2) span

**True root cause: TBD — requires deeper investigation**.

Hypotheses to test:
1. **Goal-relevance pruning** (PR-13d backward sweep) excluding a needed
   rule. The `_compute_goal_relevant_rules` filters rules to only those
   transitively contributing to the goal — verify it includes
   `structural_segment_composition` for `dx|launch_0|impact_2`.
2. **vx-constant linking** missing across phases. `vx|launch_0|b1`,
   `vx|apex_1|b1`, `vx|impact_2|b1` are 3 distinct state quantities;
   `ax=0` preload makes them numerically equal but no rule explicitly
   links them. Check if `constant_segment_quantity_linking_rules` is
   emitted for vx.
3. **Numerical guard** (`RuleSkipped` from `safe_div`) failing for
   intermediate division at `dy=0` or `vy=0` boundaries. Apex has
   `vy=0` which could trip kinematic rules using `dt = (v_end - v_start)/a`
   with `a=0` (oh wait, ax=0 in horizontal direction; v_end=v_start
   means dt=0/0 = RuleSkipped). This could break `dx_apex_impact`
   chain via uniform-x kinematics.
4. **Sign convention** — symmetric kinematic rule `v² = v0² + 2as`
   admits 2 solutions; rule may produce wrong sign for `vy_impact`,
   then break downstream `dt_apex_impact = (vy_impact - 0) / -g`.
5. **Multi-segment rule activation gating** — maybe
   `structural_segment_composition_rules` only emits for `dt/dy/ds` but
   silently skips `dx` for asymmetric flights. Check
   `ADDITIVE_SEGMENT_NAMES` policy.

**Why other goals work**:
- α, β, γ, ε use chains that don't transit `dx|launch_0|impact_2`
- α uses single-segment `dt|launch_0|apex_1`
- β uses `y_apex = y_launch + dy_launch_apex` (forward y-composition direct)
- γ probably uses `dt_total = dt_launch_apex + dt_apex_impact` (segment
  composition for dt)
- ε likely uses energy approach: `Em_impact = Em_launch` with `W_grav =
  m·g·(y_launch - y_impact) = m·g·80`

Only δ requires the full `dx_total` chain through 3-phase kinematics.

**Recommended fix**: TBD — need investigation first. Could be:
- **Quick fix** if hypothesis 2 (add vx-constant linking via
  `constant_segment_quantity_linking_rules` for vx in projectile-x regime)
- **Algorithmic fix** if hypothesis 1 (rework goal-relevance pruning)
- **Numerical fix** if hypothesis 3 (handle apex boundary specially)
- **Spec fix** if hypothesis 4 (add sign convention rule for vertical
  square-root)

**Effort**: investigation ~30-60min; fix depends on root cause.

**Status**: open — investigation deferred to next session
**Related**: LT-1 (different rule library gap, same family of «multi-segment
projectile with non-trivial coordinates»). Both unblocked once their root
causes are isolated.

### UPDATE 2026-08-22 — root cause found: `DiscoveryConfig.max_depth`, not a rule gap

Reproduced on a hand-built `ParsedExercise` matching the statement above
(phases `launch_0`/`apex_1`/`impact_2`, events `apex`/`ground_impact`,
tags `projectile_launch`+`free_flight`+`constant_acceleration`).

**The rule library is complete and correct.** Sub-goal bisection at
`max_paths=20_000`:

```
dx|launch_0|apex_1|b1    -> 4 paths,  30.039
dx|apex_1|impact_2|b1    -> 32 paths, 85.326
dx|launch_0|impact_2|b1  -> 0 paths        <-- both premises reachable
```

`structural.segment_composition` DOES emit the joining rule
(`needs: dx|launch_0|apex_1, dx|apex_1|impact_2`). Depth scan on δ alone:

```
max_depth=10  paths=0                (default)
max_depth=11  paths=32  value=115.366   <-- correct
```

The shortest chain is **exactly 11 steps**; the default cuts at 10:

```
dy|launch_0|impact_2  <- structural.y_composition
vx|launch_0           <- projectile.decomposition_horizontal
vy|launch_0           <- projectile.decomposition_vertical_launch
dt|launch_0|apex_1    <- projectile.velocity_update_y
vx|apex_1             <- kinematics.const_accel
dx|launch_0|apex_1    <- kinematics.const_accel
dy|launch_0|apex_1    <- projectile.displacement_update_y
dy|apex_1|impact_2    <- structural.segment_composition
dt|apex_1|impact_2    <- projectile.displacement_update_y
dx|apex_1|impact_2    <- kinematics.const_accel
dx|launch_0|impact_2  <- structural.segment_composition
```

**Why the symmetric fixture (`projectile_45deg.alpha`) passes**: the
`same_level` event preloads `dy|<first>|<last>|b1 = 0`, which supplies
step 1 as a given ⇒ 10 steps, exactly at the limit. `ground_impact`
preloads `y|<phase> = 0` (a *state* quantity), so `dy` over the span must
still be derived ⇒ 11 steps.

**All 5 hypotheses above are void.** `dx` is already in
`ADDITIVE_SEGMENT_NAMES` (H5); goal-relevance pruning keeps the
composition rule (H1); no `RuleSkipped` fires on this chain (H3).

**Discrepancy with the original depth scan**: the entry above records
`depth=13/14/15 → cores=0`. Could not reproduce; the original run was on
an LLM extraction whose tags may have differed from the reconstruction
used here. Flagged, not resolved.

**Cost of the fix**: raising `max_depth` 10 → 12 is a one-line change, but
this δ goal alone went 13.0s → 34.3s (~2.6×). Needs an acceptance-suite
timing measurement before it ships.

**Status**: root cause CONFIRMED (config limit, not a rule gap). Fix
deliberately NOT applied — `max_depth` is expected to be revisited
wholesale later; the project is in an experimentation phase where the
current limit is an accepted constraint. Reclassify from 🟠 High to
🔵 Known-limitation.

---

## LT-4 — Force-active-per-segment: flat dispatcher emitted dead-end rules in absent segments

**Date**: 2026-05-10
**Severity**: 🟠 **High** — common Greek curriculum pattern (force removed mid-trajectory)
silently failed on multi-goal exercises.

**Exercise context**: block-on-floor — F applied during segment 0→1 only,
removed for segment 1→2. Goals: derive μ + F magnitude from kinematic data.

**Observed failure**: d3 (F magnitude) unreachable; d2 (μ) blocking_fields
list included `vy|force_off_1|b1` (phantom requirement). Root cause: the
flat dispatcher in `skill_rules.py::_dispatch_flat_segment` consumed
`body_force_indices` (body-level union via `_extract_force_indices`)
instead of `seg_force_indices`, so it emitted `force_decomposition`,
`flat_fy_force_sum`, `collinear_force_sum` rules in segment 1→2 that
required `F1|p1|p2`, `fy1|p1|p2`, etc. — none of which had producer chains
because F1 was absent there. The chain broke ⇒ μ unreachable ⇒ F unreachable.

The inclined dispatcher (`_dispatch_inclined_segment`) already consumed
`seg_force_indices` correctly pre-PR-γ; only the flat dispatcher had the
asymmetry.

**Fix**: PR-γ (commit pending, branch `travel-analysis` 2026-05-11) —
3-line change in `_dispatch_flat_segment`: rename parameter
`body_force_indices` → `seg_force_indices`, swap call site, remove dead
local var. Plus ARCHITECTURE.md §1363 + §1387 spec sync.

**Status**: fixed-PR-γ (2026-05-11)
**Related**: plan `findings/2026-05-10-rule-library-completeness-plan.md` §4;
review `findings/2026-05-11-pr-gamma-review.md`.

---

## LT-5 — Multi-segment energy/work composition (W_friction, W_gravity, ...) not enabled

**Date**: 2026-05-10
**Severity**: 🟡 **Medium** — common in Greek energy exercises («συνολικό έργο τριβής
σε όλη τη διαδρομή»). Workaround: provide per-segment values + sum manually.

**Exercise context**: block-on-floor — goal `W_friction|start_0|stop_2|b1`
returned 0 paths from BFS.

**Observed failure**: «no rule produces this quantity». Root cause:
`policies.py::ADDITIVE_SEGMENT_NAMES` was a hardcoded 4-tuple
`("dt", "dx", "dy", "ds")`. Energy/work quantities were NOT in the list,
so `structural_segment_composition_rules` did not emit multi-segment
composition for them.

**Fix (partial)**: PR-α (commit `1a096af`, 2026-05-10) — extended
`ADDITIVE_SEGMENT_NAMES` with 4 confirmed names: `W_friction`, `W_gravity`,
`W_net`, `W_applied`. Plan-suggested names `W_total` / `W_external` were
renamed to library actual; `dEk` / `dU` / `dEm` were omitted (not segment
quantities in this library — state-deltas computed inline).

**Fix (remaining)**: PR-β (planned) — dynamic per-force `W_F<i>` composition
built on PR-α + PR-γ. Per-force work multi-segment composition still gated
on PR-β.

**Status**: partial-fix-PR-α; full-fix-PR-β-pending
**Related**: plan `findings/2026-05-10-rule-library-completeness-plan.md` §3 + §5.

---

## LT-6 — Possible BFS gap when a segment has no forces and no friction

**Date**: 2026-05-11
**Severity**: ⚪ **Low** — theoretical; surfaced by PR-γ independent review
(`findings/2026-05-11-pr-gamma-review.md` Finding 3). Not yet triggered by
any real exercise — flagged here so future investigators have context.

**Theoretical scenario**: a flat segment with NEITHER external forces NOR
friction. Post-PR-γ, `seg_force_indices` is empty + `has_friction=False`
⇒ `collinear_force_sum_rules` returns `()` per `dynamics_laws.py:414`
(vacuous equation guard). Result: no producer for `fnx|<seg>|b<n>`. BFS
goals depending on `fnx` in such a segment may not reach.

**Why it didn't surface in PR-γ tests**: the BFS-reachability test
(`test_ax_in_absent_force_segment_reaches_ready`) used a goal derivable
via the kinematic chain (`vx_start`, `vx_end`, `dt`) which bypasses
`fnx`. A goal that genuinely depends on the dynamics chain for that
segment would surface this gap.

**Possible fix candidates** (not yet investigated):
- Add a K0-no-friction `fnx = 0` zero-arg rule (clean structural identity
  for «no horizontal forces»).
- Or rely on `newton_x` family to always emit + cover the K=0 case there.
- Or accept as-is: the BFS will succeed for kinematic goals, fail for
  dynamics goals — which may be correct semantics for «inertial» segments.

**Status**: open — investigation deferred. Re-open if a real exercise
surfaces it.
**Related**: PR-γ review §3 Finding 3.

### UPDATE 2026-08-22 — surfaced immediately; NOT theoretical. Superseded by LT-9.

First attempt at a realistic construction triggered it. The scope is also
wider than «goals depending on `fnx`» — see LT-9, which supersedes this
entry with the full reproduction and root cause. Severity was ⚪ Low;
actual severity is 🟠 High.

---

## LT-7 — Vertical motion with a ≠ g has no kinematic chain (crane / lift / hoist)

**Date**: 2026-08-22
**Severity**: 🟠 **High** — Α' Λυκείου Κεφ. 1.2 core content. Every
«ανύψωση φορτίου», «ανελκυστήρας», «γερανός» exercise fails outright.

**Origin**: LT-1 identified this gap but framed it around air resistance
(«κατακόρυφη κίνηση με αντίσταση αέρα»), which is **not Greek Lyceum
content** — air resistance is neglected throughout Α'/Β' Λυκείου. That
framing made the gap look exotic and deferrable. It is not: the same gap
is hit by the most ordinary vertical-dynamics exercises in the syllabus.

**Exercise** (no air resistance anywhere):
> «Γερανός ανυψώνει φορτίο μάζας m=20 kg από την ηρεμία με σταθερή
> επιτάχυνση a=2 m/s² προς τα πάνω. g=10 m/s². Να βρεθούν (α) η τάση του
> συρματόσχοινου, (β) η ταχύτητα και (γ) το ύψος στα 3 s.»

Correct: T = m(g+a) = 240 N, v = 6 m/s, h = 9 m.

**Observed** at `max_depth=12, max_paths=20_000`, tags
`["constant_acceleration"]`:

```
F1|p0|p1|b1   -> 0 paths
vy|p1|b1      -> 0 paths
dy|p0|p1|b1   -> 0 paths
```

Producer census on the emitted rule set:

```
producers of vy|p1|b1 : 0        <-- nothing in the library produces it
producers of dy|p0|p1|b1 : 2
    structural.y_composition   needs: y|p0|b1, y|p1|b1        (y unknown)
    energy.work_gravity        needs: W_gravity, m, g         (W unknown)
```

Same result for the constant-velocity variant («ανεβαίνει με σταθερή
ταχύτητα 2 m/s»): `uniform_velocity` preloads `ax = 0`, not `ay = 0`, and
`kinematics.uniform` is x-axis only ⇒ both goals 0 paths.

**Root cause**: identical to LT-1 — `kinematics.const_accel` and
`kinematics.uniform` are x-axis only; the (`vy`,`ay`,`dy`) chain exists
solely inside `projectile_vertical_motion_laws`, gated on `free_flight`,
which preloads `ay = −g`.

**Control confirming the diagnosis**: same exercise with tags
`["contact","free_flight"]` and `ay` given explicitly returns all three
goals correctly (240 N / 6 m/s / 9 m). The machinery exists; it is locked
behind a tag whose physics is wrong for this scenario.

**Note on `energy.work_external_force_flat`**: it needs (`fxi`, `dx`) —
work of a *vertical* force over a *vertical* displacement has no
producer. `families.md:389-395` already documents this deferral («full 2D
form fxi·dx + fyi·dy is deferred»). PR α as specified in LT-1 (new
kinematic family only) does **not** close it.

**Recommended fix**: PR α as specified in LT-1, or preferably PR β
(preloader/activation decoupling) — see LT-9 for why β now dominates.

**Status**: open
**Related**: LT-1 (same root cause, unrealistic framing), LT-9 (shared
architectural cause), `phase-6-acceptance.md:114` (carried-forward risk),
`2026-05-10-rule-library-completeness-plan.md:647`.

---

## LT-8 — `contact` asserts vertical equilibrium unconditionally ⇒ two contradictory answers

**Date**: 2026-08-22
**Severity**: 🔴 **Critical** — the only finding so far that produces a
**wrong numeric answer instead of a visible failure**. In a teaching tool
this is strictly worse than 0 paths: nothing signals to the student that
the result is unsound.

**Exercise**:
> «Άνθρωπος μάζας m=60 kg στέκεται σε ζυγαριά μέσα σε ανελκυστήρα που
> ανεβαίνει με επιτάχυνση a=2 m/s². g=10 m/s². Τι δείχνει η ζυγαριά;»

Correct: N = m(g+a) = 720 N. (Α' Λυκείου, φαινόμενο βάρος.)

**Observed** with tags `["contact","constant_acceleration"]` and `ay`
given:

```
GOAL n|p0|p1|b1   paths=2
   value = 600   (1 path)     <-- WRONG
   value = 720   (1 path)     <-- correct

  path giving 720                    path giving 600
  fny <- dynamics.newton_y           fny <- flat.fy_equilibrium
  w   <- dynamics.weight_magnitude   w   <- dynamics.weight_magnitude
  n   <- flat.fy_force_sum           n   <- flat.fy_force_sum
```

`fny|p0|p1|b1` itself resolves to **both 0 and 120** depending on path.
The engine has no cross-path consistency check, so both are emitted as
valid teacher derivations.

**Root cause**: `TAG_RULE_EFFECTS["contact"]` includes
`flat.fy_equilibrium` (`regime_rule_registry.py:158`), which emits a
**zero-argument** rule asserting `fny = 0`
(`dynamics_laws.py:550-567`). That is true only when the body has no
vertical acceleration. It is asserted on *every* contact segment, so any
body accelerating vertically while in contact (every elevator problem)
gets a false premise injected with no precondition.

**Degrades to silently-wrong when `ay` is asked rather than given.**
Variant: «ανεβαίνει 9 m σε 3 s από ηρεμία — βρες την επιτάχυνση και την
τάση» (m=20 kg; correct a=2, T=240 N):

```
tags=[contact, constant_acceleration]:  ay -> 0    T -> 200 N
tags=[contact, free_flight]:            ay -> −10  T -> 0 N
```

With `constant_acceleration` the equilibrium rule is the *only* surviving
producer, so the single reported answer is «T = mg = 200 N» — plausible
enough to pass a reader's sanity check.

**The fix is ~90% already built.** `flat_newton_y_rules` (`fny = m·ay`,
plus the `ay` and `m` inverses) is fully implemented in
`dynamics_laws.py:573`, has a live dispatcher hook
(`skill_rules.py:317-318`), and is documented as intentionally dormant in
`implementation-plan.md:279` («**`flat.newton_y` family** (vertical motion
on flat surface) | Defined but not gated | When `vertical_motion` tag is
added»). No tag in `TAG_RULE_EFFECTS` ever puts `flat.newton_y` in a
family set, so the code is unreachable today.

Measured by injecting segment families by hand (no source edits):

```
contact today (BASE + flat.fy_equilibrium)   -> 2 paths  {720, 600}   MIXED
BASE without flat.fy_equilibrium             -> 1 path   {720}        correct
BASE + flat.newton_y, no fy_equilibrium      -> 2 paths  {720, 720}   correct, 2 methods
BASE + both                                  -> 3 paths  {720,720,600} still MIXED
```

Gating in the dormant family and gating **out** `flat.fy_equilibrium` for
vertically-accelerating segments yields two independent correct
derivations — which is what the teacher-side PathTree wants.

**Recommended fix**:
1. Add the `vertical_motion` tag already anticipated by
   `implementation-plan.md:279`; include `flat.newton_y`, exclude
   `flat.fy_equilibrium`.
2. Longer term: `flat.fy_equilibrium` should not be an unconditional
   assertion of any tag. It is a *conclusion* (valid when `ay = 0`), not a
   premise — same class of error as LT-9.
3. Independently: a consistency guard that flags when one quantity
   resolves to two different values across paths of the same goal. This
   would have caught LT-8 automatically, and would also catch the
   preload-vs-given contradiction noted in LT-1's `free_flight`
   workaround.

**Status**: open — recommend prioritising over LT-7/LT-9 despite being
rarer, because it is the only one that fails invisibly.
**Related**: LT-7, LT-9, `implementation-plan.md:279` (dormant family),
`families.md:130-140`.

---

## LT-9 — No rule derives a = 0 from the absence of forces (1st law not reachable)

**Date**: 2026-08-22
**Severity**: 🟠 **High** — supersedes LT-6, which recorded this as
⚪ Low / theoretical. It reproduces on the simplest exercise in the
syllabus.

**Exercise**:
> «Σώμα κινείται σε λείο οριζόντιο επίπεδο με ταχύτητα 5 m/s. Δεν
> ασκείται καμία οριζόντια δύναμη. Πού βρίσκεται μετά από 3 s;»

Correct: a = 0, v = 5 m/s, x = 15 m.

**Observed** with tags `["contact","no_friction","constant_acceleration"]`,
`max_depth=12`:

```
ax|p0|p1|b1   -> 0 paths
fnx|p0|p1|b1  -> 0 paths
vx|p1|b1      -> 0 paths
dx|p0|p1|b1   -> 0 paths
```

All four — not just the `fnx`-dependent goal LT-6 predicted. The whole
chain collapses.

**Root cause**: `collinear_force_sum_rules` returns `()` when there are
neither force indices nor friction (`dynamics_laws.py:414-415`, vacuous-
equation guard). The only remaining producer of `fnx` is
`dynamics.newton_x` (`needs: m, ax`) — and the only producer of `ax` is
`dynamics.newton_x` (`needs: fnx, m`). Circular. Nothing breaks the cycle,
because **no rule asserts `fnx = 0` for «no forces act»**.

Controls isolating it:

```
+ declared force F1        -> ax=2,  fnx=4,  vx=11, dx=24   OK
+ friction (rough_surface) -> ax=−2, fnx=−4, vx=−1, dx=6    OK
tags=[uniform_velocity]    -> ax=0,  fnx=0,  vx=5,  dx=15   OK
```

**`families.md:130-140` claims otherwise.** The `dynamics.newton_axis`
entry states: «The 1st law (inertia) is the special case f_net_axis = 0 ⇒
a_axis = 0, captured implicitly by this same family.» It is not captured —
`f_net_axis = 0` has no producer in the no-force case, so the implication
never has an antecedent. The family doc should be corrected along with the
fix.

**Workaround and why it is not acceptable**: tagging `uniform_velocity`
works because it preloads `ax = 0`. But that requires the LLM to already
know the motion is uniform — i.e. to have done the physics before
labelling it. Choosing the safe, more general `constant_acceleration`
dead-ends. Same perverse incentive as LT-1: the extractor is punished for
picking the semantically correct broader tag.

**Shared architectural cause with LT-7**:

> **On the y-axis and in the no-force case, acceleration is *declared* by a
> tag, never *derived* by a rule.**
> `free_flight` declares `ay = −g`; `uniform_velocity` declares `ax = 0`;
> `contact` declares `fny = 0` (LT-8); `constant_acceleration` declares
> nothing. No declaration is ever checked against the givens, and when two
> declarations conflict nothing detects it.

**PR β's deferral trigger has fired.** LT-1 deferred PR β (decoupling
activation tags from preload tags — *not* the α/γ/β plan's PR-β, see the
name-collision warning in LT-1) with the condition *«only if 1-2 more LT
findings expose similar bundled-tag mismatches»*. LT-7, LT-8 and LT-9 are
three. PR β dominates PR α, which only patches LT-7 and not even
completely (see the `work_external_force_flat` note there).

**Recommended fix** — PR β alone does NOT close this finding. Being
precise about what each does:

| | LT-7 | LT-8 | LT-9 |
|---|:---:|:---:|:---:|
| PR α (`vertical_const_accel` family) | ✅ | — | — |
| PR β (activation/preload split) | ✅ | — | ⚠️ makes it *expressible*, not derivable |
| `vertical_motion` tag: gate **in** `flat.newton_y` + gate **out** `flat.fy_equilibrium` | — | ✅ | — |
| K0 rule: zero-arg `fnx = 0` when no forces ∧ no friction | — | — | ✅ |

PR β lets a `no_horizontal_forces → ax = 0` preload tag be attached
cleanly, but that is still a **declaration** the extractor has to choose.
The 1st law should be a **derivation**: emit `fnx = 0` as a zero-arg rule
from `collinear_force_sum_rules` when `force_indices` is empty and
`has_friction` is False, instead of the current `return ()` at
`dynamics_laws.py:414-415`. Small, local, and independent of PR α/β —
this is the actual fix for LT-9.

Ordering suggestion: PR β first (structural, unblocks LT-7 and shrinks
the tag surface), then the `vertical_motion` tag (LT-8 — the only finding
that fails silently), then K0 (LT-9).

**Status**: open — supersedes LT-6
**Related**: LT-6 (original, under-rated), LT-7, LT-8, LT-1 §PR β,
`families.md:130-140` (incorrect claim), `dynamics_laws.py:414`.
