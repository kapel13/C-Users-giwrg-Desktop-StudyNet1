"""Tests for the LLM context extraction layer.

Covers:
- StatementContext schema creation with optional future-facing fields
- Stub extractor: scenario detection, givens, goal, fallback, errors
- OpenAI extractor: mocked API response parsing, validation, fallback
- Prompt template wiring
- Canonical fallback shape
- Missing API key fail-fast

All OpenAI tests use mocked responses — no live API calls.
"""

from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from prototype.llm_context.models import (
    CheckpointHint,
    ScenarioState,
    StatementContext,
)
from prototype.llm_context.extractor import (
    EXTRACTION_STATUS_INVALID_MODEL_OUTPUT,
    EXTRACTION_STATUS_PROVIDER_FAILURE,
    EXTRACTION_STATUS_UNSUPPORTED,
    ExtractionOutcome,
    VALID_QUANTITY_KEYS,
    VALID_SKILL_CODES,
    OpenAIStatementContextExtractor,
    StatementContextExtractor,
    StubStatementContextExtractor,
    _detect_unsupported_scope_signals,
    _make_fallback,
    _validate_givens,
    _validate_goal,
)
from prototype.path_discovery.scenarios import SCENARIO_CATALOG
from prototype.physics_quantities import (
    CANONICAL_QUANTITY_KEYS,
    LEGACY_ALIAS_KEYS,
    SUPPORTED_QUANTITY_KEYS,
    get_quantity_policy,
)


# ---------------------------------------------------------------------------
# Helpers for mocking OpenAI responses
# ---------------------------------------------------------------------------

def _mock_openai_response(data: dict) -> SimpleNamespace:
    """Build a fake OpenAI ChatCompletion response from a dict."""
    content = json.dumps(data)
    message = SimpleNamespace(content=content)
    choice = SimpleNamespace(message=message)
    return SimpleNamespace(choices=[choice])


def _mock_openai_response_raw(content: str) -> SimpleNamespace:
    """Build a fake OpenAI ChatCompletion response from raw string content."""
    message = SimpleNamespace(content=content)
    choice = SimpleNamespace(message=message)
    return SimpleNamespace(choices=[choice])


def _make_mock_client(response: SimpleNamespace) -> MagicMock:
    """Create a mock OpenAI client that returns the given response."""
    client = MagicMock()
    client.chat.completions.create.return_value = response
    return client


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def stub_extractor() -> StubStatementContextExtractor:
    return StubStatementContextExtractor()


@pytest.fixture
def extractor() -> StubStatementContextExtractor:
    """Backward-compatible fixture name for stub extractor tests."""
    return StubStatementContextExtractor()


def _openai_extractor_with_response(data: dict) -> OpenAIStatementContextExtractor:
    """Create an OpenAI extractor with a mock client returning the given data."""
    response = _mock_openai_response(data)
    client = _make_mock_client(response)
    return OpenAIStatementContextExtractor(client=client)


# ---------------------------------------------------------------------------
# Schema tests (unchanged)
# ---------------------------------------------------------------------------

class TestStatementContextSchema:
    """Test that StatementContext can be created with all field combinations."""

    def test_minimal_creation(self):
        ctx = StatementContext(scenario_id="kinematics_1d_const_accel")
        assert ctx.scenario_id == "kinematics_1d_const_accel"
        assert ctx.givens == {}
        assert ctx.goal == ""
        assert ctx.allowed_skill_codes == ()
        assert ctx.notes == ()
        assert ctx.confidence is None
        assert ctx.states == ()
        assert ctx.checkpoint_hints == ()

    def test_full_creation(self):
        ctx = StatementContext(
            scenario_id="vertical_throw_to_top",
            givens={"v0": 20.0, "a": -10.0, "v": 0.0},
            goal="h",
            allowed_skill_codes=("energy.kinetic_potential",),
            notes=("test note",),
            confidence=0.9,
            states=(ScenarioState(id="launch", label="Launch point"),),
            checkpoint_hints=(
                CheckpointHint(
                    quantity="v",
                    state_id="launch",
                    surface_symbol="v₀",
                ),
            ),
        )
        assert ctx.scenario_id == "vertical_throw_to_top"
        assert ctx.givens == {"v0": 20.0, "a": -10.0, "v": 0.0}
        assert ctx.goal == "h"
        assert ctx.allowed_skill_codes == ("energy.kinetic_potential",)
        assert ctx.confidence == 0.9
        assert len(ctx.states) == 1
        assert ctx.states[0].id == "launch"
        assert len(ctx.checkpoint_hints) == 1
        assert ctx.checkpoint_hints[0].quantity == "v"
        assert ctx.checkpoint_hints[0].state_id == "launch"

    def test_future_facing_fields_default_empty(self):
        ctx = StatementContext(
            scenario_id="kinematics_1d_const_accel",
            givens={"v0": 0.0, "a": 2.0, "t": 10.0},
            goal="v",
        )
        assert ctx.states == ()
        assert ctx.checkpoint_hints == ()

    def test_scenario_state_frozen(self):
        state = ScenarioState(id="top", label="Top point")
        with pytest.raises(AttributeError):
            state.id = "other"  # type: ignore[misc]

    def test_checkpoint_hint_frozen(self):
        hint = CheckpointHint(quantity="v", state_id="top", surface_symbol="v₀")
        with pytest.raises(AttributeError):
            hint.quantity = "a"  # type: ignore[misc]


# ---------------------------------------------------------------------------
# Stub: scenario detection tests (preserved)
# ---------------------------------------------------------------------------

