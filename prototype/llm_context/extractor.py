"""Statement context extraction: deterministic stub + real OpenAI-backed path.

This module provides two extractors sharing a common validation layer:

- StubStatementContextExtractor: deterministic keyword-based extractor
  for tests and manual fallback (the original stub, preserved).
- OpenAIStatementContextExtractor: real LLM-backed extractor that sends
  the problem statement to OpenAI and parses the structured JSON response.

Both extractors enforce the same post-extraction validation:
- scenario_id must exist in the current scenario catalog
- goal must be a registry-supported quantity key
- givens values must be numeric
- any violation triggers the canonical fallback result

The OpenAI extractor treats model output as untrusted input and validates
every field deterministically before constructing StatementContext.
"""

from __future__ import annotations

import json
import math
import os
import re
from dataclasses import dataclass

from prototype.llm_context.models import StatementContext
from prototype.llm_context.prompt_templates import (
    build_system_prompt,
    describe_output_schema,
)
from prototype.path_discovery.scenarios import SCENARIO_CATALOG
from prototype.physics_quantities import SUPPORTED_QUANTITY_KEYS
"""
Legacy shadow regex definitions remain below only as frozen historical text.

The effective stub regexes are redefined later next to the stub extractor and
should be the only runtime patterns edited going forward.
# Conservative force-canon support: keep the extractor surface-friendly, but
# accept explicit Fnet_x when a caller uses it in custom statements.
_GIVENS_PATTERN = re.compile(
    r"(?<![a-zA-Z])"
    r"(vy0|vy|vâ‚€|v0|Fapp|F_app|Fnet_x|Fnet|F_net|mu|Î¼|v|a|t|s|h|m|g|f|w|N)"
    r"\s*[=:]\s*"
    r"(-?\d+(?:\.\d+)?)"
    r"(?:\s*(?:m/sÂ²|m/s|kg|N|m|s))?",
)

_GOAL_SYMBOL_PATTERN = re.compile(
    r"(?:find|Î²ÏÎµÏ‚|Î²ÏÎµÎ¯Ï„Îµ|calculate|determine|goal[:\s]+|Î½Î±\s+Î²ÏÎµÎ¸(?:ÎµÎ¯|ÎµÎ¹)|Î½Î±\s+Ï…Ï€Î¿Î»Î¿Î³Î¹ÏƒÏ„(?:ÎµÎ¯|ÎµÎ¹))\s*"
    r"(?:the\s+|Ï„Î·[Î½Ï‚]?\s+|Ï„Î¿[Î½Ï‚]?\s+|Ï„Î¿Î½?\s+)?"
    r"(vy0|vy|v0|vâ‚€|Fapp|Fnet_x|Fnet|mu|Î¼|[vasthmgfwN])\b",
    re.IGNORECASE,
)

# Conservative force-canon support: keep the extractor surface-friendly, but
# accept explicit Fnet_x when a caller uses it in custom statements.
_GIVENS_PATTERN = re.compile(
    r"(?<![a-zA-Z])"
    r"(vy0|vy|vâ‚€|v0|Fapp|F_app|Fnet_x|Fnet|F_net|mu|Î¼|v|a|t|s|h|m|g|f|w|N)"
    r"\s*[=:]\s*"
    r"(-?\d+(?:\.\d+)?)"
    r"(?:\s*(?:m/sÂ²|m/s|kg|N|m|s))?",
)

_GOAL_SYMBOL_PATTERN = re.compile(
    r"(?:find|Î²ÏÎµÏ‚|Î²ÏÎµÎ¯Ï„Îµ|calculate|determine|goal[:\s]+|Î½Î±\s+Î²ÏÎµÎ¸(?:ÎµÎ¯|ÎµÎ¹)|Î½Î±\s+Ï…Ï€Î¿Î»Î¿Î³Î¹ÏƒÏ„(?:ÎµÎ¯|ÎµÎ¹))\s*"
    r"(?:the\s+|Ï„Î·[Î½Ï‚]?\s+|Ï„Î¿[Î½Ï‚]?\s+|Ï„Î¿Î½?\s+)?"
    r"(vy0|vy|v0|vâ‚€|Fapp|Fnet_x|Fnet|mu|Î¼|[vasthmgfwN])\b",
    re.IGNORECASE,
)
"""


