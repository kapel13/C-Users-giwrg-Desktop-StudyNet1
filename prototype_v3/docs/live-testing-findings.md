---
status: live-log
purpose: track issues found during real-world LLM extraction + solver runs
last_updated: 2026-05-11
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
