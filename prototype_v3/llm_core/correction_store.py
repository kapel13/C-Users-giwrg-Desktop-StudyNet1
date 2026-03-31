"""
Generic few-shot correction store.

MOVED FROM: prototype_v2/llm_ingestion/engine/correction_store.py
CHANGES: None. Already subject-agnostic in v2.

Purpose:
  Store and retrieve past LLM extraction mistakes as few-shot examples.
  Subject modules call find_relevant_corrections() passing their own
  scenario hints and regime tags. The store is domain-neutral.

Used by:
  subject_modules/physics/ingestion/engine/prompt_builder.py
  (and any future subject's prompt builder)
"""
