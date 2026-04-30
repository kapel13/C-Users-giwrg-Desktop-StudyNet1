# Reviews — prototype_v3 implementation log

Permanent log of every review event during the v3.0 build. **Every review goes in here.** No reviews in chat, no reviews in commit messages, no reviews in random Notion pages.

## Why this directory exists

1. **Single source of truth** — όλα τα reviews σε ένα μέρος, διαθέσιμα σε `git log` + grep.
2. **Process contract** — αν ένα milestone αρχείο μένει ANEMPTY όταν ξεκινάει η επόμενη φάση, αυτό είναι process violation που εντοπίζεται με `grep -L "Outcome: " milestones/*.md`.
3. **Lessons accumulate** — ο επόμενος implementer (recognizer/matcher cycle, v3.x) μπορεί να μάθει από τα στραβά του v3.0 χωρίς να μας ρωτήσει.
4. **Calibration data** — actual LOC vs estimated, actual duration vs estimated, ποιες decisions εξετάσαμε vs ποιες χάσαμε. Επόμενες ομάδες μπαίνουν με data.

## Directory structure

```
reviews/
├── README.md                    ← this file
├── milestones/                  ← M1–M7 milestone gate reviews
│   ├── M1-solver-alive.md
│   ├── M2-single-body-acceptance.md
│   ├── M3-inclined-energy.md
│   ├── M4-live-ingestion.md
│   ├── M5-multi-body.md
│   ├── M6-architecture-invariants.md
│   └── M7-acceptance-complete.md
├── retrospectives/              ← End-of-phase retros (Phase 0–6)
│   ├── phase-0-scaffolding.md
│   ├── phase-1-foundation.md
│   ├── phase-2-physics-domain.md
│   ├── phase-3-ingestion.md
│   ├── phase-4-application.md
│   ├── phase-5-bootstrap-ci.md
│   └── phase-6-acceptance.md
├── weekly/                      ← Monday status checks (week-NN.md)
│   └── (filled as weeks happen)
├── spot-checks/                 ← Ad-hoc architecture spot-checks
│   └── (filled when red flags trigger; naming: YYYY-MM-DD-topic.md)
└── lessons-learned.md           ← Rolling log of crystallized insights
```

## Workflow — when to write what

| Review type | When | Where to write | Template source |
|---|---|---|---|
| **Per-PR review** | At PR open + at PR review | GitHub PR description (NOT in this dir) | `implementation-instructions.md §6.1` |
| **Milestone gate** | When the last PR of a phase merges | `milestones/M<N>-<name>.md` | `implementation-instructions.md §6.2` |
| **Phase retrospective** | Right after milestone gate review | `retrospectives/phase-<N>-<name>.md` | `implementation-instructions.md §6.3` |
| **Weekly check-in** | Every Monday morning | `weekly/week-<NN>.md` (new file each week) | `implementation-instructions.md §6.4` |
| **Architecture spot-check** | When red flag triggers | `spot-checks/YYYY-MM-DD-<topic>.md` | (free-form, see existing spot-checks for shape) |
| **Lessons learned** | Every time something non-obvious surfaces | Append to `lessons-learned.md` | Free-form, one bullet per insight |

## File status convention

Every review file starts with frontmatter:

```yaml
---
status: pending          # pending → in_progress → complete
date: YYYY-MM-DD         # filled when work begins
reviewers: [name1, name2]
outcome: TBD             # TBD → pass | conditional_pass | fail
---
```

`status: pending` files are scaffolds, kept under git so the structure is enforced. The implementer fills them in as work happens. CI does **not** check these — it's social contract, not enforced invariant. If someone skips a milestone review, that shows up as `status: pending` in `git log` and is a clear handover failure to address in the next phase retro.

## Quick commands

```bash
# Find any milestone never reviewed
grep -L "status: complete" prototype_v3/implementation/reviews/milestones/*.md

# Find all "what slowed us down" entries across retros
grep -A 5 "What slowed us down" prototype_v3/implementation/reviews/retrospectives/*.md

# All spot-checks for a given month
ls prototype_v3/implementation/reviews/spot-checks/2026-05-*.md

# Latest lessons learned
tail -20 prototype_v3/implementation/reviews/lessons-learned.md
```

## What does NOT go here

- **PR-level review comments** — those live in GitHub PR threads. This dir is for **aggregated** reviews above PR level.
- **Code itself** — never copy code into review files. Cite by file:line and PR number.
- **Architecture decisions** — those go into `ARCHITECTURE.md` (with §IBD/RQ/OD/OQ codes). Reviews can *trigger* decisions, but the decisions land in the spec, not in the review file.
- **Personal notes** — keep your scratch notes elsewhere. This dir is shared project history.
