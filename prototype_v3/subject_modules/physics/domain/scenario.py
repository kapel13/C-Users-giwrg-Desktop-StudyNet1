"""
physics/domain/scenario.py

STATUS: STRIPPED in prototype_v3 (organizational only — NOT in solve path).

`ScenarioDef` is reduced from v2's behaviour-driving role to a teacher-UI /
curriculum-tool data record. It plays no role in path discovery, rule
gating, or LLM ingestion. Per ARCHITECTURE.md §"`scenario.py` — ScenarioDef
(organizational only)" and §RQ-14:

What is REMOVED from v2's ScenarioDef:
  - `allowed_rule_families` field — derived at runtime per-segment via
    resolve_segment_rule_families() (regime_rule_registry.py); not stored.
  - `PhaseIndex` class — phases are plain strings in v3 (semantic
    naming like "launch_0", "apex_1"). v2's PhaseIndex enforced "p"
    prefix, blocking semantic names.
  - `ScenarioDef.body_count_validator` — derived from body_timelines
    in ParsedExercise.

What is KEPT for teacher tooling:
  - SCENARIOS dict (organizational only, not consulted at solve time)
  - resolve_scenario(id) helper

Shape (v3):
  @dataclass(frozen=True)
  class ScenarioDef:
      id: str
      label: str
      phases: tuple[str, ...]               # plain strings, semantic names
      body_count: int
      phase_events: dict[str, str]
      segment_regimes: dict[tuple[str, str], list[str]]

CI guard (test_import_graph.py Guard 3) forbids any teacher-side hot-path
module from importing this file — `scenario.py` is on the FORBIDDEN list
to prevent the v2 registry-coupling pattern from regressing.

Import changes (v2 → v3):
  RuleVariant  ← shared_kernel.domain.rule_variant
  QuantityRef  ← shared_kernel.domain.quantity_ref
  (PhaseIndex no longer exists)
"""
