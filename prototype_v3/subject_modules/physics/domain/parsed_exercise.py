"""
physics/domain/parsed_exercise.py

Central data model for the physics exercise pipeline.
Output of the LLM ingestion, input to the BFS solver.

Classes:
  SegmentRegime      — regime tags for one segment (from_phase → to_phase)
  BodyTimeline       — per-body phase structure (phases, events, regimes)
  InteractionSpec    — LLM-extracted cross-body interaction
  RelationSpec       — mapper-produced cross-body equality constraint
  ParsedExercise     — top-level exercise model (Pydantic, used as response_format)

See ARCHITECTURE.md §Core Data Structures for full spec.
"""
