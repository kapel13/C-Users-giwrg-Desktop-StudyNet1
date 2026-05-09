---
status: complete (light retroactive fill — PR-C3 2026-05-09)
date: 2026-05-09 (effective close at PR-C3)
duration_actual: ~3-5 days hands-on, spread across 2 weeks calendar (Sprint 4)
duration_estimated: 1 week
prs_included: PR-24, PR-25a, + Sprint 4 follow-ups (PR-UI-1, PR-C1, PR-C2, PR-C3, 0.E)
milestones_closed: M7
---

# Phase 6 retrospective — Acceptance & polish (FINAL PHASE)

> Template source: `implementation-instructions.md §6.3`
>
> **Final retrospective for v3.0.** Output of this retro is the handover document for v3.x recognizer/matcher cycle.
>
> **Note:** Phase 3 (Ingestion), Phase 4 (Application), Phase 5 (Bootstrap/CI) had no dedicated retros — their notes live in M4/M5/M6 milestone files and `lessons-learned.md`. Reference those when filling «What slowed us down throughout the entire build».

## What went well throughout the entire build

- **Solo+AI workflow scaled cleanly through 16+ PRs**. No process
  ceremony cost; per-PR commit messages + plan-deviations.md +
  lessons-learned.md collectively did the work of formal milestone reviews.
- **Methodology lite (post-Sprint-3)** — independent-agent
  post-implementation reviews caught 2 critical bugs (PR-DAG-1
  `min`→`max` layer semantic, PR-BFS-1 Phase 0 prediction divergence)
  that user/implementer would have shipped without it. Replicated for
  PR-UI-1 + PR-C1 with similar success. Pattern proven, kept for v3.x.
- **Architecture invariants caught real drift early**: 60 guards by
  ship close, mostly added in response to specific bugs (PR-A6
  non-degenerate-angle tests, PR-DAG-1 backward-compat properties,
  PR-BFS-1 unique_cores baseline). Each guard has a story.
- **Live testing revealed real gaps that synthetic fixtures didn't**:
  LT-1 (helicopter, vertical motion with non-gravity force) + LT-3
  (cliff projectile asymmetric multi-segment delta) both surfaced from
  user-supplied real-world exercises during PR-DAG-1/PR-C1 visual tests.
  These are now v3.x scope but would have been invisible from
  curated-fixture-only testing.
- **0.E ablation gave clear cost-decision data** — Opus retained based on
  empirical evidence (Sonnet 8% cheaper but regresses 2 critical
  categories; Haiku 74% cheaper but catastrophic on multi_segment_friction).
  $1 spent for confidence in a decision that would have had years of
  cost impact.

## What slowed us down throughout the entire build

- **Sign-convention bug latency** (PR-09 → PR-A6 = ~2 weeks). Lesson:
  non-degenerate-angle tests at PR-merge time, not retroactively.
- **JSON paste from markdown rendering** — control characters injected
  by browser broke Streamlit text_area paste in 2 visual tests. Fix
  was tooling (PowerShell `Get-Content -Raw -Encoding UTF8 |
  Set-Clipboard`), not code.
- **Pricing constants drift** (LT-2): ARCH-documented Opus pricing went
  3× stale between 2026-04 spec write and 2026-05-08 verification.
  Added quarterly-verification cadence to methodology doc.
- **Process drift** (M2-M7 milestones never formally filled at
  ship-time): caught by finding 3.7. PR-C3 light retroactive fill
  closed the doc gap; the substance lived in plan-deviations.md +
  per-PR commit messages.

## LOC vs estimate (final phase)

| PR | Estimated | Actual | Ratio |
|---|---|---|---|
| PR-24 | 3500 |  |  |
| PR-25a | 200 |  |  |

## Cumulative LOC actuals — full v3.0

- shared_kernel/: TBD
- path_discovery/: TBD
- llm_core/: TBD
- physics/domain/: TBD
- physics/ingestion/: TBD
- bootstrap/ + interfaces/: TBD
- tests/: TBD
- families.md: ~200 (skeleton)
- **Total**: TBD

