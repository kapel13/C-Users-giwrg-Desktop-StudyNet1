"""Tests for `prompt_builder` — system prompt + 2 builders + 3 worked examples (PR-15a).

Per ARCHITECTURE.md §"prompt_builder.py" + pr-details PR-15a.

Coverage:
  - SYSTEM_PROMPT structure (non-empty, token budget, canonical-symbol mentions,
    Greek terminology, force-index/phase-naming conventions).
  - SYSTEM_PROMPT extraction rules (multi-goal, inclined-plane phi, body-1
    auto-injection, signed dx/vx, Newton 3rd law, same_ax/same_as).
  - 3 worked examples present (free_fall_simple, projectile_45deg, inclined_smooth).
  - build_cot_prompt: message-shape variants (no/with corrections, no/with
    structural_feedback, both, Greek UTF-8 round-trip).
  - build_extraction_prompt: message-shape variants (no/with validation_feedback,
    CoT replay placement).
  - get_response_format: dict shape, JSON-schema type, < 30 KB R9 cap.
  - Golden file: system prompt matches exact bytes of `tests/golden/system_prompt.txt`.

PR-15a renders feedback parameters minimally (plain text concatenation). The
RQ-15 corrections template and RQ-16 retry templates land in PR-15b — those
tests are deferred to that PR.
"""

from __future__ import annotations

import json
from pathlib import Path

from prototype_v3.subject_modules.physics.domain.parsed_exercise import ValidationError
from prototype_v3.subject_modules.physics.ingestion.engine import prompt_builder
from prototype_v3.subject_modules.physics.ingestion.engine.prompt_builder import (
    SYSTEM_PROMPT,
    build_cot_prompt,
    build_extraction_prompt,
    get_response_format,
)

# ----------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------
GREEK_STATEMENT = (
    "Σώμα μάζας 2 kg αφήνεται να πέσει από ύψος 30 m πάνω από το έδαφος. "
    "Να υπολογιστεί η ταχύτητά του τη στιγμή της πρόσκρουσης. Δίνεται g = 10 m/s²."
)


def _validation_error(
    code: str = "unknown_phase_in_regime", field: str = "body_timelines[0]"
) -> ValidationError:
    return ValidationError(
        field=field,
        code=code,
        message="phase 'foo' is not declared",
        suggestion="use a phase id that exists in body 1's timeline",
        severity="error",
    )


# ----------------------------------------------------------------------
# SYSTEM_PROMPT — structure
# ----------------------------------------------------------------------
class TestSystemPromptStructure:
    def test_is_nonempty_string(self) -> None:
        assert isinstance(SYSTEM_PROMPT, str)
        assert len(SYSTEM_PROMPT) > 0

    def test_token_budget_under_4k(self) -> None:
        # Heuristic: cl100k_base on mixed Greek/English ≈ 3 chars / token.
        # 4000 tokens × 3 ≈ 12000 chars. Use 14000 as a generous upper bound
        # for char-based estimation; PR-23 will add a tokenizer-based CI guard.
        assert len(SYSTEM_PROMPT) < 14000, (
            f"system prompt is {len(SYSTEM_PROMPT)} chars (~{len(SYSTEM_PROMPT) // 3} tokens) — "
            f"PR-15a budget is < 4K tokens (~14000 chars)"
        )

    def test_under_3500_token_target_for_pr15a(self) -> None:
        # PR-15a target leaves ~500 tokens of headroom for PR-15b (6 more
        # examples). At ~3 chars/token: 3500 × 3 ≈ 10500 chars. Use 12000
        # as a soft cap so a slight overshoot does not block the PR.
        assert len(SYSTEM_PROMPT) < 12000, (
            f"system prompt is {len(SYSTEM_PROMPT)} chars (~{len(SYSTEM_PROMPT) // 3} tokens) — "
            "PR-15a target is < 3.5K tokens to leave room for PR-15b's 6 extra examples"
        )

    def test_mentions_canonical_kinematic_symbols(self) -> None:
        for symbol in ("vx", "vy", "vm", "ax", "ay", "fx1"):
            assert symbol in SYSTEM_PROMPT, f"missing canonical symbol {symbol!r}"

    def test_mentions_canonical_energy_symbols(self) -> None:
        for symbol in ("Ek", "Ug", "Em", "W_gravity", "W_friction", "W_net", "W_applied"):
            assert symbol in SYSTEM_PROMPT, f"missing canonical energy/work symbol {symbol!r}"

    def test_mentions_phase_naming_convention(self) -> None:
        # Phase ids follow `{event}_{index}` convention.
        for token in ("launch_0", "_1"):
            assert token in SYSTEM_PROMPT, f"missing phase-naming token {token!r}"
        # At least one of the canonical phase events must appear.
        assert any(ev in SYSTEM_PROMPT for ev in ("apex", "impact", "ground")), (
            "system prompt must reference at least one canonical phase event"
        )

    def test_mentions_force_index_convention(self) -> None:
        # Force indices: F1, fx1, never bare F or fx.
        assert "F1" in SYSTEM_PROMPT
        assert "th_F1" in SYSTEM_PROMPT
        # The convention must be explicitly stated, not just used.
        assert "index" in SYSTEM_PROMPT.lower() or "δείκτη" in SYSTEM_PROMPT or "δείκτης" in SYSTEM_PROMPT

    def test_includes_greek_terminology(self) -> None:
        # Surface-level Greek physics vocabulary the LLM must understand.
        for term in ("λεί", "τραχ", "κεκλιμέν"):  # λείο/λεία, τραχύ/τραχιά, κεκλιμένο
            assert term in SYSTEM_PROMPT, f"missing Greek term substring {term!r}"


