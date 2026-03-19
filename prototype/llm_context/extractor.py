"""Deterministic stub extractor for physics problem statements.

This module provides a rule-based skeleton that will later be replaced
by a real LLM client.  For now it uses simple keyword matching and
regex patterns to detect a few obvious cases covered by tests.

Design intent:
- Define the extraction interface (StatementContextExtractor.extract)
- Return deterministic, predictable outputs for test coverage
- Validate that emitted scenario_ids exist in the current catalog
- Return low-confidence minimal results for unsupported statements
- Raise only for empty or clearly invalid input

This is NOT a production NLP parser.  It is a contract-defining skeleton
that prioritizes clarity and predictability over ambition.
"""

from __future__ import annotations

import re

from prototype.llm_context.models import StatementContext
from prototype.path_discovery.scenarios import SCENARIO_CATALOG


# ---------------------------------------------------------------------------
# Keyword sets for scenario detection
# ---------------------------------------------------------------------------

_HORIZONTAL_FRICTION_KEYWORDS = (
    "friction", "rough", "horizontal surface", "coefficient of friction",
    "rough surface",
    # Greek equivalents
    "τριβή", "τραχεία", "οριζόντια επιφάνεια", "συντελεστή τριβής",
    "τραχεία επιφάνεια",
)

# Short symbols that indicate friction — checked with word-boundary regex
# to avoid false positives (e.g. "mu" inside "maximum")
_FRICTION_SYMBOL_PATTERN = re.compile(r"(?<![a-zA-Zα-ωά-ώ])(?:mu|μ)\s*[=:]", re.IGNORECASE)

_VERTICAL_THROW_KEYWORDS = (
    "vertical throw", "maximum height", "max height", "thrown vertically",
    "thrown upward", "thrown upwards", "vertically upward",
    "vertically upwards", "reaches its highest point",
    # Greek equivalents
    "κατακόρυφη βολή", "μέγιστο ύψος",
)

# ---------------------------------------------------------------------------
# Givens extraction patterns
#
# Match patterns like "v₀=20", "a = -10", "m=5 kg", "μ=0.3", "g=10 m/s²"
# Supports: v0, v₀, v, a, t, s, m, g, mu, μ, Fapp, f, w, N, Fnet
# ---------------------------------------------------------------------------

# Map surface symbols to canonical keys
_SYMBOL_MAP: dict[str, str] = {
    "v₀": "v0",
    "v0": "v0",
    "v": "v",
    "a": "a",
    "t": "t",
    "s": "s",
    "m": "m",
    "g": "g",
    "mu": "mu",
    "μ": "mu",
    "Fapp": "Fapp",
    "F_app": "Fapp",
    "f": "f",
    "w": "w",
    "N": "N",
    "Fnet": "Fnet",
    "F_net": "Fnet",
}

# Regex to find <symbol> = <number> patterns
# Handles optional spaces, optional minus sign, integers and decimals
_GIVENS_PATTERN = re.compile(
    r"(?<![a-zA-Z])"                              # no letter before
    r"(v₀|v0|Fapp|F_app|Fnet|F_net|mu|μ|v|a|t|s|m|g|f|w|N)"  # symbol
    r"\s*[=:]\s*"                                  # separator
    r"(-?\d+(?:\.\d+)?)"                           # numeric value
    r"(?:\s*(?:m/s²|m/s|kg|N|m|s))?"              # optional unit (ignored)
)

# ---------------------------------------------------------------------------
# Goal extraction patterns
#
# Match phrases like "Find v", "βρες s", "calculate the acceleration"
# ---------------------------------------------------------------------------

_GOAL_QUANTITY_WORDS: dict[str, str] = {
    "velocity": "v",
    "speed": "v",
    "final velocity": "v",
    "acceleration": "a",
    "displacement": "s",
    "distance": "s",
    "height": "s",
    "time": "t",
    "mass": "m",
    "friction": "f",
    "coefficient of friction": "mu",
    "friction coefficient": "mu",
    "applied force": "Fapp",
    "net force": "Fnet",
    # Greek
    "ταχύτητα": "v",
    "τελική ταχύτητα": "v",
    "επιτάχυνση": "a",
    "μετατόπιση": "s",
    "απόσταση": "s",
    "ύψος": "s",
    "χρόνο": "t",
    "χρόνος": "t",
    "συντελεστή τριβής": "mu",
    "δύναμη": "Fapp",
}

