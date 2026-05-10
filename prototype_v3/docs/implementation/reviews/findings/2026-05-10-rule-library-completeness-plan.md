---
status: design
date: 2026-05-10
author: Claude (Opus 4.7, 1M context)
scope: Rule-library completeness — 3 PRs (α + β + γ) closing remaining
       multi-segment composition gaps + force-active-per-segment.
       Prerequisite plumbing for v3.x recognizer/matcher cycle.
branch: travel-analysis
HEAD_at_planning: 75229f0  # post-v3.0 ship (Sprint 4 complete)
prerequisites:
  - PR-DAG-1 + PR-BFS-1 (Rich DAG + A′ dedup) — shipped Sprint 3
  - findings/2026-05-08-sprint4-execution-plan.md (Sprint 4 reference)
  - docs/live-testing-findings.md (LT-1, LT-3 documented; LT-4, LT-5 to be added)
total_estimated_effort: 4-5 working hours across 1-2 sessions
findings_closed: LT-4 (force-active-per-segment), LT-5 (energy multi-segment composition)
unblocks: v3.x recognizer/matcher cycle (Layer 4-5)
---

# Rule-library completeness plan — α / β / γ

> **Purpose**: persist the implementation plan for 3 small PRs that close
> the remaining multi-segment + variable-force gaps in the v3.0 rule
> library. These were surfaced by live testing post-v3.0-ship (block-on-
> floor exercise, helicopter, cliff projectile) and are **prerequisite
> plumbing** for the v3.x recognizer/matcher cycle — the matcher needs a
> «complete enough» PathTree to give fair student feedback.

---

## §1. Why these PRs exist now (post-v3.0)

v3.0 shipped feature-complete (Sprint 4 close, 27/27 valid findings).
But **live testing exposed 2 distinct rule-library gaps** that synthetic
acceptance fixtures did not surface:

### Gap 1 — multi-segment energy/work composition (LT-5)

**Symptom**: `W_friction|start_0|stop_2|b1` returns 0 paths from BFS.
Empirically verified: «no rule produces this quantity».

**Root cause**: `policies.py::ADDITIVE_SEGMENT_NAMES` is a hardcoded
4-tuple `("dt", "dx", "dy", "ds")`. The `structural_segment_composition_rules`
(in `structural_laws.py`) iterates over that list and emits composition
rules `q|p_a|p_c = q|p_a|p_b + q|p_b|p_c` for every spanning phase pair.
Energy/work quantities (`W_friction`, `W_gravity`, `dEk`, `dU`, `dEm`)
are NOT in the list — so multi-segment composition is unreachable.

### Gap 2 — force-active-per-segment (LT-4)

**Symptom**: Exercise with F1 applied in segment 0→1 only (force
removed at t1) reports `vy|force_off_1|b1` as blocker for the goal
«derive μ from kinematic data». Adding `vy=0` at all phases doesn't
fix it — the deeper blocker is `mu|b1` itself (no chain found).

**Root cause**: `_extract_force_indices` in `skill_rules.py` scans the
entire exercise for `F<i>` patterns and returns a body-level set. Once
F1 is found anywhere (e.g., in `th_F1|start_0|force_off_1`), F1 is
treated as «present» in ALL body segments. The `flat_fy_force_sum_rules`
for segment 1→2 then requires `fy1|force_off_1|stop_2|b1` to derive `n`,
but no value or derivation chain produces it (F not active there). The
chain breaks ⇒ `n` unreachable ⇒ `μ` unreachable ⇒ `F` unreachable.

### Why this matters for v3.x recognizer/matcher cycle

The matcher consumes the teacher-side PathTree. It needs the tree to
contain **every valid student route**, not just one canonical solution.
Common Greek curriculum patterns:

- **Multi-segment energy reasoning**: «το συνολικό έργο της τριβής στη
  διαδρομή = -ΔKE_τελικό». Without LT-5 fix, the matcher cannot
  validate this — even though it's correct physics.
- **Force-removed-mid-trajectory exercises**: blocks pushed for part of
  distance then released; pendulum string tension on/off; etc. Without
  LT-4 fix, the entire class is broken at path-discovery level.

