"""
physics/ingestion/correction_store.py

Physics-layer wrapper over `llm_core.correction_store`.

STATUS: NEW in prototype_v3. No v2 source — v2 had a single monolithic
correction store with physics knowledge baked in. v3 splits it:
    - llm_core/correction_store.py  → generic (key, wrong, correct) store
    - this module                   → physics-specific key construction,
                                      CorrectionExample schema, JSON backend
                                      I/O, auto-harvest hook.

See ARCHITECTURE.md §OD-4 for the module-placement decision and
§"correction_store.py" (under "physics/ingestion/engine") for the full
spec including JSON schema and auto-harvest policy.

Backend
-------
JSON file at `subject_modules/physics/ingestion/corrections.json`
(commit-tracked). Chosen over SQLite because the v3.0 corrections
collection is expected to stay < 100 entries, PR diffs must stay
reviewable, and we want zero-ops. Migration to SQLite is trivial if scale
ever demands it.

JSON schema (one entry per correction):

    {
      "corrections": [
        {
          "id": "uuid-v4",
          "statement": "Σώμα μάζας 2kg εκτοξεύεται με γωνία 30°...",
          "wrong_output":   { ... },
          "correct_output": { ... },
          "correction_reason": "LLM omitted segment_regimes for ascent",
          "regime_tags":   ["projectile_launch", "free_flight"],
          "phase_counts":  [3],
          "phase_events":  ["APEX", "GROUND_IMPACT"],
          "source":        "manual" | "auto_harvest",
          "harvested_at":  "2026-04-16T12:34:56Z",
          "harvest_stage": "stage_2_cross_reference" | null
        }
      ]
    }

Writes are atomic: serialise to `corrections.json.tmp`, `os.replace`.
Encoding: UTF-8, 2-space indent, `ensure_ascii=False` so Greek stays
readable in PRs.

Public API (to implement)
-------------------------

    @dataclass(frozen=True)
    class CorrectionExample:
        id: str                                # stable UUID for dedup
        statement: str
        wrong_output: dict
        correct_output: dict
        correction_reason: str
        regime_tags: tuple[str, ...]           # flattened across bodies
        phase_counts: tuple[int, ...]          # sorted, per body
        phase_events: tuple[str, ...]          # sorted across bodies
        source: str = "manual"                 # "manual" | "auto_harvest"
        harvest_stage: str | None = None

    class PhysicsCorrectionStore:
        def __init__(self, path: pathlib.Path, *, generic_store):
            '''Load corrections.json once; hold a reference to the
            generic llm_core store for delegation.'''
            ...

        def build_lookup_key(self, exercise: ParsedExercise) -> frozenset[str]:
            '''Encode regime tags + sorted phase counts + phase event
            names into an opaque frozenset[str]. The generic store never
            interprets this key.'''
            ...

        def query(self, exercise: ParsedExercise) -> list[CorrectionExample]:
            '''Exact lookup by build_lookup_key; on miss, fall back to
            a tags-only key (frozenset(all_tags)). Returns CorrectionExample
            instances, never raw (wrong, correct) tuples.'''
            ...

        def query_by_text(self, statement_text: str) -> list[CorrectionExample]:
            '''Step 1 (CoT) injection hook — called BEFORE any
            ParsedExercise exists (see RQ-15 for why corrections must
            fire in Step 1, not Step 2). Tokenises the statement,
            computes Jaccard similarity against stored statements, and
            returns the top 2 with similarity >= 0.3 (threshold is
            configurable via settings).'''
            ...

        def harvest(
            self,
            statement_text: str,
            wrong_extraction: dict,
            correct_extraction: dict,
            *,
            reason: str,
            stage: str,
        ) -> None:
            '''Auto-harvest hook for Stage 2 cross-reference retries
            that succeeded after LLM feedback. Constructs a
            CorrectionExample with source="auto_harvest", computes the
            lookup key from correct_extraction, appends to the JSON
            file atomically, and reloads the in-memory index.

            Deduplication: if an entry with identical
            (statement, wrong_output, correct_output) already exists,
            this is a no-op.

            Called only on retry SUCCESS. Final failures are NOT
            harvested — they represent genuine extraction failures, not
            correction-worthy patterns.'''
            ...

Key-construction notes
----------------------
- `regime_tags`: flatten `exercise.bodies[*].segment_regimes[*].tags`,
  deduplicate, sort. Tags are the primary discriminator.
- `phase_counts`: per-body `len(body.timeline)` values, sorted. Captures
  structural shape (2-body vs 1-body, 2-phase vs 3-phase).
- `phase_events`: flatten `exercise.bodies[*].timeline[*].event` (where
  non-null), deduplicate, sort. APEX / GROUND_IMPACT / SAME_LEVEL /
  HORIZ_LAUNCH / FREE_FALL_DROP.

The three are concatenated into a single `frozenset[str]` with
disambiguating prefixes so the generic store cannot confuse a regime
tag with a phase event name:

    frozenset({
        f"tag:{tag}"          for tag   in regime_tags,
        f"cnt:{count}"        for count in phase_counts,
        f"evt:{event}"        for event in phase_events,
    })

Implementation dependencies
---------------------------
- `llm_core.correction_store`: generic (key, wrong, correct) store
  exposing `lookup(key) -> list[tuple[str, str]]`, `store(key, wrong,
  correct)`.
- `physics.domain.parsed_exercise.ParsedExercise` (for the typed
  `query` and `build_lookup_key` signatures).
- `uuid.uuid4` for fresh correction IDs.
- `datetime.datetime.now(tz=UTC).isoformat()` for `harvested_at`.
- `pathlib.Path.replace` for atomic writes.

No functions are exported from this stub. Implementation will be filed
alongside `ingest_statement` in a dedicated ingestion-layer PR.
"""