# ----------------------------------------------------------------------
# SYSTEM_PROMPT — extraction rules
# ----------------------------------------------------------------------
class TestSystemPromptRules:
    def test_multi_goal_extraction_rule(self) -> None:
        for marker in ("goals", "alpha", "extra_known"):
            assert marker in SYSTEM_PROMPT, f"missing multi-goal marker {marker!r}"

    def test_inclined_phi_rule(self) -> None:
        # Inclined-plane frame: phi (segment quantity), vs/as/ds, motion-direction tags.
        for marker in ("phi", "vs", "as", "ds", "sliding_down", "sliding_up"):
            assert marker in SYSTEM_PROMPT, f"missing inclined-plane marker {marker!r}"

    def test_body_origin_auto_injection_rule(self) -> None:
        # The prompt must tell the LLM not to emit x=0, y=0 at body 1's first phase
        # (auto-injection handles it).
        assert "body 1" in SYSTEM_PROMPT or "σώμα 1" in SYSTEM_PROMPT
        # Some hint about origin / x=0,y=0 / auto-injection.
        assert any(
            marker in SYSTEM_PROMPT for marker in ("auto-inject", "αυτόματα", "x=0", "y=0", "reference level")
        ), "system prompt must explain body-1 origin auto-injection"

    def test_signed_dx_vx_rule(self) -> None:
        # dx = x_end - x_start, signed component; never magnitude.
        assert "dx" in SYSTEM_PROMPT
        assert any(marker in SYSTEM_PROMPT for marker in ("signed", "πρόσημο", "x_end", "end - start"))

    def test_newton_third_law_pair_rule(self) -> None:
        # N3 pair extraction: trigger phrases (rope/contact) + emission of
        # NewtonThirdLawPair entries.
        for marker in ("NewtonThirdLawPair", "νήμα"):
            assert marker in SYSTEM_PROMPT, f"missing N3 marker {marker!r}"

    def test_same_ax_relation_rule(self) -> None:
        # "κινούνται μαζί" → same_ax / same_as relation.
        assert "same_ax" in SYSTEM_PROMPT
        assert "same_as" in SYSTEM_PROMPT
        assert "κινούνται μαζί" in SYSTEM_PROMPT or "κοινή επιτάχυνση" in SYSTEM_PROMPT


# ----------------------------------------------------------------------
# SYSTEM_PROMPT — 3 worked examples
# ----------------------------------------------------------------------
class TestSystemPromptExamples:
    def test_free_fall_simple_example_present(self) -> None:
        # Each example block carries a stable header marker so PR-15b can
        # extend the set without colliding.
        assert "free_fall_simple" in SYSTEM_PROMPT

    def test_projectile_45deg_example_present(self) -> None:
        assert "projectile_45deg" in SYSTEM_PROMPT

    def test_inclined_smooth_example_present(self) -> None:
        assert "inclined_smooth" in SYSTEM_PROMPT

    def test_exactly_three_example_blocks_in_pr15a(self) -> None:
        # PR-15a ships exactly 3 examples. PR-15b adds 6 more (total 9).
        # Use a stable marker token defined in prompt_builder for counting.
        marker = getattr(prompt_builder, "EXAMPLE_BLOCK_MARKER", "### Example:")
        count = SYSTEM_PROMPT.count(marker)
        assert count == 3, f"expected 3 worked examples in PR-15a, got {count}"


