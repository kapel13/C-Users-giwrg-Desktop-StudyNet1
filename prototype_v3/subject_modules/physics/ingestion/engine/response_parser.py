"""physics/ingestion/engine/response_parser.py — LLM JSON → ParsedExercise.

Per ARCHITECTURE.md §"response_parser.py" + pr-details PR-16.

Public API
----------
parse_extraction(raw_json_str: str) -> ParsedExercise
    Deserialize the LLM's Step-2 structured-output JSON envelope into a
    Pydantic-validated `ParsedExercise`. With Anthropic structured outputs
    (tool-use mechanism) the JSON is canonical and parses directly; this
    function adds light recovery for the one shape the legacy LLM markdown
    era produced:
      - Outer Markdown code fence wrapping clean JSON, with the fence on
        its own line: ```\\n{...}\\n``` or ```json\\n{...}\\n```.
      - Optional leading/trailing whitespace around the fence.
      - The language tag after ``` is ignored (`json`, `javascript`, `python`,
        even no tag — all accepted).

    NOT supported (pathological cases that fall through to ValidationError):
      - Prose BEFORE the opening fence: «Here is the JSON: ```json{...}```».
      - Prose AFTER the closing fence: «```json{...}``` Note: ...».
      - Single-line fence (no newline after opening): «```json {...} ```».

    Rationale for the narrow contract: Anthropic tool-use returns clean
    JSON without fences or prose. Code-fence stripping is purely defensive
    against an adapter that wraps raw model text. Aggressive prose-extraction
    (find first `{`, last `}`) risks pulling JSON-like substrings out of
    Greek prose — false positives are worse than failed parses. The caller
    (`ingest_statement`) catches `ValidationError` and routes to the Stage 2
    retry loop, so failed parses do not silently corrupt downstream state.

    Raises pydantic.ValidationError on:
      - Malformed JSON (parse failure)
      - Schema violations (wrong type, missing required field, unknown enum)
      - Stage 1 cross-reference rule failures (e.g. unknown phase in
        regime, unknown phase in event, etc. — see
        ParsedExercise.validate_structure)

The `ingest_statement` use case wraps this with retry logic per RQ-16
(Stage 2 retry escalation). Errors raised here are unrecoverable Stage 1
failures — the LLM's output is structurally invalid and no retry shape
can fix it without re-prompting the model from scratch.

Imports per pr-details:
  ParsedExercise ← physics.domain.parsed_exercise
"""

from __future__ import annotations

from prototype_v3.subject_modules.physics.domain.parsed_exercise import ParsedExercise


def parse_extraction(raw_json_str: str) -> ParsedExercise:
    """Parse the raw Step-2 JSON envelope into a `ParsedExercise`.

    The Anthropic adapter's tool-use mechanism returns clean JSON, so the
    happy path is `model_validate_json(raw_json_str)`. This wrapper
    additionally tolerates:
      - Markdown code fences (`` ```json ... ``` ``) — defensive against
        adapters that don't unwrap them.
      - Leading/trailing whitespace.
    """
    cleaned = _strip_code_fences(raw_json_str)
    return ParsedExercise.model_validate_json(cleaned)


def _strip_code_fences(s: str) -> str:
    """Remove a single pair of leading + trailing Markdown code fences.

    Handles three shapes:
      - ```json\\n{...}\\n```
      - ```\\n{...}\\n```
      - {...}     (no fence — passthrough)

    Whitespace around the fences is tolerated. Multiple fence pairs are
    NOT supported — the function strips at most one outer pair.
    """
    s = s.strip()
    if not s.startswith("```"):
        return s
    # Find the first newline after the opening fence (skips the optional
    # language tag, e.g. "```json").
    nl = s.find("\n")
    if nl == -1:
        # Single-line ```...``` — degenerate; treat as no-fence.
        return s
    body = s[nl + 1 :]
    # Strip trailing fence if present.
    if body.rstrip().endswith("```"):
        body = body.rstrip()[:-3]
    return body.strip()


__all__ = ["parse_extraction"]