# ---------------------------------------------------------------------------
# Quantity symbols accepted by the current registry
# ---------------------------------------------------------------------------

VALID_QUANTITY_KEYS: frozenset[str] = SUPPORTED_QUANTITY_KEYS

VALID_SKILL_CODES: frozenset[str] = frozenset({
    code
    for scenario in SCENARIO_CATALOG.values()
    for code in scenario.allowed_skill_codes
})

EXTRACTION_STATUS_OK = "ok"
EXTRACTION_STATUS_UNSUPPORTED = "unsupported"
EXTRACTION_STATUS_INVALID_MODEL_OUTPUT = "invalid_model_output"
EXTRACTION_STATUS_PROVIDER_FAILURE = "provider_failure"


@dataclass(frozen=True)
class ExtractionOutcome:
    """Extraction result plus a minimal explicit status for integration."""

    context: StatementContext
    status: str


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
        (
            "oblique",
            "projectile",
            "thrown at an angle",
            "launched at an angle",
            "projected at an angle",
            "υπό γωνία",
            "λοξά",
            "λοξή βολή",
        ),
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


def _make_fallback_outcome(reason: str, *, status: str) -> ExtractionOutcome:
    """Return a canonical fallback plus explicit extraction status."""
    return ExtractionOutcome(context=_make_fallback(reason), status=status)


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
    """Return the goal if it is a valid registry-supported quantity key."""
    if isinstance(raw, str) and raw in VALID_QUANTITY_KEYS:
        return raw
    return None


def _validate_givens(raw: object) -> dict[str, float] | None:
    """Return validated givens dict, or None if malformed."""
    if not isinstance(raw, dict):
        return None
    result: dict[str, float] = {}
    for k, v in raw.items():
        if not isinstance(k, str) or k not in VALID_QUANTITY_KEYS:
            return None
        if isinstance(v, bool):
            return None
        try:
            value = float(v)
        except (TypeError, ValueError):
            return None
        if not math.isfinite(value):
            return None
        result[k] = value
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
    if isinstance(raw, bool):
        return None
    try:
        val = float(raw)
        if not math.isfinite(val):
            return None
        return max(0.0, min(1.0, val))
    except (TypeError, ValueError):
        return None


def _validate_notes(raw: object) -> tuple[str, ...]:
    """Return validated notes tuple; defaults to empty on bad input."""
    if not isinstance(raw, (list, tuple)):
        return ()
    return tuple(str(n) for n in raw if isinstance(n, str))


_STARTS_FROM_REST_MARKERS: tuple[str, ...] = (
    "starts from rest",
    "starting from rest",
    "starts at rest",
    "initially at rest",
    "from rest",
    "ξεκινά από την ηρεμία",
    "ξεκινά από ηρεμία",
    "ξεκινάει από την ηρεμία",
    "ξεκινάει από ηρεμία",
    "ξεκινα από την ηρεμία",
    "ξεκινα από ηρεμία",
    "ξεκιναει από την ηρεμία",
    "ξεκιναει από ηρεμία",
)


def _augment_givens_from_statement_phrases(
    statement: str,
    givens: dict[str, float],
    *,
    notes: tuple[str, ...] = (),
) -> tuple[dict[str, float], tuple[str, ...]]:
    """Add conservative inferred givens from strong statement wording."""
    if "v0" in givens:
        return givens, notes

    lower = statement.lower()
    if any(marker in lower for marker in _STARTS_FROM_REST_MARKERS):
        augmented = dict(givens)
        augmented["v0"] = 0.0
        return (
            augmented,
            notes + ("inferred v0=0 from starts-from-rest wording",),
        )

    return givens, notes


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

# Keep the stub extractor intentionally legacy-biased for current teacher-facing
# production/custom-statement behavior. Horizontal simple-1D statements may still
# emit v / v0 / s here; downstream interpretation can map those into the new
# internal vx / vx0 / x kinematics canon without changing the teacher surface.
_SYMBOL_MAP: dict[str, str] = {
    "vy0": "vy0", "vy": "vy",
    "v₀": "v0", "v0": "v0", "v": "v", "a": "a", "t": "t", "s": "s", "h": "h",
    "m": "m", "g": "g", "mu": "mu", "μ": "mu", "Fapp": "Fapp",
    "F_app": "Fapp", "f": "f", "w": "w", "N": "N", "Fnet": "Fnet",
    "F_net": "Fnet", "Fnet_x": "Fnet_x",
}