class TestScenarioDetection:
    """Test that the stub extractor maps keywords to the correct scenario ids."""

    def test_horizontal_friction_english(self, extractor: StubStatementContextExtractor):
        stmt = (
            "A 10 kg block on a rough horizontal surface with coefficient "
            "of friction μ=0.3 is pushed with Fapp=50 N. Find a."
        )
        ctx = extractor.extract(stmt)
        assert ctx.scenario_id == "horizontal_rough_surface"

    def test_horizontal_friction_greek(self, extractor: StubStatementContextExtractor):
        stmt = (
            "Σώμα m=10 kg σε τραχεία οριζόντια επιφάνεια (μ=0.3, g=10 m/s²). "
            "Ασκείται Fapp=50 N. Βρες την επιτάχυνση a."
        )
        ctx = extractor.extract(stmt)
        assert ctx.scenario_id == "horizontal_rough_surface"

    def test_vertical_throw_english(self, extractor: StubStatementContextExtractor):
        stmt = (
            "A ball is thrown vertically upward with v₀=20 m/s. "
            "Find the maximum height."
        )
        ctx = extractor.extract(stmt)
        assert ctx.scenario_id == "vertical_throw_to_top"

    def test_vertical_throw_greek(self, extractor: StubStatementContextExtractor):
        stmt = (
            "Κατακόρυφη βολή με v₀=20 m/s, a=-10 m/s², v=0. "
            "Βρες μέγιστο ύψος."
        )
        ctx = extractor.extract(stmt)
        assert ctx.scenario_id == "vertical_throw_to_top"

    def test_constant_accel_motion(self, extractor: StubStatementContextExtractor):
        stmt = (
            "A car starts from rest (v0=0) with acceleration a=2 m/s². "
            "After t=10 s, find the velocity v."
        )
        ctx = extractor.extract(stmt)
        assert ctx.scenario_id == "kinematics_1d_const_accel"

    def test_all_emitted_ids_are_in_catalog(
        self, extractor: StubStatementContextExtractor
    ):
        statements = [
            "A block on a rough surface with friction μ=0.3, m=5 kg. Find a.",
            "Thrown vertically upward with v₀=15 m/s. Find maximum height.",
            "A car with v0=0, a=3 m/s², t=5 s. Find v.",
        ]
        for stmt in statements:
            ctx = extractor.extract(stmt)
            assert ctx.scenario_id in SCENARIO_CATALOG, (
                f"Emitted scenario_id '{ctx.scenario_id}' not in catalog"
            )

    def test_unsupported_statement_emits_canonical_fallback_id(self, extractor: StubStatementContextExtractor):
        ctx = extractor.extract("Some unsupported quantum mechanics problem about photons.")
        assert ctx.scenario_id == ""


# ---------------------------------------------------------------------------
# Stub: givens extraction tests (preserved)
# ---------------------------------------------------------------------------

class TestGivensExtraction:
    def test_basic_givens(self, extractor: StubStatementContextExtractor):
        stmt = "v0=10, a=2, t=5. Find v."
        ctx = extractor.extract(stmt)
        assert ctx.givens["v0"] == 10.0
        assert ctx.givens["a"] == 2.0
        assert ctx.givens["t"] == 5.0

    def test_negative_values(self, extractor: StubStatementContextExtractor):
        stmt = "v₀=20 m/s, a=-10 m/s², v=0. Find s."
        ctx = extractor.extract(stmt)
        assert ctx.givens["v0"] == 20.0
        assert ctx.givens["a"] == -10.0
        assert ctx.givens["v"] == 0.0

    def test_decimal_values(self, extractor: StubStatementContextExtractor):
        stmt = "On a rough surface, μ=0.3, m=10.5 kg, g=9.8 m/s². Find a."
        ctx = extractor.extract(stmt)
        assert ctx.givens["mu"] == 0.3
        assert ctx.givens["m"] == 10.5
        assert ctx.givens["g"] == 9.8

    def test_fapp_extraction(self, extractor: StubStatementContextExtractor):
        stmt = "Fapp=50 N on a rough surface. Find a."
        ctx = extractor.extract(stmt)
        assert ctx.givens["Fapp"] == 50.0

    def test_explicit_fnet_x_given_is_extracted(
        self, extractor: StubStatementContextExtractor
    ):
        stmt = (
            "A block on a rough horizontal surface has Fnet_x=20 N and m=10 kg. "
            "Find a."
        )
        ctx = extractor.extract(stmt)
        assert ctx.scenario_id == "horizontal_rough_surface"
        assert ctx.givens["Fnet_x"] == 20.0
        assert ctx.givens["m"] == 10.0

    def test_no_givens_returns_empty_dict(
        self, extractor: StubStatementContextExtractor
    ):
        stmt = "A ball is thrown vertically upward. Find the maximum height."
        ctx = extractor.extract(stmt)
        assert ctx.givens == {}

    def test_spaces_around_equals(self, extractor: StubStatementContextExtractor):
        stmt = "v0 = 15, a = -10. Find the displacement s."
        ctx = extractor.extract(stmt)
        assert ctx.givens["v0"] == 15.0
        assert ctx.givens["a"] == -10.0


# ---------------------------------------------------------------------------
# Stub: goal extraction tests (preserved)
# ---------------------------------------------------------------------------

class TestGoalExtraction:
    def test_find_v(self, extractor: StubStatementContextExtractor):
        stmt = "v0=0, a=2, t=10. Find v."
        ctx = extractor.extract(stmt)
        assert ctx.goal == "v"

    def test_find_a(self, extractor: StubStatementContextExtractor):
        stmt = "v0=10, v=30, t=5. Find a."
        ctx = extractor.extract(stmt)
        assert ctx.goal == "a"

    def test_find_s(self, extractor: StubStatementContextExtractor):
        stmt = "v₀=20, a=-10, v=0. Find s."
        ctx = extractor.extract(stmt)
        assert ctx.goal == "s"

    def test_find_t_greek(self, extractor: StubStatementContextExtractor):
        stmt = "v₀=10, a=-2, v=0. Βρες t."
        ctx = extractor.extract(stmt)
        assert ctx.goal == "t"

    def test_find_acceleration_word(self, extractor: StubStatementContextExtractor):
        stmt = "v0=10, v=30, t=5. Find the acceleration."
        ctx = extractor.extract(stmt)
        assert ctx.goal == "a"

    def test_find_displacement_word(self, extractor: StubStatementContextExtractor):
        stmt = "v0=0, a=3, t=4. Calculate the displacement."
        ctx = extractor.extract(stmt)
        assert ctx.goal == "s"

    def test_find_fapp_greek(self, extractor: StubStatementContextExtractor):
        stmt = (
            "Σώμα m=5 kg, a=4 m/s², g=10 m/s², μ=0.2 σε τραχεία επιφάνεια. "
            "Βρες τη δύναμη."
        )
        ctx = extractor.extract(stmt)
        assert ctx.goal == "Fapp"

    def test_find_explicit_fnet_x_symbol(
        self, extractor: StubStatementContextExtractor
    ):
        stmt = (
            "A block on a rough horizontal surface has m=10 kg and a=2 m/s^2. "
            "Find Fnet_x."
        )
        ctx = extractor.extract(stmt)
        assert ctx.scenario_id == "horizontal_rough_surface"
        assert ctx.goal == "Fnet_x"

    def test_no_goal_returns_empty(self, extractor: StubStatementContextExtractor):
        stmt = "Some random text with v0=5, a=3."
        ctx = extractor.extract(stmt)
        assert ctx.goal == ""


# ---------------------------------------------------------------------------
# Stub: combined extraction tests (preserved)
# ---------------------------------------------------------------------------

