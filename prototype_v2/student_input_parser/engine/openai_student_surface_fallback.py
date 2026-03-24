"""Optional OpenAI-backed fallback for unrecognized student lines."""

from __future__ import annotations

from dataclasses import dataclass
import os

from prototype_v2.shared_kernel.contracts.exercise_context import ExerciseContext
from prototype_v2.shared_kernel.contracts.student_step import StudentStep
from prototype_v2.student_input_parser.application.dto import RecognizedSurface
from prototype_v2.student_input_parser.engine.skill_recognizer import recognize_skill
from prototype_v2.student_input_parser.engine.step_splitter import normalize_step_text
from prototype_v2.student_input_parser.engine.symbolic_recognizer import (
    recognize_symbolic_skill,
)

_DEFAULT_MODEL = "gpt-5-mini"
_API_KEY_ENV = "OPENAI_STUDENT_FALLBACK_API_KEY"
_MODEL_ENV = "OPENAI_STUDENT_FALLBACK_MODEL"
_SCHEMA_NAME = "student_surface_fallback"
_TEXT_FORMAT = {
    "format": {
        "type": "json_schema",
        "name": _SCHEMA_NAME,
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "recognized": {"type": "boolean"},
                "surface_text": {"type": "string"},
            },
            "required": ["recognized", "surface_text"],
            "additionalProperties": False,
        },
    }
}


class StudentSurfaceFallbackError(RuntimeError):
    """Raised when the optional student fallback provider fails."""


@dataclass(frozen=True)
class FallbackRecognizedSurface:
    """One student surface recovered via the optional LLM fallback."""

    recognition: RecognizedSurface
    interpreted_text: str


def _build_fallback_prompt(
    step_text: str,
    context: ExerciseContext,
    *,
    allow_scalar_vertical_aliases: bool,
) -> str:
    scalar_vertical_rule = (
        "- Scalar vertical aliases like v, v0, and gt are allowed in this context when they clearly refer "
        "to vertical motion.\n"
        if allow_scalar_vertical_aliases
        else "- Avoid scalar vertical aliases like v and v0 unless they are already parser-safe for this scenario.\n"
    )
    return (
        "Rewrite one student physics line into a parser-friendly equivalent only when the rewrite is high-confidence.\n"
        "Return JSON only.\n\n"
        "Required JSON shape:\n"
        '{\n'
        '  "recognized": false,\n'
        '  "surface_text": ""\n'
        '}\n\n'
        "Rules:\n"
        f"- Current scenario_id: {context.scenario_id}.\n"
        f"- body_count: {context.body_count}.\n"
        f"- phase_count: {context.phase_count}.\n"
        "- Rewrite only one line into one equivalent equation.\n"
        "- Do not invent new givens, checkpoints, or extra steps.\n"
        "- Do not solve the problem numerically.\n"
        "- Use parser-friendly symbols such as dx, dy, dt, vx0, vy0, ax, ay, theta, and g when appropriate.\n"
        "- For 1D constant-acceleration lines, prefer dx/vx0/ax over x/v0/a when they mean the same thing.\n"
        f"{scalar_vertical_rule}"
        "- If the line is not safely rewritable into a parser-supported equivalent, set recognized=false and leave surface_text empty.\n\n"
        "Examples:\n"
        '- Input: "x = v0*t + 0.5*a*t^2" in kinematics_1d_const_accel\n'
        '  Output: {"recognized":true,"surface_text":"dx = vx0*t + 0.5*ax*t^2"}\n'
        '- Input: "foo = bar"\n'
        '  Output: {"recognized":false,"surface_text":""}\n\n'
        f"Student line:\n{step_text.strip()}"
    )


class OpenAIStudentSurfaceFallbackAdapter:
    """Live OpenAI adapter for student-line fallback rewriting."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str | None = None,
        client: object | None = None,
    ) -> None:
        if client is not None:
            self._client = client
        else:
            resolved_key = api_key or os.environ.get(_API_KEY_ENV, "")
            if not resolved_key:
                raise ValueError(
                    f"Student fallback API key is required. Set {_API_KEY_ENV} or pass api_key."
                )
            try:
                from openai import OpenAI
            except ImportError as exc:
                raise ImportError(
                    "The 'openai' package is required for student fallback recognition."
                ) from exc
            self._client = OpenAI(api_key=resolved_key)

        self._model = model or os.environ.get(_MODEL_ENV, _DEFAULT_MODEL)

    def suggest_surface(
        self,
        step_text: str,
        context: ExerciseContext,
        *,
        allow_scalar_vertical_aliases: bool,
    ) -> str:
        """Return one parser-friendly student surface suggestion, or an empty string."""

        if not step_text or not step_text.strip():
            raise ValueError("step_text must be non-empty.")

        try:
            response = self._client.responses.create(
                model=self._model,
                input=_build_fallback_prompt(
                    step_text,
                    context,
                    allow_scalar_vertical_aliases=allow_scalar_vertical_aliases,
                ),
                store=False,
                text=_TEXT_FORMAT,
            )
            output_text = getattr(response, "output_text", "")
            if not output_text or not str(output_text).strip():
                raise StudentSurfaceFallbackError(
                    "OpenAI student fallback returned empty output_text."
                )
            import json

            payload = json.loads(str(output_text))
        except StudentSurfaceFallbackError:
            raise
        except Exception as exc:
            raise StudentSurfaceFallbackError(
                "Student fallback provider request failed."
            ) from exc
        if not payload.get("recognized"):
            return ""
        surface_text = str(payload.get("surface_text", "")).strip()
        return surface_text


def get_live_student_surface_fallback_adapter(
    *,
    enabled: bool = False,
) -> OpenAIStudentSurfaceFallbackAdapter | None:
    """Return a live fallback adapter only when the dedicated student key exists."""

    if not enabled:
        return None
    api_key = os.environ.get(_API_KEY_ENV, "")
    if not api_key:
        return None
    return OpenAIStudentSurfaceFallbackAdapter(api_key=api_key)


def recognize_llm_fallback_skill(
    step: StudentStep,
    context: ExerciseContext,
    *,
    allow_scalar_vertical_aliases: bool,
    adapter: OpenAIStudentSurfaceFallbackAdapter | None,
) -> FallbackRecognizedSurface | None:
    """Try one optional LLM rewrite, then reuse the normal parser pipeline."""

    if adapter is None:
        return None

    suggested_text = adapter.suggest_surface(
        step.raw_text,
        context,
        allow_scalar_vertical_aliases=allow_scalar_vertical_aliases,
    )
    if not suggested_text:
        return None

    synthetic_step = StudentStep(
        index=step.index,
        raw_text=suggested_text,
        normalized_text=normalize_step_text(suggested_text),
    )
    recognition = recognize_skill(
        synthetic_step,
        context,
        allow_scalar_vertical_aliases=allow_scalar_vertical_aliases,
    )
    if recognition is None:
        recognition = recognize_symbolic_skill(
            synthetic_step,
            context,
            allow_scalar_vertical_aliases=allow_scalar_vertical_aliases,
        )
    if recognition is None:
        return None

    return FallbackRecognizedSurface(
        recognition=recognition,
        interpreted_text=synthetic_step.normalized_text,
    )
