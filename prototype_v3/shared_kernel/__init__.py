"""
shared_kernel — Cross-cutting contracts and generic solver primitives.

All modules in prototype_v3 may depend on shared_kernel.
shared_kernel must NOT depend on any subject module.

v2 → v3 changes:
  domain/ gains 3 new files moved from subject_modules/physics/domain/:
    - rule_variant.py  (was rule_models.py)
    - quantity_ref.py  (same name, new location)
    - solver_state.py  (was state.py, class renamed State → SolverState)
"""