class TestCombinedExtraction:
    def test_dynamics_exercise_full(self, extractor: StubStatementContextExtractor):
        stmt = (
            "Σώμα m=10 kg σε τραχεία οριζόντια επιφάνεια (μ=0.3, g=10 m/s²). "
            "Ασκείται Fapp=50 N. Βρες την επιτάχυνση a."
        )
        ctx = extractor.extract(stmt)
        assert ctx.scenario_id == "horizontal_rough_surface"
        assert ctx.givens == {"m": 10.0, "mu": 0.3, "g": 10.0, "Fapp": 50.0}
        assert ctx.goal == "a"
        assert ctx.confidence is not None
        assert ctx.confidence >= 0.5

    def test_vertical_throw_full(self, extractor: StubStatementContextExtractor):
        stmt = (
            "A ball is thrown vertically upward with v₀=20 m/s, a=-10 m/s², "
            "v=0. Find the maximum height h."
        )
        ctx = extractor.extract(stmt)
        assert ctx.scenario_id == "vertical_throw_to_top"
        assert ctx.givens["v0"] == 20.0
        assert ctx.givens["a"] == -10.0
        assert ctx.givens["v"] == 0.0
        assert ctx.goal == "h"

    def test_kinematics_full(self, extractor: StubStatementContextExtractor):
        stmt = (
            "A car starts from rest (v0=0) with acceleration a=2 m/s². "
            "After t=10 s, find v."
        )
        ctx = extractor.extract(stmt)
        assert ctx.scenario_id == "kinematics_1d_const_accel"
        assert ctx.givens == {"v0": 0.0, "a": 2.0, "t": 10.0}
        assert ctx.goal == "v"

    def test_kinematics_infers_v0_from_greek_starts_from_rest(
        self, extractor: StubStatementContextExtractor
    ):
        stmt = (
            "Σώμα ξεκινά από την ηρεμία με επιτάχυνση a=2 m/s² "
            "για t=10 s. Να βρεθεί η τελική ταχύτητα v."
        )
        ctx = extractor.extract(stmt)
        assert ctx.scenario_id == "kinematics_1d_const_accel"
        assert ctx.givens == {"v0": 0.0, "a": 2.0, "t": 10.0}
        assert ctx.goal == "v"
        assert "inferred v0=0 from starts-from-rest wording" in ctx.notes


# ---------------------------------------------------------------------------
# Stub: fallback and error tests (preserved)
# ---------------------------------------------------------------------------

class TestFallbackAndErrors:
    def test_unsupported_statement_returns_canonical_fallback(
        self, extractor: StubStatementContextExtractor
    ):
        stmt = "Explain the photoelectric effect and Planck's constant."
        ctx = extractor.extract(stmt)
        assert ctx.scenario_id == ""
        assert ctx.givens == {}
        assert ctx.goal == ""
        assert ctx.allowed_skill_codes == ()
        assert ctx.confidence == 0.0
        assert any("fallback" in n or "no scenario" in n for n in ctx.notes)

    def test_unsupported_does_not_raise(
        self, extractor: StubStatementContextExtractor
    ):
        stmt = "Quantum entanglement between two particles."
        ctx = extractor.extract(stmt)
        assert isinstance(ctx, StatementContext)
        assert ctx.scenario_id == ""

    def test_empty_string_raises(self, extractor: StubStatementContextExtractor):
        with pytest.raises(ValueError, match="non-empty"):
            extractor.extract("")

    def test_whitespace_only_raises(self, extractor: StubStatementContextExtractor):
        with pytest.raises(ValueError, match="non-empty"):
            extractor.extract("   \n\t  ")

    def test_fallback_shape_matches_canonical_contract(
        self, extractor: StubStatementContextExtractor
    ):
        stmt = "An unrelated biology question about photosynthesis."
        ctx = extractor.extract(stmt)
        assert ctx.scenario_id == ""
        assert ctx.givens == {}
        assert ctx.goal == ""
        assert ctx.allowed_skill_codes == ()

    def test_stub_extract_outcome_marks_unsupported(self, extractor: StubStatementContextExtractor):
        outcome = extractor.extract_outcome("An unrelated biology question.")
        assert outcome.status == EXTRACTION_STATUS_UNSUPPORTED
        assert outcome.context.scenario_id == ""


# ---------------------------------------------------------------------------
# Prompt template tests (preserved + extended)
# ---------------------------------------------------------------------------

class TestPromptTemplates:
    def test_system_prompt_contains_scenario_ids(self):
        from prototype.llm_context.prompt_templates import build_system_prompt
        prompt = build_system_prompt()
        assert "kinematics_1d_const_accel" in prompt
        assert "vertical_throw_to_top" in prompt
        assert "horizontal_rough_surface" in prompt

    def test_system_prompt_constrains_behavior(self):
        from prototype.llm_context.prompt_templates import build_system_prompt
        prompt = build_system_prompt()
        assert "NOT solve" in prompt or "must NOT" in prompt.lower()
        assert "Do NOT invent" in prompt
        assert "closest scenario" not in prompt

    def test_output_schema_describes_json(self):
        from prototype.llm_context.prompt_templates import describe_output_schema
        schema = describe_output_schema()
        assert "scenario_id" in schema
        assert "givens" in schema
        assert "goal" in schema
        assert "confidence" in schema

    def test_system_prompt_returns_string(self):
        from prototype.llm_context.prompt_templates import build_system_prompt
        assert isinstance(build_system_prompt(), str)
        assert len(build_system_prompt()) > 100

    def test_output_schema_returns_string(self):
        from prototype.llm_context.prompt_templates import describe_output_schema
        assert isinstance(describe_output_schema(), str)
        assert len(describe_output_schema()) > 50

    def test_system_prompt_lists_valid_goal_symbols(self):
        from prototype.llm_context.prompt_templates import build_system_prompt
        prompt = build_system_prompt()
        assert "v0" in prompt
        assert "Fapp" in prompt
        assert "Fnet" in prompt

    def test_system_prompt_contains_examples(self):
        from prototype.llm_context.prompt_templates import build_system_prompt
        prompt = build_system_prompt()
        assert "EXAMPLES:" in prompt
        assert "Example 1:" in prompt
        assert "Example 5:" in prompt

    def test_system_prompt_describes_canonical_direction_and_alias_policy(self):
        from prototype.llm_context.prompt_templates import build_system_prompt
        prompt = build_system_prompt()
        assert "Long-term canonical direction:" in prompt
        assert "vx, vx0, vy, vy0, v_mag, x, h" in prompt
        assert "Fnet_x" in prompt
        assert "Legacy surface/input aliases still supported for compatibility: v, v0, s, Fnet." in prompt
        assert "For ordinary 1D / backward-compatible cases, keep using v, v0, s." in prompt
        assert "Do NOT rewrite plain v to vx" in prompt

    def test_system_prompt_contains_mixed_case_composition_example(self):
        from prototype.llm_context.prompt_templates import build_system_prompt
        prompt = build_system_prompt()
        assert '"scenario_id":"horizontal_rough_surface"' in prompt
        assert '"allowed_skill_codes":["kinematics.velocity"' in prompt

    def test_system_prompt_requires_full_kinematics_pack_for_mixed_cases(self):
        from prototype.llm_context.prompt_templates import build_system_prompt
        prompt = build_system_prompt()
        assert "full constant-acceleration kinematics pack" in prompt
        assert '"goal":"v","allowed_skill_codes":["kinematics.velocity","kinematics.displacement","kinematics.v_squared","kinematics.avg_velocity"]' in prompt

    def test_system_prompt_requires_non_empty_goal(self):
        from prototype.llm_context.prompt_templates import build_system_prompt
        prompt = build_system_prompt()
        assert "The goal is required" in prompt
        assert "If a given is unclear" in prompt
        assert "If a given or goal is unclear, leave it empty" not in prompt

    def test_system_prompt_does_not_force_borderline_classification(self):
        from prototype.llm_context.prompt_templates import build_system_prompt
        prompt = build_system_prompt()
        assert "still choose one" not in prompt
        assert "plausibly fits one of the supported" in prompt


