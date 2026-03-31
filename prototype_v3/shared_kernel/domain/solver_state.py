"""
Generic solver state container.

MOVED FROM: prototype_v2/subject_modules/physics/domain/state.py
RENAMED:    State → SolverState
REASON: State is just a frozen dict[QuantityRef, float] used by the BFS
        engine to track known quantities during search. It has no physics
        logic. Moving it here makes the BFS engine fully subject-agnostic.

What it is:
  A frozen dataclass wrapping a dict of known quantities (QuantityRef → float).
  The BFS engine starts with the exercise givens as initial SolverState,
  then expands it by applying RuleVariants until the goal QuantityRef is known.

  Methods:
    has(ref)         → bool    check if quantity is known
    has_all(refs)    → bool    check multiple quantities
    get(ref)         → float   retrieve a value
    with_quantity()  → SolverState  immutable update (returns new instance)
    signature()      → str     stable string for cycle detection

Import changes (v2 → v3):
  # v2
  from prototype_v2.subject_modules.physics.domain.state import State
  # v3
  from prototype_v3.shared_kernel.domain.solver_state import SolverState

Depends on:
  shared_kernel.domain.quantity_ref.QuantityRef
"""
