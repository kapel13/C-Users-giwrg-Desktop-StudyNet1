# Reviews — prototype_v3 implementation log

Permanent log of every review event during the v3.0 build, **calibrated for a single-engineer + AI assistant setup**.

## Why this directory exists

1. **Single source of truth** — όλα τα reviews σε ένα μέρος, διαθέσιμα σε `git log` + grep.
2. **Process contract** — αν ένα milestone αρχείο μένει `status: pending` όταν ξεκινάει η επόμενη φάση, αυτό είναι process violation που εντοπίζεται με `grep -L "status: complete" milestones/*.md`.
3. **Lessons accumulate** — ο επόμενος implementer (recognizer/matcher cycle, v3.x) μπορεί να μάθει από τα στραβά του v3.0 χωρίς να μας ρωτήσει.
4. **Calibration data** — actual LOC vs estimated, actual duration vs estimated. Επόμενες ομάδες μπαίνουν με data.

## Review cadence — single engineer + AI

| Review type | Συχνότητα | Διάρκεια | Πού γράφεται |
|---|---|---|---|
| **Per-PR review** | Κάθε PR (~26 total) | 10–30 min | GitHub PR description |
| **Milestone gate** | M1–M7 (7×) | 30–60 min | `milestones/M<N>-<name>.md` |
| **Phase retro** | **3× μόνο**: Phase 1, Phase 2, Phase 6 | 1 hour | `retrospectives/phase-<N>-<name>.md` |
| **Architecture spot-check** | Ad-hoc (~5 expected) | 30–90 min | `spot-checks/YYYY-MM-DD-<topic>.md` |
| **Lessons learned** | Append as you go | < 5 min/entry | `lessons-learned.md` |

**Total review overhead: ~12 hours** σε 12–16 weeks (~2.5% του project time).

### Φάσεις χωρίς retro (Phase 0, 3, 4, 5)

Δεν έχουν δικό τους retro. Παρατηρήσεις από αυτές τις φάσεις γράφονται στο **milestone gate notes** του αντίστοιχου M (M4 για Phase 3, M5 για Phase 4, M6 για Phase 5). Η Phase 0 (PR-00 scaffolding, half day) δεν χρειάζεται retro καθόλου — αν κάτι αξίζει, append στο `lessons-learned.md`.

### Δεν έχουμε weekly check-ins

Single engineer που δουλεύει solo δεν χρειάζεται structured Monday meeting. Blockers εμφανίζονται φυσικά στο chat. Όταν συμβαίνει κάτι μη-τετριμμένο → `lessons-learned.md` με ημερομηνία.

## Directory structure

```
reviews/
├── README.md                    ← this file
├── milestones/                  ← M1–M7 milestone gate reviews (pre-created stubs)
│   ├── M1-solver-alive.md
│   ├── M2-single-body-acceptance.md
│   ├── M3-inclined-energy.md
│   ├── M4-live-ingestion.md
│   ├── M5-multi-body.md
│   ├── M6-architecture-invariants.md
│   └── M7-acceptance-complete.md
├── retrospectives/              ← 3 retros only (Phase 1, 2, 6)
│   ├── phase-1-foundation.md
│   ├── phase-2-physics-domain.md
│   └── phase-6-acceptance.md
├── spot-checks/                 ← ad-hoc (`YYYY-MM-DD-<topic>.md`)
└── lessons-learned.md           ← rolling append-only log
```

## File status convention

Every review file starts with frontmatter:

```yaml
---
status: pending          # pending → in_progress → complete
date: YYYY-MM-DD         # filled when work begins
reviewers: [name1]       # για single-engineer setup: [self + claude]
outcome: TBD             # TBD → pass | conditional_pass | fail
---
```

`status: pending` files είναι scaffolds — τα γεμίζεις καθώς δουλεύεις. CI **δεν** τα ελέγχει — είναι social contract, όχι enforced invariant. Αν παραλείψεις milestone review, εμφανίζεται ως `status: pending` στο `git log` και είναι ξεκάθαρο handover failure.

## Workflow per review type

### Per-PR review (στο GitHub PR description, ΟΧΙ εδώ)
1. Ανοίγεις PR με template από `implementation-instructions.md §6.1`
2. Self-checklist + AI assistant review
3. Address comments → merge

### Milestone gate review
1. Όταν τελευταίο PR της φάσης merge-άρεται, άνοιξε `milestones/M<N>-*.md`
2. `status: pending` → `status: in_progress`, βάλε `date: YYYY-MM-DD`
3. Τρέξε όλα τα pass criteria, τίκαρε
4. Συμπλήρωσε health checks + plan feasibility re-check
5. Outcome: pass / conditional_pass / fail
6. `status: complete`, commit (μήνυμα: `M<N>: <outcome>`)

### Phase retrospective (μόνο για Phase 1, 2, 6)
1. Αμέσως μετά το αντίστοιχο milestone gate (M1, M3, M7)
2. Γέμισε LOC table, what went well, what slowed us down
3. Calibration verdict — αν ratio > 1.3× consistently, scale future estimates
4. Append crystallized insights στο `lessons-learned.md`

### Architecture spot-check
1. Όταν red flag (από `implementation-instructions.md §7`) → δημιούργησε `spot-checks/YYYY-MM-DD-<topic>.md`
2. Τεκμηρίωσε: trigger, ARCHITECTURE.md ασάφεια, decision, follow-up actions
3. Αν προκύπτει ARCHITECTURE.md update → ξεχωριστό commit στον spec

### Lessons learned (append as you go)
1. Όταν κάτι μη-τετριμμένο surface-άρει — μέσα σε λεπτά
2. 1–3 sentences, με PR/file/section reference
3. Tag με category: `[spec]`, `[tooling]`, `[testing]`, `[llm]`, `[physics]`, `[process]`, `[performance]`

## Quick commands

```bash
# Find any milestone never reviewed
grep -L "status: complete" prototype_v3/implementation/reviews/milestones/*.md

# Find all "what slowed us down" entries
grep -A 5 "What slowed us down" prototype_v3/implementation/reviews/retrospectives/*.md

# All spot-checks for a given month
ls prototype_v3/implementation/reviews/spot-checks/2026-05-*.md 2>/dev/null

# Latest lessons learned
tail -30 prototype_v3/implementation/reviews/lessons-learned.md
```

## What does NOT go here

- **PR-level review comments** — στο GitHub PR thread.
- **Code itself** — never copy code into review files. Cite by file:line + PR number.
- **Architecture decisions** — στο `ARCHITECTURE.md` (με §IBD/RQ/OD/OQ codes). Reviews *τριγγάρουν* αποφάσεις, αλλά οι αποφάσεις land στο spec.
- **Personal scratch notes** — αλλού.
