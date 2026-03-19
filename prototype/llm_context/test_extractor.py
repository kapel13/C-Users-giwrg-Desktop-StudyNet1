"""Tests for the LLM context extraction stub.

Covers:
- StatementContext schema creation with optional future-facing fields
- Scenario detection for the three known scenario types
- Givens extraction from explicit numeric patterns
- Goal extraction from explicit phrases
- Low-confidence fallback for unsupported statements
- ValueError for empty input
- Emitted scenario_ids are valid catalog entries
"""

from __future__ import annotations

import pytest

from prototype.llm_context.models import (
    CheckpointHint,
    ScenarioState,
    StatementContext,
)
from prototype.llm_context.extractor import StatementContextExtractor
from prototype.path_discovery.scenarios import SCENARIO_CATALOG


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def extractor() -> StatementContextExtractor:
    return StatementContextExtractor()


# ---------------------------------------------------------------------------
# Schema tests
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
            goal="s",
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
        assert ctx.goal == "s"
        assert ctx.allowed_skill_codes == ("energy.kinetic_potential",)
        assert ctx.confidence == 0.9
        assert len(ctx.states) == 1
        assert ctx.states[0].id == "launch"
        assert len(ctx.checkpoint_hints) == 1
        assert ctx.checkpoint_hints[0].quantity == "v"
        assert ctx.checkpoint_hints[0].state_id == "launch"

    def test_future_facing_fields_default_empty(self):
        """States and checkpoint_hints exist but default to empty tuples."""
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
# Scenario detection tests
# ---------------------------------------------------------------------------

class TestScenarioDetection:
    """Test that the extractor maps keywords to the correct scenario ids."""

    def test_horizontal_friction_english(self, extractor: StatementContextExtractor):
        stmt = (
            "A 10 kg block on a rough horizontal surface with coefficient "
            "of friction μ=0.3 is pushed with Fapp=50 N. Find a."
        )
        ctx = extractor.extract(stmt)
        assert ctx.scenario_id == "horizontal_rough_surface"

    def test_horizontal_friction_greek(self, extractor: StatementContextExtractor):
        stmt = (
            "Σώμα m=10 kg σε τραχεία οριζόντια επιφάνεια (μ=0.3, g=10 m/s²). "
            "Ασκείται Fapp=50 N. Βρες την επιτάχυνση a."
        )
        ctx = extractor.extract(stmt)
        assert ctx.scenario_id == "horizontal_rough_surface"

    def test_vertical_throw_english(self, extractor: StatementContextExtractor):
        stmt = (
            "A ball is thrown vertically upward with v₀=20 m/s. "
            "Find the maximum height."
        )
        ctx = extractor.extract(stmt)
        assert ctx.scenario_id == "vertical_throw_to_top"

    def test_vertical_throw_greek(self, extractor: StatementContextExtractor):
        stmt = (
            "Κατακόρυφη βολή με v₀=20 m/s, a=-10 m/s², v=0. "
            "Βρες μέγιστο ύψος."
        )
        ctx = extractor.extract(stmt)
        assert ctx.scenario_id == "vertical_throw_to_top"

    def test_constant_accel_motion(self, extractor: StatementContextExtractor):
        stmt = (
            "A car starts from rest (v0=0) with acceleration a=2 m/s². "
            "After t=10 s, find the velocity v."
        )
        ctx = extractor.extract(stmt)
        assert ctx.scenario_id == "kinematics_1d_const_accel"

    def test_all_emitted_ids_are_in_catalog(
        self, extractor: StatementContextExtractor
    ):
        """Every scenario_id the extractor emits must exist in the catalog."""
        statements = [
            "A block on a rough surface with friction μ=0.3, m=5 kg. Find a.",
            "Thrown vertically upward with v₀=15 m/s. Find maximum height.",
            "A car with v0=0, a=3 m/s², t=5 s. Find v.",
            "Some unsupported quantum mechanics problem about photons.",
        ]
        for stmt in statements:
            ctx = extractor.extract(stmt)
            assert ctx.scenario_id in SCENARIO_CATALOG, (
                f"Emitted scenario_id '{ctx.scenario_id}' not in catalog"
            )


# ---------------------------------------------------------------------------
# Givens extraction tests
# ---------------------------------------------------------------------------

class TestGivensExtraction:
    """Test that explicit numeric patterns are parsed correctly."""

    def test_basic_givens(self, extractor: StatementContextExtractor):
        stmt = "v0=10, a=2, t=5. Find v."
        ctx = extractor.extract(stmt)
        assert ctx.givens["v0"] == 10.0
        assert ctx.givens["a"] == 2.0
        assert ctx.givens["t"] == 5.0

    def test_negative_values(self, extractor: StatementContextExtractor):
        stmt = "v₀=20 m/s, a=-10 m/s², v=0. Find s."
        ctx = extractor.extract(stmt)
        assert ctx.givens["v0"] == 20.0
        assert ctx.givens["a"] == -10.0
        assert ctx.givens["v"] == 0.0

    def test_decimal_values(self, extractor: StatementContextExtractor):
        stmt = "On a rough surface, μ=0.3, m=10.5 kg, g=9.8 m/s². Find a."
        ctx = extractor.extract(stmt)
        assert ctx.givens["mu"] == 0.3
        assert ctx.givens["m"] == 10.5
        assert ctx.givens["g"] == 9.8

    def test_fapp_extraction(self, extractor: StatementContextExtractor):
        stmt = "Fapp=50 N on a rough surface. Find a."
        ctx = extractor.extract(stmt)
        assert ctx.givens["Fapp"] == 50.0

    def test_no_givens_returns_empty_dict(
        self, extractor: StatementContextExtractor
    ):
        stmt = "A ball is thrown vertically upward. Find the maximum height."
        ctx = extractor.extract(stmt)
        assert ctx.givens == {}

    def test_spaces_around_equals(self, extractor: StatementContextExtractor):
        stmt = "v0 = 15, a = -10. Find the displacement s."
        ctx = extractor.extract(stmt)
        assert ctx.givens["v0"] == 15.0
        assert ctx.givens["a"] == -10.0


