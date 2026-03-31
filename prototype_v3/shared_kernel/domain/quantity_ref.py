"""
Scoped quantity reference — generic solver primitive.

MOVED FROM: prototype_v2/subject_modules/physics/domain/quantity_ref.py
REASON: QuantityRef has zero physics-specific logic. It is a generic
        key/identifier used by both solvers (BFS, symbolic) and all
        subject modules. It belongs in shared_kernel, not in physics.

What it is:
  A scoped reference to any named quantity, with optional phase/body/end_phase
  scoping. Works for physics (vy at phase p1, body 1) or any future subject
  that needs scoped quantities.

  Scope kinds:
    global        → name only              e.g. gravity g
    body_constant → name + body            e.g. mass m of body 1
    state         → name + phase + body    e.g. velocity vy at p0, body 1
    segment       → name + phase + end_phase + body  e.g. displacement dx p0→p1

Import changes (v2 → v3):
  # v2
  from prototype_v2.subject_modules.physics.domain.quantity_ref import QuantityRef
  # v3
  from prototype_v3.shared_kernel.domain.quantity_ref import QuantityRef

Depends on:
  shared_kernel.domain.value_object.ValueObject
  shared_kernel.domain.exceptions.InvariantViolation
"""
