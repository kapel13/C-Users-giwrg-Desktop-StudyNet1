"""physics/ingestion/correction_store.py — physics-specific correction
store with JSON persistence + auto-harvest hook (PR-17, refined PR-C2).

Per ARCHITECTURE.md §"correction_store.py" (under physics/ingestion) +
§DF-3 (sequential schema-version migration policy — v3.0 ships at
schema_version=1; future bumps are deferred to v3.x) + pr-details PR-17.

PR-C2 (Decision 0.D Option b sealed 2026-05-06): the v3.0-era split
between a generic `llm_core.correction_store.CorrectionStore` and this
physics-specific wrapper has been collapsed — the generic store was
never imported by this module (always standalone) and had no other
consumers. The generic was deleted in PR-C2. This module is the sole
correction-store implementation in v3.0; future v3.x subjects (e.g.,
chemistry) can fork and rename if a generic abstraction becomes useful
when there's actual reuse.

Public API
----------
CorrectionExample
    Frozen dataclass holding the full per-correction record. Manual
    entries default `confidence=1.0`; auto-harvested entries are written
    with `confidence=0.6` and `harvested_at=<ISO 8601 UTC>`. Tuples are
    used for collections so the dataclass remains hashable.

CorrectionStoreFull
    Raised when all 500 entries are `source="manual"` and an
    auto-harvest tries to add a 501st. Defensive: should not happen in
    practice (manual entries are SME-curated and rare).

PhysicsCorrectionStore
    JSON-backed store with the four public methods documented in
    pr-details PR-17 §"Public API":

      build_lookup_key(exercise) -> frozenset[str]
          Encode regime tags + sorted phase counts + phase event names
          into an opaque `frozenset[str]` for the generic store. Format:
            tag:<name>           (one per unique regime tag)
            phase_count:<N>      (one per body, sorted, with duplicates)
            event:<name>         (one per unique phase event)

      query(exercise) -> list[CorrectionExample]
          Exact-key match first; if 0 results, retry with the tags-only
          subset of the key. Results sorted by confidence descending;
          entries with confidence < 0.2 are filtered (kept in file for
          audit but treated as inert).

      query_by_text(statement_text, top_k=2) -> list[CorrectionExample]
          For Step 1 (CoT) injection per RQ-15, where no ParsedExercise
          exists yet. Tokenize on whitespace + punctuation. Rank by
          `confidence * jaccard_similarity`; threshold the product at
          ≥ 0.18 (the spec's `0.3 * 0.6` floor). Top-k returned.

      harvest(statement_text, wrong_extraction, correct_extraction,
              *, reason, stage) -> None
          Auto-harvest hook called by `ingest_statement` after a
          successful Stage 2 retry. Side effects:
            - Dedup: identical `(statement, wrong, correct)` triple → no-op.
            - Same lookup key + same `correct_output` → reinforce
              existing entry's confidence via the asymptotic formula
              `c ← 1 − 0.5·(1 − c)`. No new entry written.
            - Same lookup key + different `correct_output` → decay all
              matching existing entries by `× 0.5` and write a new entry
              with `confidence = 0.6 * 0.5 = 0.3` so the contradiction
              propagates immediately.
            - Capacity cap (`MAX_CORRECTIONS = 500`): when full, evict
              oldest auto_harvest by `harvested_at`; manual entries are
              never auto-evicted. If all 500 are manual, raise
              `CorrectionStoreFull`.
          Atomic JSON write: write to `corrections.json.tmp`, then
          `os.replace`.

Spec sources:
  ARCHITECTURE.md §"correction_store.py" (lines 2953-3036)
  ARCHITECTURE.md §OD-4 (lines 3960-3975)
  ARCHITECTURE.md §DF-3 (lines 5074-5086)
  pr-details.md PR-17 (lines 1352-1402)
"""

from __future__ import annotations

import json
import os
import re
import uuid
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from prototype_v3.subject_modules.physics.domain.parsed_exercise import ParsedExercise

