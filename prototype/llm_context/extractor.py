"""Statement context extraction: deterministic stub + real OpenAI-backed path.

This module provides two extractors sharing a common validation layer:

- StubStatementContextExtractor: deterministic keyword-based extractor
  for tests and manual fallback (the original stub, preserved).
- OpenAIStatementContextExtractor: real LLM-backed extractor that sends
  the problem statement to OpenAI and parses the structured JSON response.

Both extractors enforce the same post-extraction validation:
- scenario_id must exist in the current scenario catalog
- goal must be a canonical quantity key
- givens values must be numeric
- any violation triggers the canonical fallback result

The OpenAI extractor treats model output as untrusted input and validates
every field deterministically before constructing StatementContext.
"""

from __future__ import annotations

import json
import os
import re

from prototype.llm_context.models import StatementContext
from prototype.llm_context.prompt_templates import (
    build_system_prompt,
    describe_output_schema,
)
from prototype.path_discovery.scenarios import SCENARIO_CATALOG


# ---------------------------------------------------------------------------
# Canonical quantity keys used by the current prototype
# ---------------------------------------------------------------------------

VALID_QUANTITY_KEYS: frozenset[str] = frozenset({
    "v0", "v", "a", "t", "s", "m", "g", "mu",
    "Fapp", "f", "w", "N", "Fnet",
})

VALID_SKILL_CODES: frozenset[str] = frozenset({
    code
    for scenario in SCENARIO_CATALOG.values()
    for code in scenario.allowed_skill_codes
})


# ---------------------------------------------------------------------------
# Deterministic unsupported-scope guard for clearly out-of-domain statements
# ---------------------------------------------------------------------------

_UNSUPPORTED_SCOPE_SIGNAL_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "pendulum",
        ("pendulum", "swing", "lowest point", "ekkremes", "εκκρεμές"),
    ),
    (
        "oblique_projectile",
        ("oblique", "projectile", "angle", "γωνία", "λοξά", "λοξή βολή"),
    ),
    (
        "circular_motion",
        ("circular motion", "κυκλική τροχιά", "centripetal", "κεντρομόλος"),
    ),
)


# ---------------------------------------------------------------------------
# Canonical fallback result
# ---------------------------------------------------------------------------

def _make_fallback(reason: str) -> StatementContext:
    """Return the canonical fallback result with the given reason."""
    return StatementContext(
        scenario_id="",
        givens={},
        goal="",
        allowed_skill_codes=(),
        confidence=0.0,
        notes=(reason,),
    )


def _detect_unsupported_scope_signals(statement: str) -> tuple[str, ...]:
    """Return a tuple of matched out-of-scope signal group names."""
    lower = statement.lower()
    matches: list[str] = []
    for signal_name, keywords in _UNSUPPORTED_SCOPE_SIGNAL_GROUPS:
        if any(keyword.lower() in lower for keyword in keywords):
            matches.append(signal_name)

    # Multi-phase / checkpoint-style wording should stay out of scope until
    # explicit checkpoint-aware modeling exists. Keep the guard narrow so it
    # does not catch ordinary rough-surface + motion follow-up cases.
    if any(
        phrase in lower
        for phrase in (
            "δεύτερο τμήμα",
            "second segment",
            "second phase",
            "μετά σε λείο",
            "then on a smooth surface",
        )
    ):
        matches.append("multi_phase_motion")

    return tuple(matches)


# ---------------------------------------------------------------------------
# Shared validation helpers
# ---------------------------------------------------------------------------

def _validate_scenario_id(raw: str) -> str | None:
    """Return the scenario_id if it exists in the catalog, else None."""
    if isinstance(raw, str) and raw in SCENARIO_CATALOG:
        return raw
    return None


def _validate_goal(raw: str) -> str | None:
    """Return the goal if it is a valid canonical quantity key, else None."""
    if isinstance(raw, str) and raw in VALID_QUANTITY_KEYS:
        return raw
    return None


