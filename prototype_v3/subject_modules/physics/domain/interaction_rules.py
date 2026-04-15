"""
physics/domain/interaction_rules.py

Cross-body FORCE-LEVEL rules: Newton 3rd law linking and composite system Newton.
Companion to encounter_rules.py (which handles positional/temporal cross-body rules).

STATUS: NEW in prototype_v3 — no v2 equivalent.

Background
----------
The BFS is a numerical forward-propagation engine: a RuleVariant fires only when
every input quantity is already a known number. When two bodies interact (contact,
rope, etc.), their per-body Newton equations form a coupled system:
  - Body A Newton:  F_ext + F_reaction_A = m_A * ax_A   (F_reaction_A unknown)
  - Body B Newton:  F_contact_B = m_B * ax_B             (ax_B unknown)
  - Linking:        ax_A = ax_B
None of these can fire first — circular dependency. The two generators in this
module break the deadlock.

Public API
----------
newton_third_law_linking_rules(
    pairs: tuple[NewtonThirdLawPair, ...],
    exercise: ParsedExercise,
) -> tuple[RuleVariant, ...]:
    For each pair, emits 2 RuleVariants per shared axis:
      forward:  F_{ia}_axis = −F_{ib}_axis   (needs fb, produces fa)
      reverse:  F_{ib}_axis = −F_{ia}_axis   (needs fa, produces fb)
    Family: cross_body.newton_third_law
    Always active — no tag gate. Raises ConfigurationError for cross-frame pairs.

composite_system_newton_rules(
    exercise: ParsedExercise,
) -> tuple[RuleVariant, ...]:
    Detects connected components of bodies linked by BOTH a NewtonThirdLawPair AND
    a same_ax (or same_as) RelationSpec on the same segment. For each such component:
      - Internal forces (in N3 pair within component) are excluded from the sum.
      - External forces of all bodies in the component are summed.
      - Emits: Σ F_external = (Σ m_i) · a_common   (+ solve-for-one-unknown inverses)
    Family: cross_body.composite_system_newton
    Always active — fires when valid component exists regardless of segment tags.
    Scope: collinear components only (all bodies share the same axis frame).
           Incline ↔ flat mixed components → raises ConfigurationError.

Design decisions
----------------
- Two generators, not one: N3 linking alone cannot unblock the BFS deadlock.
  The composite rule is the primary deadlock-breaker; N3 linking provides the
  cross-check paths and enables solving for individual interaction forces after a
  is known.
- same_ax is the second edge condition for composite: two bodies can share an N3
  pair yet have different accelerations (e.g. one slides on top of the other).
  The composite only applies to rigid-unit motion, signalled explicitly by same_ax.
- No 'role' annotation required on forces: interaction status is fully determined
  by membership in a NewtonThirdLawPair. No ForceSpec or role field needed.
- 3-body chains work automatically: connected-components algorithm generalises to
  any number of bodies in a collinear chain.

Out of scope (v3.0):
- Atwood / pulley rope (force direction changes across pulley)
- Spring-coupled bodies (force proportional to relative displacement)
- Incline ↔ flat cross-frame interactions

See ARCHITECTURE.md §interaction_rules.py for full pseudocode, worked example,
and complete limitation table.

Import dependencies:
  RuleVariant       ← shared_kernel.domain.rule_variant
  QuantityRef       ← shared_kernel.domain.quantity_ref
  ParsedExercise    ← physics.domain.parsed_exercise
  NewtonThirdLawPair ← physics.domain.parsed_exercise
  RelationSpec      ← physics.domain.parsed_exercise
"""
