"""Persistent store for curated ingestion correction examples.

Each correction captures a real LLM mistake, the reason it was wrong,
and the correct output. These are used as dynamic few-shot examples
in the extraction prompt.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Sequence


_DEFAULT_STORE_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "correction_examples.jsonl"


@dataclass(frozen=True)
class CorrectionExample:
    """One curated correction from a real ingestion mistake."""

    # The original exercise statement text
    statement: str

    # What the LLM returned (wrong)
    wrong_output: dict

    # What it SHOULD have returned (correct)
    correct_output: dict

    # Brief human explanation of what went wrong and why
    correction_reason: str

    # Tags for retrieval relevance (e.g. ["vertical", "ambiguous_symbol", "free_fall"])
    tags: tuple[str, ...] = field(default_factory=tuple)

    # Optional: which scenario this applies to
    scenario_id: str = ""


def save_correction(
    example: CorrectionExample,
    *,
    store_path: Path | str | None = None,
) -> Path:
    """Append one correction example to the JSONL store.

    Creates the file and parent directories if they don't exist.
    Returns the path to the store file.
    """
    path = Path(store_path or _DEFAULT_STORE_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)

    record = asdict(example)
    # Convert tuple to list for JSON serialization
    record["tags"] = list(record["tags"])

    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")

    return path


def load_corrections(
    *,
    store_path: Path | str | None = None,
) -> list[CorrectionExample]:
    """Load all correction examples from the JSONL store."""
    path = Path(store_path or _DEFAULT_STORE_PATH)
    if not path.exists():
        return []

    examples: list[CorrectionExample] = []
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            record = json.loads(line)
            record["tags"] = tuple(record.get("tags", ()))
            examples.append(CorrectionExample(**record))
    return examples


def find_relevant_corrections(
    *,
    scenario_id: str = "",
    regime_tags: Sequence[str] = (),
    max_results: int = 3,
    store_path: Path | str | None = None,
) -> list[CorrectionExample]:
    """Find the most relevant correction examples for a given context.

    Scoring: exact scenario_id match = 3 points, each matching tag = 1 point.
    Returns up to max_results, sorted by relevance (highest first).
    """
    all_examples = load_corrections(store_path=store_path)
    if not all_examples:
        return []

    tag_set = set(regime_tags)
    scored: list[tuple[int, CorrectionExample]] = []

    for ex in all_examples:
        score = 0
        if scenario_id and ex.scenario_id == scenario_id:
            score += 3
        score += len(set(ex.tags) & tag_set)
        # Even with score 0, the example has some value
        scored.append((score, ex))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [ex for _, ex in scored[:max_results]]


def format_correction_for_prompt(example: CorrectionExample) -> str:
    """Format one correction example as a prompt-ready string."""
    wrong = json.dumps(example.wrong_output, ensure_ascii=False)
    correct = json.dumps(example.correct_output, ensure_ascii=False)
    return (
        f"Statement: \"{example.statement}\"\n"
        f"WRONG output: {wrong}\n"
        f"Reason: {example.correction_reason}\n"
        f"CORRECT output: {correct}"
    )