def _validate_givens(raw: object) -> dict[str, float] | None:
    """Return validated givens dict, or None if malformed."""
    if not isinstance(raw, dict):
        return None
    result: dict[str, float] = {}
    for k, v in raw.items():
        if not isinstance(k, str):
            return None
        try:
            result[k] = float(v)
        except (TypeError, ValueError):
            return None
    return result


def _validate_allowed_skill_codes(raw: object) -> tuple[str, ...] | None:
    """Return validated skill codes tuple, or None if malformed/unknown."""
    if raw is None:
        return ()
    if not isinstance(raw, (list, tuple)):
        return None
    codes: list[str] = []
    for item in raw:
        if not isinstance(item, str) or item not in VALID_SKILL_CODES:
            return None
        codes.append(item)
    return tuple(codes)


def _validate_confidence(raw: object) -> float | None:
    """Return clamped confidence float, or None on bad input."""
    if raw is None:
        return None
    try:
        val = float(raw)
        return max(0.0, min(1.0, val))
    except (TypeError, ValueError):
        return None


def _validate_notes(raw: object) -> tuple[str, ...]:
    """Return validated notes tuple; defaults to empty on bad input."""
    if not isinstance(raw, (list, tuple)):
        return ()
    return tuple(str(n) for n in raw if isinstance(n, str))


# ---------------------------------------------------------------------------
# Keyword sets for stub scenario detection (preserved from original)
# ---------------------------------------------------------------------------

_HORIZONTAL_FRICTION_KEYWORDS = (
    "friction", "rough", "horizontal surface", "coefficient of friction",
    "rough surface",
    "τριβή", "τραχεία", "οριζόντια επιφάνεια", "συντελεστή τριβής",
    "τραχεία επιφάνεια",
)

_FRICTION_SYMBOL_PATTERN = re.compile(
    r"(?<![a-zA-Zα-ωά-ώ])(?:mu|μ)\s*[=:]", re.IGNORECASE,
)

_VERTICAL_THROW_KEYWORDS = (
    "vertical throw", "maximum height", "max height", "thrown vertically",
    "thrown upward", "thrown upwards", "vertically upward",
    "vertically upwards", "reaches its highest point",
    "κατακόρυφη βολή", "μέγιστο ύψος",
)

# ---------------------------------------------------------------------------
# Givens extraction patterns (stub)
# ---------------------------------------------------------------------------

_SYMBOL_MAP: dict[str, str] = {
    "v₀": "v0", "v0": "v0", "v": "v", "a": "a", "t": "t", "s": "s",
    "m": "m", "g": "g", "mu": "mu", "μ": "mu", "Fapp": "Fapp",
    "F_app": "Fapp", "f": "f", "w": "w", "N": "N", "Fnet": "Fnet",
    "F_net": "Fnet",
}

_GIVENS_PATTERN = re.compile(
    r"(?<![a-zA-Z])"
    r"(v₀|v0|Fapp|F_app|Fnet|F_net|mu|μ|v|a|t|s|m|g|f|w|N)"
    r"\s*[=:]\s*"
    r"(-?\d+(?:\.\d+)?)"
    r"(?:\s*(?:m/s²|m/s|kg|N|m|s))?",
)

# ---------------------------------------------------------------------------
# Goal extraction patterns (stub)
# ---------------------------------------------------------------------------

_GOAL_QUANTITY_WORDS: dict[str, str] = {
    "velocity": "v", "speed": "v", "final velocity": "v",
    "acceleration": "a", "displacement": "s", "distance": "s",
    "height": "s", "time": "t", "mass": "m", "friction": "f",
    "coefficient of friction": "mu", "friction coefficient": "mu",
    "applied force": "Fapp", "net force": "Fnet",
    "ταχύτητα": "v", "τελική ταχύτητα": "v", "επιτάχυνση": "a",
    "μετατόπιση": "s", "απόσταση": "s", "ύψος": "s",
    "χρόνο": "t", "χρόνος": "t", "συντελεστή τριβής": "mu",
    "δύναμη": "Fapp",
}