# ---------------------------------------------------------------------------
# Goal extraction tests
# ---------------------------------------------------------------------------

class TestGoalExtraction:
    """Test that the goal quantity is correctly identified."""

    def test_find_v(self, extractor: StatementContextExtractor):
        stmt = "v0=0, a=2, t=10. Find v."
        ctx = extractor.extract(stmt)
        assert ctx.goal == "v"

    def test_find_a(self, extractor: StatementContextExtractor):
        stmt = "v0=10, v=30, t=5. Find a."
        ctx = extractor.extract(stmt)
        assert ctx.goal == "a"

    def test_find_s(self, extractor: StatementContextExtractor):
        stmt = "v₀=20, a=-10, v=0. Find s."
        ctx = extractor.extract(stmt)
        assert ctx.goal == "s"

    def test_find_t_greek(self, extractor: StatementContextExtractor):
        stmt = "v₀=10, a=-2, v=0. Βρες t."
        ctx = extractor.extract(stmt)
        assert ctx.goal == "t"

    def test_find_acceleration_word(self, extractor: StatementContextExtractor):
        stmt = "v0=10, v=30, t=5. Find the acceleration."
        ctx = extractor.extract(stmt)
        assert ctx.goal == "a"

    def test_find_displacement_word(self, extractor: StatementContextExtractor):
        stmt = "v0=0, a=3, t=4. Calculate the displacement."
        ctx = extractor.extract(stmt)
        assert ctx.goal == "s"

    def test_find_fapp_greek(self, extractor: StatementContextExtractor):
        stmt = (
            "Σώμα m=5 kg, a=4 m/s², g=10 m/s², μ=0.2 σε τραχεία επιφάνεια. "
            "Βρες τη δύναμη."
        )
        ctx = extractor.extract(stmt)
        assert ctx.goal == "Fapp"

    def test_no_goal_returns_empty(self, extractor: StatementContextExtractor):
        stmt = "Some random text with v0=5, a=3."
        ctx = extractor.extract(stmt)
        # No "find" or "βρες" phrase, so goal is empty
        assert ctx.goal == ""


# ---------------------------------------------------------------------------
# Combined scenario + givens + goal tests
# ---------------------------------------------------------------------------

class TestCombinedExtraction:
    """End-to-end extraction tests matching exercise-like statements."""

    def test_dynamics_exercise_full(self, extractor: StatementContextExtractor):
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

    def test_vertical_throw_full(self, extractor: StatementContextExtractor):
        stmt = (
            "A ball is thrown vertically upward with v₀=20 m/s, a=-10 m/s², "
            "v=0. Find the maximum height s."
        )
        ctx = extractor.extract(stmt)
        assert ctx.scenario_id == "vertical_throw_to_top"
        assert ctx.givens["v0"] == 20.0
        assert ctx.givens["a"] == -10.0
        assert ctx.givens["v"] == 0.0
        assert ctx.goal == "s"

    def test_kinematics_full(self, extractor: StatementContextExtractor):
        stmt = (
            "A car starts from rest (v0=0) with acceleration a=2 m/s². "
            "After t=10 s, find v."
        )
        ctx = extractor.extract(stmt)
        assert ctx.scenario_id == "kinematics_1d_const_accel"
        assert ctx.givens == {"v0": 0.0, "a": 2.0, "t": 10.0}
        assert ctx.goal == "v"


# ---------------------------------------------------------------------------
# Fallback / error handling tests
# ---------------------------------------------------------------------------

class TestFallbackAndErrors:
    """Test unsupported statements and invalid input."""

    def test_unsupported_statement_returns_low_confidence(
        self, extractor: StatementContextExtractor
    ):
        stmt = "Explain the photoelectric effect and Planck's constant."
        ctx = extractor.extract(stmt)
        assert ctx.confidence is not None
        assert ctx.confidence <= 0.2
        assert ctx.scenario_id in SCENARIO_CATALOG
        assert any("fallback" in n or "no scenario" in n for n in ctx.notes)

    def test_unsupported_does_not_raise(
        self, extractor: StatementContextExtractor
    ):
        """Non-empty unsupported statements must NOT raise."""
        stmt = "Quantum entanglement between two particles."
        ctx = extractor.extract(stmt)
        assert isinstance(ctx, StatementContext)

    def test_empty_string_raises(self, extractor: StatementContextExtractor):
        with pytest.raises(ValueError, match="non-empty"):
            extractor.extract("")

    def test_whitespace_only_raises(self, extractor: StatementContextExtractor):
        with pytest.raises(ValueError, match="non-empty"):
            extractor.extract("   \n\t  ")

    def test_fallback_scenario_id_is_valid(
        self, extractor: StatementContextExtractor
    ):
        """Even the fallback scenario_id must exist in the catalog."""
        stmt = "An unrelated biology question about photosynthesis."
        ctx = extractor.extract(stmt)
        assert ctx.scenario_id in SCENARIO_CATALOG


# ---------------------------------------------------------------------------
# Prompt template tests
# ---------------------------------------------------------------------------

class TestPromptTemplates:
    """Test that prompt-building helpers produce valid strings."""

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