Pre-α/β/γ: matcher would give **unfair feedback** on standard exercises.
Post-α/β/γ: PathTree is «complete enough» that the matcher can be
trusted to give fair per-step feedback. Hence: **prerequisite plumbing**
for v3.x.

---

## §2. The 3 PRs in dependency-aware order

| # | PR | Effort | Closes | Depends on |
|---|---|---:|---|---|
| 1 | **PR-α** — static `ADDITIVE_SEGMENT_NAMES` extension | 30-45min | LT-5 (partial), d4 of block exercise | none |
| 2 | **PR-γ** — segment-aware `_extract_force_indices` | 2-3h | LT-4, d3 of block exercise | none (independent of α) |
| 3 | **PR-β** — dynamic `W_F<i>` composition | 1-1.5h | LT-5 (full), per-force multi-segment work | PR-α + PR-γ (clean state) |

**Recommended order**: α → γ → β. Reasoning:
- α is standalone simple, fast win, validates the «extend
  `ADDITIVE_SEGMENT_NAMES`» pattern.
- γ is the structural fix; its baseline shifts and rule-emission logic
  changes are isolated to `_extract_force_indices` + dispatcher calls.
- β depends on γ for clean per-force work composition (W_F<i> in
  inactive segments needs to be auto-derivable as 0, which γ provides).

---

## §3. PR-α — Static `ADDITIVE_SEGMENT_NAMES` extension

### §3.1 Goal

Extend the loop in `structural_segment_composition_rules` (already
implemented for `dt`/`dx`/`dy`/`ds`) to additionally compose
`W_friction`, `W_gravity`, `W_total`, `W_external`, `dEk`, `dU`, `dEm`
across multi-segment spans.

### §3.2 Files & exact changes

**1. `prototype_v3/subject_modules/physics/domain/policies.py`**

Single-line constant extension:

```python
ADDITIVE_SEGMENT_NAMES: tuple[str, ...] = (
    # Kinematic (carried over):
    "dt", "dx", "dy", "ds",
    # Path-integral work quantities (PR-α 2026-05-10):
    "W_friction", "W_gravity", "W_total", "W_external",
    # Energy changes (PR-α 2026-05-10):
    "dEk", "dU", "dEm",
)
```

**2. Pre-flight grep** — verify quantity names match library output

Before adding to the list, grep `prototype_v3/subject_modules/physics/domain/`
to confirm quantity names. If a name doesn't match an actually-emitted
rule's `produces`, OMIT it from the list (don't add unreachable
composition targets).

**3. Tests** (`prototype_v3/tests/path_discovery/test_path_dag.py` or
fresh `tests/physics/test_additive_quantities.py`):

```python
def test_w_friction_multi_segment_composition():
    """Pin: W_friction|p_a|p_c = W_friction|p_a|p_b + W_friction|p_b|p_c.

    Block-on-floor 3-phase synthetic exercise. Provide per-segment
    W_friction values; assert composition produces the multi-segment value.
    """
    ...
```

Plus 1 acceptance regression to confirm `_UNIQUE_CORES_BASELINE`
shifts where expected (e.g. `multi_segment_friction` fixture may now
have more cores).

### §3.3 Risks