# ----------------------------------------------------------------------
# Constants (tunable but pinned by spec)
# ----------------------------------------------------------------------
MAX_CORRECTIONS = 500
_MANUAL_CONFIDENCE = 1.0
_AUTO_HARVEST_CONFIDENCE = 0.6
_CONFIDENCE_FLOOR = 0.2  # entries below are filtered from query, not deleted
_QUERY_BY_TEXT_THRESHOLD = 0.18  # confidence * jaccard product floor
_DEFAULT_TOP_K = 2
_SCHEMA_VERSION = 1


class CorrectionStoreFull(Exception):
    """All 500 entries are `source="manual"`; cannot evict to make room
    for an auto-harvest. Per pr-details PR-17 §6: explicit failure beats
    silent loss. Should not occur in practice (manual entries are SME-
    curated and rare)."""


@dataclass(frozen=True)
class CorrectionExample:
    """One correction record. Frozen for hashability + immutability."""

    id: str
    statement: str
    wrong_output: dict[str, Any]
    correct_output: dict[str, Any]
    correction_reason: str
    regime_tags: tuple[str, ...]
    phase_counts: tuple[int, ...]
    phase_events: tuple[str, ...]
    source: str = "manual"  # "manual" | "auto_harvest"
    harvest_stage: str | None = None
    confidence: float = _MANUAL_CONFIDENCE
    harvested_at: str | None = None  # ISO 8601 UTC string


# ----------------------------------------------------------------------
# Tokenizer for Jaccard similarity (whitespace + punctuation split)
# ----------------------------------------------------------------------
# Match runs of word characters (letters/digits/underscore — Greek
# letters included via `\w` under default Unicode mode). Punctuation
# and whitespace become token boundaries. Lowercase normalization
# inside `_tokenize` makes Jaccard case-insensitive.
_TOKEN_PATTERN = re.compile(r"\w+", re.UNICODE)


def _tokenize(text: str) -> frozenset[str]:
    """Split text on whitespace + punctuation, lowercase, return token set."""
    return frozenset(m.group(0).lower() for m in _TOKEN_PATTERN.finditer(text))


def _jaccard(a: frozenset[str], b: frozenset[str]) -> float:
    """Jaccard similarity of two token sets. 0 if either side empty."""
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


# ----------------------------------------------------------------------
# Lookup-key construction (pure function on a ParsedExercise)
# ----------------------------------------------------------------------
def _build_lookup_key(exercise: ParsedExercise) -> frozenset[str]:
    """Build the opaque frozenset[str] lookup key for a ParsedExercise."""
    regime_tags: set[str] = set()
    phase_counts_list: list[int] = []
    phase_events: set[str] = set()
    for body_timeline in exercise.body_timelines:
        phase_counts_list.append(len(body_timeline.phases))
        for seg in body_timeline.segment_regimes:
            regime_tags.update(seg.tags)
        phase_events.update(body_timeline.phase_events.values())
    parts: list[str] = []
    parts.extend(f"tag:{t}" for t in regime_tags)
    parts.extend(f"phase_count:{n}" for n in sorted(phase_counts_list))
    parts.extend(f"event:{e}" for e in phase_events)
    return frozenset(parts)


def _entry_full_key(entry: CorrectionExample) -> frozenset[str]:
    """Reconstruct an entry's lookup key from its stored fields.

    Matches the shape of `_build_lookup_key` exactly so equality works.
    """
    parts: list[str] = []
    parts.extend(f"tag:{t}" for t in entry.regime_tags)
    parts.extend(f"phase_count:{n}" for n in sorted(entry.phase_counts))
    parts.extend(f"event:{e}" for e in entry.phase_events)
    return frozenset(parts)


def _entry_tags_only_key(entry: CorrectionExample) -> frozenset[str]:
    """Project an entry's key onto tag-prefix entries only — used by
    the tags-only fallback path in `query`."""
    return frozenset(f"tag:{t}" for t in entry.regime_tags)