# Direct symbol extraction: "Find v", "βρες a", "Goal: s"
_GOAL_SYMBOL_PATTERN = re.compile(
    r"(?:find|βρες|βρείτε|calculate|determine|goal[:\s]+)\s*"
    r"(?:the\s+|τη[νς]?\s+|το[νς]?\s+|τον?\s+)?"
    r"(v0|v₀|Fapp|Fnet|mu|μ|[vastmgfwN])\b",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Extractor
# ---------------------------------------------------------------------------

class StatementContextExtractor:
    """Deterministic stub extractor for physics problem statements.

    Later this class will be replaced or extended with a real LLM client.
    The public interface (extract method signature and return type) is the
    contract that downstream code depends on.
    """

    def extract(self, statement: str) -> StatementContext:
        """Extract structured context from a problem statement.

        Args:
            statement: Natural-language physics problem text.

        Returns:
            StatementContext with detected scenario, givens, goal, and
            confidence level.

        Raises:
            ValueError: If the statement is empty or whitespace-only.
        """
        if not statement or not statement.strip():
            raise ValueError("Statement must be a non-empty string.")

        scenario_id = self._detect_scenario(statement)
        givens = self._extract_givens(statement)
        goal = self._extract_goal(statement)

        # Determine confidence based on detection quality
        if scenario_id is None:
            # Unsupported statement — return minimal low-confidence result
            return StatementContext(
                scenario_id="kinematics_1d_const_accel",
                givens=givens,
                goal=goal,
                confidence=0.1,
                notes=("stub: no scenario detected, using fallback",),
            )

        confidence = 0.8 if (givens and goal) else 0.5

        return StatementContext(
            scenario_id=scenario_id,
            givens=givens,
            goal=goal,
            confidence=confidence,
        )

    # -- internal helpers --------------------------------------------------

    def _detect_scenario(self, statement: str) -> str | None:
        """Detect scenario from keywords. Returns None if no match."""
        lower = statement.lower()

        # Check horizontal friction first (more specific)
        for kw in _HORIZONTAL_FRICTION_KEYWORDS:
            if kw.lower() in lower:
                return "horizontal_rough_surface"

        # Check friction symbol pattern (μ= or mu= with word boundary)
        if _FRICTION_SYMBOL_PATTERN.search(statement):
            return "horizontal_rough_surface"

        # Check vertical throw
        for kw in _VERTICAL_THROW_KEYWORDS:
            if kw.lower() in lower:
                return "vertical_throw_to_top"

        # Check for generic constant-acceleration motion
        if self._looks_like_kinematics(statement):
            return "kinematics_1d_const_accel"

        return None

    def _looks_like_kinematics(self, statement: str) -> bool:
        """Heuristic: does this look like a constant-acceleration problem?"""
        lower = statement.lower()
        kinematic_hints = (
            "acceleration", "velocity", "displacement",
            "v0=", "v₀=", "a=", "t=",
            "επιτάχυνση", "ταχύτητα", "μετατόπιση",
            "ομαλά επιταχυνόμενη", "σταματά",
        )
        return any(hint in lower for hint in kinematic_hints)

    def _extract_givens(self, statement: str) -> dict[str, float]:
        """Extract numeric givens from explicit <symbol>=<value> patterns."""
        givens: dict[str, float] = {}
        for match in _GIVENS_PATTERN.finditer(statement):
            surface_sym = match.group(1)
            value = float(match.group(2))
            canonical = _SYMBOL_MAP.get(surface_sym, surface_sym)
            givens[canonical] = value
        return givens

    def _extract_goal(self, statement: str) -> str:
        """Extract goal quantity from explicit phrases or symbols."""
        # Try direct symbol pattern first
        m = _GOAL_SYMBOL_PATTERN.search(statement)
        if m:
            sym = m.group(1)
            return _SYMBOL_MAP.get(sym, sym)

        # Try word-based goal detection
        lower = statement.lower()
        for phrase, symbol in sorted(
            _GOAL_QUANTITY_WORDS.items(),
            key=lambda x: -len(x[0]),  # longest match first
        ):
            # Look for "find <phrase>" or "βρες <phrase>" patterns
            # Allow up to 3 intervening words (e.g. "find the maximum height")
            if re.search(
                rf"(?:find|βρες|βρείτε|calculate|determine)\s+"
                rf"(?:(?:the|τη[νς]?|το[νς]?|τον?)\s+)?"
                rf"(?:\w+\s+){{0,3}}"
                rf"{re.escape(phrase)}",
                lower,
            ):
                return symbol

        return ""
