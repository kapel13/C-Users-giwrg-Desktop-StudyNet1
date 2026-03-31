"""
physics/engine — Physics-specific utilities.

STATUS: Unchanged from prototype_v2. Import fixes only.
SOURCE: prototype_v2/subject_modules/physics/engine/

Files:
  rule_selector.py      select applicable rules for a given state
  target_resolution.py  resolve target quantities for goal-finding
  validators.py         is_finite_number() and other physics validators

NOTE: is_finite_number() in validators.py was imported by the v2 BFS engine.
      In v3, the BFS engine uses math.isfinite directly (subject-agnostic).
      validators.py remains here for any physics-internal use.
"""
