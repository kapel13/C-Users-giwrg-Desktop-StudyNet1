---
status: decision
date: 2026-05-05
decided: 2026-05-06
audited: 2026-05-06 (full callers + docs + tests survey — see §6)
decision: Option (b) — delete the generic `llm_core/correction_store.py`; physics-specific
          implementation stays as the only correction store in v3.0; generic abstraction
          deferred to v3.x when a second subject demands it.
reviewers: [user, claude-opus-4-7]
trigger: post-implementation review finding 3.4 (`llm_core/correction_store.py` is dead code);
         finding 8.2 (`migration-and-risks.md:79` echoes the same false delegation claim).
unblocks:
  - PR-C2 (Sprint 4 of unified implementation plan) — dead code + spec drift cleanup
risk_class: very_low (audited — zero production callers; one test file deleted; four docs
            amended)
---

# Generic `CorrectionStore` disposition — Decision 0.D spot-check

## §1. Problem statement

The post-implementation review surfaced two related defects on the same code surface:

- **Finding 3.4** — `prototype_v3/llm_core/correction_store.py` (the generic
  `CorrectionStore` class) is imported nowhere except its own re-export
  in `llm_core/__init__.py:30` and its dedicated test file
  `tests/llm_core/test_correction_store.py`. The physics-specific
  `subject_modules/physics/ingestion/correction_store.py` (`PhysicsCorrectionStore`)
  does NOT delegate to it — it is a full standalone reimplementation.
