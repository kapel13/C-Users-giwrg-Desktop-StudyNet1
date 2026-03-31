"""
llm_core — Subject-agnostic LLM infrastructure.

NEW MODULE in v3. Extracted from prototype_v2/llm_ingestion/.

Contains ONLY the parts of llm_ingestion that are truly generic —
i.e., they have no knowledge of physics, math, or any other subject.

Files:
  openai_adapter.py    Generic OpenAI API wrapper.
                       Accepts a pre-built prompt string, returns raw JSON.
                       No domain knowledge whatsoever.

  correction_store.py  Generic few-shot correction mechanism.
                       Stores and retrieves past extraction mistakes.
                       Subject modules configure it with their own
                       scenario/tag hints.

What is NOT here (moved to subject modules):
  prompt_builder.py        → subject_modules/physics/ingestion/engine/
  response_parser.py       → subject_modules/physics/ingestion/engine/
  regime_rule_registry.py  → subject_modules/physics/ingestion/engine/
  scoped_quantity_builder.py → subject_modules/physics/ingestion/engine/
  mappers.py               → subject_modules/physics/ingestion/engine/
  application/use_cases/   → subject_modules/physics/ingestion/application/

Design principle:
  llm_core knows HOW to call an LLM.
  Subject modules know WHAT to ask and how to interpret the answer.
"""