# ---------------------------------------------------------------------------
# Canonical fallback shape tests
# ---------------------------------------------------------------------------

class TestCanonicalFallback:
    """Test the canonical fallback result shape."""

    def test_fallback_shape(self):
        fb = _make_fallback("test reason")
        assert fb.scenario_id == ""
        assert fb.givens == {}
        assert fb.goal == ""
        assert fb.allowed_skill_codes == ()
        assert fb.confidence == 0.0
        assert "test reason" in fb.notes

    def test_fallback_notes_contain_reason(self):
        fb = _make_fallback("something went wrong")
        assert len(fb.notes) == 1
        assert fb.notes[0] == "something went wrong"


# ---------------------------------------------------------------------------
# Backward compatibility: StatementContextExtractor alias
# ---------------------------------------------------------------------------

class TestBackwardCompatibility:
    """The old class name still works as an alias for the stub."""

    def test_alias_is_stub(self):
        assert StatementContextExtractor is StubStatementContextExtractor

    def test_alias_works(self):
        ext = StatementContextExtractor()
        ctx = ext.extract("v0=0, a=2, t=10. Find v.")
        assert ctx.goal == "v"


# ===================================================================
# OpenAI extractor tests (all mocked — no live API calls)
# ===================================================================

class TestOpenAIExtractorConstruction:
    """Test construction and fail-fast behavior."""

    def test_missing_api_key_raises_at_construction(self):
        """Missing OPENAI_API_KEY should fail at construction, not at request."""
        with patch.dict("os.environ", {}, clear=True):
            # Ensure no key in env and no key passed
            with pytest.raises(ValueError, match="API key"):
                OpenAIStatementContextExtractor()

    def test_missing_api_key_with_empty_string(self):
        with patch.dict("os.environ", {"OPENAI_API_KEY": ""}, clear=True):
            with pytest.raises(ValueError, match="API key"):
                OpenAIStatementContextExtractor()

    def test_injected_client_bypasses_key_check(self):
        """If a client is injected, no API key is needed."""
        mock_client = MagicMock()
        ext = OpenAIStatementContextExtractor(client=mock_client)
        assert ext._client is mock_client

    def test_custom_model(self):
        mock_client = MagicMock()
        ext = OpenAIStatementContextExtractor(client=mock_client, model="gpt-4o")
        assert ext._model == "gpt-4o"

    @patch.dict("os.environ", {}, clear=True)
    def test_default_model(self):
        mock_client = MagicMock()
        ext = OpenAIStatementContextExtractor(client=mock_client)
        assert ext._model == "gpt-4o-mini"

    def test_model_from_env(self):
        mock_client = MagicMock()
        with patch.dict("os.environ", {"OPENAI_MODEL": "gpt-4o"}):
            ext = OpenAIStatementContextExtractor(client=mock_client)
            assert ext._model == "gpt-4o"


class TestOpenAIExtractorEmptyInput:
    """Empty/whitespace input raises ValueError before any API call."""

    def test_empty_string_raises(self):
        mock_client = MagicMock()
        ext = OpenAIStatementContextExtractor(client=mock_client)
        with pytest.raises(ValueError, match="non-empty"):
            ext.extract("")
        mock_client.chat.completions.create.assert_not_called()

    def test_whitespace_raises(self):
        mock_client = MagicMock()
        ext = OpenAIStatementContextExtractor(client=mock_client)
        with pytest.raises(ValueError, match="non-empty"):
            ext.extract("   \t\n  ")
        mock_client.chat.completions.create.assert_not_called()


