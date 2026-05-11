---
date: 2026-05-11
reviewer: independent agent (general-purpose, Claude Opus)
scope: PR-γ — segment-aware _dispatch_flat_segment (post-impl review)
verdict: conditional pass
pr_branch_head_at_review: pre-commit (skill_rules.py + test_skill_rules_force_indices.py uncommitted)
plan_section: findings/2026-05-10-rule-library-completeness-plan.md §4
---

# PR-γ Independent Post-Implementation Review

## §1. Verdict summary

The behavioural fix is correct, minimal, and TDD-ordered (test file mtime
05:19 vs `skill_rules.py` mtime 05:32 — 13 min apart, test-first
verified). The implementer took a simpler-than-spec path — rename +
arg-swap in `_dispatch_flat_segment` instead of refactoring
`_extract_force_indices` return type — and it is sufficient because
`seg_force_indices` was already computed at `skill_rules.py:435` and
consumed by the inclined dispatcher pre-PR-γ. **Conditional pass** —
4 findings require disposition before final ship.

## §2. Per-item verdicts

1. **TDD ordering**: PASS — mtime confirms test-first (05:19 → 05:32).
2. **Characterization coverage**: PASS — F1-in-both-segments fixture
   locks the body-level path. `_extract_force_indices` has zero
   production callers post-PR-γ; only 7 unit-test invocations remain.
3. **Sign-convention coupling**: PASS — PR-A6 inclined tests untouched.
   Inclined dispatcher consumed `seg_force_indices` pre-PR-γ already.
4. **All callers audited**: PASS — production calls of
   `_extract_force_indices` = 0 (was 1, removed). `_segment_force_indices`
   call at line 435 is pre-existing. `interaction_rules.py` has its own
   per-segment-correct `_segment_force_indices_internal`.
5. **Composite-system impact**: PASS — `composite_system_newton_rules`
   uses its own internal helper, per-segment-correct by construction.
6. **Architecture invariants**: NOT RUN by reviewer (per instructions).
   Static check: zero matches for affected symbols in `tests/architecture/`.
7. **Body-level helper retention**: PASS — kept for test compat. Correct
   decision; only unit tests still exercise it.
8. **Plan deviation**: PASS (favourable) — simpler approach genuinely
   sufficient. Spec-prescribed dict-refactor would have forced ~7 test
   rewrites unnecessarily.

## §3. Findings

### Finding 1 — Doc drift in ARCHITECTURE.md (HIGH severity)

**Where**: `prototype_v3/docs/ARCHITECTURE.md` lines 1363 + 1387.

**What**: Both lines still assert that `collinear_force_sum_rules`
consumes the body-level set via `_extract_force_indices`. Both
statements are now FALSE.

**Why it matters**: Next implementer / matcher author will be misled by
spec that contradicts code.

**Fix**: update both paragraphs to reference `_segment_force_indices`
for flat-frame consumers. ~5 line edit.

### Finding 2 — Plan acceptance criterion not pinned (MEDIUM)

**Where**: plan §4.5 acceptance criterion «Block-on-floor d2 (μ) + d3
(F) both reach `ready`».

**What**: The new test file inspects rule-library emission only, not
BFS reachability for the originating LT-4 fixture.

**Why it matters**: Bug-motivating scenario is not pinned. A future
regression could re-introduce the symptom without breaking unit tests.

**Fix**: add a BFS-reachability integration test that loads the
block-on-floor LT-4 fixture and asserts d2/d3 reach `ready`.

### Finding 3 — Potential BFS gap surfaced (MEDIUM)

**Where**: `dynamics_laws.py:414` — `collinear_force_sum_rules` returns
`()` when `force_indices` is empty AND `has_friction=False`.

**What**: Post-PR-γ, a flat segment with no forces and no friction has
no producer for `fnx|<seg>|b<n>`. New test fixture
`_flat_three_phase_F1_only_in_first_segment` triggers this in segment
p1→p2. BFS goals depending on `fnx` for that segment may not reach.

**Why it matters**: New unit tests pass (they check emission, not
reachability), but the rule-library hole is real.

**Fix candidates**:
- Add a K0-no-friction `fnx = 0` zero-arg rule (a clean structural
  identity for "no horizontal forces").
- Or: route via `flat.fy_force_sum` always-emitting K=0 case + ensure
  newton_x always emits.
- Investigate scope: is there ALREADY a fallback? grep for newton_x
  emission when forces empty.

### Finding 4 — `_extract_force_indices` becomes prod-dead (LOW)

**Where**: `skill_rules.py:133`.

**What**: After PR-γ, `_extract_force_indices` has zero production
callers; only unit tests exercise it.

**Why it matters**: Dead code. Either retire or document the retention.

**Fix candidates**: delete + retire its 7 unit tests, OR add a comment
annotation explaining it's preserved for API parity but no longer used
in dispatch.

## §4. Recommended follow-ups (in priority order)

1. **MUST (in PR-γ before push)**: update `ARCHITECTURE.md` §1363 +
   §1387 per Finding 1. Stale spec causes future drift.
2. **SHOULD (in PR-γ or immediate follow-up)**: add block-on-floor
   d2/d3 BFS reachability test per Finding 2.
3. **SHOULD (investigate, decide later)**: Finding 3 — does empty-
   segment `fnx = 0` need explicit emission? May not need fix if
   newton_x or some other path covers it.
4. **MAY (PR-γ optional cleanup)**: Finding 4 — annotate
   `_extract_force_indices` or retire it.
5. **MAY (history hygiene)**: refresh `pr-details.md:437,700-710`
   historical references to clarify they describe PR-12-era behaviour.

## §5. Notes

The reviewer could not Write its own findings file due to a tool
restriction. This file was persisted by the implementer (Claude in main
context) verbatim from the reviewer's final message.