_GIVENS_PATTERN = re.compile(
    r"(?<![a-zA-Z])"
    r"(vy0|vy|v₀|v0|Fapp|F_app|Fnet|F_net|mu|μ|v|a|t|s|h|m|g|f|w|N)"
    r"\s*[=:]\s*"
    r"(-?\d+(?:\.\d+)?)"
    r"(?:\s*(?:m/s²|m/s|kg|N|m|s))?",
)

# ---------------------------------------------------------------------------
# Goal extraction patterns (stub)
# ---------------------------------------------------------------------------

_GOAL_QUANTITY_WORDS: dict[str, str] = {
    "velocity": "v", "speed": "v", "final velocity": "v",
    "vertical velocity": "vy",
    "acceleration": "a", "displacement": "s", "distance": "s",
    "height": "h", "max height": "h", "maximum height": "h",
    "vertical height": "h", "time": "t", "mass": "m", "friction": "f",
    "coefficient of friction": "mu", "friction coefficient": "mu",
    "applied force": "Fapp", "net force": "Fnet",
    "ταχύτητα": "v", "τελική ταχύτητα": "v", "κατακόρυφη ταχύτητα": "vy", "επιτάχυνση": "a",
    "μετατόπιση": "s", "απόσταση": "s", "ύψος": "h", "μέγιστο ύψος": "h",
    "χρόνο": "t", "χρόνος": "t", "συντελεστή τριβής": "mu",
    "δύναμη": "Fapp",
}

