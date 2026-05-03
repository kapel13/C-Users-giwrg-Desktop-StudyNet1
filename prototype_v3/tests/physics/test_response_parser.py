"""Tests for `physics/ingestion/engine/response_parser.py` (PR-16).

Per ARCHITECTURE.md §"response_parser.py" + pr-details PR-16.

Coverage:
  - Plain JSON (no fence) → parses cleanly.
  - Markdown code fence ` ```json...``` ` → fence stripped, then parses.
  - Bare code fence ` ```...``` ` (no language tag) → fence stripped.
  - Leading/trailing whitespace → tolerated.
  - Greek UTF-8 statement labels round-trip cleanly.
  - Malformed JSON → pydantic.ValidationError raised.
  - Truncated JSON → pydantic.ValidationError raised.
  - Empty / whitespace-only → pydantic.ValidationError raised.
  - Invalid schema (Pydantic ValidationError surfaces) → raised, not swallowed.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from prototype_v3.subject_modules.physics.domain.parsed_exercise import ParsedExercise
from prototype_v3.subject_modules.physics.ingestion.engine.response_parser import (
    parse_extraction,
)

# Reusable minimal valid ParsedExercise JSON (free-fall pattern, single goal).
_VALID_JSON = (
    '{"body_timelines":[{"body":1,"phases":["drop_0","impact_1"],'
    '"phase_events":{"impact_1":"ground_impact"},'
    '"segment_regimes":[{"from_phase":"drop_0","to_phase":"impact_1",'
    '"tags":["free_flight","constant_acceleration"]}]}],'
    '"known":{"m|b1":2,"g":10,"y|drop_0|b1":30,"vx|drop_0|b1":0,"vy|drop_0|b1":0},'
    '"goals":[{"id":"alpha","label":"ταχύτητα","quantity":"vy|impact_1|b1","extra_known":{}}]}'
)


# ----------------------------------------------------------------------
# Happy paths
# ----------------------------------------------------------------------
class TestPlainJson:
    def test_plain_json_parses(self) -> None:
        result = parse_extraction(_VALID_JSON)
        assert isinstance(result, ParsedExercise)
        assert len(result.body_timelines) == 1
        assert len(result.goals) == 1
        assert result.goals[0].id == "alpha"

    def test_plain_json_preserves_greek_text(self) -> None:
        result = parse_extraction(_VALID_JSON)
        assert result.goals[0].label == "ταχύτητα"

    def test_leading_trailing_whitespace_tolerated(self) -> None:
        wrapped = f"   \n  {_VALID_JSON}  \n  "
        result = parse_extraction(wrapped)
        assert isinstance(result, ParsedExercise)


# ----------------------------------------------------------------------
# Code fence stripping
# ----------------------------------------------------------------------
class TestCodeFenceStripping:
    def test_json_lang_fence_stripped(self) -> None:
        wrapped = f"```json\n{_VALID_JSON}\n```"
        result = parse_extraction(wrapped)
        assert isinstance(result, ParsedExercise)

    def test_bare_fence_stripped(self) -> None:
        wrapped = f"```\n{_VALID_JSON}\n```"
        result = parse_extraction(wrapped)
        assert isinstance(result, ParsedExercise)

    def test_fence_with_surrounding_whitespace(self) -> None:
        wrapped = f"  \n```json\n{_VALID_JSON}\n```  \n"
        result = parse_extraction(wrapped)
        assert isinstance(result, ParsedExercise)

    def test_no_trailing_fence_still_parses(self) -> None:
        # Edge case: opening fence but missing closing → strip leading fence
        # only, attempt parse on whatever remains.
        wrapped = f"```json\n{_VALID_JSON}"
        result = parse_extraction(wrapped)
        assert isinstance(result, ParsedExercise)

    def test_unrecognized_language_tag_still_strips(self) -> None:
        # The language tag after ``` is ignored — `python`, `javascript`,
        # bare, etc. all accepted (the tag content has no semantic meaning
        # to the parser; only the fence itself is a marker).
        for tag in ("javascript", "python", "ts", ""):
            wrapped = f"```{tag}\n{_VALID_JSON}\n```"
            result = parse_extraction(wrapped)
            assert isinstance(result, ParsedExercise), f"failed for tag {tag!r}"


# ----------------------------------------------------------------------
# Contract boundary — pathological cases that DO fail (documented)
# ----------------------------------------------------------------------
class TestPathologicalCasesFailLoudly:
    """The fence-stripper handles the «outer fence on its own line»
    shape only. These pathological cases fall through to ValidationError
    by design — see `parse_extraction` docstring rationale. The tests
    pin the failure behavior so a future "more aggressive recovery"
    refactor must consciously revisit each case (and its risk of
    extracting wrong content from prose).
    """

    def test_prose_after_closing_fence_fails(self) -> None:
        # Trailing prose after the closing fence is not stripped;
        # the parse fails on the trailing characters.
        wrapped = f"```json\n{_VALID_JSON}\n```\nNote: the body falls."
        with pytest.raises(ValidationError):
            parse_extraction(wrapped)

    def test_prose_before_opening_fence_fails(self) -> None:
        # Leading prose means the string does not start with ```;
        # the fence-stripper does nothing and the parse fails.
        wrapped = f"Here is the JSON:\n```json\n{_VALID_JSON}\n```"
        with pytest.raises(ValidationError):
            parse_extraction(wrapped)

    def test_single_line_fence_fails(self) -> None:
        # `\`\`\`json {...} \`\`\`` (no newline after opening fence)
        # — the stripper requires a newline as the language-tag terminator.
        wrapped = f"```json {_VALID_JSON} ```"
        with pytest.raises(ValidationError):
            parse_extraction(wrapped)


# ----------------------------------------------------------------------
# Failure modes
# ----------------------------------------------------------------------
class TestFailureModes:
    def test_malformed_json_raises_validation_error(self) -> None:
        with pytest.raises(ValidationError):
            parse_extraction('{"this is": not valid json')

    def test_truncated_json_raises_validation_error(self) -> None:
        truncated = _VALID_JSON[:-50]  # chop off the closing braces
        with pytest.raises(ValidationError):
            parse_extraction(truncated)

    def test_empty_string_raises_validation_error(self) -> None:
        with pytest.raises(ValidationError):
            parse_extraction("")

    def test_whitespace_only_raises_validation_error(self) -> None:
        with pytest.raises(ValidationError):
            parse_extraction("   \n  \t  ")

    def test_invalid_schema_raises_validation_error(self) -> None:
        # Missing required `body_timelines` field.
        bad = '{"known":{},"goals":[]}'
        with pytest.raises(ValidationError):
            parse_extraction(bad)

    def test_unknown_relation_kind_raises_validation_error(self) -> None:
        # ParsedExercise enforces RelationSpec.kind ∈ canonical list.
        bad = _VALID_JSON.rstrip("}") + (
            ',"relations":[{"kind":"same_BOGUS","body_a":1,"body_b":2,"phase_a":"x","phase_b":"y"}]}'
        )
        with pytest.raises(ValidationError):
            parse_extraction(bad)


# ----------------------------------------------------------------------
# Round-trip
# ----------------------------------------------------------------------
class TestRoundTrip:
    def test_dump_then_parse_returns_equivalent_model(self) -> None:
        ex_a = parse_extraction(_VALID_JSON)
        ex_b = parse_extraction(ex_a.model_dump_json())
        assert ex_a.model_dump_json() == ex_b.model_dump_json()


# ----------------------------------------------------------------------
# Module surface
# ----------------------------------------------------------------------
def test_response_parser_module_exports_parse_extraction() -> None:
    from prototype_v3.subject_modules.physics.ingestion.engine import response_parser

    assert hasattr(response_parser, "parse_extraction")
    assert "parse_extraction" in response_parser.__all__