class TestOpenAIUnsupportedSignalGuard:
    """Clearly unsupported scope signals should short-circuit safely."""

    def test_pendulum_statement_returns_fallback_before_api_call(self):
        mock_client = MagicMock()
        ext = OpenAIStatementContextExtractor(client=mock_client)

        ctx = ext.extract(
            "A pendulum swings from one point to another. Find its speed at the lowest point."
        )

        assert ctx.scenario_id == ""
        assert ctx.givens == {}
        assert ctx.goal == ""
        assert ctx.allowed_skill_codes == ()
        assert ctx.confidence == 0.0
        assert any("pendulum" in note for note in ctx.notes)
        mock_client.chat.completions.create.assert_not_called()

    def test_oblique_projectile_statement_returns_fallback_before_api_call(self):
        mock_client = MagicMock()
        ext = OpenAIStatementContextExtractor(client=mock_client)

        ctx = ext.extract(
            "Σώμα εκτοξεύεται λοξά με αρχική ταχύτητα 20 m/s υπό γωνία 30 μοιρών."
        )

        assert ctx.scenario_id == ""
        assert ctx.givens == {}
        assert ctx.goal == ""
        assert ctx.allowed_skill_codes == ()
        assert ctx.confidence == 0.0
        assert any("oblique_projectile" in note for note in ctx.notes)
        mock_client.chat.completions.create.assert_not_called()

    def test_circular_motion_statement_returns_fallback_before_api_call(self):
        mock_client = MagicMock()
        ext = OpenAIStatementContextExtractor(client=mock_client)

        ctx = ext.extract(
            "Σώμα κινείται σε κυκλική τροχιά ακτίνας R με ταχύτητα v. Να βρεθεί η κεντρομόλος επιτάχυνση."
        )

        assert ctx.scenario_id == ""
        assert ctx.givens == {}
        assert ctx.goal == ""
        assert ctx.allowed_skill_codes == ()
        assert ctx.confidence == 0.0
        assert any("circular_motion" in note for note in ctx.notes)
        mock_client.chat.completions.create.assert_not_called()

    def test_multi_phase_statement_returns_fallback_before_api_call(self):
        mock_client = MagicMock()
        ext = OpenAIStatementContextExtractor(client=mock_client)

        ctx = ext.extract(
            "Σώμα κινείται πρώτα σε τραχεία επιφάνεια και μετά σε λείο επίπεδο. Να βρεθεί η ταχύτητα στο δεύτερο τμήμα."
        )

        assert ctx.scenario_id == ""
        assert ctx.givens == {}
        assert ctx.goal == ""
        assert ctx.allowed_skill_codes == ()
        assert ctx.confidence == 0.0
        assert any("multi_phase_motion" in note for note in ctx.notes)
        mock_client.chat.completions.create.assert_not_called()

    def test_supported_vertical_throw_is_not_blocked_by_guard(self):
        response = _mock_openai_response({
            "scenario_id": "vertical_throw_to_top",
            "givens": {"v0": 20.0},
            "goal": "h",
            "confidence": 0.9,
        })
        client = _make_mock_client(response)
        ext = OpenAIStatementContextExtractor(client=client)

        ctx = ext.extract(
            "A body is thrown vertically upward with v0=20 m/s. Find maximum height h."
        )

        assert ctx.scenario_id == "vertical_throw_to_top"
        client.chat.completions.create.assert_called_once()

    def test_supported_rough_surface_motion_case_is_not_blocked_by_guard(self):
        response = _mock_openai_response({
            "scenario_id": "horizontal_rough_surface",
            "givens": {"m": 10.0, "f": 20.0, "Fapp": 50.0, "v0": 0.0, "t": 3.0},
            "goal": "v",
            "allowed_skill_codes": ["kinematics.velocity"],
            "confidence": 0.8,
        })
        client = _make_mock_client(response)
        ext = OpenAIStatementContextExtractor(client=client)

        ctx = ext.extract(
            "Σώμα σε τραχεία οριζόντια επιφάνεια με m=10 kg, f=20 N, Fapp=50 N, v0=0 και t=3 s. Να βρεθεί η ταχύτητα v."
        )

        assert ctx.scenario_id == "horizontal_rough_surface"
        client.chat.completions.create.assert_called_once()

    def test_supported_non_projectile_angle_reference_is_not_blocked_by_guard(self):
        response = _mock_openai_response({
            "scenario_id": "kinematics_1d_const_accel",
            "givens": {"v0": 0.0, "a": 2.0, "t": 10.0},
            "goal": "v",
            "confidence": 0.8,
        })
        client = _make_mock_client(response)
        ext = OpenAIStatementContextExtractor(client=client)

        ctx = ext.extract(
            "A car moves in one dimension; the diagram labels the x-axis angle as 0 degrees. Given v0=0, a=2, t=10. Find v."
        )

        assert ctx.scenario_id == "kinematics_1d_const_accel"
        client.chat.completions.create.assert_called_once()

    def test_signal_helper_detects_known_out_of_scope_markers(self):
        assert _detect_unsupported_scope_signals(
            "A pendulum swings to the lowest point."
        ) == ("pendulum",)
        assert _detect_unsupported_scope_signals(
            "Σώμα εκτοξεύεται λοξά υπό γωνία 30 μοιρών."
        ) == ("oblique_projectile",)
        assert _detect_unsupported_scope_signals(
            "Σώμα κινείται σε κυκλική τροχιά και έχει κεντρομόλο επιτάχυνση."
        ) == ("circular_motion",)
        assert _detect_unsupported_scope_signals(
            "Σώμα κινείται πρώτα σε τραχεία επιφάνεια και μετά σε λείο επίπεδο. Να βρεθεί η ταχύτητα στο δεύτερο τμήμα."
        ) == ("multi_phase_motion",)

    def test_signal_helper_ignores_non_projectile_angle_reference(self):
        assert _detect_unsupported_scope_signals(
            "A car moves in one dimension and the diagram marks the x-axis angle as 0 degrees. Given v0=0, a=2, t=10. Find v."
        ) == ()


