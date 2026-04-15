"""
physics/ingestion/engine/response_parser.py

MOVED FROM: prototype_v2/llm_ingestion/engine/response_parser.py
CHANGES:
  - Import fixes (llm_core, shared_kernel paths).
  - Parses into ParsedExercise (not v2 StatementExtraction).
  - ParsedExercise now includes newton_third_law_pairs field — parser passes
    through the LLM-emitted list without transformation.
  - RelationSpec kinds expanded: same_ax and same_as are LLM-emitted directly
    (not derived from InteractionSpec by the mapper); parser accepts them.
  - No scenario_id field in schema.

With structured outputs (response_format=ParsedExercise), this is mostly
deserialization. Pydantic validation in ParsedExercise.validate_structure()
catches structural errors (invalid phase references, missing force indices, etc.).

Cross-body fields handled:
  - interactions: list[InteractionSpec]          — positional/temporal encounters
  - relations: list[RelationSpec]                — same_x/y/dt populated by mapper;
                                                   same_ax/same_as populated by LLM
  - newton_third_law_pairs: list[NewtonThirdLawPair] — action/reaction pairs, pass-through

The mappers.py step runs AFTER response_parser.py and converts InteractionSpec →
RelationSpec (same_x, same_y, same_dt). By the time the ParsedExercise reaches
the solver, relations is fully populated and interactions is no longer read.
"""