_GOAL_SYMBOL_PATTERN = re.compile(
    r"(?:find|βρες|βρείτε|calculate|determine|goal[:\s]+)\s*"
    r"(?:the\s+|τη[νς]?\s+|το[νς]?\s+|τον?\s+)?"
    r"(v0|v₀|Fapp|Fnet|mu|μ|[vastmgfwN])\b",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Stub extractor (preserved original)
# ---------------------------------------------------------------------------

class StubStatementContextExtractor:
    """Deterministic keyword-based extractor for tests and manual fallback.

    This is the original stub extractor, preserved for local testing and
    comparison with the real LLM-backed path.
    """

    def extract(self, statement: str) -> StatementContext:
        if not statement or not statement.strip():
            raise ValueError("Statement must be a non-empty string.")

        scenario_id = self._detect_scenario(statement)
        givens = self._extract_givens(statement)
        goal = self._extract_goal(statement)

        if scenario_id is None:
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

    def _detect_scenario(self, statement: str) -> str | None:
        lower = statement.lower()
        for kw in _HORIZONTAL_FRICTION_KEYWORDS:
            if kw.lower() in lower:
                return "horizontal_rough_surface"
        if _FRICTION_SYMBOL_PATTERN.search(statement):
            return "horizontal_rough_surface"
        for kw in _VERTICAL_THROW_KEYWORDS:
            if kw.lower() in lower:
                return "vertical_throw_to_top"
        if self._looks_like_kinematics(statement):
            return "kinematics_1d_const_accel"
        return None

    def _looks_like_kinematics(self, statement: str) -> bool:
        lower = statement.lower()
        kinematic_hints = (
            "acceleration", "velocity", "displacement",
            "v0=", "v₀=", "a=", "t=",
            "επιτάχυνση", "ταχύτητα", "μετατόπιση",
            "ομαλά επιταχυνόμενη", "σταματά",
        )
        return any(hint in lower for hint in kinematic_hints)

    def _extract_givens(self, statement: str) -> dict[str, float]:
        givens: dict[str, float] = {}
        for match in _GIVENS_PATTERN.finditer(statement):
            surface_sym = match.group(1)
            value = float(match.group(2))
            canonical = _SYMBOL_MAP.get(surface_sym, surface_sym)
            givens[canonical] = value
        return givens

    def _extract_goal(self, statement: str) -> str:
        m = _GOAL_SYMBOL_PATTERN.search(statement)
        if m:
            sym = m.group(1)
            return _SYMBOL_MAP.get(sym, sym)
        lower = statement.lower()
        for phrase, symbol in sorted(
            _GOAL_QUANTITY_WORDS.items(), key=lambda x: -len(x[0]),
        ):
            if re.search(
                rf"(?:find|βρες|βρείτε|calculate|determine)\s+"
                rf"(?:(?:the|τη[νς]?|το[νς]?|τον?)\s+)?"
                rf"(?:\w+\s+){{0,3}}"
                rf"{re.escape(phrase)}",
                lower,
            ):
                return symbol
        return ""


# Backward-compatible alias: the original class name still works
StatementContextExtractor = StubStatementContextExtractor


# ---------------------------------------------------------------------------
# OpenAI-backed extractor
# ---------------------------------------------------------------------------

class OpenAIStatementContextExtractor:
    """Real LLM-backed extractor using the OpenAI API.

    Sends the problem statement to an OpenAI model with structured output
    instructions, parses the JSON response, and validates every field
    deterministically before constructing a StatementContext.

    Construction fails immediately if OPENAI_API_KEY is not set.

    Usage::

        extractor = OpenAIStatementContextExtractor()
        ctx = extractor.extract("A car starts from rest ...")
    """

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str | None = None,
        client: object | None = None,
    ) -> None:
        """Initialize the OpenAI extractor.

        Args:
            api_key: OpenAI API key. Falls back to OPENAI_API_KEY env var.
            model: Model name. Falls back to OPENAI_MODEL env var, then
                   defaults to "gpt-4o-mini".
            client: Optional pre-constructed OpenAI client (for testing).
                    If provided, api_key is not required.
        """
        if client is not None:
            self._client = client
        else:
            resolved_key = api_key or os.environ.get("OPENAI_API_KEY", "")
            if not resolved_key:
                raise ValueError(
                    "OpenAI API key is required. Set OPENAI_API_KEY environment "
                    "variable or pass api_key to the constructor."
                )
            try:
                from openai import OpenAI
            except ImportError as exc:
                raise ImportError(
                    "The 'openai' package is required for OpenAIStatementContextExtractor. "
                    "Install it with: pip install openai"
                ) from exc
            self._client = OpenAI(api_key=resolved_key)

        self._model = model or os.environ.get("OPENAI_MODEL", "gpt-4o-mini")

    def extract(self, statement: str) -> StatementContext:
        """Extract structured context from a problem statement via OpenAI.

        Args:
            statement: Natural-language physics problem text.

        Returns:
            StatementContext with validated fields, or the canonical fallback
            if the model output is invalid.

        Raises:
            ValueError: If the statement is empty or whitespace-only.
        """
        if not statement or not statement.strip():
            raise ValueError("Statement must be a non-empty string.")

        unsupported_signals = _detect_unsupported_scope_signals(statement)
        if unsupported_signals:
            return _make_fallback(
                "Unsupported current-scope signal(s): "
                + ", ".join(unsupported_signals)
            )

        system_prompt = build_system_prompt() + "\n\n" + describe_output_schema()

        try:
            response = self._client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": statement},
                ],
                temperature=0.0,
                response_format={"type": "json_object"},
            )
        except Exception as exc:
            return _make_fallback(f"OpenAI API call failed: {exc}")

        return self._parse_response(response)

    def _parse_response(self, response: object) -> StatementContext:
        """Parse and validate the OpenAI API response."""
        try:
            content = response.choices[0].message.content
        except (AttributeError, IndexError, TypeError):
            return _make_fallback("Failed to read response content")

        if not content:
            return _make_fallback("Empty response content from model")

        try:
            data = json.loads(content)
        except (json.JSONDecodeError, TypeError):
            return _make_fallback("Model returned invalid JSON")

        if not isinstance(data, dict):
            return _make_fallback("Model returned non-object JSON")

        # --- Validate each field deterministically ---

        scenario_id = _validate_scenario_id(data.get("scenario_id", ""))
        if scenario_id is None:
            return _make_fallback(
                f"Invalid scenario_id from model: {data.get('scenario_id', '')!r}"
            )

        goal = _validate_goal(data.get("goal", ""))
        if goal is None:
            return _make_fallback(
                f"Invalid goal from model: {data.get('goal', '')!r}"
            )

        givens = _validate_givens(data.get("givens", {}))
        if givens is None:
            return _make_fallback(
                f"Malformed givens from model: {data.get('givens')!r}"
            )

        allowed_skill_codes = _validate_allowed_skill_codes(
            data.get("allowed_skill_codes", [])
        )
        if allowed_skill_codes is None:
            return _make_fallback(
                f"Invalid allowed_skill_codes from model: {data.get('allowed_skill_codes')!r}"
            )
        notes = _validate_notes(data.get("notes", []))
        confidence = _validate_confidence(data.get("confidence"))

        return StatementContext(
            scenario_id=scenario_id,
            givens=givens,
            goal=goal,
            allowed_skill_codes=allowed_skill_codes,
            notes=notes,
            confidence=confidence,
        )