class TestOpenAIExtractorValidResponse:
    """Test parsing of valid structured model responses."""

    def test_valid_kinematics_response(self):
        ext = _openai_extractor_with_response({
            "scenario_id": "kinematics_1d_const_accel",
            "givens": {"v0": 0.0, "a": 2.0, "t": 10.0},
            "goal": "v",
            "allowed_skill_codes": [],
            "notes": ["kinematics problem"],
            "confidence": 0.95,
        })
        ctx = ext.extract("A car starts from rest with a=2 m/s². Find v after t=10 s.")
        assert ctx.scenario_id == "kinematics_1d_const_accel"
        assert ctx.givens == {"v0": 0.0, "a": 2.0, "t": 10.0}
        assert ctx.goal == "v"
        assert ctx.confidence == 0.95
        assert ctx.allowed_skill_codes == ()
        assert "kinematics problem" in ctx.notes

    def test_valid_response_infers_v0_from_greek_starts_from_rest_phrase(self):
        ext = _openai_extractor_with_response({
            "scenario_id": "kinematics_1d_const_accel",
            "givens": {"a": 2.0, "t": 10.0},
            "goal": "v",
            "allowed_skill_codes": [],
            "notes": ["kinematics problem"],
            "confidence": 0.95,
        })
        ctx = ext.extract(
            "Σώμα ξεκινά από την ηρεμία με επιτάχυνση a=2 m/s² για t=10 s. Να βρεθεί η τελική ταχύτητα v."
        )
        assert ctx.scenario_id == "kinematics_1d_const_accel"
        assert ctx.givens == {"v0": 0.0, "a": 2.0, "t": 10.0}
        assert ctx.goal == "v"
        assert "kinematics problem" in ctx.notes
        assert "inferred v0=0 from starts-from-rest wording" in ctx.notes

    def test_valid_dynamics_response(self):
        ext = _openai_extractor_with_response({
            "scenario_id": "horizontal_rough_surface",
            "givens": {"m": 10.0, "mu": 0.3, "g": 10.0, "Fapp": 50.0},
            "goal": "a",
            "allowed_skill_codes": [],
            "notes": [],
            "confidence": 0.9,
        })
        ctx = ext.extract("Block on rough surface, find acceleration.")
        assert ctx.scenario_id == "horizontal_rough_surface"
        assert ctx.givens["m"] == 10.0
        assert ctx.goal == "a"

    def test_valid_vertical_throw_response(self):
        ext = _openai_extractor_with_response({
            "scenario_id": "vertical_throw_to_top",
            "givens": {"v0": 20.0, "a": -10.0, "v": 0.0},
            "goal": "h",
            "allowed_skill_codes": ["energy.kinetic_potential"],
            "notes": [],
            "confidence": 0.85,
        })
        ctx = ext.extract("Ball thrown up with v0=20. Find max height.")
        assert ctx.scenario_id == "vertical_throw_to_top"
        assert ctx.goal == "h"
        assert ctx.allowed_skill_codes == ("energy.kinetic_potential",)

    def test_valid_allowed_skill_codes_are_preserved(self):
        ext = _openai_extractor_with_response({
            "scenario_id": "horizontal_rough_surface",
            "givens": {"m": 5.0, "mu": 0.2},
            "goal": "s",
            "allowed_skill_codes": ["kinematics.displacement"],
            "confidence": 0.6,
        })
        ctx = ext.extract("Block on rough surface, then find displacement.")
        assert ctx.allowed_skill_codes == ("kinematics.displacement",)

    def test_confidence_clamped_to_range(self):
        ext = _openai_extractor_with_response({
            "scenario_id": "kinematics_1d_const_accel",
            "givens": {},
            "goal": "v",
            "confidence": 1.5,  # above max
        })
        ctx = ext.extract("Find v.")
        assert ctx.confidence == 1.0

    def test_confidence_clamped_negative(self):
        ext = _openai_extractor_with_response({
            "scenario_id": "kinematics_1d_const_accel",
            "givens": {},
            "goal": "v",
            "confidence": -0.5,
        })
        ctx = ext.extract("Find v.")
        assert ctx.confidence == 0.0

    def test_missing_optional_fields_use_defaults(self):
        ext = _openai_extractor_with_response({
            "scenario_id": "kinematics_1d_const_accel",
            "givens": {"v0": 0.0},
            "goal": "v",
        })
        ctx = ext.extract("Find v with v0=0.")
        assert ctx.allowed_skill_codes == ()
        assert ctx.notes == ()
        assert ctx.confidence is None


class TestOpenAIExtractorInvalidScenario:
    """Invalid scenario_id from model triggers canonical fallback."""

    def test_invented_scenario_id(self):
        ext = _openai_extractor_with_response({
            "scenario_id": "quantum_entanglement",
            "givens": {"v0": 10.0},
            "goal": "v",
            "confidence": 0.8,
        })
        ctx = ext.extract("Some problem statement.")
        assert ctx.scenario_id == ""
        assert ctx.givens == {}
        assert ctx.goal == ""
        assert ctx.confidence == 0.0
        assert any("Invalid scenario_id" in n for n in ctx.notes)

    def test_empty_scenario_id(self):
        ext = _openai_extractor_with_response({
            "scenario_id": "",
            "givens": {},
            "goal": "v",
            "confidence": 0.5,
        })
        ctx = ext.extract("Some problem.")
        assert ctx.scenario_id == ""
        assert ctx.confidence == 0.0

    def test_numeric_scenario_id(self):
        ext = _openai_extractor_with_response({
            "scenario_id": 42,
            "givens": {},
            "goal": "v",
            "confidence": 0.5,
        })
        ctx = ext.extract("Some problem.")
        assert ctx.scenario_id == ""
        assert ctx.confidence == 0.0

    def test_close_but_wrong_scenario_id(self):
        """Even a close spelling is rejected — no fuzzy matching."""
        ext = _openai_extractor_with_response({
            "scenario_id": "kinematics_1d_const_acceleration",  # wrong suffix
            "givens": {"v0": 0.0},
            "goal": "v",
            "confidence": 0.9,
        })
        ctx = ext.extract("Find v.")
        assert ctx.scenario_id == ""
        assert ctx.confidence == 0.0


class TestOpenAIExtractorInvalidGoal:
    """Invalid goal from model triggers canonical fallback."""

    def test_phrase_as_goal(self):
        ext = _openai_extractor_with_response({
            "scenario_id": "kinematics_1d_const_accel",
            "givens": {"v0": 0.0},
            "goal": "final velocity",  # not a canonical key
            "confidence": 0.8,
        })
        ctx = ext.extract("Find the velocity.")
        assert ctx.scenario_id == ""
        assert ctx.confidence == 0.0
        assert any("Invalid goal" in n for n in ctx.notes)

    def test_equation_as_goal(self):
        ext = _openai_extractor_with_response({
            "scenario_id": "kinematics_1d_const_accel",
            "givens": {},
            "goal": "v = v0 + at",
            "confidence": 0.7,
        })
        ctx = ext.extract("Find v.")
        assert ctx.scenario_id == ""
        assert ctx.confidence == 0.0

    def test_empty_goal(self):
        """Empty goal string is not in VALID_QUANTITY_KEYS, triggers fallback."""
        ext = _openai_extractor_with_response({
            "scenario_id": "kinematics_1d_const_accel",
            "givens": {},
            "goal": "",
            "confidence": 0.5,
        })
        ctx = ext.extract("Some problem.")
        assert ctx.scenario_id == ""
        assert ctx.confidence == 0.0