- **Finding 8.2** — Multiple docs (`migration-and-risks.md:79,125`,
  `pr-details.md:1354,1375`, `ARCHITECTURE.md` §"correction_store.py" + §OD-4,
  the physics module's own docstring at `correction_store.py:2`) all repeat
  the same false claim: «the physics wrapper wraps / delegates to the generic
  `llm_core.correction_store`». Direct code reading proves this is untrue.

The defect is **architectural drift in design**: the spec planned a clean separation
(`llm_core` = subject-agnostic store, `physics/ingestion` = physics-specific key
shaping over the generic). PR-17 (which shipped the physics wrapper) silently
abandoned the delegation because the two APIs are **fundamentally incompatible**
(see §2). The generic class shipped anyway as scaffolding, and the docs were
never updated to reflect what actually got built.

## §2. Why the generic class was abandoned at implementation time — API incompatibility

### `llm_core/correction_store.py` — the generic class (47 lines)

```python
class CorrectionStore:
    def store(self, key: frozenset[str], wrong: str, correct: str) -> None
    def lookup(self, key: frozenset[str]) -> list[tuple[str, str]]
    def all_entries(self) -> list[tuple[frozenset[str], str, str]]
```

Stores opaque `(key, wrong: str, correct: str)` triples. No persistence, no
semantic awareness, no confidence math.

### `subject_modules/physics/ingestion/correction_store.py` — the physics class (519 lines)

```python
class PhysicsCorrectionStore:
    def build_lookup_key(self, exercise: ParsedExercise) -> frozenset[str]
    def query(self, exercise: ParsedExercise) -> list[CorrectionExample]
    def query_by_text(self, text: str, top_k=2) -> list[CorrectionExample]
    def harvest(self, statement, wrong, correct, *, reason, stage) -> None
```

Stores rich `CorrectionExample` dataclasses with 12 fields (id, statement,
wrong_output, correct_output, correction_reason, regime_tags, phase_counts,
phase_events, source, harvest_stage, confidence, harvested_at).

**Cannot be expressed via the generic store**:
- JSON-backed persistence with atomic `os.replace` write
- Reinforce / decay confidence math (`c ← 1 − 0.5·(1 − c)`, `× 0.5`)
- Capacity cap (500) + LRU eviction with manual-entry preservation
- Tags-only fallback query
- Jaccard-similarity-based `query_by_text` with `≥ 0.18` threshold
- Schema versioning for DF-3 migration cascade
- Auto-harvest with reason/stage tracking

The generic store's API can store strings; it cannot store any of the above
semantics. PR-17's author (correctly) chose to reimplement everything rather
than try to extend the generic class — but did so silently, leaving the spec
docs untouched.

## §3. Options

### Option (a) — wire the delegation post-hoc

Two sub-paths, both rejected:

**(a1)** Extend the generic class to be confidence-aware (add `CorrectionExample`,
JSON persistence, eviction, schema versioning, etc.):
- Defeats the «subject-agnostic» raison d'être of the generic class.
- All the new infrastructure is subject-irrelevant in principle but YAGNI: there
  is no second consumer to justify the abstraction overhead.
- Effort: ~400-500 LOC + tests + spec rewrite. Net negative ROI.

**(a2)** Make `PhysicsCorrectionStore` use the generic as a thin pass-through
backing (e.g. `generic.store(key, wrong=json.dumps(wrong_dict), correct=json.dumps(example))`):
- Pointless indirection. The generic adds zero value beyond a flat in-memory dict.
- Effort: ~50-100 LOC of glue + audit. Net negative ROI; codebase gets harder to
  reason about, not easier.

### Option (b) — delete the generic class (RECOMMENDED)

Remove the `CorrectionStore` class entirely. Keep `PhysicsCorrectionStore` as
the only correction store in v3.0. Amend the four docs that lie. Add a
plan-deviations entry that records the architectural decision and points to
v3.x re-introduction conditions.

**Pros**:
- Removes 47 lines of dead production code + 129 lines of dead test code = 176 LOC of removable noise.
- Eliminates 4 documentation lies that confuse new contributors.
- Clarifies that v3.0 is single-subject and infrastructure speculation is deferred.
- Future re-introduction (when a second subject lands) will be redesigned against
  REAL requirements from two consumers, not speculative ones from one.

**Cons**:
- Loses speculative scaffolding for v3.x (judged not valuable: incompatible API
  means it would need redesign anyway).
- Removes the `tests/llm_core/test_correction_store.py` file (13 tests, 129 lines)
  that test dead code — not a real loss because they protect nothing in production.

## §4. Decision: Option (b) — delete

**Rationale**:
1. **Zero production callers** (verified by grep — see §6).
2. **API incompatibility means no future re-use as-is**: even if v3.x adds math
   or chemistry, the current `CorrectionStore` API cannot store confidence,
   schema versions, or persistence metadata. It would need redesign. So keeping
   it «for v3.x reuse» is illusory.
3. **YAGNI**: v3.0 ships single-subject. Generic infrastructure for hypothetical
   second consumers is not justified.
4. **Fixes 4 doc lies in one move**: `ARCHITECTURE.md` §OD-4 + §"correction_store.py",
   `migration-and-risks.md`, `pr-details.md`, plus the physics module's own
   self-misdescription.
5. **No behavioural change for users**: `PhysicsCorrectionStore` already does
   ALL the real work today; deletion of the unused generic class is invisible
   from the ingestion pipeline's perspective.

## §5. Implementation work for PR-C2

### Code deletions

| Path | Lines | Action |
|---|---|---|
| `prototype_v3/llm_core/correction_store.py` | 47 | **Delete entire file** |
| `prototype_v3/llm_core/__init__.py:30` | 1 | Remove `from prototype_v3.llm_core.correction_store import CorrectionStore` |
| `prototype_v3/llm_core/__init__.py:35` | 1 | Remove `"CorrectionStore",` from `__all__` |
| `prototype_v3/tests/llm_core/test_correction_store.py` | 129 | **Delete entire file** (13 tests of dead code) |

### Code edits (docstrings + comments — not behavioural)

| Path | Line | Current text | New text |
|---|---|---|---|
| `subject_modules/physics/ingestion/correction_store.py` | 1-3 | «physics-specific wrapper over the generic `llm_core.correction_store`» | «physics-specific correction store with JSON persistence + auto-harvest hook (PR-17, standalone implementation per Decision 0.D)» |
| `subject_modules/physics/ingestion/correction_store.py` | 5-9 | «Per ARCHITECTURE.md §"correction_store.py"... §OD-4 (split policy: generic store stays in llm_core, physics-specific key construction lives here)» | «Per ARCHITECTURE.md §"correction_store.py"... §OD-4 (post-Decision-0.D: v3.0 ships physics-only; generic store deferred to v3.x)» |
| `subject_modules/physics/ingestion/__init__.py` | 31 | `llm_core.correction_store        (for few-shot corrections)` | (delete the line — the package no longer exists) |

### Spec edits in `docs/ARCHITECTURE.md`

| Line(s) | Current | New |
|---|---|---|
| 2955 | «Physics-specific wrapper over `llm_core/correction_store.py`...» | «Physics-specific correction store. Generic abstraction deferred to v3.x per Decision 0.D.» |
| 3626 | `"prototype_v3.llm_core.correction_store",` (in `LLM_CORE_MODULES` import-graph allowlist) | **delete** the entry |
| 3968-3984 (§OD-4 entire) | «Decision: Option (b) — split into a generic store in `llm_core/` and a physics-specific wrapper in `physics/ingestion/`» + 4-paragraph rationale presenting the generic class as foundation | Rewrite §OD-4: «**Original decision (PR-17 era)**: Option (b) split. **Revised decision (Decision 0.D, 2026-05-05)**: physics-specific implementation only in v3.0; generic abstraction proved an architectural mismatch (incompatible APIs) and is deferred to v3.x when a second subject's requirements can inform a real abstraction.» Keep the historical record visible. |

### Spec edits in `docs/implementation/migration-and-risks.md`

| Line | Current | New |
|---|---|---|
| 79 | `**Rewrite** (wraps generic `llm_core.correction_store`; ...)` | `**Rewrite** (physics-specific reimplementation; `corrections.json` starts empty)` |
| 125 | `wraps the generic `llm_core.correction_store`. Adds physics-specific lookup-key shaping...` | `physics-specific correction store with JSON persistence and auto-harvest hook. Lookup-key shaping (`(statement_normalized, regime_tags, phase_counts, phase_events)` per OD-4) and confidence math live entirely here.` |

### Spec edits in `docs/implementation/pr-details.md`

| Line | Current | New |
|---|---|---|
| 1354 | `**Goal**: ship the physics-specific wrapper over the generic `llm_core.correction_store`.` | `**Goal**: ship the physics-specific correction store (`PhysicsCorrectionStore`). Includes the `CorrectionExample` schema, `build_lookup_key`, `query`, `query_by_text`, and the `harvest` hook.` |
| 1375 | `calls `build_lookup_key` then `llm_core.correction_store.lookup(key)`.` | `calls `build_lookup_key` then walks the local `_entries` list for exact-key match.` |

### `plan-deviations.md` entry

```markdown
**Decision 0.D — Generic CorrectionStore deletion (closes findings 3.4 + 8.2)**
Date: <PR-C2 ship date>

The original ARCHITECTURE.md §OD-4 specified a split: generic
`llm_core/correction_store.py` for the in-memory key→pairs lookup, and a
physics-specific wrapper at `subject_modules/physics/ingestion/correction_store.py`
that delegated to it. PR-17 (which shipped the physics wrapper) abandoned the
delegation silently because the two APIs are incompatible: the generic class
stores opaque `(key, wrong: str, correct: str)` triples, while the physics
wrapper needs rich `CorrectionExample` dataclasses with confidence math, JSON
persistence, eviction logic, and schema versioning — none of which the generic
API can express.

The generic class shipped anyway as speculative v3.x scaffolding but acquired
zero production callers. Four documents (ARCHITECTURE.md §OD-4, migration-and-
risks.md:79,125, pr-details.md:1354,1375) repeated the false delegation claim.

Resolution per Decision 0.D spot-check (2026-05-05): delete the generic class
+ its re-export + its test file (177 LOC removed); rewrite the four docs to
reflect physics-only reality; preserve the architectural intent in §OD-4 as
historical record. v3.x re-introduction will be driven by real second-subject
requirements, not speculation.

Decision spot-check: reviews/spot-checks/2026-05-05-correction-store-disposition.md
(Option b — delete).
```

### Architecture guard verification

`tests/architecture/test_import_graph.py` Guard 2 (`llm_core` cannot import physics):
- Currently includes `prototype_v3.llm_core.correction_store` in `LLM_CORE_MODULES`
  allowlist (ARCHITECTURE.md:3626 spec text mirrors this).
- **After deletion**: remove this entry. Guard still applies to
  `llm_adapter.py` + `anthropic_adapter.py` + `openai_adapter.py` (the remaining
  llm_core modules).

## §6. Pre-PR audit results (2026-05-06)

### §6.1 — Production caller survey

Grep for `from prototype_v3.llm_core.correction_store` and
`from prototype_v3.llm_core import.*CorrectionStore`:

| Path | Caller type | Production? |
|---|---|---|
| `llm_core/__init__.py:30` | Re-export | No (just re-export) |
| `tests/llm_core/test_correction_store.py:15` | Direct import for tests | No (tests dead code) |
| `subject_modules/physics/ingestion/__init__.py:31` | Comment-only reference | No (string in docstring) |
| `subject_modules/physics/ingestion/correction_store.py:2` | Self-misdescription in docstring | No (string in docstring) |

**Production callers**: zero. The generic class is fully dead in the production code path.

### §6.2 — Test file inventory

`tests/llm_core/test_correction_store.py`:
- **129 lines**, 13 test methods
- All test the generic `CorrectionStore` class API: `store`, `lookup`, `all_entries`
- None of these methods are called by anything else in the test suite
- Zero overlap with the physics test file `tests/physics/test_correction_store.py`
  (which tests `PhysicsCorrectionStore` separately and exhaustively)

**Verdict**: full deletion. Nothing depends on these tests; they protect dead code.

### §6.3 — Docs that lie (4 files, 7 specific lines)

Confirmed by direct read of each file:

| File | Line(s) | Status |
|---|---|---|
| `docs/ARCHITECTURE.md` | 2955 | Says «wrapper over `llm_core/correction_store.py`» |
| `docs/ARCHITECTURE.md` | 3626 | Includes deleted module in import-graph allowlist |
| `docs/ARCHITECTURE.md` | 3968-3984 (§OD-4) | Entire section presents the generic class as a foundation that is delegated to |
| `docs/implementation/migration-and-risks.md` | 79 | «wraps generic `llm_core.correction_store`» |
| `docs/implementation/migration-and-risks.md` | 125 | «wraps the generic `llm_core.correction_store`» |
| `docs/implementation/pr-details.md` | 1354 | «physics-specific wrapper over the generic» |
| `docs/implementation/pr-details.md` | 1375 | «calls `llm_core.correction_store.lookup(key)`» — directly false |
| `subject_modules/physics/ingestion/correction_store.py` | 2 | Module docstring claims «wrapper over the generic» |
| `subject_modules/physics/ingestion/__init__.py` | 31 | Inline comment references «`llm_core.correction_store` (for few-shot corrections)» |

**Total edits in PR-C2**: 9 lines across 5 files.

### §6.4 — Architecture guard impact

`tests/architecture/test_import_graph.py` reads `LLM_CORE_MODULES` from
`ARCHITECTURE.md:3623-3627` (or hardcoded — TBD by PR-C2 author). Removing
`prototype_v3.llm_core.correction_store` from the list keeps the guard
applicable to the remaining modules. **No guard breakage**.

### §6.5 — Behavioral impact summary

| Surface | Impact |
|---|---|
| `bootstrap/container.py` | None — wires `PhysicsCorrectionStore`, not `CorrectionStore` |
| Ingestion pipeline (`ingest_statement`, `generate_paths_from_*`) | None — uses the physics class |
| `corrections.json` data file | None — handled by the physics class |
| Physics tests | None — separate test file |
| Architecture guards | None (allowlist entry removed in lock-step) |
| LLM API contract | None |
| Live-mode extraction | None |

**Net behavioural change**: zero. This is pure dead code removal.

### §6.6 — Risk class summary

| Dimension | Assessment |
|---|---|
| Production callers affected | 0 |
| Test files deleted | 1 (`tests/llm_core/test_correction_store.py`) |
| Test files affected (kept) | 0 |
| Spec lines edited | 9 across 5 files |
| Hidden references | 0 (full grep performed) |
| Behavioural change | None |
| Reversibility | Trivial (revert the deletion commit) |

**Risk class**: very_low. Pure dead-code removal + doc truth-restoration.

## §7. What this unblocks

- **PR-C2** (Sprint 4) can ship the deletion + doc updates as one atomic change.
- The architectural narrative in `ARCHITECTURE.md` §OD-4 becomes truthful again
  (with a clear historical note that the original split design was abandoned
  pre-shipping).
- New contributors reading the docs get a single coherent story instead of a
  4-file lie chain.

## §8. v3.x re-introduction guidance (defer until a real second consumer)

If/when a second subject (math, chemistry, biology) is added to the project,
the correction store abstraction may be re-introduced. Conditions for that
re-introduction:

1. **At least two real subject modules need correction-store functionality**
   — not speculative, not «we might want it later».
2. **Both subjects' correction-store requirements have been catalogued**
   — what does each need that the other does not? Is the overlap big enough
   to justify a shared abstraction, or is each sufficiently subject-specific
   that two side-by-side implementations are clearer?
3. **The shared abstraction is designed AGAINST the actual two requirements**,
   not generalised from one. If physics needs confidence math and the new
   subject does not, that is a sign the abstraction should NOT include it
   (or should make it pluggable via a strategy parameter).
4. **Persistence semantics are reconciled**: v3.0's physics store uses
   schema-versioned JSON. A second subject might prefer SQLite or a remote
   store. The re-introduction should pick a persistence layer or make it
   pluggable.

These guidance notes go into the `plan-deviations.md` entry for Decision 0.D
so future contributors know what to consider when v3.x scope opens up the
multi-subject question.

## §9. Open questions (none blocking)

- **(CQ-1)** Should the deletion happen in PR-C2 (bundled with other Sprint 4
  cleanup) or as a standalone PR-C2-bis for cleaner blame? **Decision: bundle
  in PR-C2.** It is cosmetic enough to fit alongside other dead-code removals.
- **(CQ-2)** Should the `OD-4` section in ARCHITECTURE.md be retained at all,
  or removed entirely as a historical footnote? **Decision: retain** with the
  «original / revised» framing per §5 above. Preserves audit trail.
- **(CQ-3)** Is there any concern that removing the import-graph allowlist
  entry might mask a real Guard 2 violation? **Decision: no** — Guard 2 still
  protects the remaining `llm_core/*.py` modules; one fewer module on the
  allowlist makes the guard slightly stricter, not looser.

## §10. Cross-references

- `findings/2026-05-04-post-implementation-review.md` §3.4 — original finding (dead generic class)
- `findings/2026-05-04-post-implementation-review.md` §8.2 — `migration-and-risks.md:79` echoes the lie
- `findings/2026-05-04-findings-plus-bfs-implementation-plan.md` §3 Decision 0.D — gating
- `findings/2026-05-04-findings-plus-bfs-implementation-plan.md` §7 PR-C2 — execution slot
- `ARCHITECTURE.md:2955` — physics correction_store description (to amend)
- `ARCHITECTURE.md:3626` — Guard 2 allowlist entry (to remove)
- `ARCHITECTURE.md:3968-3984` (§OD-4) — original split design (to amend with «revised» note)
- `migration-and-risks.md:79,125` — false delegation claims (to amend)
- `pr-details.md:1354,1375` — false delegation claims (to amend)
- `subject_modules/physics/ingestion/correction_store.py:1-9` — self-misdescription (to amend)
- `subject_modules/physics/ingestion/__init__.py:31` — stale reference (to delete)
- `prototype_v3/llm_core/correction_store.py` — file to delete
- `prototype_v3/llm_core/__init__.py:30,35` — re-export to delete
- `prototype_v3/tests/llm_core/test_correction_store.py` — test file to delete
