"""
physics/domain/linking_laws.py

STATUS: RESERVED — empty in v3.0.

This file is a deliberate placeholder slot for future cross-body coupling
laws that do not fit into `interaction_rules.py` or `encounter_rules.py`.
v2's content (state↔segment composition + shared-quantity linking) has
been MOVED to `structural_laws.py` per the v3 unification of within-body
position/displacement composition.

See ARCHITECTURE.md §"linking_laws.py — RESERVED for future cross-body
coupling" for the full rationale.

Future scope (per the curriculum roadmap, ARCHITECTURE.md §"Physics
Curriculum Roadmap"):

  v3.y — Oscillations: spring coupling rules
    - F_spring = -k·(x_b - x_a - L_0)
    - new quantity `k` (spring constant)
    - this file becomes the home for spring laws

  Beyond v3.y (deferred without commitment):
    - Rope tension across pulleys (rope direction changes at pulley)
    - Atwood machines
    - Other cross-body coupling that is neither N3 contact (handled by
      interaction_rules.py) nor positional/temporal equality (handled by
      encounter_rules.py)

Why kept rather than deleted:
  Signalling. A reader who sees only `interaction_rules.py` and
  `encounter_rules.py` might wonder where rope/spring physics would go;
  this reserved slot answers that question by appearing in the same
  physics/domain neighbourhood as the other cross-body modules.

Why no v3.0 scope:
  - Rope across a pulley changes direction of the tension vector at the
    pulley — cannot be modelled as a symmetric F_a = -F_b N3 pair.
  - Spring coupling needs the relative-displacement law and introduces
    a new quantity (`k`) and a new rule family that doesn't fit the
    existing `cross_body.*` taxonomy.
  - Atwood machines compose rope-over-pulley with N3.

These are deliberately out of scope for v3.0 and v3.x.

v2 reference:
  v2 had a populated linking_laws.py doing state↔segment composition
  and shared-quantity linking. That functionality moves into
  structural_laws.py in v3 (see structural_laws.py docstring and
  ARCHITECTURE.md §"structural_laws.py — within-body position/
  displacement composition"). The v3 linking_laws.py slot has different
  intended scope from v2's; it is a reuse of the file name, not a port.

No imports of this module from anywhere else in v3.0. No functions
exported.
"""