# ----------------------------------------------------------------------
# PhysicsCorrectionStore
# ----------------------------------------------------------------------
class PhysicsCorrectionStore:
    """JSON-backed correction store with auto-harvest + confidence math.

    Construction loads `corrections.json` from `path` once. Subsequent
    `harvest` calls write atomically through `<path>.tmp` + os.replace.
    """

    def __init__(self, path: Path) -> None:
        self._path = path
        self._entries: list[CorrectionExample] = []
        self._load()

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------
    def _load(self) -> None:
        if not self._path.exists():
            self._entries = []
            return
        blob = json.loads(self._path.read_text(encoding="utf-8"))
        version = blob.get("schema_version", _SCHEMA_VERSION)
        # v3.0 ships only schema_version=1. DF-3 defers the migration
        # cascade to the first real schema change in v3.x.
        if version != _SCHEMA_VERSION:
            raise ValueError(
                f"Unsupported corrections.json schema_version={version!r}; "
                f"expected {_SCHEMA_VERSION}. Future versions require "
                "the DF-3 migration cascade (deferred to v3.x)."
            )
        self._entries = [_deserialize_entry(e) for e in blob.get("corrections", [])]

    def _save(self) -> None:
        blob = {
            "schema_version": _SCHEMA_VERSION,
            "corrections": [_serialize_entry(c) for c in self._entries],
        }
        text = json.dumps(blob, ensure_ascii=False, indent=2)
        tmp_path = self._path.with_suffix(self._path.suffix + ".tmp")
        tmp_path.write_text(text, encoding="utf-8")
        os.replace(str(tmp_path), str(self._path))

    # ------------------------------------------------------------------
    # Public API — build_lookup_key
    # ------------------------------------------------------------------
    def build_lookup_key(self, exercise: ParsedExercise) -> frozenset[str]:
        """See module docstring §Public API."""
        return _build_lookup_key(exercise)

    # ------------------------------------------------------------------
    # Public API — query
    # ------------------------------------------------------------------
    def query(self, exercise: ParsedExercise) -> list[CorrectionExample]:
        """Exact-key lookup with tags-only fallback. Sorted by confidence
        descending; entries below the 0.2 floor are filtered out."""
        key = self.build_lookup_key(exercise)
        results = self._match_exact(key)
        if results:
            return self._rank_by_confidence(results)
        # Tags-only fallback: project to tag prefixes and retry.
        tags_only = frozenset(k for k in key if k.startswith("tag:"))
        results = self._match_tags_only(tags_only)
        return self._rank_by_confidence(results)

    def _match_exact(self, key: frozenset[str]) -> list[CorrectionExample]:
        return [e for e in self._entries if _entry_full_key(e) == key]

    def _match_tags_only(self, tags_key: frozenset[str]) -> list[CorrectionExample]:
        # Subset semantic: entry's tag set ⊆ query's tag set. An entry
        # for a simpler exercise (fewer tags) is considered relevant to
        # a more complex query that contains all its tags. This is the
        # practical intent of «tags-only fallback» — broader matching
        # after exact key fails. See plan-deviations PR-17 for the
        # spec-ambiguity resolution rationale (the spec literally says
        # «build frozenset(all_regime_tags), retry» without specifying
        # equality vs subset; we pick subset).
        return [e for e in self._entries if _entry_tags_only_key(e) and _entry_tags_only_key(e) <= tags_key]

    @staticmethod
    def _rank_by_confidence(
        entries: list[CorrectionExample],
    ) -> list[CorrectionExample]:
        # Filter out below-floor entries, then sort by confidence desc.
        eligible = [e for e in entries if e.confidence >= _CONFIDENCE_FLOOR]
        eligible.sort(key=lambda c: -c.confidence)
        return eligible

    def _enforce_capacity_before_append(self) -> None:
        """Make room for one new entry. Called on every harvest path that
        appends. If the store has < MAX_CORRECTIONS entries, no-op. If
        full, evict oldest auto_harvest by harvested_at; manual entries
        are NEVER evicted. If all 500 entries are manual, raise
        CorrectionStoreFull rather than silently dropping the new entry.
        """
        if len(self._entries) < MAX_CORRECTIONS:
            return
        evictable = [
            (i, e)
            for i, e in enumerate(self._entries)
            if e.source == "auto_harvest" and e.harvested_at is not None
        ]
        if not evictable:
            raise CorrectionStoreFull(
                f"Cannot harvest: store at MAX_CORRECTIONS={MAX_CORRECTIONS} "
                "and all entries are source=manual (never auto-evicted). "
                "Manual review required to free space."
            )
        # Pick the oldest (smallest harvested_at).
        evictable.sort(key=lambda t: t[1].harvested_at or "")
        oldest_idx = evictable[0][0]
        del self._entries[oldest_idx]

    # ------------------------------------------------------------------
    # Public API — query_by_text
    # ------------------------------------------------------------------
    def query_by_text(
        self,
        statement_text: str,
        top_k: int = _DEFAULT_TOP_K,
    ) -> list[CorrectionExample]:
        """Step-1 (CoT) injection lookup per RQ-15. Rank by confidence ×
        jaccard; threshold product at ≥ 0.18; return top_k.

        `top_k` is clamped at 0 — negative values would otherwise hit
        Python's negative-slice semantics (`scored[:-1]` returns all-but-
        last) which is silently surprising. Caller passing 0 or negative
        gets an empty list; passing a positive int gets at most that many
        entries.
        """
        if top_k <= 0:
            return []
        query_tokens = _tokenize(statement_text)
        if not query_tokens:
            return []
        scored: list[tuple[float, CorrectionExample]] = []
        for entry in self._entries:
            entry_tokens = _tokenize(entry.statement)
            jaccard = _jaccard(query_tokens, entry_tokens)
            score = entry.confidence * jaccard
            if score >= _QUERY_BY_TEXT_THRESHOLD:
                scored.append((score, entry))
        # Higher score first; ties broken by id (deterministic).
        scored.sort(key=lambda t: (-t[0], t[1].id))
        return [c for _, c in scored[:top_k]]

    # ------------------------------------------------------------------
    # Public API — harvest
    # ------------------------------------------------------------------
    def harvest(
        self,
        statement_text: str,
        wrong_extraction: dict[str, Any],
        correct_extraction: dict[str, Any],
        *,
        reason: str,
        stage: str,
    ) -> None:
        """Auto-harvest a (wrong, correct) pair. Side effects per spec.

        Order of operations:
          1. Dedup by (statement, wrong, correct) triple → no-op.
          2. Build lookup key from `correct_extraction`.
          3. Same-key + same correct_output → reinforce, no new write.
          4. Same-key + different correct_output → decay matches, append new.
          5. New key → check capacity, evict oldest auto_harvest if full,
             then append.
          6. Persist.
        """
        # 1. Dedup check.
        for entry in self._entries:
            if (
                entry.statement == statement_text
                and entry.wrong_output == wrong_extraction
                and entry.correct_output == correct_extraction
            ):
                return  # exact triple already stored — silent no-op

        # 2. Build the key from correct_extraction.
        try:
            correct_exercise = ParsedExercise.model_validate(correct_extraction)
        except Exception as exc:
            raise ValueError(f"correct_extraction must be a valid ParsedExercise dict: {exc}") from exc
        new_key = self.build_lookup_key(correct_exercise)

        # 3 + 4. Key-collision branch.
        same_key_indices: list[int] = []
        for i, entry in enumerate(self._entries):
            if _entry_full_key(entry) == new_key:
                same_key_indices.append(i)

        if same_key_indices:
            # Differentiate reinforce vs decay by correct_output equality.
            agreeing_idx = [
                i for i in same_key_indices if self._entries[i].correct_output == correct_extraction
            ]
            disagreeing_idx = [i for i in same_key_indices if i not in agreeing_idx]

            # Per-entry handling — spec covers single-entry case
            # (pr-details PR-17 §7); mixed (some agreeing + some
            # disagreeing) decomposes naturally as «apply each rule
            # per entry». See `test_mixed_agreeing_and_disagreeing` for
            # the contract pin.
            #
            # Reinforce every agreeing entry (asymptotic bump toward 1.0).
            for i in agreeing_idx:
                e = self._entries[i]
                new_conf = 1.0 - 0.5 * (1.0 - e.confidence)
                self._entries[i] = replace(e, confidence=new_conf)

            # Decay every disagreeing entry (× 0.5).
            for i in disagreeing_idx:
                e = self._entries[i]
                self._entries[i] = replace(e, confidence=e.confidence * 0.5)

            if not disagreeing_idx:
                # Pure-reinforce path: agreeing entries already represent
                # this content; do not write a new duplicate. Persist
                # and return.
                self._save()
                return

            # At least one disagreement existed: write a new entry with
            # contradiction-propagation confidence (0.6 × 0.5 = 0.3).
            # Even in the mixed case (some agreed), recording a fresh
            # decayed entry preserves the audit trail of the contradiction
            # while the reinforced agreeing entry retains the higher-
            # confidence voice. Future queries surface the high-confidence
            # entry first; the low-confidence one is filtered out by the
            # 0.2 floor on the next decay cycle.
            new_confidence = _AUTO_HARVEST_CONFIDENCE * 0.5
        else:
            new_confidence = _AUTO_HARVEST_CONFIDENCE

        # Capacity cap — applies to BOTH paths that append a new entry
        # (new-key path AND decay path). Reinforce path returns above
        # and never reaches here, so it skips the cap check correctly.
        self._enforce_capacity_before_append()

        # Append the new entry.
        new_entry = CorrectionExample(
            id=str(uuid.uuid4()),
            statement=statement_text,
            wrong_output=wrong_extraction,
            correct_output=correct_extraction,
            correction_reason=reason,
            regime_tags=tuple(sorted(set(correct_exercise_tags(correct_exercise)))),
            phase_counts=tuple(sorted(len(t.phases) for t in correct_exercise.body_timelines)),
            phase_events=tuple(sorted(set(correct_exercise_events(correct_exercise)))),
            source="auto_harvest",
            harvest_stage=stage,
            confidence=new_confidence,
            harvested_at=datetime.now(UTC).isoformat(),
        )
        self._entries.append(new_entry)
        self._save()

    # ------------------------------------------------------------------
    # Test-only helpers (prefixed with _ to discourage non-test callers)
    # ------------------------------------------------------------------
    def _inject_for_test(self, entry: CorrectionExample) -> None:
        """Append an entry directly without going through harvest. Used
        by tests to pin specific confidence / harvested_at values for
        deterministic assertions on retrieval and eviction."""
        self._entries.append(entry)

    def _all_entries_for_test(self) -> list[CorrectionExample]:
        """Defensive copy of the entire entries list. Test-only."""
        return list(self._entries)