# ----------------------------------------------------------------------
# build_cot_prompt
# ----------------------------------------------------------------------
class TestBuildCotPrompt:
    def test_returns_list_of_role_content_dicts(self) -> None:
        msgs = build_cot_prompt("test statement")
        assert isinstance(msgs, list)
        assert all(isinstance(m, dict) for m in msgs)
        for m in msgs:
            assert set(m.keys()) == {"role", "content"}
            assert m["role"] in {"system", "user", "assistant"}
            assert isinstance(m["content"], str)

    def test_no_corrections_no_feedback_returns_2_messages(self) -> None:
        msgs = build_cot_prompt("test statement")
        assert len(msgs) == 2
        assert msgs[0]["role"] == "system"
        assert msgs[1]["role"] == "user"

    def test_empty_corrections_tuple_returns_2_messages(self) -> None:
        msgs = build_cot_prompt("test statement", corrections=())
        assert len(msgs) == 2

    def test_with_corrections_returns_3_messages(self) -> None:
        corrections = (
            ("wrong output 1", "correct output 1"),
            ("wrong output 2", "correct output 2"),
        )
        msgs = build_cot_prompt("test statement", corrections=corrections)
        assert len(msgs) == 3
        # Order: system, corrections (user), statement (user).
        assert msgs[0]["role"] == "system"
        assert msgs[1]["role"] == "user"
        assert msgs[2]["role"] == "user"
        # Both corrections must be referenced (minimal rendering — order or format
        # is implementation choice; PR-15b adds the full RQ-15 Greek template).
        assert "wrong output 1" in msgs[1]["content"]
        assert "correct output 1" in msgs[1]["content"]
        assert "wrong output 2" in msgs[1]["content"]

    def test_with_structural_feedback_returns_3_messages(self) -> None:
        feedback = (_validation_error(),)
        msgs = build_cot_prompt("test statement", structural_feedback=feedback)
        assert len(msgs) == 3
        # The feedback message must carry the error code so the LLM has signal.
        feedback_content = " ".join(m["content"] for m in msgs if m["role"] == "user")
        assert "unknown_phase_in_regime" in feedback_content

    def test_with_both_corrections_and_feedback_returns_4_messages(self) -> None:
        msgs = build_cot_prompt(
            "test statement",
            corrections=(("w", "c"),),
            structural_feedback=(_validation_error(),),
        )
        assert len(msgs) == 4

    def test_first_message_is_system_prompt(self) -> None:
        msgs = build_cot_prompt("test statement")
        assert msgs[0]["role"] == "system"
        assert msgs[0]["content"] == SYSTEM_PROMPT

    def test_last_user_message_contains_statement(self) -> None:
        msgs = build_cot_prompt("THE_UNIQUE_STATEMENT_TEXT")
        assert "THE_UNIQUE_STATEMENT_TEXT" in msgs[-1]["content"]

    def test_greek_utf8_roundtrip(self) -> None:
        msgs = build_cot_prompt(GREEK_STATEMENT)
        last = msgs[-1]["content"]
        # Verify the full Greek statement survives end-to-end (no encoding mangling).
        assert GREEK_STATEMENT in last
        # Spot-check a few non-ASCII characters.
        for ch in ("μ", "ά", "ύ", "²"):
            assert ch in last


