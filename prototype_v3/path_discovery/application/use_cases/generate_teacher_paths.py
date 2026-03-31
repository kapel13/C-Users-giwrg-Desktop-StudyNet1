"""
Main use case: generate teacher solution paths for an exercise.

STATUS: Logic unchanged from prototype_v2. Import fixes only.
SOURCE: prototype_v2/path_discovery/application/use_cases/generate_teacher_paths.py

Responsibilities:
  1. Validate inputs (max_paths, max_depth, exercise, preparation status)
  2. Load rules from subject module:
       physics → rules_for_scenario(scenario_id) or all_physics_rules()
       (future math → math_rules_for_topic())
  3. Add encounter/relation rules if exercise has multi-body relations
  4. Call discover_paths() from engines/numerical_bfs/
  5. Wrap result in TeacherPathGenerationResult with outcome code

Outcome codes:
  READY    → paths found, preparation was clean
  WEAK     → paths found but preparation was weak or result was capped
  FALLBACK → paths found from fallback preparation
  GUARDED  → no paths, or blocked by validation

Import changes (v2 → v3):
  from prototype_v3.path_discovery.engines.numerical_bfs.discovery_engine import discover_paths
  (was: from prototype_v2.path_discovery.engine.discovery_engine import discover_paths)
"""
