"""Tests for `prompt_builder` — system prompt + 2 builders + 9 worked examples (PR-15a + PR-15b).

Per ARCHITECTURE.md §"prompt_builder.py" + pr-details PR-15a + PR-15b.

Coverage:
  - SYSTEM_PROMPT structure (non-empty, token budget asserted via tiktoken,
    canonical-symbol mentions, Greek terminology, force-index/phase-naming
    conventions).
  - SYSTEM_PROMPT extraction rules (multi-goal, inclined-plane phi, body-1
    auto-injection, signed dx/vx, Newton 3rd law, same_ax/same_as).
  - 9 worked examples present (3 PR-15a + 6 PR-15b: inclined_rough_up,
    multi_segment_friction, two_body_contact_flat, encounter_simple,
    multi_goal_simple, energy_conservation_only).
  - All embedded JSON examples parse (sanity check that the minified JSONs
    used in PR-15b are valid round-trippable JSON).
  - build_cot_prompt: message-shape variants (no/with corrections, no/with
    structural_feedback, both, Greek UTF-8 round-trip). Corrections is now a
    3-tuple `(statement_excerpt, wrong, correct)` per PR-15b RQ-15 template.
  - build_extraction_prompt: message-shape variants (no/with validation_feedback,
    CoT replay placement).
  - RQ-15 corrections template (Διορθώσεις για παρόμοια προβλήματα): full
    Greek format with numbered list.
  - RQ-16 validation_feedback template (Step 2 attempt 2): Greek header +
    bullets + Suggested + closer.
  - RQ-16 structural_feedback template (Step 1 attempt 3): Greek header +
    bullets (no Suggested) + closer.
  - get_response_format: dict shape, JSON-schema type, < 30 KB R9 cap.
  - Golden file: system prompt matches exact bytes of `tests/golden/system_prompt.txt`.

Token budget cap is 6 500 tokens (re-baselined from 4 K in plan-deviations
PR-15b — original 4 K was structurally inconsistent with 6 fixture-aligned
worked examples; 6 215 measured at PR-15b ship time).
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

    def test_token_budget_under_6500(self) -> None:
        # Token budget cap re-baselined from 4 K to 6 500 in PR-15b; see
        # plan-deviations.md «PR-15b — System-prompt token cap re-baselined»
        # for the empirical justification (6 fixture-aligned examples
        # inherently exceed 4 K). Asserted via tiktoken cl100k_base — char-
        # based estimation is unreliable for Greek-heavy prompts (~3 chars/
        # token, not 4) per lessons-learned 2026-05-02.
        import tiktoken

        enc = tiktoken.get_encoding("cl100k_base")
        tokens = len(enc.encode(SYSTEM_PROMPT))
        assert tokens < 6500, (
            f"system prompt is {tokens} tokens (chars: {len(SYSTEM_PROMPT)}) — "
            f"PR-15b cap is < 6 500 tokens. Either compress or open a "
            f"plan-deviations entry justifying a further re-baseline."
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
# SYSTEM_PROMPT — 9 worked examples (3 PR-15a + 6 PR-15b)
# ----------------------------------------------------------------------
class TestSystemPromptExamples:
    # PR-15a baseline trio — kept verbatim across PR-15b.
    def test_free_fall_simple_example_present(self) -> None:
        assert "free_fall_simple" in SYSTEM_PROMPT

    def test_projectile_45deg_example_present(self) -> None:
        assert "projectile_45deg" in SYSTEM_PROMPT

    def test_inclined_smooth_example_present(self) -> None:
        assert "inclined_smooth" in SYSTEM_PROMPT

    # PR-15b additions — each demonstrates an independent capability the
    # LLM must acquire (slope-frame friction, multi-segment regime gating,
    # composite-system Newton, encounter mapping, multi-goal extraction,
    # energy-as-goal emission).
    def test_inclined_rough_up_example_present(self) -> None:
        assert "inclined_rough_up" in SYSTEM_PROMPT

    def test_multi_segment_friction_example_present(self) -> None:
        assert "multi_segment_friction" in SYSTEM_PROMPT

    def test_two_body_contact_flat_example_present(self) -> None:
        assert "two_body_contact_flat" in SYSTEM_PROMPT

    def test_encounter_simple_example_present(self) -> None:
        assert "encounter_simple" in SYSTEM_PROMPT

    def test_multi_goal_simple_example_present(self) -> None:
        assert "multi_goal_simple" in SYSTEM_PROMPT

    def test_energy_conservation_only_example_present(self) -> None:
        assert "energy_conservation_only" in SYSTEM_PROMPT

    def test_exactly_nine_example_blocks_in_pr15b(self) -> None:
        # PR-15a shipped 3 examples; PR-15b extends to 9.
        marker = getattr(prompt_builder, "EXAMPLE_BLOCK_MARKER", "### Example:")
        count = SYSTEM_PROMPT.count(marker)
        assert count == 9, f"expected 9 worked examples in PR-15b, got {count}"

    def test_all_embedded_jsons_parse(self) -> None:
        # PR-15b minified the JSONs in-place to fit the token budget; this
        # test guards against malformed JSON (mismatched braces, missing
        # commas, etc.) by parsing each example's payload constant.
        for name in (
            "_FREE_FALL_SIMPLE_JSON",
            "_PROJECTILE_45DEG_JSON",
            "_INCLINED_SMOOTH_JSON",
            "_INCLINED_ROUGH_UP_JSON",
            "_MULTI_SEGMENT_FRICTION_JSON",
            "_TWO_BODY_CONTACT_FLAT_JSON",
            "_ENCOUNTER_SIMPLE_JSON",
            "_MULTI_GOAL_SIMPLE_JSON",
            "_ENERGY_CONSERVATION_ONLY_JSON",
        ):
            payload = getattr(prompt_builder, name)
            obj = json.loads(payload)
            assert "body_timelines" in obj, f"{name} missing body_timelines"
            assert "goals" in obj, f"{name} missing goals"
            assert obj["goals"], f"{name} has empty goals"

    def test_all_embedded_jsons_pass_pydantic_stage1(self) -> None:
        # Beyond raw JSON parse, every embedded example must round-trip
        # through ParsedExercise.model_validate_json (Stage 1 — Pydantic
        # structural validation). This catches schema drift in worked
        # examples (e.g. typo in a phase reference, wrong enum value,
        # missing required field) that would teach the LLM the wrong
        # output shape and silently break live extractions.
        from prototype_v3.subject_modules.physics.domain.parsed_exercise import (
            ParsedExercise,
        )

        for name in (
            "_FREE_FALL_SIMPLE_JSON",
            "_PROJECTILE_45DEG_JSON",
            "_INCLINED_SMOOTH_JSON",
            "_INCLINED_ROUGH_UP_JSON",
            "_MULTI_SEGMENT_FRICTION_JSON",
            "_TWO_BODY_CONTACT_FLAT_JSON",
            "_ENCOUNTER_SIMPLE_JSON",
            "_MULTI_GOAL_SIMPLE_JSON",
            "_ENERGY_CONSERVATION_ONLY_JSON",
        ):
            payload = getattr(prompt_builder, name)
            # Pydantic validation must succeed; the assertion failure
            # message includes the example id so a future regression
            # localises immediately.
            ex = ParsedExercise.model_validate_json(payload)
            assert ex.body_count >= 1, f"{name} produced 0 bodies"
            assert ex.goals, f"{name} produced empty goals after validation"

    def test_all_embedded_jsons_pass_stage2_cross_reference(self) -> None:
        # Stage 2 — cross-reference validation. Worked examples should
        # not contain references to non-existent phases, undeclared force
        # indices, or other consistency errors. ALL severity-"error"
        # findings are forbidden; ALL severity-"warning" findings are
        # forbidden EXCEPT the documented `tag_coherence_direction_requires_friction`
        # warning on `_INCLINED_SMOOTH_JSON` (the worked example
        # mirrors the `inclined_smooth.parsed_exercise.json` fixture
        # which carries `sliding_down` on a `no_friction` segment for
        # OD-2 «positive = down the incline» pedagogical convention;
        # the warning is documented as no-op per Stage 2 policy and
        # was intentionally downgraded — see plan-deviations PR-05).
        from prototype_v3.subject_modules.physics.domain.parsed_exercise import (
            ParsedExercise,
            validate_parsed_exercise,
        )

        ALLOWED_WARNINGS = {
            "_INCLINED_SMOOTH_JSON": {"tag_coherence_direction_requires_friction"},
        }

        for name in (
            "_FREE_FALL_SIMPLE_JSON",
            "_PROJECTILE_45DEG_JSON",
            "_INCLINED_SMOOTH_JSON",
            "_INCLINED_ROUGH_UP_JSON",
            "_MULTI_SEGMENT_FRICTION_JSON",
            "_TWO_BODY_CONTACT_FLAT_JSON",
            "_ENCOUNTER_SIMPLE_JSON",
            "_MULTI_GOAL_SIMPLE_JSON",
            "_ENERGY_CONSERVATION_ONLY_JSON",
        ):
            payload = getattr(prompt_builder, name)
            ex = ParsedExercise.model_validate_json(payload)
            issues = validate_parsed_exercise(ex)

            errors = [e for e in issues if e.severity == "error"]
            assert not errors, f"{name} produced Stage 2 errors: " + "; ".join(
                f"[{e.code}] {e.field}" for e in errors
            )

            allowed = ALLOWED_WARNINGS.get(name, set())
            unexpected_warnings = [e for e in issues if e.severity == "warning" and e.code not in allowed]
            assert not unexpected_warnings, (
                f"{name} produced unexpected Stage 2 warnings: "
                + "; ".join(f"[{e.code}] {e.field}" for e in unexpected_warnings)
                + (f" (allowed for this example: {sorted(allowed)})" if allowed else "")
            )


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
        # PR-15b: corrections are 3-tuples (statement_excerpt, wrong, correct)
        # per RQ-15 template. The orchestrator (PR-19) extracts these from
        # CorrectionExample.statement / .wrong_output / .correct_output.
        corrections = (
            ("statement excerpt 1", "wrong output 1", "correct output 1"),
            ("statement excerpt 2", "wrong output 2", "correct output 2"),
        )
        msgs = build_cot_prompt("test statement", corrections=corrections)
        assert len(msgs) == 3
        assert msgs[0]["role"] == "system"
        assert msgs[1]["role"] == "user"
        assert msgs[2]["role"] == "user"
        # All three components of each correction must appear in the rendered
        # template (full RQ-15 format is asserted in TestRQ15CorrectionsTemplate).
        assert "statement excerpt 1" in msgs[1]["content"]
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
            corrections=(("stmt", "w", "c"),),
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

    def test_no_validation_feedback_returns_4_messages_ending_with_user(self) -> None:
        """Anthropic Messages API requires the conversation to END με role=user
        (no assistant-message prefill on Claude). After the CoT replay we
        append a terse user prompt that triggers the tool call."""
        msgs = build_extraction_prompt("test statement", "cot reasoning")
        assert len(msgs) == 4
        # Order: system, user (statement), assistant (CoT replay), user (trigger).
        assert msgs[0]["role"] == "system"
        assert msgs[1]["role"] == "user"
        assert msgs[2]["role"] == "assistant"
        assert msgs[3]["role"] == "user"  # trigger — required by Anthropic API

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
# RQ-15 corrections template (PR-15b — full Greek format)
# ----------------------------------------------------------------------
class TestRQ15CorrectionsTemplate:
    """RQ-15 — corrections injected at Step 1 (CoT). Format per pr-details
    PR-15b §2: numbered list with `<stmt> — λάθος: <wrong>; σωστό: <correct>`.
    Empty corrections → message omitted entirely (per RQ-15: «if 0 matches →
    omit the user message entirely»).
    """

    def test_zero_corrections_omits_message(self) -> None:
        # Per RQ-15: «If 0 matches → omit the corrections user message entirely».
        msgs = build_cot_prompt("test statement", corrections=())
        assert len(msgs) == 2  # system + statement only

    def test_full_greek_template_header_present(self) -> None:
        msgs = build_cot_prompt(
            "test statement",
            corrections=(("stmt-A", "wrong-A", "correct-A"),),
        )
        corrections_msg = msgs[1]["content"]
        assert "Διορθώσεις για παρόμοια προβλήματα:" in corrections_msg

    def test_numbered_list_format(self) -> None:
        msgs = build_cot_prompt(
            "test statement",
            corrections=(
                ("stmt-A", "wrong-A", "correct-A"),
                ("stmt-B", "wrong-B", "correct-B"),
                ("stmt-C", "wrong-C", "correct-C"),
            ),
        )
        content = msgs[1]["content"]
        # Numbered "1. ", "2. ", "3. " — RQ-15 spec format.
        assert "1. stmt-A" in content
        assert "2. stmt-B" in content
        assert "3. stmt-C" in content

    def test_correction_entry_uses_lasos_sosto_separator(self) -> None:
        # Each entry: "<stmt> — λάθος: <wrong>; σωστό: <correct>".
        msgs = build_cot_prompt(
            "test statement",
            corrections=(("Σώμα μάζας 2 kg...", "wrong-X", "correct-X"),),
        )
        content = msgs[1]["content"]
        assert "λάθος: wrong-X" in content
        assert "σωστό: correct-X" in content
        # All three components on one logical line.
        assert "Σώμα μάζας 2 kg... — λάθος: wrong-X; σωστό: correct-X" in content

    def test_all_three_corrections_components_rendered(self) -> None:
        # Statement excerpt (component 1), wrong (component 2), correct (3) all present.
        msgs = build_cot_prompt(
            "test statement",
            corrections=(("STMT_TOK", "WRONG_TOK", "CORRECT_TOK"),),
        )
        content = msgs[1]["content"]
        assert "STMT_TOK" in content
        assert "WRONG_TOK" in content
        assert "CORRECT_TOK" in content


# ----------------------------------------------------------------------
# RQ-16 validation_feedback template (Step 2 attempt 2)
# ----------------------------------------------------------------------
class TestRQ16ValidationFeedbackTemplate:
    """RQ-16 attempt 2 — Step 2 retry with surface-error feedback. Format:

    Στην προηγούμενη εξαγωγή σου εντοπίστηκαν τα ακόλουθα σφάλματα:
    - [<code>] <field>: <message>
      Suggested: <suggestion>
    Διόρθωσέ τα και ξανα-εξάγαγε.
    """

    def test_full_greek_template_header_present(self) -> None:
        msgs = build_extraction_prompt(
            "test statement",
            "cot reasoning",
            validation_feedback=(_validation_error(),),
        )
        feedback = msgs[3]["content"]
        assert "Στην προηγούμενη εξαγωγή σου εντοπίστηκαν τα ακόλουθα σφάλματα:" in feedback

    def test_full_greek_template_footer_present(self) -> None:
        msgs = build_extraction_prompt(
            "test statement",
            "cot reasoning",
            validation_feedback=(_validation_error(),),
        )
        feedback = msgs[3]["content"]
        assert "Διόρθωσέ τα και ξανα-εξάγαγε." in feedback

    def test_each_error_renders_code_field_message(self) -> None:
        msgs = build_extraction_prompt(
            "test statement",
            "cot reasoning",
            validation_feedback=(_validation_error(code="UNIQUE_CODE_TOK", field="UNIQUE_FIELD_TOK"),),
        )
        feedback = msgs[3]["content"]
        # Bullet format: "- [<code>] <field>: <message>"
        assert "- [UNIQUE_CODE_TOK] UNIQUE_FIELD_TOK: phase 'foo' is not declared" in feedback

    def test_suggestion_line_indented_and_present(self) -> None:
        msgs = build_extraction_prompt(
            "test statement",
            "cot reasoning",
            validation_feedback=(_validation_error(),),
        )
        feedback = msgs[3]["content"]
        # Suggestion line: "  Suggested: <suggestion>" (2-space indent).
        assert "  Suggested: use a phase id that exists in body 1's timeline" in feedback

    def test_multiple_errors_all_rendered(self) -> None:
        msgs = build_extraction_prompt(
            "test statement",
            "cot reasoning",
            validation_feedback=(
                _validation_error(code="CODE1", field="field1"),
                _validation_error(code="CODE2", field="field2"),
                _validation_error(code="CODE3", field="field3"),
            ),
        )
        feedback = msgs[3]["content"]
        assert "[CODE1]" in feedback
        assert "[CODE2]" in feedback
        assert "[CODE3]" in feedback


# ----------------------------------------------------------------------
# RQ-16 structural_feedback template (Step 1 attempt 3)
# ----------------------------------------------------------------------
class TestRQ16StructuralFeedbackTemplate:
    """RQ-16 attempt 3 — Step 1 re-run with structural feedback. Format:

        Σε προηγούμενες προσπάθειες, η εξαγωγή απέτυχε δομικά. Σφάλματα:
        - [<code>] <field>: <message>
        Επανεξέτασε τη συλλογιστική σου από την αρχή και δώσε καθαρή
        ανάλυση body/phase/regime/known/goals.

    NO `Suggested:` lines — structural retry asks the LLM to re-reason
    from scratch rather than patch the previous answer.
    """

    def test_full_greek_template_header_present(self) -> None:
        msgs = build_cot_prompt(
            "test statement",
            structural_feedback=(_validation_error(),),
        )
        feedback = msgs[1]["content"]
        assert "Σε προηγούμενες προσπάθειες, η εξαγωγή απέτυχε δομικά. Σφάλματα:" in feedback

    def test_full_greek_template_footer_present(self) -> None:
        msgs = build_cot_prompt(
            "test statement",
            structural_feedback=(_validation_error(),),
        )
        feedback = msgs[1]["content"]
        assert "Επανεξέτασε τη συλλογιστική σου από την αρχή" in feedback
        assert "ανάλυση body/phase/regime/known/goals" in feedback

    def test_no_suggested_line_in_structural(self) -> None:
        # Spec contract: structural_feedback omits Suggested lines.
        msgs = build_cot_prompt(
            "test statement",
            structural_feedback=(_validation_error(),),
        )
        feedback = msgs[1]["content"]
        assert "Suggested:" not in feedback, (
            "structural_feedback should NOT include 'Suggested:' lines per RQ-16"
        )

    def test_each_error_renders_code_field_message(self) -> None:
        msgs = build_cot_prompt(
            "test statement",
            structural_feedback=(_validation_error(code="STRUCT_CODE", field="STRUCT_FIELD"),),
        )
        feedback = msgs[1]["content"]
        assert "- [STRUCT_CODE] STRUCT_FIELD: phase 'foo' is not declared" in feedback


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