## Cumulative project duration

- Estimated: 12–16 weeks
- Actual: TBD weeks
- Δ: TBD

## Final cost summary

- Total live LLM API spend: TBD
- Cost per acceptance fixture (median): TBD
- Cost per cached-mode test run: $0 (no API)

## Spec drift discovered (full project)

- **OD-2 sign asymmetry** (PR-A6): two decomposition families used
  oppositely-signed conventions; spec text contradicted itself.
- **OD-4 generic CorrectionStore split** (PR-C2 / Decision 0.D): planned
  abstraction never materialized — wrapper was always standalone.
- **R9 schema-size cap** (PR-C2): OpenAI-specific; moot post-Anthropic-
  first switch in PR-04.
- **Anthropic Opus pricing** (LT-2): drifted 3× between 2026-04 ARCH
  documentation and 2026-05-08 empirical verification.
- **`families.md` orphan list** (PR-C3): 11 active entries never emitted
  by acceptance fixtures; tagged `reserved-for-v3.x` to silence the
  CI warning.

## Final risk register

**Risks closed during build**:
- R3 (multi-body deadlock) — closed PR-11 + PR-20
- R7 (incline sign) — fully closed PR-A6 (was partial at PR-09)
- R9 (Pydantic schema bloat) — became moot post-PR-04 (Anthropic tool-use)
- 2.1, 2.2 (BFS saturation) — closed PR-BFS-1 (A′ at-finalization dedup)

**Risks active for v3.x (carried forward)**:
- LT-1 (vertical motion non-gravity force) — rule library gap, requires
  `kinematics.vertical_const_accel` family OR preloader decoupling
- LT-3 (cliff projectile delta) — TBD root cause investigation
- Future fixture spec revisions (encounter_simple `relations` field)
- Per-fixture-difficulty model routing (Haiku-for-simple + Opus-for-
  complex) — gated on a difficulty classifier

**Risks added during build that are now retired**:
- 0.E (model ablation) — REJECTED switch, Opus retained as default

## Lessons that should pin to v3.x cycle

(See `lessons-learned.md` for the canonical list. Highlights:)
- Independent-agent post-implementation review pattern (Sprint 3 onwards)
- Live testing log (`live-testing-findings.md`) for runtime gaps that
  synthetic fixtures don't expose
- Quarterly pricing-constant verification cadence (LT-2 follow-up)
- Non-degenerate-angle tests for any sign-convention-sensitive family
- «If it looks like a missing rule, grep harder before proposing a
  long-term fix» (LT-3 lesson — initial diagnosis was wrong, user's
  sharp review caught it before a long-term fix shipped)

## Handover to v3.x recognizer/matcher cycle

- [ ] PR-25b scope clear (Greek content + curriculum mapping)
- [ ] `lessons-learned.md` is comprehensive (not crammed into final week)
- [ ] No teacher-side rework needed
- [ ] All forward-compat items in `ARCHITECTURE.md §"Teacher → Matcher Contract"` confirmed working as designed
- [ ] First v3.x design exercise scoped: 1-page recognizer contract sketch + «common ~20 textbook shortcuts» first cut

## Process improvements for v3.x

1. **Keep the methodology lite + post-impl review pattern**. Proven on
   PR-DAG-1, PR-BFS-1, PR-UI-1, PR-C1. Catches what self-review misses.
2. **Live-testing-findings.md as a first-class doc**, parallel to
   reviews/findings/. Real-world exercises surface gaps that
   acceptance-fixture-only testing doesn't.
3. **Pricing constants on a quarterly-verify schedule** (LT-2 fix).
4. **Per-PR commit messages as the primary documentation channel**.
   Milestone forms + retrospectives proved less useful than dense commit
   messages + plan-deviations.md cross-links. Continue this in v3.x —
   formal retros only when a phase has surprising structural learnings
   to pin (Phase-2 sign-convention is the only example so far).
5. **Independent-agent reviews scale**: ~5 min per non-trivial PR, $0
   marginal cost on cached prompts, real bug catches. Make this default
   for v3.x recognizer/matcher cycle work.