class TestOpenAIExtractorMalformedGivens:
    """Malformed givens from model triggers canonical fallback."""

    def test_givens_with_non_numeric_value(self):
        ext = _openai_extractor_with_response({
            "scenario_id": "kinematics_1d_const_accel",
            "givens": {"v0": "fast"},
            "goal": "v",
            "confidence": 0.8,
        })
        ctx = ext.extract("Find v.")
        assert ctx.scenario_id == ""
        assert ctx.confidence == 0.0
        assert any("Malformed givens" in n for n in ctx.notes)

    def test_givens_is_list(self):
        ext = _openai_extractor_with_response({
            "scenario_id": "kinematics_1d_const_accel",
            "givens": [10, 20, 30],
            "goal": "v",
            "confidence": 0.8,
        })
        ctx = ext.extract("Find v.")
        assert ctx.scenario_id == ""
        assert ctx.confidence == 0.0

    def test_givens_is_string(self):
        ext = _openai_extractor_with_response({
            "scenario_id": "kinematics_1d_const_accel",
            "givens": "v0=10",
            "goal": "v",
            "confidence": 0.8,
        })
        ctx = ext.extract("Find v.")
        assert ctx.scenario_id == ""
        assert ctx.confidence == 0.0

    def test_givens_with_non_canonical_key(self):
        ext = _openai_extractor_with_response({
            "scenario_id": "kinematics_1d_const_accel",
            "givens": {"velocity": 10.0},
            "goal": "v",
            "confidence": 0.8,
        })
        ctx = ext.extract("Find v.")
        assert ctx.scenario_id == ""
        assert ctx.confidence == 0.0
        assert any("Malformed givens" in n for n in ctx.notes)

    def test_givens_with_bool_value(self):
        ext = _openai_extractor_with_response({
            "scenario_id": "kinematics_1d_const_accel",
            "givens": {"v0": True},
            "goal": "v",
            "confidence": 0.8,
        })
        ctx = ext.extract("Find v.")
        assert ctx.scenario_id == ""
        assert ctx.confidence == 0.0

    def test_givens_with_nan_value(self):
        ext = _openai_extractor_with_response({
            "scenario_id": "kinematics_1d_const_accel",
            "givens": {"v0": float("nan")},
            "goal": "v",
            "confidence": 0.8,
        })
        ctx = ext.extract("Find v.")
        assert ctx.scenario_id == ""
        assert ctx.confidence == 0.0

    def test_givens_with_infinity_value(self):
        ext = _openai_extractor_with_response({
            "scenario_id": "kinematics_1d_const_accel",
            "givens": {"v0": float("inf")},
            "goal": "v",
            "confidence": 0.8,
        })
        ctx = ext.extract("Find v.")
        assert ctx.scenario_id == ""
        assert ctx.confidence == 0.0


class TestOpenAIExtractorInvalidConfidence:
    """Invalid confidence values trigger canonical fallback."""

    def test_confidence_nan_triggers_fallback(self):
        ext = _openai_extractor_with_response({
            "scenario_id": "kinematics_1d_const_accel",
            "givens": {},
            "goal": "v",
            "confidence": float("nan"),
        })
        ctx = ext.extract("Find v.")
        assert ctx.scenario_id == ""
        assert ctx.confidence == 0.0
        assert any("Invalid confidence" in n for n in ctx.notes)

    def test_confidence_infinity_triggers_fallback(self):
        ext = _openai_extractor_with_response({
            "scenario_id": "kinematics_1d_const_accel",
            "givens": {},
            "goal": "v",
            "confidence": float("inf"),
        })
        ctx = ext.extract("Find v.")
        assert ctx.scenario_id == ""
        assert ctx.confidence == 0.0
        assert any("Invalid confidence" in n for n in ctx.notes)


class TestOpenAIExtractorInvalidAllowedSkillCodes:
    """Invalid allowed_skill_codes from model triggers canonical fallback."""

    def test_unknown_skill_code_triggers_fallback(self):
        ext = _openai_extractor_with_response({
            "scenario_id": "horizontal_rough_surface",
            "givens": {"m": 5.0},
            "goal": "a",
            "allowed_skill_codes": ["dynamics.rocket_equation"],
            "confidence": 0.7,
        })
        ctx = ext.extract("Find a.")
        assert ctx.scenario_id == ""
        assert ctx.confidence == 0.0
        assert any("allowed_skill_codes" in n for n in ctx.notes)

    def test_non_list_allowed_skill_codes_triggers_fallback(self):
        ext = _openai_extractor_with_response({
            "scenario_id": "horizontal_rough_surface",
            "givens": {"m": 5.0},
            "goal": "a",
            "allowed_skill_codes": "kinematics.velocity",
            "confidence": 0.7,
        })
        ctx = ext.extract("Find a.")
        assert ctx.scenario_id == ""
        assert ctx.confidence == 0.0

    def test_non_string_item_triggers_fallback(self):
        ext = _openai_extractor_with_response({
            "scenario_id": "horizontal_rough_surface",
            "givens": {"m": 5.0},
            "goal": "a",
            "allowed_skill_codes": ["kinematics.velocity", 42],
            "confidence": 0.7,
        })
        ctx = ext.extract("Find a.")
        assert ctx.scenario_id == ""
        assert ctx.confidence == 0.0


class TestOpenAIExtractorParseFailure:
    """Various parse failures trigger canonical fallback."""

    def test_invalid_json_response(self):
        response = _mock_openai_response_raw("This is not JSON at all")
        client = _make_mock_client(response)
        ext = OpenAIStatementContextExtractor(client=client)
        ctx = ext.extract("Find v.")
        assert ctx.scenario_id == ""
        assert ctx.confidence == 0.0
        assert any("invalid JSON" in n for n in ctx.notes)

    def test_empty_response_content(self):
        response = _mock_openai_response_raw("")
        client = _make_mock_client(response)
        ext = OpenAIStatementContextExtractor(client=client)
        ctx = ext.extract("Find v.")
        assert ctx.scenario_id == ""
        assert ctx.confidence == 0.0
        assert any("Empty response" in n for n in ctx.notes)

    def test_null_response_content(self):
        message = SimpleNamespace(content=None)
        choice = SimpleNamespace(message=message)
        response = SimpleNamespace(choices=[choice])
        client = _make_mock_client(response)
        ext = OpenAIStatementContextExtractor(client=client)
        ctx = ext.extract("Find v.")
        assert ctx.scenario_id == ""
        assert ctx.confidence == 0.0

    def test_json_array_instead_of_object(self):
        response = _mock_openai_response_raw('[{"scenario_id": "kinematics_1d_const_accel"}]')
        client = _make_mock_client(response)
        ext = OpenAIStatementContextExtractor(client=client)
        ctx = ext.extract("Find v.")
        assert ctx.scenario_id == ""
        assert ctx.confidence == 0.0
        assert any("non-object" in n for n in ctx.notes)

    def test_no_choices_in_response(self):
        response = SimpleNamespace(choices=[])
        client = _make_mock_client(response)
        ext = OpenAIStatementContextExtractor(client=client)
        ctx = ext.extract("Find v.")
        assert ctx.scenario_id == ""
        assert ctx.confidence == 0.0

    def test_api_call_exception(self):
        client = MagicMock()
        client.chat.completions.create.side_effect = RuntimeError("network error")
        ext = OpenAIStatementContextExtractor(client=client)
        ctx = ext.extract("Find v.")
        assert ctx.scenario_id == ""
        assert ctx.confidence == 0.0
        assert any("API call failed" in n for n in ctx.notes)

    def test_api_call_exception_extract_outcome_marks_provider_failure(self):
        client = MagicMock()
        client.chat.completions.create.side_effect = RuntimeError("network error")
        ext = OpenAIStatementContextExtractor(client=client)
        outcome = ext.extract_outcome("Find v.")
        assert outcome.status == EXTRACTION_STATUS_PROVIDER_FAILURE
        assert outcome.context.scenario_id == ""

    def test_invalid_model_output_extract_outcome_marks_invalid_output(self):
        response = _mock_openai_response({
            "scenario_id": "kinematics_1d_const_accel",
            "givens": {"velocity": 10.0},
            "goal": "v",
            "confidence": 0.8,
        })
        client = _make_mock_client(response)
        ext = OpenAIStatementContextExtractor(client=client)
        outcome = ext.extract_outcome("Find v.")
        assert outcome.status == EXTRACTION_STATUS_INVALID_MODEL_OUTPUT
        assert outcome.context.scenario_id == ""

    def test_unsupported_extract_outcome_marks_unsupported(self):
        client = MagicMock()
        ext = OpenAIStatementContextExtractor(client=client)
        outcome = ext.extract_outcome(
            "A pendulum swings from one point to another. Find its speed at the lowest point."
        )
        assert outcome.status == EXTRACTION_STATUS_UNSUPPORTED
        assert outcome.context.scenario_id == ""


