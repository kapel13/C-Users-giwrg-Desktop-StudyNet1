"""
One scoped rule application — a single step in a teacher solution path.

STATUS: Logic unchanged. Import fix only.
SOURCE: prototype_v2/path_discovery/domain/path_step.py

Import change (v2 → v3):
  # v2 — PathStep knew about physics
  from prototype_v2.subject_modules.physics.domain.quantity_ref import QuantityRef
  # v3 — PathStep uses generic shared_kernel primitive
  from prototype_v3.shared_kernel.domain.quantity_ref import QuantityRef

Contains:
  PathStep(variant_id, family, produced: QuantityRef, produced_value, formula_text)
"""
