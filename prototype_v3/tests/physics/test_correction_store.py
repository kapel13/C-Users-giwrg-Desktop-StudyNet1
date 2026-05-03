"""Tests for `physics/ingestion/correction_store.py` (PR-17).

Per ARCHITECTURE.md §"correction_store.py" (under physics/ingestion) +
§OD-4 + §DF-3 + pr-details PR-17 acceptance criteria.

Coverage (mapped 1:1 to pr-details PR-17 §"Acceptance criteria"):
  - Store and query round-trip (Greek statement preserved).
  - Tags-only fallback fires when exact-match returns nothing.
  - Auto-harvest dedup: storing the same `(statement, wrong, correct)`
    twice → only 1 entry.
  - JSON file written atomically (mock `os.replace` to verify).
  - `query_by_text` Jaccard threshold filters correctly.
  - Capacity cap: pre-populate 500 auto-harvest entries; harvest a 501st
    → oldest `auto_harvest` evicted by `harvested_at`; pinned `manual`
    survives.
  - All-manual full store: pre-populate 500 manual entries; harvest a
    501st → raises `CorrectionStoreFull`. No silent drop.
  - Confidence reinforce on agreement: harvest twice with same `(key,
    correct_output)` but different `wrong_output` → 1 entry, confidence
    climbs from 0.6 → 0.8 (asymptotic formula `1 − 0.5·(1 − c)`).
  - Confidence decay on contradiction: harvest two entries with same
    lookup key but different `correct_output` → both entries' confidence
    drops by `0.5×` (existing: 0.6 → 0.3; new: written with 0.3).
  - Confidence-weighted retrieval: store one entry with `confidence=0.9`
    and one with `confidence=0.15` (below floor); `query` returns only
    the 0.9 entry.
  - `query_by_text` weighted ranking: two entries with identical Jaccard
    similarity but different confidence (0.9 vs 0.5) → higher-confidence
    entry ranks first.

Plus reviewer-grade coverage:
  - CorrectionExample dataclass shape (frozen, hashable, default values).
  - build_lookup_key construction from ParsedExercise.
  - Empty store / empty corrections.json shape.
  - Persistence round-trip (save → load → save → load).
  - Greek UTF-8 round-trip in statement and correction_reason.
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from prototype_v3.subject_modules.physics.domain.parsed_exercise import ParsedExercise

# ----------------------------------------------------------------------
# Public API import (red phase: this import will FAIL until PR-17 ships)
# ----------------------------------------------------------------------
from prototype_v3.subject_modules.physics.ingestion.correction_store import (
    CorrectionExample,
    CorrectionStoreFull,
    PhysicsCorrectionStore,
)


# ----------------------------------------------------------------------
# Helpers — minimal valid fixtures
# ----------------------------------------------------------------------
def _free_fall_exercise() -> ParsedExercise:
    """Single-body 2-phase free-fall ParsedExercise. The canonical shape
    used to derive lookup keys: tags={free_flight, constant_acceleration},
    phase_counts=(2,), phase_events={ground_impact}."""
    return ParsedExercise(
        body_timelines=[
            {
                "body": 1,
                "phases": ["drop_0", "impact_1"],
                "phase_events": {"impact_1": "ground_impact"},
                "segment_regimes": [
                    {
                        "from_phase": "drop_0",
                        "to_phase": "impact_1",
                        "tags": ["free_flight", "constant_acceleration"],
                    }
                ],
            }
        ],
        known={"m|b1": 2, "g": 10, "y|drop_0|b1": 30, "vx|drop_0|b1": 0, "vy|drop_0|b1": 0},
        goals=[
            {
                "id": "alpha",
                "label": "ταχύτητα",
                "quantity": "vy|impact_1|b1",
                "extra_known": {},
            }
        ],
    )


def _projectile_exercise() -> ParsedExercise:
    """Single-body 3-phase projectile ParsedExercise — different shape
    (3 phases, two segment regimes, apex+same_level events) so its
    lookup key is distinct from _free_fall_exercise()."""
    return ParsedExercise(
        body_timelines=[
            {
                "body": 1,
                "phases": ["launch_0", "apex_1", "impact_2"],
                "phase_events": {"apex_1": "apex", "impact_2": "same_level"},
                "segment_regimes": [
                    {
                        "from_phase": "launch_0",
                        "to_phase": "apex_1",
                        "tags": ["projectile_launch", "free_flight", "constant_acceleration"],
                    },
                    {
                        "from_phase": "apex_1",
                        "to_phase": "impact_2",
                        "tags": ["free_flight", "constant_acceleration"],
                    },
                ],
            }
        ],
        known={"m|b1": 2, "g": 10, "y|launch_0|b1": 0, "vm|launch_0|b1": 20, "th|launch_0|b1": 45},
        goals=[
            {
                "id": "alpha",
                "label": "βεληνεκές",
                "quantity": "dx|launch_0|impact_2|b1",
                "extra_known": {},
            }
        ],
    )


def _empty_store(tmp_path: Path) -> PhysicsCorrectionStore:
    """Build a fresh PhysicsCorrectionStore backed by a tmp_path JSON
    file containing the canonical empty shape."""
    path = tmp_path / "corrections.json"
    path.write_text(
        json.dumps({"schema_version": 1, "corrections": []}, ensure_ascii=False),
        encoding="utf-8",
    )
    return PhysicsCorrectionStore(path)


# ----------------------------------------------------------------------
# CorrectionExample dataclass shape
# ----------------------------------------------------------------------
class TestCorrectionExampleDataclass:
    def test_is_frozen(self) -> None:
        ex = CorrectionExample(
            id="uid-1",
            statement="Σώμα...",
            wrong_output={"a": 1},
            correct_output={"a": 2},
            correction_reason="reason",
            regime_tags=("free_flight",),
            phase_counts=(2,),
            phase_events=("ground_impact",),
        )
        with pytest.raises((AttributeError, Exception)):
            ex.confidence = 0.5  # frozen dataclass should reject

    def test_defaults_for_manual(self) -> None:
        ex = CorrectionExample(
            id="uid-1",
            statement="x",
            wrong_output={},
            correct_output={},
            correction_reason="",
            regime_tags=(),
            phase_counts=(),
            phase_events=(),
        )
        # Default source = "manual", confidence = 1.0, harvested_at = None.
        assert ex.source == "manual"
        assert ex.confidence == 1.0
        assert ex.harvested_at is None
        assert ex.harvest_stage is None

    def test_collections_are_tuples_not_lists(self) -> None:
        # Must be tuple for hashability (frozen dataclass).
        ex = CorrectionExample(
            id="uid-1",
            statement="x",
            wrong_output={},
            correct_output={},
            correction_reason="",
            regime_tags=("a", "b"),
            phase_counts=(2, 3),
            phase_events=("apex",),
        )
        assert isinstance(ex.regime_tags, tuple)
        assert isinstance(ex.phase_counts, tuple)
        assert isinstance(ex.phase_events, tuple)


# ----------------------------------------------------------------------
# build_lookup_key
# ----------------------------------------------------------------------
class TestBuildLookupKey:
    def test_free_fall_key_shape(self, tmp_path: Path) -> None:
        store = _empty_store(tmp_path)
        ex = _free_fall_exercise()
        key = store.build_lookup_key(ex)
        # Key is a frozenset of prefixed strings.
        assert isinstance(key, frozenset)
        # Tags appear as `tag:<name>`.
        assert "tag:free_flight" in key
        assert "tag:constant_acceleration" in key
        # Phase counts as `phase_count:<N>`.
        assert "phase_count:2" in key
        # Events as `event:<name>`.
        assert "event:ground_impact" in key

    def test_two_body_key_carries_both_phase_counts(self, tmp_path: Path) -> None:
        store = _empty_store(tmp_path)
        ex = ParsedExercise(
            body_timelines=[
                {
                    "body": 1,
                    "phases": ["a", "b"],
                    "phase_events": {},
                    "segment_regimes": [
                        {
                            "from_phase": "a",
                            "to_phase": "b",
                            "tags": ["free_flight", "constant_acceleration"],
                        }
                    ],
                },
                {
                    "body": 2,
                    "phases": ["c", "d", "e"],
                    "phase_events": {},
                    "segment_regimes": [
                        {
                            "from_phase": "c",
                            "to_phase": "d",
                            "tags": ["free_flight", "constant_acceleration"],
                        },
                        {
                            "from_phase": "d",
                            "to_phase": "e",
                            "tags": ["free_flight", "constant_acceleration"],
                        },
                    ],
                },
            ],
            known={
                "g": 10,
                "m|b1": 1,
                "m|b2": 1,
                "y|a|b1": 0,
                "vx|a|b1": 0,
                "vy|a|b1": 0,
                "y|c|b2": 0,
                "vx|c|b2": 0,
                "vy|c|b2": 0,
            },
            goals=[{"id": "alpha", "label": "x", "quantity": "dt|a|b|b1", "extra_known": {}}],
        )
        key = store.build_lookup_key(ex)
        # Body 1 has 2 phases; body 2 has 3 phases.
        assert "phase_count:2" in key
        assert "phase_count:3" in key

    def test_distinct_exercises_produce_distinct_keys(self, tmp_path: Path) -> None:
        store = _empty_store(tmp_path)
        k_free_fall = store.build_lookup_key(_free_fall_exercise())
        k_projectile = store.build_lookup_key(_projectile_exercise())
        assert k_free_fall != k_projectile


# ----------------------------------------------------------------------
# query (exact key + tags-only fallback)
# ----------------------------------------------------------------------
class TestQuery:
    def test_empty_store_returns_empty_list(self, tmp_path: Path) -> None:
        store = _empty_store(tmp_path)
        ex = _free_fall_exercise()
        assert store.query(ex) == []

    def test_exact_key_match(self, tmp_path: Path) -> None:
        store = _empty_store(tmp_path)
        ex = _free_fall_exercise()
        store.harvest(
            statement_text="Σώμα μάζας 2 kg αφήνεται να πέσει.",
            wrong_extraction={"foo": "bar"},
            correct_extraction=ex.model_dump(),
            reason="test",
            stage="stage_2_cross_reference",
        )
        results = store.query(ex)
        assert len(results) == 1
        assert results[0].statement == "Σώμα μάζας 2 kg αφήνεται να πέσει."

    def test_tags_only_fallback_when_exact_miss(self, tmp_path: Path) -> None:
        store = _empty_store(tmp_path)
        # Harvest with one shape (free_fall: 2 phases, ground_impact event).
        ff = _free_fall_exercise()
        store.harvest(
            statement_text="orig",
            wrong_extraction={"a": 1},
            correct_extraction=ff.model_dump(),
            reason="r",
            stage="s",
        )
        # Query with a different shape (3 phases, different events) but
        # SAME tags (free_flight + constant_acceleration). Exact key
        # misses; tags-only fallback should return the entry.
        proj = _projectile_exercise()
        results = store.query(proj)
        # The projectile shares free_flight + constant_acceleration tags.
        # Tags-only fallback fires.
        assert len(results) == 1

    def test_filters_low_confidence_entries(self, tmp_path: Path) -> None:
        # Confidence floor: entries with confidence < 0.2 are excluded
        # from query results (kept in file for audit).
        store = _empty_store(tmp_path)
        ff = _free_fall_exercise()
        # Pre-populate two entries via direct internal injection so we
        # can pin their confidence values precisely. Then query.
        store._inject_for_test(
            CorrectionExample(
                id="high",
                statement="A",
                wrong_output={"x": 1},
                correct_output=ff.model_dump(),
                correction_reason="r",
                regime_tags=("free_flight", "constant_acceleration"),
                phase_counts=(2,),
                phase_events=("ground_impact",),
                source="manual",
                confidence=0.9,
            )
        )
        store._inject_for_test(
            CorrectionExample(
                id="low",
                statement="B",
                wrong_output={"x": 2},
                correct_output=ff.model_dump(),
                correction_reason="r",
                regime_tags=("free_flight", "constant_acceleration"),
                phase_counts=(2,),
                phase_events=("ground_impact",),
                source="auto_harvest",
                confidence=0.15,  # below 0.2 floor
            )
        )
        results = store.query(ff)
        ids = [r.id for r in results]
        assert "high" in ids
        assert "low" not in ids  # filtered by floor

    def test_results_sorted_by_confidence_descending(self, tmp_path: Path) -> None:
        store = _empty_store(tmp_path)
        ff = _free_fall_exercise()
        store._inject_for_test(
            CorrectionExample(
                id="medium",
                statement="A",
                wrong_output={"x": 1},
                correct_output=ff.model_dump(),
                correction_reason="r",
                regime_tags=("free_flight", "constant_acceleration"),
                phase_counts=(2,),
                phase_events=("ground_impact",),
                source="manual",
                confidence=0.5,
            )
        )
        store._inject_for_test(
            CorrectionExample(
                id="high",
                statement="B",
                wrong_output={"x": 2},
                correct_output=ff.model_dump(),
                correction_reason="r",
                regime_tags=("free_flight", "constant_acceleration"),
                phase_counts=(2,),
                phase_events=("ground_impact",),
                source="manual",
                confidence=0.9,
            )
        )
        results = store.query(ff)
        assert [r.id for r in results] == ["high", "medium"]


# ----------------------------------------------------------------------
# query_by_text
# ----------------------------------------------------------------------
class TestQueryByText:
    def test_empty_store_returns_empty(self, tmp_path: Path) -> None:
        store = _empty_store(tmp_path)
        assert store.query_by_text("anything") == []

    def test_jaccard_similarity_above_threshold(self, tmp_path: Path) -> None:
        store = _empty_store(tmp_path)
        ff = _free_fall_exercise()
        statement = "Σώμα μάζας 2 kg αφήνεται να πέσει από ύψος 30 m."
        store.harvest(
            statement_text=statement,
            wrong_extraction={"x": 1},
            correct_extraction=ff.model_dump(),
            reason="r",
            stage="s",
        )
        # Query with very similar text (high jaccard) — should match.
        # auto_harvest confidence = 0.6; jaccard ≈ 1.0 → product ≈ 0.6 ≥ 0.18.
        results = store.query_by_text(statement)
        assert len(results) == 1

    def test_jaccard_below_threshold_filtered_out(self, tmp_path: Path) -> None:
        store = _empty_store(tmp_path)
        ff = _free_fall_exercise()
        store.harvest(
            statement_text="Σώμα μάζας 2 kg αφήνεται να πέσει.",
            wrong_extraction={"x": 1},
            correct_extraction=ff.model_dump(),
            reason="r",
            stage="s",
        )
        # Completely unrelated text → very low jaccard → filtered.
        results = store.query_by_text("aaa bbb ccc completely unrelated lorem ipsum dolor sit amet")
        assert results == []

    def test_top_k_zero_returns_empty(self, tmp_path: Path) -> None:
        store = _empty_store(tmp_path)
        ff = _free_fall_exercise()
        store.harvest("Statement", {"x": 1}, ff.model_dump(), reason="r", stage="s")
        # top_k=0 must return empty (not "all entries up to position 0").
        assert store.query_by_text("Statement", top_k=0) == []

    def test_negative_top_k_clamped_to_zero(self, tmp_path: Path) -> None:
        # Defensive contract: negative top_k returns empty rather than
        # falling into Python's negative-slice semantics. Pin this so
        # callers can pass through arbitrary integers without surprise.
        store = _empty_store(tmp_path)
        ff = _free_fall_exercise()
        store.harvest("Statement", {"x": 1}, ff.model_dump(), reason="r", stage="s")
        assert store.query_by_text("Statement", top_k=-1) == []
        assert store.query_by_text("Statement", top_k=-100) == []

    def test_top_k_limit(self, tmp_path: Path) -> None:
        store = _empty_store(tmp_path)
        ff = _free_fall_exercise()
        # Harvest 3 entries with identical statements (all match identically).
        for i in range(3):
            store.harvest(
                statement_text=f"Σώμα μάζας {i} kg αφήνεται να πέσει.",
                wrong_extraction={"x": i},
                correct_extraction=ff.model_dump(),
                reason="r",
                stage="s",
            )
        # top_k=2 → only 2 returned despite 3 matches.
        results = store.query_by_text("Σώμα μάζας 1 kg αφήνεται να πέσει.", top_k=2)
        assert len(results) <= 2

    def test_higher_confidence_ranks_first_when_jaccard_tied(self, tmp_path: Path) -> None:
        # Confidence-weighted ranking: same jaccard, higher confidence wins.
        store = _empty_store(tmp_path)
        ff = _free_fall_exercise()
        statement = "test statement same words"
        # Inject with different confidences but identical statement (so
        # jaccard against query == 1.0 for both).
        store._inject_for_test(
            CorrectionExample(
                id="low_conf",
                statement=statement,
                wrong_output={"x": 1},
                correct_output=ff.model_dump(),
                correction_reason="r",
                regime_tags=("free_flight",),
                phase_counts=(2,),
                phase_events=("ground_impact",),
                source="auto_harvest",
                confidence=0.5,
            )
        )
        store._inject_for_test(
            CorrectionExample(
                id="high_conf",
                statement=statement,
                wrong_output={"x": 2},
                correct_output=ff.model_dump(),
                correction_reason="r",
                regime_tags=("free_flight",),
                phase_counts=(2,),
                phase_events=("ground_impact",),
                source="manual",
                confidence=0.9,
            )
        )
        results = store.query_by_text(statement, top_k=2)
        assert [r.id for r in results] == ["high_conf", "low_conf"]


# ----------------------------------------------------------------------
# harvest — basic behavior
# ----------------------------------------------------------------------
class TestHarvestBasic:
    def test_harvest_appends_correction_with_auto_harvest_source(self, tmp_path: Path) -> None:
        store = _empty_store(tmp_path)
        ff = _free_fall_exercise()
        store.harvest(
            statement_text="stmt",
            wrong_extraction={"a": 1},
            correct_extraction=ff.model_dump(),
            reason="r",
            stage="stage_2_cross_reference",
        )
        results = store.query(ff)
        assert len(results) == 1
        c = results[0]
        assert c.source == "auto_harvest"
        assert c.confidence == 0.6
        assert c.harvested_at is not None  # ISO 8601 string
        assert c.harvest_stage == "stage_2_cross_reference"

    def test_harvest_dedup_identical_triple_is_no_op(self, tmp_path: Path) -> None:
        store = _empty_store(tmp_path)
        ff = _free_fall_exercise()
        wrong = {"a": 1}
        correct = ff.model_dump()
        store.harvest(
            statement_text="stmt",
            wrong_extraction=wrong,
            correct_extraction=correct,
            reason="r",
            stage="s",
        )
        store.harvest(  # same triple
            statement_text="stmt",
            wrong_extraction=wrong,
            correct_extraction=correct,
            reason="r",
            stage="s",
        )
        results = store.query(ff)
        assert len(results) == 1  # not 2

    def test_harvest_preserves_greek_text(self, tmp_path: Path) -> None:
        store = _empty_store(tmp_path)
        ff = _free_fall_exercise()
        greek = "Σώμα μάζας 2 kg αφήνεται να πέσει από ύψος 30 m. Δίνεται g = 10 m/s²."
        store.harvest(
            statement_text=greek,
            wrong_extraction={"x": 1},
            correct_extraction=ff.model_dump(),
            reason="LLM omitted segment_regimes",
            stage="stage_2_cross_reference",
        )
        results = store.query(ff)
        assert len(results) == 1
        assert results[0].statement == greek
        assert results[0].correction_reason == "LLM omitted segment_regimes"


# ----------------------------------------------------------------------
# harvest — confidence reinforce / decay
# ----------------------------------------------------------------------
class TestConfidenceReinforce:
    def test_reinforce_on_same_correct_different_wrong(self, tmp_path: Path) -> None:
        # Same lookup key + same correct_output, different wrong_output:
        # DO NOT add new entry; bump existing confidence:
        # 0.6 → 1 - 0.5 * (1 - 0.6) = 0.8
        store = _empty_store(tmp_path)
        ff = _free_fall_exercise()
        correct = ff.model_dump()
        store.harvest(
            statement_text="A",
            wrong_extraction={"x": 1},
            correct_extraction=correct,
            reason="r",
            stage="s",
        )
        store.harvest(
            statement_text="A",  # same statement
            wrong_extraction={"x": 2},  # DIFFERENT wrong
            correct_extraction=correct,
            reason="r",
            stage="s",
        )
        results = store.query(ff)
        # Asymptotic reinforce: 0.6 → 0.8.
        assert len(results) == 1
        assert abs(results[0].confidence - 0.8) < 1e-9

    def test_reinforce_asymptotic_toward_one(self, tmp_path: Path) -> None:
        # Multiple reinforce cycles: 0.6 → 0.8 → 0.9 → 0.95
        store = _empty_store(tmp_path)
        ff = _free_fall_exercise()
        correct = ff.model_dump()
        for i in range(3):
            store.harvest(
                statement_text="A",
                wrong_extraction={"x": i},
                correct_extraction=correct,
                reason="r",
                stage="s",
            )
        results = store.query(ff)
        # 0.6 → 0.8 → 0.9 → 0.95 after 3 harvests.
        # First harvest writes 0.6. Then 2 reinforce cycles.
        assert abs(results[0].confidence - 0.9) < 1e-9


class TestMixedAgreeingAndDisagreeing:
    """Pin behavior for the mixed case (some existing entries agree, some
    disagree). Spec only covers single-entry; this test was added during
    PR-17 review when the original implementation incorrectly decayed
    agreeing entries instead of reinforcing them.
    """

    def test_mixed_per_entry_handling(self, tmp_path: Path) -> None:
        store = _empty_store(tmp_path)
        ff = _free_fall_exercise()
        correct_a = ff.model_dump()
        correct_b = ff.model_copy(update={"known": {**ff.known, "g": 9.81}}).model_dump()

        # Round 1: write correct_a → 1 entry, conf=0.6.
        store.harvest("S", {"x": 1}, correct_a, reason="r", stage="s")
        # Round 2: write correct_b (disagrees with correct_a) → both decay,
        # new written with conf 0.3. State: [correct_a@0.3, correct_b@0.3].
        store.harvest("S", {"x": 2}, correct_b, reason="r", stage="s")

        entries = store._all_entries_for_test()
        assert len(entries) == 2
        a_idx = next(i for i, e in enumerate(entries) if e.correct_output == correct_a)
        b_idx = next(i for i, e in enumerate(entries) if e.correct_output == correct_b)
        assert abs(entries[a_idx].confidence - 0.3) < 1e-9
        assert abs(entries[b_idx].confidence - 0.3) < 1e-9

        # Round 3: write correct_a again. Existing matches: one agrees
        # (correct_a entry), one disagrees (correct_b entry). Per-entry
        # rule:
        #   - correct_a entry @ 0.3 → REINFORCE: 1 - 0.5*(1 - 0.3) = 0.65
        #   - correct_b entry @ 0.3 → DECAY: 0.3 * 0.5 = 0.15
        #   - Disagreement existed, so a new entry IS written with conf 0.3.
        store.harvest("S", {"x": 3}, correct_a, reason="r", stage="s")
        entries = store._all_entries_for_test()
        # Now 3 entries: original correct_a (reinforced), original correct_b
        # (decayed), and the new correct_a duplicate (decayed-from-0.6).
        assert len(entries) == 3

        a_entries = [e for e in entries if e.correct_output == correct_a]
        b_entries = [e for e in entries if e.correct_output == correct_b]
        assert len(a_entries) == 2  # original (reinforced) + new (decayed)
        assert len(b_entries) == 1

        # Original correct_a should have been REINFORCED to 0.65 (NOT
        # decayed to 0.15 — that was the original bug).
        a_confs = sorted(e.confidence for e in a_entries)
        # One at 0.3 (the new one), one at 0.65 (reinforced).
        assert abs(a_confs[0] - 0.3) < 1e-9
        assert abs(a_confs[1] - 0.65) < 1e-9
        # correct_b decayed once more to 0.15.
        assert abs(b_entries[0].confidence - 0.15) < 1e-9


class TestConfidenceDecay:
    def test_decay_on_same_key_different_correct(self, tmp_path: Path) -> None:
        # Same lookup key + DIFFERENT correct_output:
        # Both entries' confidence multiplied by 0.5.
        # Existing: 0.6 → 0.3. New: written with 0.6 * 0.5 = 0.3.
        # The two correct_extraction dicts must produce the same
        # lookup key (= same regime tags + phase counts + events) but
        # differ in some field that does NOT change the key (e.g.
        # numeric value in `known`). ParsedExercise has extra="forbid"
        # so we can't add unknown fields.
        store = _empty_store(tmp_path)
        ff = _free_fall_exercise()
        correct_a = ff.model_dump()
        # `correct_b` differs only in a `known` numeric value — same
        # body_timelines structure → same lookup key, but as a dict
        # equality check `correct_a != correct_b`.
        correct_b = ff.model_copy(update={"known": {**ff.known, "g": 9.81}}).model_dump()
        assert correct_a != correct_b  # sanity: they really differ
        store.harvest(
            statement_text="X",
            wrong_extraction={"y": 1},
            correct_extraction=correct_a,
            reason="r",
            stage="s",
        )
        store.harvest(
            statement_text="X",
            wrong_extraction={"y": 2},
            correct_extraction=correct_b,  # different
            reason="r",
            stage="s",
        )
        # Both entries should now exist with confidence 0.3.
        # Note: query filters at confidence < 0.2, so 0.3 entries DO appear.
        all_entries = store._all_entries_for_test()
        # Both must be present.
        assert len(all_entries) == 2
        for c in all_entries:
            assert abs(c.confidence - 0.3) < 1e-9


# ----------------------------------------------------------------------
# Capacity cap + LRU eviction
# ----------------------------------------------------------------------
class TestCapacityCap:
    def test_pure_auto_harvest_cap_evicts_oldest(self, tmp_path: Path) -> None:
        # Pre-populate 500 auto-harvest entries with sequential
        # harvested_at timestamps, then harvest the 501st.
        # The oldest (smallest harvested_at) should be evicted.
        store = _empty_store(tmp_path)
        ff = _free_fall_exercise()
        # 500 entries with distinct (statement, wrong, correct) triples
        # so they don't dedup or collide on the same key.
        for i in range(500):
            store._inject_for_test(
                CorrectionExample(
                    id=f"old-{i}",
                    statement=f"stmt-{i}",
                    wrong_output={"x": i},
                    correct_output={"y": i},
                    correction_reason="r",
                    regime_tags=("free_flight", "constant_acceleration"),
                    phase_counts=(2,),
                    phase_events=("ground_impact",),
                    source="auto_harvest",
                    harvested_at=f"2026-01-01T00:00:{i:02d}Z"
                    if i < 60
                    else f"2026-01-01T00:{i // 60:02d}:{i % 60:02d}Z",
                    confidence=0.6,
                )
            )
        # Now harvest 501st — must evict oldest (harvested_at min).
        store.harvest(
            statement_text="new",
            wrong_extraction={"x": 999},
            correct_extraction=ff.model_dump(),
            reason="r",
            stage="s",
        )
        all_entries = store._all_entries_for_test()
        assert len(all_entries) == 500  # cap maintained
        ids = {c.id for c in all_entries}
        assert "old-0" not in ids  # oldest evicted
        assert "old-499" in ids  # newest survives

    def test_pinned_manual_survives_eviction(self, tmp_path: Path) -> None:
        # 1 manual entry pre-pinned + 499 auto_harvest. Harvest 501st →
        # oldest auto_harvest evicted; manual untouched.
        store = _empty_store(tmp_path)
        ff = _free_fall_exercise()
        store._inject_for_test(
            CorrectionExample(
                id="pinned-manual",
                statement="manual",
                wrong_output={"m": 1},
                correct_output={"m": 2},
                correction_reason="r",
                regime_tags=("free_flight",),
                phase_counts=(2,),
                phase_events=(),
                source="manual",
                confidence=1.0,
            )
        )
        for i in range(499):
            store._inject_for_test(
                CorrectionExample(
                    id=f"auto-{i}",
                    statement=f"a-{i}",
                    wrong_output={"x": i},
                    correct_output={"y": i},
                    correction_reason="r",
                    regime_tags=("free_flight",),
                    phase_counts=(2,),
                    phase_events=("ground_impact",),
                    source="auto_harvest",
                    harvested_at=f"2026-01-01T00:00:{i % 60:02d}Z"
                    if i < 60
                    else f"2026-01-01T00:{(i // 60) % 60:02d}:{i % 60:02d}Z",
                    confidence=0.6,
                )
            )
        store.harvest(
            statement_text="new",
            wrong_extraction={"x": 9999},
            correct_extraction=ff.model_dump(),
            reason="r",
            stage="s",
        )
        all_entries = store._all_entries_for_test()
        assert len(all_entries) == 500
        ids = {c.id for c in all_entries}
        assert "pinned-manual" in ids  # manual NEVER evicted

    def test_all_manual_full_store_raises(self, tmp_path: Path) -> None:
        # 500 manual entries + 1 auto harvest → CorrectionStoreFull.
        store = _empty_store(tmp_path)
        ff = _free_fall_exercise()
        for i in range(500):
            store._inject_for_test(
                CorrectionExample(
                    id=f"m-{i}",
                    statement=f"m-{i}",
                    wrong_output={"x": i},
                    correct_output={"y": i},
                    correction_reason="r",
                    regime_tags=("free_flight",),
                    phase_counts=(2,),
                    phase_events=(),
                    source="manual",
                    confidence=1.0,
                )
            )
        with pytest.raises(CorrectionStoreFull):
            store.harvest(
                statement_text="new",
                wrong_extraction={"x": 9999},
                correct_extraction=ff.model_dump(),
                reason="r",
                stage="s",
            )


# ----------------------------------------------------------------------
# Persistence + atomic write
# ----------------------------------------------------------------------
class TestPersistence:
    def test_atomic_write_uses_os_replace(self, tmp_path: Path) -> None:
        store = _empty_store(tmp_path)
        ff = _free_fall_exercise()
        with patch("os.replace") as mock_replace:
            store.harvest(
                statement_text="x",
                wrong_extraction={"a": 1},
                correct_extraction=ff.model_dump(),
                reason="r",
                stage="s",
            )
            # os.replace must be called at least once during the harvest
            # (atomic .tmp → final swap per pr-details PR-17 §9).
            assert mock_replace.called

    def test_round_trip_save_load_save_load(self, tmp_path: Path) -> None:
        path = tmp_path / "corrections.json"
        path.write_text(
            json.dumps({"schema_version": 1, "corrections": []}),
            encoding="utf-8",
        )
        ff = _free_fall_exercise()
        store_a = PhysicsCorrectionStore(path)
        store_a.harvest(
            statement_text="round-trip",
            wrong_extraction={"x": 1},
            correct_extraction=ff.model_dump(),
            reason="r",
            stage="s",
        )
        # Re-construct from the same path → should load the harvested entry.
        store_b = PhysicsCorrectionStore(path)
        results = store_b.query(ff)
        assert len(results) == 1
        assert results[0].statement == "round-trip"

    def test_initial_empty_corrections_json_shape(self, tmp_path: Path) -> None:
        # PR-17 §10: corrections.json ships as
        # {"schema_version": 1, "corrections": []}.
        path = tmp_path / "fresh.json"
        # Construct against a path that doesn't exist yet, OR provide a
        # default factory. The store should accept missing-file as
        # "empty store" OR provide an initialise call. Pin spec:
        # PR-17 doc says «Loaded once per construction». Construct
        # against an explicit empty-shape file.
        path.write_text(json.dumps({"schema_version": 1, "corrections": []}), encoding="utf-8")
        store = PhysicsCorrectionStore(path)
        ff = _free_fall_exercise()
        assert store.query(ff) == []

    def test_utf8_ensure_ascii_false_on_disk(self, tmp_path: Path) -> None:
        store = _empty_store(tmp_path)
        ff = _free_fall_exercise()
        greek = "Σώμα μάζας 2 kg"
        store.harvest(
            statement_text=greek,
            wrong_extraction={"x": 1},
            correct_extraction=ff.model_dump(),
            reason="r",
            stage="s",
        )
        path = tmp_path / "corrections.json"
        on_disk = path.read_text(encoding="utf-8")
        # Greek must appear LITERALLY in the file (not as escaped \u sequences).
        assert greek in on_disk


# ----------------------------------------------------------------------
# Module surface
# ----------------------------------------------------------------------
class TestModuleSurface:
    def test_public_exports(self) -> None:
        from prototype_v3.subject_modules.physics.ingestion import correction_store

        for name in ("CorrectionExample", "CorrectionStoreFull", "PhysicsCorrectionStore"):
            assert hasattr(correction_store, name), f"missing public export {name!r}"
            assert name in correction_store.__all__
