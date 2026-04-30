"""
physics/domain/events.py

PhysicsEvent enum and event_constraints().

PhysicsEvent values (string enum, lowercase): "apex", "ground_impact", "same_level".
  v2 events HORIZ_LAUNCH and FREE_FALL_DROP are removed in v3 — initial conditions
  go directly into ParsedExercise.known instead. See ARCHITECTURE.md §"v2 Reference
  Notes — Why HORIZ_LAUNCH and FREE_FALL_DROP are not in PhysicsEvent".

event_constraints(event, phase_id, body, phases) → tuple[RuleVariant, ...]
  Produces zero-argument or single-dependency RuleVariants for the given event.
  'phases' is this body's phase list (used for segment-spanning constraints like SAME_LEVEL).

See ARCHITECTURE.md §events.py for full spec.
"""