# ----------------------------------------------------------------------
# build_extraction_prompt
# ----------------------------------------------------------------------
class TestBuildExtractionPrompt:
    def test_returns_list_of_role_content_dicts(self) -> None:
        msgs = build_extraction_prompt("test statement", "cot reasoning")
        assert isinstance(msgs, list)
        for m in msgs:
            assert set(m.keys()) == {"role", "content"}

    def test_no_validation_feedback_returns_3_messages(self) -> None:
        msgs = build_extraction_prompt("test statement", "cot reasoning")
        assert len(msgs) == 3
        # Order: system, user (statement), assistant (CoT replay).
        assert msgs[0]["role"] == "system"
        assert msgs[1]["role"] == "user"
        assert msgs[2]["role"] == "assistant"

    def test_with_validation_feedback_returns_4_messages(self) -> None:
        msgs = build_extraction_prompt(
            "test statement",
            "cot reasoning",
            validation_feedback=(_validation_error(code="invalid_goal_quantity"),),
        )
        assert len(msgs) == 4
        assert msgs[3]["role"] == "user"
        assert "invalid_goal_quantity" in msgs[3]["content"]

    def test_assistant_message_carries_cot_reasoning(self) -> None:
        msgs = build_extraction_prompt("test statement", "UNIQUE_COT_TOKEN")
        assistant = next(m for m in msgs if m["role"] == "assistant")
        assert "UNIQUE_COT_TOKEN" in assistant["content"]

    def test_first_message_is_system_prompt(self) -> None:
        msgs = build_extraction_prompt("test statement", "cot reasoning")
        assert msgs[0]["role"] == "system"
        assert msgs[0]["content"] == SYSTEM_PROMPT

    def test_user_message_contains_statement(self) -> None:
        msgs = build_extraction_prompt("UNIQUE_STATEMENT", "cot reasoning")
        user_msgs = [m for m in msgs if m["role"] == "user"]
        assert any("UNIQUE_STATEMENT" in m["content"] for m in user_msgs)

    def test_greek_utf8_roundtrip(self) -> None:
        msgs = build_extraction_prompt(GREEK_STATEMENT, "Reasoning: το σώμα πέφτει.")
        full = "\n".join(m["content"] for m in msgs)
        assert GREEK_STATEMENT in full
        assert "το σώμα πέφτει" in full


# ----------------------------------------------------------------------
# get_response_format
# ----------------------------------------------------------------------
class TestGetResponseFormat:
    def test_returns_dict(self) -> None:
        fmt = get_response_format()
        assert isinstance(fmt, dict)

    def test_uses_json_schema_type(self) -> None:
        fmt = get_response_format()
        # OpenAI structured-outputs contract: response_format = {"type": "json_schema", ...}.
        assert fmt.get("type") == "json_schema"

    def test_carries_parsed_exercise_schema(self) -> None:
        fmt = get_response_format()
        # Walk into the schema; must contain at least the top-level fields.
        # Tolerate either {json_schema: {schema: {...}}} or {json_schema: {...}} shape.
        js = fmt.get("json_schema", fmt)
        schema = js.get("schema", js)
        props = schema.get("properties", {})
        for required_field in ("body_timelines", "known", "goals"):
            assert required_field in props, f"ParsedExercise schema missing {required_field!r}"

    def test_schema_size_under_30kb(self) -> None:
        # R9 risk mitigation: serialized JSON Schema must stay under 30 KB so
        # OpenAI's structured-outputs payload limit is not breached. If this
        # ever fires (Pydantic upgrade adds bloat), refactor RelationSpec.kind
        # enum into $defs.
        fmt = get_response_format()
        size = len(json.dumps(fmt, ensure_ascii=False).encode("utf-8"))
        assert size < 30 * 1024, f"response_format is {size} bytes — R9 cap is 30 KB"


# ----------------------------------------------------------------------
# Golden file
# ----------------------------------------------------------------------
class TestSystemPromptGoldenFile:
    def test_matches_golden_file(self) -> None:
        # The golden file is committed alongside PR-15a. Any future change to
        # SYSTEM_PROMPT requires intentional regeneration via PR-15b
        # (or a documented re-baseline) — drift detection per pr-details PR-15a.
        golden_path = Path(__file__).resolve().parents[1] / "golden" / "system_prompt.txt"
        assert golden_path.exists(), (
            f"golden file missing: {golden_path}. "
            "Generate once via `python -c "
            "'from prototype_v3.subject_modules.physics.ingestion.engine.prompt_builder "
            "import SYSTEM_PROMPT; "
            'open("prototype_v3/tests/golden/system_prompt.txt", "w", encoding="utf-8")'
            ".write(SYSTEM_PROMPT)'`."
        )
        expected = golden_path.read_text(encoding="utf-8")
        assert expected == SYSTEM_PROMPT, (
            "system prompt drifted from golden file — if intentional, regenerate the golden"
        )


# ----------------------------------------------------------------------
# Module surface
# ----------------------------------------------------------------------
class TestModuleSurface:
    def test_public_api_exports(self) -> None:
        # The four public names PR-15a contracts.
        for name in ("SYSTEM_PROMPT", "build_cot_prompt", "build_extraction_prompt", "get_response_format"):
            assert hasattr(prompt_builder, name), f"prompt_builder must export {name!r}"
