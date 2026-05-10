---
status: design (TDD-ready, methodology-bolted-on 2026-05-10)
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
total_estimated_effort: 4-5 working hours across 1-2 sessions + ~45min methodology overhead
findings_closed: LT-4 (force-active-per-segment), LT-5 (energy multi-segment composition)
unblocks: v3.x recognizer/matcher cycle (Layer 4-5)
methodology_source: docs/implementation/implementation-instructions.md §2 (workflow), §4 (daily discipline), §5 (review cadence), §6.1 (PR template)
tdd_required: true  # tests-first per user feedback memory 2026-05-10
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

## §2.5 Per-PR ritual (applies to α, γ, β)

> Compressed from `implementation-instructions.md §2 / §4 / §5.5 / §6.1`
> for post-ship work — same discipline, no milestone forms.

**5-step ritual per PR**:

1. **Anchors + pre-flight** — re-read ARCHITECTURE.md anchors cited in the PR section + grep/read any existing code that defines the contract.
2. **RED** — write failing tests from acceptance criteria. Run; confirm fail is an assertion error, not an import error. Tests BEFORE any code change (per `feedback_tdd.md` memory).
3. **GREEN** — minimum code to pass.
4. **Guards** — `pytest -m "not live" && ruff check`. Architecture guards (`pytest tests/architecture/`) green. Update baselines (`_UNIQUE_CORES_BASELINE`, `_SATURATION_XFAIL`) explicitly with rationale.
5. **Commit + push** — message cites PR-α/γ/β + the ARCHITECTURE.md anchor + 1-2 sentence WHY. PR-γ only: run independent-agent post-impl review (Sprint 3 pattern) before next PR.

**Escalation** — if a spec ambiguity surfaces (quantity name mismatch in grep, ambiguous segment semantics, etc.), stop. Either log an `ASSUMPTIONS:` note in commit body OR amend ARCHITECTURE.md before continuing. No autopilot.

**Lessons-learned** — append within minutes to `reviews/lessons-learned.md` when something non-obvious surfaces (baseline shift you didn't predict, refactor-induced regression, naming mismatch). Don't batch at end.

---

## §3. PR-α — Static `ADDITIVE_SEGMENT_NAMES` extension

### §3.1 Goal

Extend the loop in `structural_segment_composition_rules` (already
implemented for `dt`/`dx`/`dy`/`ds`) to additionally compose
`W_friction`, `W_gravity`, `W_total`, `W_external`, `dEk`, `dU`, `dEm`
across multi-segment spans.

### §3.2 TDD-ordered execution

> Apply §2.5 ritual. Steps below specialize it for PR-α.

#### §3.2.0 Step 0 — Pre-flight grep (DISCOVERY, no test)

Verify which of the 7 candidate names actually exist as rule outputs:

```bash
grep -rn 'produces.*"W_friction"\|"W_gravity"\|"W_total"\|"W_external"\|"dEk"\|"dU"\|"dEm"' \
     prototype_v3/subject_modules/physics/domain/
```

For each name confirmed by an actually-emitted rule's `produces` (or
similar field), record it in a working note. Names without confirming
hits are OMITTED from this PR with a TODO note in code; defer to v3.x
or rename per spec.

**Anchors to re-read before writing tests** (§2.5 step 1 — anchors):
- `ARCHITECTURE.md §"structural_laws.py"` — composition rules iterate
  over `ADDITIVE_SEGMENT_NAMES`
- `ARCHITECTURE.md §"Cross-segment shared-quantity linking"` — formal
  composition contract `q|p_a|p_c = q|p_a|p_b + q|p_b|p_c`
- `policies.py` current state — confirm 4-tuple and pattern

#### §3.2.1 Step 1 — RED: failing tests first

Create `prototype_v3/tests/physics/test_additive_quantities.py` (NEW
file). Write the tests **before** any change to `policies.py`:

