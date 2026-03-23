"""OpenAI-backed adapter for teacher statement extraction payloads."""

from __future__ import annotations

import os

from prototype_v2.llm_ingestion.engine.prompt_builder import (
    build_statement_ingestion_prompt,
)

_DEFAULT_MODEL = "gpt-5-mini"
_SCHEMA_NAME = "teacher_statement_extraction"
_TEXT_FORMAT = {
    "format": {
        "type": "json_schema",
        "name": _SCHEMA_NAME,
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "scenario_id": {"type": "string"},
                "body_count": {"type": "integer"},
                "phase_count": {"type": "integer"},
                "givens": {
                    "type": "array",
                    "items": {
                        "anyOf": [
                            {"type": "string"},
                            {
                                "type": "object",
                                "properties": {
                                    "symbol": {"type": "string", "minLength": 1},
                                    "value": {"type": ["number", "null"]},
                                    "unit": {"type": "string"},
                                },
                                "required": ["symbol", "value", "unit"],
                                "additionalProperties": False,
                            },
                        ]
                    },
                },
                "goal": {"type": "string"},
            },
            "required": [
                "scenario_id",
                "body_count",
                "phase_count",
                "givens",
                "goal",
            ],
            "additionalProperties": False,
        },
    }
}


class OpenAIStatementExtractionAdapter:
    """Live OpenAI adapter that returns extraction JSON for teacher statements."""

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
            resolved_key = api_key or os.environ.get("OPENAI_API_KEY", "")
            if not resolved_key:
                raise ValueError(
                    "OpenAI API key is required. Set OPENAI_API_KEY or pass api_key."
                )
            try:
                from openai import OpenAI
            except ImportError as exc:
                raise ImportError(
                    "The 'openai' package is required for live teacher statement extraction."
                ) from exc
            self._client = OpenAI(api_key=resolved_key)

        self._model = model or os.environ.get("OPENAI_MODEL", _DEFAULT_MODEL)

    def extract_payload(self, statement_text: str) -> str:
        """Return one strict JSON payload for downstream teacher ingestion."""
        return self.extract_payload_with_options(
            statement_text,
            restrict_to_registered_scenarios=True,
        )

    def extract_payload_with_options(
        self,
        statement_text: str,
        *,
        restrict_to_registered_scenarios: bool,
    ) -> str:
        """Return one strict JSON payload with configurable scenario guidance."""

        if not statement_text or not statement_text.strip():
            raise ValueError("statement_text must be non-empty.")

        response = self._client.responses.create(
            model=self._model,
            input=build_statement_ingestion_prompt(
                statement_text,
                restrict_to_registered_scenarios=restrict_to_registered_scenarios,
            ),
            store=False,
            text=_TEXT_FORMAT,
        )
        output_text = getattr(response, "output_text", "")
        if not output_text or not str(output_text).strip():
            raise ValueError("OpenAI statement extraction returned empty output_text.")
        return str(output_text)
