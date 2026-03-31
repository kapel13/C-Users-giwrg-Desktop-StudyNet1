"""
Generic rule variant — the atomic unit of solver knowledge.

MOVED FROM: prototype_v2/subject_modules/physics/domain/rule_models.py
REASON: RuleVariant contains no physics logic whatsoever. It is a dataclass
        describing a deterministic computation rule: given some inputs,
        produce one output. This is the interface between subject domain
        knowledge and the solvers (BFS, symbolic).

What it is:
  A frozen dataclass representing one deterministic scoped rule:
    id           — unique identifier
    family       — rule group (used by engine for filtering)
    needs        — tuple[QuantityRef, ...] inputs required
    produces     — QuantityRef output produced
    compute_fn   — Callable that runs the actual computation
    formula_text — human-readable formula string (for display)
    input_names  — optional explicit parameter names for compute_fn

  Subject modules (physics, math, ...) produce tuples of RuleVariant.
  Solvers (numerical_bfs, symbolic) consume tuples of RuleVariant.
  Neither knows about the other — they communicate only via this contract.

Import changes (v2 → v3):
  # v2 (discovery_engine imported from physics!)
  from prototype_v2.subject_modules.physics.domain.skill_rules import RuleVariant
  # v3 (discovery_engine imports from shared_kernel)
  from prototype_v3.shared_kernel.domain.rule_variant import RuleVariant

Depends on:
  shared_kernel.domain.quantity_ref.QuantityRef
"""
