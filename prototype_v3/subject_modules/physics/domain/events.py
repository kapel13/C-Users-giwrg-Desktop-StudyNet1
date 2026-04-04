"""
physics/domain/events.py

PhysicsEvent enum and event_constraints().

PhysicsEvent values: APEX, GROUND_IMPACT, SAME_LEVEL, HORIZ_LAUNCH, FREE_FALL_DROP

event_constraints(event, phase_id, body, phases) → tuple[RuleVariant, ...]
  Produces zero-argument or single-dependency RuleVariants for the given event.
  'phases' is this body's phase list (used for segment-spanning constraints like SAME_LEVEL).

See ARCHITECTURE.md §events.py for full spec.
"""
