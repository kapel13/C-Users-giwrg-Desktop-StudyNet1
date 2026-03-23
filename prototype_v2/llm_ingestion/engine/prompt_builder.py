"""Prompt builders for statement-to-structured-context extraction."""

from __future__ import annotations


def build_statement_ingestion_prompt(statement_text: str) -> str:
    """Build a minimal prompt for extracting scenario/givens/goal hints."""

    return (
        "Read the physics exercise statement and extract:\n"
        "1. scenario_id suggestion\n"
        "2. body_count\n"
        "3. phase_count suggestion\n"
        "4. givens as objects with symbol and numeric value when present"
        " (fallback to plain symbols if a value cannot be extracted)\n"
        "5. goal as plain symbol\n\n"
        f"Statement:\n{statement_text.strip()}"
    )