_GOAL_SYMBOL_PATTERN = re.compile(
    r"(?:find|βρες|βρείτε|calculate|determine|goal[:\s]+|να\s+βρεθ(?:εί|ει)|να\s+υπολογιστ(?:εί|ει))\s*"
    r"(?:the\s+|τη[νς]?\s+|το[νς]?\s+|τον?\s+)?"
    r"(vy0|vy|v0|v₀|Fapp|Fnet|mu|μ|[vasthmgfwN])\b",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Stub extractor (preserved original)
# ---------------------------------------------------------------------------

# Keep the effective runtime stub patterns clean and explicit here. This is the
# only pattern pair the stub extractor should rely on for current teacher-side
# custom-statement parsing.
_GIVENS_PATTERN = re.compile(
    r"(?<![a-zA-Z])"
    r"(vy0|vy|v₀|v0|Fapp|F_app|Fnet_x|Fnet|F_net|mu|μ|v|a|t|s|h|m|g|f|w|N)"
    r"\s*[=:]\s*"
    r"(-?\d+(?:\.\d+)?)"
    r"(?:\s*(?:m/s²|m/s|kg|N|m|s))?",
)

_GOAL_SYMBOL_PATTERN = re.compile(
    r"(?:find|βρες|βρείτε|calculate|determine|goal[:\s]+|να\s+βρεθ(?:εί|ει)|να\s+υπολογιστ(?:εί|ει))\s*"
    r"(?:the\s+|τη[νς]?\s+|το[νς]?\s+|τον?\s+)?"
    r"(vy0|vy|v0|v₀|Fapp|Fnet_x|Fnet|mu|μ|[vasthmgfwN])\b",
    re.IGNORECASE,
)

class StubStatementContextExtractor:
    """Deterministic keyword-based extractor for tests and manual fallback.

    This is the original stub extractor, preserved for local testing and
    comparison with the real LLM-backed path.
    """

    def extract_outcome(self, statement: str) -> ExtractionOutcome:
        if not statement or not statement.strip():
            raise ValueError("Statement must be a non-empty string.")

        scenario_id = self._detect_scenario(statement)
        givens = self._extract_givens(statement)
        goal = self._extract_goal(statement)
        givens, notes = _augment_givens_from_statement_phrases(statement, givens)

        if scenario_id is None:
            return _make_fallback_outcome(
                "stub: no scenario detected, using canonical fallback",
                status=EXTRACTION_STATUS_UNSUPPORTED,
            )

        confidence = 0.8 if (givens and goal) else 0.5

        return ExtractionOutcome(
            context=StatementContext(
                scenario_id=scenario_id,
                givens=givens,
                goal=goal,
                notes=notes,
                confidence=confidence,
            ),
            status=EXTRACTION_STATUS_OK,
        )

    def extract(self, statement: str) -> StatementContext:
        return self.extract_outcome(statement).context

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
                rf"(?:find|βρες|βρείτε|calculate|determine|να\s+βρεθ(?:εί|ει)|να\s+υπολογιστ(?:εί|ει))\s+"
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

    def extract_outcome(self, statement: str) -> ExtractionOutcome:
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
            return _make_fallback_outcome(
                "Unsupported current-scope signal(s): "
                + ", ".join(unsupported_signals),
                status=EXTRACTION_STATUS_UNSUPPORTED,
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
            return _make_fallback_outcome(
                f"OpenAI API call failed: {exc}",
                status=EXTRACTION_STATUS_PROVIDER_FAILURE,
            )

        return self._parse_response(response, statement)

    def extract(self, statement: str) -> StatementContext:
        return self.extract_outcome(statement).context

    def _parse_response(self, response: object, statement: str) -> ExtractionOutcome:
        """Parse and validate the OpenAI API response."""
        try:
            content = response.choices[0].message.content
        except (AttributeError, IndexError, TypeError):
            return _make_fallback_outcome(
                "Failed to read response content",
                status=EXTRACTION_STATUS_INVALID_MODEL_OUTPUT,
            )

        if not content:
            return _make_fallback_outcome(
                "Empty response content from model",
                status=EXTRACTION_STATUS_INVALID_MODEL_OUTPUT,
            )

        try:
            data = json.loads(content)
        except (json.JSONDecodeError, TypeError):
            return _make_fallback_outcome(
                "Model returned invalid JSON",
                status=EXTRACTION_STATUS_INVALID_MODEL_OUTPUT,
            )

        if not isinstance(data, dict):
            return _make_fallback_outcome(
                "Model returned non-object JSON",
                status=EXTRACTION_STATUS_INVALID_MODEL_OUTPUT,
            )

        # --- Validate each field deterministically ---

        scenario_id = _validate_scenario_id(data.get("scenario_id", ""))
        if scenario_id is None:
            return _make_fallback_outcome(
                f"Invalid scenario_id from model: {data.get('scenario_id', '')!r}",
                status=EXTRACTION_STATUS_INVALID_MODEL_OUTPUT,
            )

        goal = _validate_goal(data.get("goal", ""))
        if goal is None:
            return _make_fallback_outcome(
                f"Invalid goal from model: {data.get('goal', '')!r}",
                status=EXTRACTION_STATUS_INVALID_MODEL_OUTPUT,
            )

        givens = _validate_givens(data.get("givens", {}))
        if givens is None:
            return _make_fallback_outcome(
                f"Malformed givens from model: {data.get('givens')!r}",
                status=EXTRACTION_STATUS_INVALID_MODEL_OUTPUT,
            )

        allowed_skill_codes = _validate_allowed_skill_codes(
            data.get("allowed_skill_codes", [])
        )
        if allowed_skill_codes is None:
            return _make_fallback_outcome(
                f"Invalid allowed_skill_codes from model: {data.get('allowed_skill_codes')!r}",
                status=EXTRACTION_STATUS_INVALID_MODEL_OUTPUT,
            )
        notes = _validate_notes(data.get("notes", []))
        raw_confidence = data.get("confidence")
        confidence = _validate_confidence(raw_confidence)
        if raw_confidence is not None and confidence is None:
            return _make_fallback_outcome(
                f"Invalid confidence from model: {raw_confidence!r}",
                status=EXTRACTION_STATUS_INVALID_MODEL_OUTPUT,
            )
        givens, notes = _augment_givens_from_statement_phrases(
            statement,
            givens,
            notes=notes,
        )

        return ExtractionOutcome(
            context=StatementContext(
                scenario_id=scenario_id,
                givens=givens,
                goal=goal,
                allowed_skill_codes=allowed_skill_codes,
                notes=notes,
                confidence=confidence,
            ),
            status=EXTRACTION_STATUS_OK,
        )