```python
"""TDD tests for PR-α — written 2026-05-10 BEFORE policies.py edit."""

from prototype_v3.subject_modules.physics.domain.policies import ADDITIVE_SEGMENT_NAMES


# Replace this list with names CONFIRMED by Step 0 grep:
_PR_ALPHA_CONFIRMED_NAMES = ("W_friction", "W_gravity", "W_total", "W_external",
                              "dEk", "dU", "dEm")


def test_additive_segment_names_extends_to_path_integral_quantities():
    """Pin: confirmed path-integral / energy-change quantities are
    members of ADDITIVE_SEGMENT_NAMES so structural_segment_composition_rules
    emits multi-segment composition for them.
    """
    missing = [n for n in _PR_ALPHA_CONFIRMED_NAMES if n not in ADDITIVE_SEGMENT_NAMES]
    assert not missing, f"PR-α regression: {missing} dropped from ADDITIVE_SEGMENT_NAMES"


def test_w_friction_multi_segment_composition_emits():
    """Pin: structural_segment_composition_rules emits W_friction|p_a|p_c
    composition rule when phase chain has 3+ phases for body 1.
    """
    from prototype_v3.subject_modules.physics.domain.structural_laws import (
        structural_segment_composition_rules,
    )
    phase_ids = ("start_0", "stop_1", "stop_2")
    rules = structural_segment_composition_rules(
        phase_ids=phase_ids,
        body=1,
        segment_rule_families={},  # empty — composition is structural, not regime-tagged
    )
    composition_targets = {r.produces for r in rules}
    assert "W_friction|start_0|stop_2|b1" in composition_targets, (
        "Expected multi-segment W_friction composition rule to be emitted"
    )
```

Run: `pytest prototype_v3/tests/physics/test_additive_quantities.py -x`.
Both tests **must fail with assertion errors** (not import errors). If
they fail with import errors → fix imports/spec before continuing.

#### §3.2.2 Step 2 — GREEN: edit `policies.py`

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

Re-run the test file: both tests pass.

#### §3.2.3 Step 3 — REFACTOR + GUARDS

```bash
pytest -m "not live"            # full suite — expect _UNIQUE_CORES_BASELINE shifts
pytest tests/architecture/      # 60+ guards green
ruff check prototype_v3/
```

Update baselines explicitly (NOT silently). Document each baseline
shift in commit body with rationale.

### §3.3 Risks

