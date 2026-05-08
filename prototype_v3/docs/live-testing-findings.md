---
status: live-log
purpose: track issues found during real-world LLM extraction + solver runs
last_updated: 2026-05-08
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