class TestOpenAIExtractorPromptWiring:
    """Verify the extractor uses prompt templates in its API call."""

    def test_system_prompt_is_sent(self):
        from prototype.llm_context.prompt_templates import (
            build_system_prompt,
            describe_output_schema,
        )

        response = _mock_openai_response({
            "scenario_id": "kinematics_1d_const_accel",
            "givens": {},
            "goal": "v",
            "confidence": 0.5,
        })
        client = _make_mock_client(response)
        ext = OpenAIStatementContextExtractor(client=client)
        ext.extract("Find v.")

        call_args = client.chat.completions.create.call_args
        messages = call_args.kwargs.get("messages", call_args[1].get("messages", []))
        system_msg = messages[0]["content"]

        expected_system = build_system_prompt() + "\n\n" + describe_output_schema()
        assert system_msg == expected_system

    def test_user_message_is_the_statement(self):
        response = _mock_openai_response({
            "scenario_id": "kinematics_1d_const_accel",
            "givens": {},
            "goal": "v",
            "confidence": 0.5,
        })
        client = _make_mock_client(response)
        ext = OpenAIStatementContextExtractor(client=client)
        ext.extract("A car starts from rest. Find v.")

        call_args = client.chat.completions.create.call_args
        messages = call_args.kwargs.get("messages", call_args[1].get("messages", []))
        user_msg = messages[1]["content"]
        assert user_msg == "A car starts from rest. Find v."

    def test_json_mode_requested(self):
        response = _mock_openai_response({
            "scenario_id": "kinematics_1d_const_accel",
            "givens": {},
            "goal": "v",
            "confidence": 0.5,
        })
        client = _make_mock_client(response)
        ext = OpenAIStatementContextExtractor(client=client)
        ext.extract("Find v.")

        call_args = client.chat.completions.create.call_args
        kwargs = call_args.kwargs if call_args.kwargs else call_args[1]
        assert kwargs.get("response_format") == {"type": "json_object"}

    def test_temperature_is_zero(self):
        response = _mock_openai_response({
            "scenario_id": "kinematics_1d_const_accel",
            "givens": {},
            "goal": "v",
            "confidence": 0.5,
        })
        client = _make_mock_client(response)
        ext = OpenAIStatementContextExtractor(client=client)
        ext.extract("Find v.")

        call_args = client.chat.completions.create.call_args
        kwargs = call_args.kwargs if call_args.kwargs else call_args[1]
        assert kwargs.get("temperature") == 0.0


# ---------------------------------------------------------------------------
# VALID_QUANTITY_KEYS consistency check
# ---------------------------------------------------------------------------

class TestValidQuantityKeys:
    """Ensure the quantity key set is consistent with prompt templates."""

    def test_keys_match_prompt_symbols(self):
        assert VALID_QUANTITY_KEYS == SUPPORTED_QUANTITY_KEYS

    def test_all_keys_are_strings(self):
        assert all(isinstance(k, str) for k in VALID_QUANTITY_KEYS)


class TestQuantityPolicyRegistry:
    def test_new_direction_symbols_are_canonical(self):
        expected = {"vx", "vx0", "vy", "vy0", "v_mag", "x", "h", "theta", "Fnet_x"}
        assert expected <= CANONICAL_QUANTITY_KEYS
        assert "a" in CANONICAL_QUANTITY_KEYS
        assert get_quantity_policy("vx") is not None
        assert get_quantity_policy("vx").classification == "canonical"

    def test_legacy_aliases_remain_supported(self):
        assert LEGACY_ALIAS_KEYS == {"v", "v0", "s", "Fnet"}
        assert LEGACY_ALIAS_KEYS <= VALID_QUANTITY_KEYS
        assert get_quantity_policy("v") is not None
        assert get_quantity_policy("v").classification == "legacy_alias"
        assert "Do not silently rewrite" in get_quantity_policy("v").notes


class TestQuantityValidationPolicy:
    def test_validation_accepts_new_canonical_symbols(self):
        for symbol in ("vx", "vx0", "vy", "vy0", "v_mag", "x", "h", "theta", "Fnet_x"):
            assert _validate_goal(symbol) == symbol

        givens = _validate_givens({
            "vx": 10,
            "vy": -4,
            "v_mag": 11,
            "x": 12,
            "Fnet_x": 15,
            "h": 3,
            "theta": 30,
        })
        assert givens == {
            "vx": 10.0,
            "vy": -4.0,
            "v_mag": 11.0,
            "x": 12.0,
            "Fnet_x": 15.0,
            "h": 3.0,
            "theta": 30.0,
        }

    def test_validation_keeps_legacy_aliases_without_rewrite(self):
        assert _validate_goal("v") == "v"
        assert _validate_goal("v0") == "v0"
        assert _validate_goal("s") == "s"
        assert _validate_goal("vx") != "v"
        assert _validate_goal("x") != "s"

        givens = _validate_givens({"v": 20, "v0": 5, "s": 12})
        assert givens == {"v": 20.0, "v0": 5.0, "s": 12.0}


class TestValidSkillCodes:
    """Ensure the allowed skill-code set stays aligned with the catalog."""

    def test_all_codes_are_strings(self):
        assert all(isinstance(code, str) for code in VALID_SKILL_CODES)

    def test_codes_cover_current_catalog(self):
        catalog_codes = {
            code
            for scenario in SCENARIO_CATALOG.values()
            for code in scenario.allowed_skill_codes
        }
        assert VALID_SKILL_CODES == catalog_codes