| Risk | Likelihood | Impact | Mitigation |
|---|:---:|:---:|---|
| `_UNIQUE_CORES_BASELINE` shifts on energy-bearing fixtures | **High (expected)** | Medium | Update baseline + document in commit (regression-pin's intended use) |
| Quantity name mismatch (e.g. `W_friction` doesn't exist verbatim) | Medium | Low | Pre-flight grep verifies; omit non-matching from the list |
| BFS depth needs +1-2 for some fixtures | Low | Low | If saturation observed, raise `_ACCEPTANCE_MAX_PATHS` or document fixture-specific depth |

### §3.4 Acceptance criteria + self-review

**Acceptance criteria:**
- [ ] Confirmed names from Step 0 grep are all members of `ADDITIVE_SEGMENT_NAMES`
- [ ] `structural_segment_composition_rules` emits `W_friction|p_a|p_c` for 3+ phase chains
- [ ] Block-on-floor d4 (W_friction total) reaches `ready`
- [ ] Baseline shifts documented in commit body

**Self-review** (5 items):
- [ ] Tests written BEFORE implementation (verify via `git log` of test file vs `policies.py`)
- [ ] `pytest -m "not live"` + `ruff check` clean
- [ ] Architecture guards green
- [ ] Commit message cites PR-α + anchor + WHY (per §2.5)
- [ ] Baselines updated explicitly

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

### §4.3 TDD-ordered execution

> Apply §2.5 ritual. Steps below specialize it for PR-γ. **Refactor
> caveat**: PR-γ changes existing function signature; characterization
> tests come BEFORE behavior tests (so we don't accidentally drop
> coverage of the body-level path).

#### §4.3.0 Step 0 — Pre-flight read

Read `skill_rules.py:133-300` (the 4 functions affected) + grep callers of `_extract_force_indices` repo-wide. Re-read ARCHITECTURE.md anchors: §"skill_rules.py — IBD-2 segment dispatch", §"flat_fy_force_sum_rules", §"force_decomposition_rules", §"Cross-segment shared-quantity linking". Record signature change + every call site. STOP and escalate if any caller is outside `skill_rules.py` without obvious update path.

#### §4.3.1 Step 1 — RED (characterization first, then new behavior)

Add tests BEFORE refactoring. Order matters — characterization first:

**(a) Characterization tests** (lock current correct behavior):

```python
# prototype_v3/tests/physics/test_skill_rules_force_indices.py (NEW)

def test_body_level_F1_present_throughout_unchanged():
    """Characterization: when F1 appears in `known` for every segment,
    rule emission is identical pre- and post-PR-γ refactor.

    This is the body-level fixture path — PR-γ MUST NOT regress it.
    """
    # Use existing canonical fixture (e.g. flat_smooth_pull) where F1
    # is present in all segments. Assert rule set is unchanged vs
    # pre-refactor snapshot.
    ...
```

**(b) New behavior tests** (drive the refactor):

```python
def test_F1_inactive_in_second_segment_omits_force_decomposition():
    """Pin: F1 declared only in segment 0→1 emits force_decomposition
    rules ONLY for that segment, NOT for segment 1→2.
    """
    ...


def test_F1_inactive_in_second_segment_omits_fy1_requirement():
    """Pin: flat_fy_force_sum_rules for segment 1→2 does NOT require
    fy1|stop_1|stop_2|b1 when F1 is absent from that segment.

    Pre-PR-γ: rules require fy1 (body-level F1 leak). Post-PR-γ: no fy1 needed.
    """
    ...


def test_block_on_floor_d3_F_magnitude_solvable():
    """Empirical: 3-phase block exercise (F applied 0→1 only) reaches
    `ready` for d3 (F magnitude) without explicit F1=0 in segment 1→2.

    Use the live-testing fixture from LT-4 (block-on-floor 2026-05-10).
    """
    ...
```

Run: all NEW behavior tests must fail; characterization test must
PASS (both pre- and post-refactor — that's its job).

#### §4.3.2 Step 2 — GREEN (refactor in dependency order)

1. **`_extract_force_indices`** (line 133): refactor return type from
   `frozenset[int]` → `dict[tuple[str, str], frozenset[int]]` (per-segment).
2. **`_segment_force_indices`** (line 150): adapt to consume new dict.
3. **`_dispatch_flat_segment`** (line ~262): swap `body_force_indices`
   → `seg_force_indices` for ALL force-related calls
   (`force_decomposition_rules`, `flat_fy_force_sum_rules`,
   `flat_fx_friction_*_rules`, etc.).
4. **`_dispatch_inclined_segment`** (line ~211): same; extend the
   already-partial segment-awareness for friction to cover
   `force_decomposition` + perp force sum.

Re-run tests after each step. Iterate until all NEW tests green and
characterization test still green.

#### §4.3.3 Step 3 — REFACTOR + GUARDS

```bash
pytest -m "not live"            # baselines may shift for body-level fixtures (verify expected)
pytest tests/architecture/      # 60+ guards
pytest tests/physics/test_acceptance.py  # acceptance fixtures regression
ruff check && mypy prototype_v3/subject_modules/physics/domain/skill_rules.py
```

#### §4.3.4 Independent-agent post-impl review (PR-γ only)

PR-γ is non-trivial (refactor + signature change + multi-call-site
update). Run methodology lite per Sprint 3 pattern:

- Spawn independent reviewer agent with this plan section + diff
- Review checklist: tests-written-first? characterization coverage adequate? body-level-F regression possible? sign-convention coupling untouched?
- Log findings in `reviews/findings/2026-05-XX-pr-gamma-review.md`

### §4.4 Risks

| Risk | Likelihood | Impact | Mitigation |
|---|:---:|:---:|---|
| Existing fixtures rely on body-level F (active throughout) — refactor breaks them | Medium | High | Backward compat: if F<i> appears in ALL segments' `known`/`goals`, behaviour unchanged. Verify against `_UNIQUE_CORES_BASELINE` (expected to be stable for body-level-F fixtures, shift only for new per-segment-F cases). |
| Subtle regressions in inclined-frame flow (uses seg_force_indices already) | Medium | Medium | Run inclined acceptance fixtures + sign-convention guards; PR-A6 tests must stay green. |
| Sign-convention coupling — F removed mid-segment changes friction direction | Low | Medium | Friction rules already segment-aware via tags (`moving_right`/`moving_left`); no coupling. |

### §4.5 Acceptance criteria + self-review

**Acceptance criteria:**
- [ ] Characterization test (body-level-F throughout) green pre- AND post-refactor
- [ ] F1 inactive in segment 1→2 emits NO `force_decomposition` for that segment
- [ ] F1 inactive in segment 1→2 emits NO `fy1` requirement in `flat_fy_force_sum`
- [ ] Block-on-floor d2 (μ) + d3 (F) both reach `ready`
- [ ] All inclined acceptance fixtures green (no regression on PR-A6 sign tests)

**Self-review** (6 items — extra for refactor):
- [ ] Tests written BEFORE refactor (characterization first, then behavior)
- [ ] All call sites of `_extract_force_indices` audited + updated
- [ ] `pytest -m "not live"` + `ruff` + `mypy skill_rules.py` clean
- [ ] Architecture guards green
- [ ] Commit message cites PR-γ + anchor + WHY (per §2.5)
- [ ] Independent-agent post-impl review run + findings file in `reviews/findings/`

### §4.6 Effort: 2-3h implementation + ~30min independent-agent review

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

### §5.2 TDD-ordered execution

> Apply §2.5 ritual. Steps below specialize it for PR-β.

#### §5.2.0 Step 0 — Pre-flight verification (DISCOVERY)

Verify the actual per-force work quantity name in the library. Likely
candidates: `W_F<i>`, `WF<i>`, `W_external_<i>`. Grep:

```bash
grep -rn 'produces.*"W_F\|"WF\|"W_external_' prototype_v3/subject_modules/physics/domain/
```

Anchors to re-read (§2.5 step 1 — anchors):
- `ARCHITECTURE.md §"structural_laws.py"`
- `ARCHITECTURE.md §"work_per_force_rules"` (or equivalent)
- `skill_rules.py:~410` — current call site of `structural_segment_composition_rules`

PR-β depends on PR-γ being merged first (W_F<i> = 0 auto-derivable in
inactive segments). Confirm PR-γ commit is in `git log` before
starting PR-β.

#### §5.2.1 Step 1 — RED: failing test first

Add to `tests/physics/test_additive_quantities.py` (PR-α file, extend):

```python
def test_w_f1_multi_segment_composition_with_inactive_segments():
    """Pin: W_F1|p_a|p_c = W_F1|p_a|p_b + W_F1|p_b|p_c, when F1 is
    inactive in segment p_b|p_c.

    Pre-PR-β: structural_segment_composition_rules does not emit
    composition for W_F1 (per-force, exercise-dependent name not in
    static ADDITIVE_SEGMENT_NAMES).
    Post-PR-β: emitted dynamically via additive_names parameter.

    Pre-condition: PR-γ merged (W_F1 in inactive segment auto-derives to 0).
    """
    from prototype_v3.subject_modules.physics.domain.skill_rules import (
        _build_segment_composition_rules,  # or whatever the call-site wrapper is
    )
    # build a 3-phase fixture with F1 in segment 0→1 only
    rules = _build_segment_composition_rules(
        phase_ids=("start_0", "stop_1", "stop_2"),
        body=1,
        body_force_indices=frozenset({1}),
        segment_rule_families={},
    )
    composition_targets = {r.produces for r in rules}
    assert "W_F1|start_0|stop_2|b1" in composition_targets


def test_structural_composition_default_uses_module_constant():
    """Backward-compat: callers passing additive_names=None get
    ADDITIVE_SEGMENT_NAMES behaviour unchanged.
    """
    ...
```

Run → both fail. Confirm failure mode is assertion (test discovered the
call signature correctly) not import error.

#### §5.2.2 Step 2 — GREEN: refactor signature + inject per-force

**(a)** `prototype_v3/subject_modules/physics/domain/structural_laws.py`:

```python
def structural_segment_composition_rules(
    phase_ids: tuple[str, ...],
    body: int,
    segment_rule_families: Mapping[tuple[str, str], set[str]],
    additive_names: tuple[str, ...] | None = None,  # NEW (PR-β)
) -> tuple[RuleVariant, ...]:
    names = additive_names if additive_names is not None else ADDITIVE_SEGMENT_NAMES
    # ... rest unchanged, replace ADDITIVE_SEGMENT_NAMES with `names`
```

**(b)** `prototype_v3/subject_modules/physics/domain/skill_rules.py` call
site (around line 410):

```python
additive_names = list(ADDITIVE_SEGMENT_NAMES)
for i in sorted(body_force_indices):
    additive_names.append(f"W_F{i}")  # or actual name confirmed in Step 0
rules.extend(
    structural_segment_composition_rules(
        tuple(phase_ids),
        body,
        segment_rule_families,
        additive_names=tuple(additive_names),
    )
)
```

Re-run tests: pass.

#### §5.2.3 Step 3 — REFACTOR + GUARDS

```bash
pytest -m "not live"
pytest tests/architecture/
ruff check && mypy prototype_v3/subject_modules/physics/domain/structural_laws.py
```

Verify PR-α regression: block-on-floor d4 (W_friction total) still
solvable after PR-β baseline shifts.

### §5.3 Risks

| Risk | Likelihood | Impact | Mitigation |
|---|:---:|:---:|---|
| Baseline shift (more cores from per-force composition) | Medium | Medium | Update + document |
| W_F<i> in inactive segment unreachable WITHOUT PR-γ | Medium | Medium | Ship after PR-γ as plan recommends; if shipped before, requires user workaround `W_F<i>|<inactive>|b1: 0` |
| Refactor breaks existing test_structural_laws callers | Low | Low | `additive_names=None` default = backward compat |

### §5.4 Acceptance criteria + self-review

**Pre-condition:** PR-γ merged (verify in `git log`).

**Acceptance criteria:**
- [ ] `structural_segment_composition_rules` accepts optional `additive_names` parameter; default preserves backward-compat
- [ ] `skill_rules.py` call site injects per-force `W_F<i>` from `body_force_indices`
- [ ] `W_F1|start_0|stop_2|b1` composable when F1 in segment 0→1 only (W_F1=0 auto in inactive, post-PR-γ)
- [ ] Block-on-floor d4 (W_friction total) still `ready` (PR-α regression check)

**Self-review** (5 items):
- [ ] Tests written BEFORE implementation
- [ ] `pytest -m "not live"` + `ruff` + `mypy` clean
- [ ] Architecture guards green
- [ ] Commit message cites PR-β + anchor + WHY (per §2.5); document confirmed quantity name
- [ ] Baselines updated explicitly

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

Apply §2.5 ritual fully per PR. Skip post-v3.0 process compression:
milestone forms, phase retrospectives, peer-review checklist (no peer in
solo+AI setup).

Per impl-instr §4 rule 1 («Ένας PR = ένας λόγος ύπαρξης»): no stacked
branches. Order is α → γ → β with explicit merges between.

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

Apply §2.5 ritual to PR-α, starting with **§3.2.0 Step 0 (pre-flight grep)**.

**Order of first session**:

1. **Step 0** (§3.2.0): grep the 7 candidate names — record confirmed
   subset. Re-read the 3 ARCHITECTURE.md anchors (§"structural_laws.py",
   §"Cross-segment shared-quantity linking", `policies.py`).
2. **Step 1 RED** (§3.2.1): write `tests/physics/test_additive_quantities.py`
   with 2 tests using the confirmed subset from Step 0. Run → both fail
   on assertion (not import).
3. **Step 2 GREEN** (§3.2.2): edit `policies.py`. Re-run → both pass.
4. **Step 3 REFACTOR** (§3.2.3): full suite + 60+ guards + ruff. Update
   `_UNIQUE_CORES_BASELINE` for shifted fixtures + document each in
   commit body.
5. **Self-review** (§3.4): run the §3.4 checklist; verify «tests written
   BEFORE implementation» via `git log` of test file vs `policies.py`.
6. **Commit + push** per §2.5 (cite PR-α + anchor + 1-2 sentence WHY).
7. Append surprises to `lessons-learned.md` if any.

Then move to PR-γ (much larger — apply §4 ritual including independent-
agent review at §4.3.4).

---

## §10. Cross-references

- **Methodology source** (NEW 2026-05-10): `docs/implementation/implementation-instructions.md`
  — §2 (sacred order), §4 (daily discipline), §5 (review cadence), §6.1 (PR template)
- **TDD memory**: `~/.claude/projects/.../memory/feedback_tdd.md` —
  user feedback 2026-05-10 «τεστ πρώτα, μετά κώδικας»
- **Master plan**: `findings/2026-05-04-findings-plus-bfs-implementation-plan.md`
  (v3.0 baseline; α/β/γ extends rule library beyond original v3.0 scope)
- **Sprint 4 plan**: `findings/2026-05-08-sprint4-execution-plan.md`
  (precedent for similar multi-PR plans)
- **Sprint 3 methodology**: `findings/2026-05-08-sprint3-methodology.md`
  (lite review pattern carried over for PR-γ)
- **Lessons learned log**: `reviews/lessons-learned.md` —
  append destination per §2.5 (and impl-instr §5.5)
- **Live testing findings**: `live-testing-findings.md` (LT-1, LT-3
  documented; LT-4, LT-5 to be added in this work)
- **PR-DAG-1 spec** (matcher contract): master plan §14 — defines the
  data shape α/β/γ produce data for
- **Architecture**: `ARCHITECTURE.md` §"structural_laws.py" + §"PathDAG"
  + §"Cross-segment shared-quantity linking" + §"skill_rules.py — IBD-2 segment dispatch"

---

*End of rule-library completeness plan.*
