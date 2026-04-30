"""Generic correction store — subject-agnostic key→pairs lookup.

Per ARCHITECTURE.md §"llm_core/correction_store.py" + §OD-4.

Holds `(key: frozenset[str], wrong: str, correct: str)` triples. The key
is opaque — the store does not interpret it. Physics-specific key
construction (regime tags + phase counts + phase events → frozenset[str])
and the `CorrectionExample` dataclass live in PR-17's
`physics/ingestion/correction_store.py`, which wraps this generic store.

Public API:
  store(key, wrong, correct)     — append; dedupes on (wrong, correct)
                                    exact match within a key.
  lookup(key) -> [(wrong, correct), ...]  — exact-key match only.
  all_entries() -> [(key, wrong, correct), ...]  — full snapshot.

Persistence: in-memory only. PR-17's physics wrapper handles JSON file
backing.
"""

from __future__ import annotations


class CorrectionStore:
    """In-memory key→pairs lookup with per-key (wrong, correct) dedup."""

    def __init__(self) -> None:
        # Map: key → list of (wrong, correct) pairs (insertion order preserved).
        self._entries: dict[frozenset[str], list[tuple[str, str]]] = {}

    def store(self, key: frozenset[str], wrong: str, correct: str) -> None:
        """Append a (wrong, correct) pair under `key`. Dedupes on exact pair."""
        bucket = self._entries.setdefault(key, [])
        pair = (wrong, correct)
        if pair not in bucket:
            bucket.append(pair)

    def lookup(self, key: frozenset[str]) -> list[tuple[str, str]]:
        """Return the (wrong, correct) pairs for `key`. Empty list if missing.

        Returns a defensive copy so callers can't mutate internal state.
        """
        return list(self._entries.get(key, ()))

    def all_entries(self) -> list[tuple[frozenset[str], str, str]]:
        """Return all stored triples as a flat list. Defensive snapshot."""
        return [(key, wrong, correct) for key, bucket in self._entries.items() for wrong, correct in bucket]