| Risk | Likelihood | Impact | Mitigation |
|---|:---:|:---:|---|
| `_UNIQUE_CORES_BASELINE` shifts on energy-bearing fixtures | **High (expected)** | Medium | Update baseline + document in commit (regression-pin's intended use) |
| Quantity name mismatch (e.g. `W_friction` doesn't exist verbatim) | Medium | Low | Pre-flight grep verifies; omit non-matching from the list |
| BFS depth needs +1-2 for some fixtures | Low | Low | If saturation observed, raise `_ACCEPTANCE_MAX_PATHS` or document fixture-specific depth |

### §3.4 Validation gates

- [ ] pytest -m "not live": all green (baseline updates accepted explicitly)
- [ ] ruff check on touched files: clean
- [ ] mypy --strict on touched files: clean (likely no type changes)
- [ ] 60+ architecture guards green (no boundary changes)
- [ ] New test pins multi-segment W_friction composition

### §3.5 Effort: 30-45min

### §3.6 Closes
- ✅ d4 of block-on-floor exercise (W_friction total)
- ✅ Partial LT-5 (energy multi-segment composition for body-level work)

---

## §4. PR-γ — Segment-aware `_extract_force_indices`

### §4.1 Goal

When force F<i> is declared only in some segments (via `th_F<i>` or
`F<i>` appearing in `known` for that specific segment), the BFS should
treat F<i> as ABSENT (not present) in segments where neither appears.
This eliminates spurious `fy<i>` / `fx<i>` requirements in inactive
segments.

### §4.2 Approach selection — Approach B (segment-aware indices)

3 approaches considered:
- **Approach A** (LLM convention): LLM declares `F<i>|<inactive>|b1: 0`
  + `th_F<i>|<inactive>|b1: 0` for inactive segments. Zero code change,
  but pushes burden to LLM extraction.
- **Approach B** (segment-aware indices): refactor `_extract_force_indices`
  to return `dict[(start, end), frozenset[int]]`. F<i> emits force-
  related rules ONLY in segments where it's declared.
- **Approach C** (regime tag): new `force_inactive` tag. Doesn't handle
  mixed cases (F1 active + F2 inactive in same segment).

**Choice: Approach B.** Cleanest architecture, no LLM contract change,
correct semantics by construction.

### §4.3 Files & exact changes

**1. `prototype_v3/subject_modules/physics/domain/skill_rules.py`**

- `_extract_force_indices` (currently line 133): refactor return type from
  `frozenset[int]` to `dict[tuple[str, str], frozenset[int]]` (per-segment
  force indices).
- `_segment_force_indices` (currently line 150): already does this; reuse
  + propagate.
- `_dispatch_flat_segment` (line ~262): use `seg_force_indices` not
  `body_force_indices` for ALL force-related calls — `force_decomposition_rules`,
  `flat_fy_force_sum_rules`, `flat_fx_friction_*_rules`, etc.
- Same for `_dispatch_inclined_segment` (line ~211): already partially
  segment-aware for friction; extend for force_decomposition + perp
  force sum.

**2. Tests** (`prototype_v3/tests/physics/test_skill_rules.py` or fresh):

```python
def test_force_inactive_segment_no_force_decomposition():
    """Pin: F1 declared only in segment 0→1 emits force_decomposition
    rules ONLY for that segment, NOT for segment 1→2.
    """
    ...

def test_force_inactive_segment_no_fy_requirement():
    """Pin: flat_fy_force_sum_rules for segment 1→2 does NOT need fy1
    when F1 is absent from that segment.
    """
    ...

def test_block_on_floor_d3_solvable():
    """Empirical: 3-phase block exercise (F applied 0→1 only) solves
    d3 (F magnitude) without explicit F1=0 in segment 1→2.
    """
    ...
```

### §4.4 Risks

| Risk | Likelihood | Impact | Mitigation |
|---|:---:|:---:|---|
| Existing fixtures rely on body-level F (active throughout) — refactor breaks them | Medium | High | Backward compat: if F<i> appears in ALL segments' `known`/`goals`, behaviour unchanged. Verify against `_UNIQUE_CORES_BASELINE` (expected to be stable for body-level-F fixtures, shift only for new per-segment-F cases). |
| Subtle regressions in inclined-frame flow (uses seg_force_indices already) | Medium | Medium | Run inclined acceptance fixtures + sign-convention guards; PR-A6 tests must stay green. |
| Sign-convention coupling — F removed mid-segment changes friction direction | Low | Medium | Friction rules already segment-aware via tags (`moving_right`/`moving_left`); no coupling. |

### §4.5 Validation gates

- [ ] pytest -m "not live": all green (baselines updated as needed)
- [ ] ruff + mypy clean on touched files
- [ ] 60/60 architecture guards green
- [ ] New tests pin force-inactive-segment behaviour
- [ ] Block-on-floor exercise: d2 (μ) + d3 (F) both `ready` post-fix
- [ ] All existing inclined fixtures still green (no regression)

### §4.6 Effort: 2-3h

### §4.7 Closes
- ✅ d3 of block-on-floor exercise (F magnitude when removed mid-trajectory)
- ✅ LT-4 (force-active-per-segment)
- ✅ Pre-condition for PR-β (W_F<i>=0 in inactive segments auto-derivable)

---

## §5. PR-β — Dynamic per-force work composition

### §5.1 Goal

Extend `structural_segment_composition_rules` to compose `W_F<i>`
across multi-segment spans, with the per-force list generated
DYNAMICALLY from `body_force_indices` (since `W_F1`, `W_F2`, etc. are
exercise-dependent).

### §5.2 Files & exact changes

**1. `prototype_v3/subject_modules/physics/domain/structural_laws.py`**

Refactor `structural_segment_composition_rules` to accept an optional
`additive_names` parameter (currently uses module-level constant):

```python
def structural_segment_composition_rules(
    phase_ids: tuple[str, ...],
    body: int,
    segment_rule_families: Mapping[tuple[str, str], set[str]],
    additive_names: tuple[str, ...] | None = None,  # NEW
) -> tuple[RuleVariant, ...]:
    """..."""
    names = additive_names if additive_names is not None else ADDITIVE_SEGMENT_NAMES
    # ... rest unchanged, replace ADDITIVE_SEGMENT_NAMES with `names`
```

**2. `subject_modules/physics/domain/skill_rules.py`**

Update call site (around line 410) to inject per-force entries:

```python
additive_names = list(ADDITIVE_SEGMENT_NAMES)
for i in sorted(body_force_indices):
    additive_names.append(f"W_F{i}")
rules.extend(
    structural_segment_composition_rules(
        tuple(phase_ids),
        body,
        segment_rule_families,
        additive_names=tuple(additive_names),
    )
)
```

**3. Pre-flight verification** — confirm `W_F<i>` is the actual library
naming (might be `WF<i>` or `W_external_<i>`).

**4. Tests**:

```python
def test_w_f1_multi_segment_composition_with_inactive_segments():
    """Pin: W_F1|p_a|p_c = W_F1|p_a|p_b + W_F1|p_b|p_c, when F1 is
    inactive in segment p_b|p_c (W_F1 there = 0 auto-derivable post-PR-γ).
    """
    ...
```

### §5.3 Risks

| Risk | Likelihood | Impact | Mitigation |
|---|:---:|:---:|---|
| Baseline shift (more cores from per-force composition) | Medium | Medium | Update + document |
| W_F<i> in inactive segment unreachable WITHOUT PR-γ | Medium | Medium | Ship after PR-γ as plan recommends; if shipped before, requires user workaround `W_F<i>|<inactive>|b1: 0` |
| Refactor breaks existing test_structural_laws callers | Low | Low | `additive_names=None` default = backward compat |

### §5.4 Validation gates

- [ ] pytest all green (baselines updated)
- [ ] ruff + mypy clean
- [ ] Architecture guards green
- [ ] New test pins per-force multi-segment composition
- [ ] Block-on-floor d4 W_friction total still solvable (regression check vs PR-α)
- [ ] If a fixture provides `W_F1` per-segment, total W_F1 derivable

### §5.5 Effort: 1-1.5h

### §5.6 Closes
- ✅ Per-force work multi-segment derivation (in conjunction with PR-γ)
- ✅ Full LT-5

---

## §6. Combined effort + sequencing

### §6.1 Total budget

```
PR-α:     30-45min
PR-γ:     2-3h
PR-β:     1-1.5h
─────────────────
Total:    ~4-5h across 1-2 sessions
```

Plus methodology lite overhead per PR (~15min × 3 = 45min):
- Pre-flight read (§3.1)
- TDD-ish if new rule families (§3.2)
- Self-review checklist (§3.4)
- Post-impl review for non-trivial PRs (PR-γ definitely; PR-α/β optional)

### §6.2 Session breakdown options

**Option 1 — single session (~5-6h)**: ship all 3 in one focused session.
Best for momentum but high cognitive fatigue.

**Option 2 — two sessions** (RECOMMENDED):
- Session 1 (~2h): PR-α + PR-γ. PR-α is quick win at start; PR-γ
  consumes most of session.
- Session 2 (~2h): PR-β + comprehensive testing across all 3.

### §6.3 Methodology lite carryover

Apply per PR:
- §3.1 spec-first re-read
- §3.2 TDD-ish for new tests
- §3.3 commit-msg-as-PR-description
- §3.4 self-review checklist pre-push
- §3.5 red flags watchlist

Skip:
- Full §6 milestone forms (process drift acknowledgment)
- Phase retrospectives (no new phase opening)

Carry over from Sprint 3/4:
- Independent-agent post-implementation review for **PR-γ** (non-trivial,
  refactor of force-index extraction across multiple skill_rules
  functions). Skip review for **PR-α** + **PR-β** (single-file changes
  with tight test coverage).

---

## §7. Live-testing-findings.md updates needed

This plan is the implementation half. The diagnostic half should land
in `live-testing-findings.md`:

### LT-4 (NEW) — Force-active-per-segment

**Severity**: 🟠 High — common Greek curriculum pattern (force removed
mid-trajectory) silently fails on multi-goal exercises.

**Triggered by**: block-on-floor exercise (2026-05-10). LLM correctly
declared F1 only in segment 0→1; rule library treated F1 as body-level
in all segments → spurious `fy1|<inactive_seg>|b1` requirements →
`mu|b1` + `F1|...|b1` unreachable.

**Fix**: PR-γ (this plan §4).

### LT-5 (NEW) — Energy/work multi-segment composition

**Severity**: 🟡 Medium — common in Greek energy exercises («συνολικό
έργο τριβής»). Workaround: provide per-segment W_friction, sum manually.

**Triggered by**: block-on-floor exercise (2026-05-10). Goal
`W_friction|start_0|stop_2|b1` returns 0 paths because no rule produces
that quantity (composition not enabled for energy in v3.0).

**Fix**: PR-α + PR-β (this plan §3 + §5).

---

## §8. v3.x readiness — what unblocks after this plan

Post-PR-α/β/γ, the PathTree is «complete enough» for the matcher in
the following sense:

| Pattern | Pre-α/β/γ | Post-α/β/γ |
|---|:---:|:---:|
| Multi-segment kinematic (`dx`, `dt`, etc.) | ✅ | ✅ |
| Multi-segment energy/work (`W_friction`, `W_gravity`, ...) | ❌ | ✅ |
| Per-force work multi-segment (`W_F1|<long_span>`) | ❌ | ✅ |
| Force removed mid-trajectory | ❌ | ✅ |
| Asymmetric projectile (LT-3) | ❌ | ❌ (still TBD root cause; separate plan) |
| Vertical motion + non-gravity force (LT-1) | ❌ | ❌ (needs `kinematics.vertical_const_accel` family — separate plan) |

So α/β/γ closes ~50% of known matcher-blocking gaps. LT-1 and LT-3
remain — those are larger architectural items deferrable to v3.x first
sprint.

**Net assessment**: α/β/γ is the **biggest single batch of matcher-
readiness work** that's also the cheapest (5h vs LT-1's ~3-4h alone for
new rule family + LT-3's TBD investigation). Best ROI before opening
v3.x recognizer cycle.

---

## §9. First action when picking up implementation

**Step 1 of PR-α**: Pre-flight grep across `subject_modules/physics/domain/`
for the 7 candidate quantity names (`W_friction`, `W_gravity`, `W_total`,
`W_external`, `dEk`, `dU`, `dEm`). For each name confirmed by an
actually-emitted rule's `produces`, add to `ADDITIVE_SEGMENT_NAMES`. Omit
the rest with a TODO note.

After grep verification, the implementation collapses to a 5-line constant
edit + 1 test. ~30min total.

---

## §10. Cross-references

- **Master plan**: `findings/2026-05-04-findings-plus-bfs-implementation-plan.md`
  (v3.0 baseline; α/β/γ extends rule library beyond original v3.0 scope)
- **Sprint 4 plan**: `findings/2026-05-08-sprint4-execution-plan.md`
  (precedent for similar multi-PR plans)
- **Sprint 3 methodology**: `findings/2026-05-08-sprint3-methodology.md`
  (lite review pattern carried over here)
- **Live testing findings**: `live-testing-findings.md` (LT-1, LT-3
  documented; LT-4, LT-5 to be added in this work)
- **PR-DAG-1 spec** (matcher contract): master plan §14 — defines the
  data shape α/β/γ produce data for
- **Architecture**: `ARCHITECTURE.md` §"structural_laws.py" + §"PathDAG"
  + §"Cross-segment shared-quantity linking"

---

*End of rule-library completeness plan.*
