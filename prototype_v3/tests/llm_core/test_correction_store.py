"""Tests for the generic correction store.

PR-04 acceptance criteria:
  - store/lookup round-trip
  - dedup on (wrong, correct) exact match
  - all_entries returns full snapshot
  - keys are isolated (different keys do not pollute lookups)

Per ARCHITECTURE.md §"llm_core/correction_store.py" + §OD-4 — generic,
no physics knowledge. Keys are opaque frozenset[str].
"""

from __future__ import annotations

from prototype_v3.llm_core import CorrectionStore


class TestEmptyStore:
    def test_lookup_returns_empty_list_for_unknown_key(self) -> None:
        store = CorrectionStore()
        assert store.lookup(frozenset({"unknown"})) == []

    def test_all_entries_empty_at_construction(self) -> None:
        store = CorrectionStore()
        assert store.all_entries() == []


class TestStoreAndLookup:
    def test_store_then_lookup_returns_pair(self) -> None:
        store = CorrectionStore()
        key = frozenset({"projectile", "free_flight"})
        store.store(key, wrong="bad output", correct="good output")
        assert store.lookup(key) == [("bad output", "good output")]

    def test_two_pairs_same_key_both_returned(self) -> None:
        store = CorrectionStore()
        key = frozenset({"k1"})
        store.store(key, wrong="w1", correct="c1")
        store.store(key, wrong="w2", correct="c2")
        result = store.lookup(key)
        assert len(result) == 2
        assert ("w1", "c1") in result
        assert ("w2", "c2") in result

    def test_different_keys_isolated(self) -> None:
        store = CorrectionStore()
        key_a = frozenset({"a"})
        key_b = frozenset({"b"})
        store.store(key_a, wrong="wA", correct="cA")
        store.store(key_b, wrong="wB", correct="cB")
        assert store.lookup(key_a) == [("wA", "cA")]
        assert store.lookup(key_b) == [("wB", "cB")]

    def test_lookup_does_not_mutate_internal_state(self) -> None:
        # The list returned by lookup must be a copy / new list — mutating
        # it must NOT affect subsequent lookups.
        store = CorrectionStore()
        key = frozenset({"k"})
        store.store(key, wrong="w", correct="c")
        first = store.lookup(key)
        first.append(("evil", "injected"))
        second = store.lookup(key)
        assert second == [("w", "c")]


class TestDedup:
    def test_storing_same_pair_twice_produces_one_entry(self) -> None:
        store = CorrectionStore()
        key = frozenset({"k"})
        store.store(key, wrong="w", correct="c")
        store.store(key, wrong="w", correct="c")
        assert store.lookup(key) == [("w", "c")]

    def test_dedup_is_per_key(self) -> None:
        # Same (wrong, correct) under different keys → 2 entries (no dedup
        # across keys).
        store = CorrectionStore()
        store.store(frozenset({"k1"}), wrong="w", correct="c")
        store.store(frozenset({"k2"}), wrong="w", correct="c")
        all_entries = store.all_entries()
        assert len(all_entries) == 2

    def test_dedup_strict_on_both_wrong_and_correct(self) -> None:
        # Same wrong, different correct → NOT a duplicate (legitimate
        # contradiction; physics wrapper handles confidence decay).
        store = CorrectionStore()
        key = frozenset({"k"})
        store.store(key, wrong="w", correct="c1")
        store.store(key, wrong="w", correct="c2")
        assert len(store.lookup(key)) == 2


class TestAllEntries:
    def test_all_entries_returns_keys_with_pairs(self) -> None:
        store = CorrectionStore()
        store.store(frozenset({"a"}), wrong="w1", correct="c1")
        store.store(frozenset({"b"}), wrong="w2", correct="c2")
        entries = store.all_entries()
        assert len(entries) == 2
        # Each entry is (key, wrong, correct)
        keys = {entry[0] for entry in entries}
        assert frozenset({"a"}) in keys
        assert frozenset({"b"}) in keys

    def test_all_entries_does_not_mutate_internal_state(self) -> None:
        store = CorrectionStore()
        store.store(frozenset({"a"}), wrong="w", correct="c")
        snapshot = store.all_entries()
        snapshot.append((frozenset({"evil"}), "x", "y"))
        # Original store unaffected
        assert len(store.all_entries()) == 1


class TestSubjectAgnostic:
    """Sanity: the store accepts any frozenset[str] as a key — no validation
    of contents. Physics-specific key construction lives in PR-17's wrapper.
    """

    def test_empty_frozenset_is_valid_key(self) -> None:
        store = CorrectionStore()
        store.store(frozenset(), wrong="w", correct="c")
        assert store.lookup(frozenset()) == [("w", "c")]

    def test_arbitrary_string_tags_accepted_as_key_elements(self) -> None:
        # Store does not interpret tag semantics — anything frozenset[str]-shaped works
        store = CorrectionStore()
        weird_key = frozenset({"αβγ", "foo bar", "with|pipe|chars", "42"})
        store.store(weird_key, wrong="w", correct="c")
        assert store.lookup(weird_key) == [("w", "c")]