# ----------------------------------------------------------------------
# Helpers used by harvest (kept module-level for testability)
# ----------------------------------------------------------------------
def correct_exercise_tags(exercise: ParsedExercise) -> list[str]:
    out: list[str] = []
    for body_timeline in exercise.body_timelines:
        for seg in body_timeline.segment_regimes:
            out.extend(seg.tags)
    return out


def correct_exercise_events(exercise: ParsedExercise) -> list[str]:
    out: list[str] = []
    for body_timeline in exercise.body_timelines:
        out.extend(body_timeline.phase_events.values())
    return out


# ----------------------------------------------------------------------
# JSON (de)serialisation
# ----------------------------------------------------------------------
def _serialize_entry(c: CorrectionExample) -> dict[str, Any]:
    return {
        "id": c.id,
        "statement": c.statement,
        "wrong_output": c.wrong_output,
        "correct_output": c.correct_output,
        "correction_reason": c.correction_reason,
        "regime_tags": list(c.regime_tags),
        "phase_counts": list(c.phase_counts),
        "phase_events": list(c.phase_events),
        "source": c.source,
        "harvest_stage": c.harvest_stage,
        "confidence": c.confidence,
        "harvested_at": c.harvested_at,
    }


def _deserialize_entry(d: dict[str, Any]) -> CorrectionExample:
    source = d.get("source", "manual")
    return CorrectionExample(
        id=d["id"],
        statement=d["statement"],
        wrong_output=d["wrong_output"],
        correct_output=d["correct_output"],
        correction_reason=d.get("correction_reason", ""),
        regime_tags=tuple(d.get("regime_tags", ())),
        phase_counts=tuple(d.get("phase_counts", ())),
        phase_events=tuple(d.get("phase_events", ())),
        source=source,
        harvest_stage=d.get("harvest_stage"),
        confidence=d.get(
            "confidence",
            _MANUAL_CONFIDENCE if source == "manual" else _AUTO_HARVEST_CONFIDENCE,
        ),
        harvested_at=d.get("harvested_at"),
    )


__all__ = [
    "MAX_CORRECTIONS",
    "CorrectionExample",
    "CorrectionStoreFull",
    "PhysicsCorrectionStore",
]
