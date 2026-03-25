"""Tests for the correction example store and prompt injection."""

from __future__ import annotations

from prototype_v2.llm_ingestion.engine.correction_store import (
    CorrectionExample,
    find_relevant_corrections,
    format_correction_for_prompt,
    load_corrections,
    save_correction,
)
from prototype_v2.llm_ingestion.engine.prompt_builder import (
    build_statement_ingestion_prompt,
)


def _make_example(
    *,
    statement: str = "A body falls from 10 m.",
    scenario_id: str = "",
    tags: tuple[str, ...] = (),
    reason: str = "wrong scenario",
) -> CorrectionExample:
    return CorrectionExample(
        statement=statement,
        wrong_output={"scenario_id": "wrong"},
        correct_output={"scenario_id": "correct"},
        correction_reason=reason,
        tags=tags,
        scenario_id=scenario_id,
    )


def test_save_and_load_correction(tmp_path):
    store = tmp_path / "store.jsonl"
    example = _make_example(
        scenario_id="free_fall",
        tags=("vertical", "free_flight"),
        reason="Used horizontal_launch instead of free_fall",
    )

    save_correction(example, store_path=store)
    loaded = load_corrections(store_path=store)

    assert len(loaded) == 1
    ex = loaded[0]
    assert ex.statement == example.statement
    assert ex.wrong_output == example.wrong_output
    assert ex.correct_output == example.correct_output
    assert ex.correction_reason == example.correction_reason
    assert ex.tags == ("vertical", "free_flight")
    assert ex.scenario_id == "free_fall"


def test_find_relevant_by_scenario(tmp_path):
    store = tmp_path / "store.jsonl"
    save_correction(_make_example(scenario_id="free_fall"), store_path=store)
    save_correction(_make_example(scenario_id="horizontal_launch"), store_path=store)
    save_correction(_make_example(scenario_id="oblique_launch"), store_path=store)

    results = find_relevant_corrections(
        scenario_id="free_fall",
        max_results=3,
        store_path=store,
    )

    assert len(results) == 3
    assert results[0].scenario_id == "free_fall"


def test_find_relevant_by_tags(tmp_path):
    store = tmp_path / "store.jsonl"
    save_correction(
        _make_example(tags=("vertical", "free_flight"), reason="a"),
        store_path=store,
    )
    save_correction(
        _make_example(tags=("horizontal",), reason="b"),
        store_path=store,
    )
    save_correction(
        _make_example(tags=("vertical", "energy"), reason="c"),
        store_path=store,
    )

    results = find_relevant_corrections(
        regime_tags=("vertical", "free_flight"),
        max_results=3,
        store_path=store,
    )

    assert len(results) == 3
    # The one with 2 matching tags should rank first
    assert results[0].correction_reason == "a"
    # The one with 1 matching tag second
    assert results[1].correction_reason == "c"
    # The one with 0 matching tags last
    assert results[2].correction_reason == "b"


def test_format_correction_for_prompt():
    example = _make_example(
        statement="Drop from 20 m",
        reason="Used wrong scenario",
    )

    formatted = format_correction_for_prompt(example)

    assert 'Statement: "Drop from 20 m"' in formatted
    assert "WRONG output:" in formatted
    assert "Reason: Used wrong scenario" in formatted
    assert "CORRECT output:" in formatted


def test_prompt_builder_injects_corrections(tmp_path):
    store = tmp_path / "store.jsonl"
    save_correction(
        _make_example(reason="misidentified scenario"),
        store_path=store,
    )

    prompt = build_statement_ingestion_prompt(
        "A body falls from 20 m.",
        max_corrections=1,
        correction_store_path=str(store),
    )

    assert "Common mistakes to avoid" in prompt
    assert "misidentified scenario" in prompt


def test_prompt_builder_no_corrections_no_section(tmp_path):
    store = tmp_path / "store.jsonl"
    save_correction(
        _make_example(reason="some mistake"),
        store_path=store,
    )

    prompt = build_statement_ingestion_prompt(
        "A body falls from 20 m.",
        max_corrections=0,
        correction_store_path=str(store),
    )

    assert "Common mistakes" not in prompt
