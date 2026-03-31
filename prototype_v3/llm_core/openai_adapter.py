"""
Generic OpenAI adapter — subject-agnostic HTTP wrapper.

MOVED FROM: prototype_v2/llm_ingestion/engine/openai_statement_extraction_adapter.py
REASON: The adapter itself has no physics logic. It accepts a prompt string
        and returns a JSON string. The subject module builds the prompt
        and parses the response — the adapter just makes the API call.

Responsibilities:
  - Manage OpenAI client lifecycle (API key, model selection)
  - Accept a pre-built prompt string from the caller
  - Enforce structured output via JSON schema (passed in by caller)
  - Return raw output_text string

What changed (v2 → v3):
  In v2, the adapter imported build_statement_ingestion_prompt() directly
  from physics prompt_builder. In v3, the prompt is built externally
  (by the subject's ingestion layer) and passed in as a string.
  The adapter is decoupled from any prompt logic.

Usage pattern (v3):
  # In subject_modules/physics/ingestion/application/use_cases/
  prompt = build_statement_ingestion_prompt(statement_text, ...)
  adapter = OpenAIAdapter(api_key=..., model=...)
  raw_json = adapter.call(prompt, json_schema=PHYSICS_SCHEMA)
  extraction = parse_statement_extraction_json(raw_json)
"""
