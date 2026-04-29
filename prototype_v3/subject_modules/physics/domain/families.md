# Physics Rule Families — Operational Mapping

This file is the **operational artifact** that maps stable family IDs to
their pedagogical metadata: Greek name, physical description, the
curriculum chapter where each family is primarily taught, lifecycle
status, the v3 version where it was introduced, and the Python
function that emits it.

Format: **YAML stream** (one document per family, separated by `---`),
parseable by `yaml.safe_load_all`. The `.md` extension is retained for
GitHub rendering convenience and human readability; the actual content
is YAML wrapped in the single fenced block below.

See ARCHITECTURE.md §"Companion artifact: families.md" for the
authoritative source rule (this doc wins until v3.0 ships, then this
file becomes runtime-authoritative), and §"Rule family naming convention"
for the canonical family list this file mirrors.

Coverage: this is a **work-in-progress** mapping. Curriculum chapters
are added as the curriculum spec is finalised; families that have not
yet been mapped to a chapter use `curriculum: TBD`.

```yaml
# ───────────────────────────────────────────────────────────────────────
# Α' Λυκείου — Κεφ. 1.1, Ευθύγραμμη Κίνηση
# ───────────────────────────────────────────────────────────────────────

- id: kinematics.uniform
  greek_name: Ευθύγραμμη ομαλή κίνηση
  description: >
    Constant-velocity kinematics on one axis: dx = v · dt with
    vel_end = vel_start. Used for segments where velocity is unchanging.
    Scoped per (start_phase, end_phase) pair, called per body.
  curriculum: Α' Λυκείου — Κεφ. 1.1, Ευθύγραμμη Κίνηση
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/core_laws.py::kinematics_1d_uniform_core_laws

---

- id: kinematics.const_accel
  greek_name: Ευθύγραμμη ομαλά μεταβαλλόμενη κίνηση
  description: >
    Per-axis kinematic chain for constant acceleration: v = v₀ + a·t,
    s = v₀·t + ½·a·t², v² = v₀² + 2·a·s, plus all inverses. Generic —
    serves linear motion (1.1), free-fall vertical motion (1.2 — with
    a = −g), and projectile components (later chapters).
  curriculum: Α' Λυκείου — Κεφ. 1.1, Ευθύγραμμη Κίνηση
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/core_laws.py::kinematics_1d_const_accel_core_laws

---

- id: structural.x_composition
  greek_name: Σύνθεση θέσης και μετατόπισης (άξονας x)
  description: >
    All-pairs state↔segment composition on the x-axis:
    dx_ij = x_j − x_i (and the two inverses solving for either endpoint).
    Lets the BFS reach any displacement directly from any pair of phase
    positions in a single rule fire — preserves the natural student step
    "displacement = final − initial position".
  curriculum: Α' Λυκείου — Κεφ. 1.1, Ευθύγραμμη Κίνηση
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/structural_laws.py::structural_x_composition_rules

---

- id: structural.y_composition
  greek_name: Σύνθεση θέσης και μετατόπισης (άξονας y)
  description: >
    All-pairs state↔segment composition on the y-axis:
    dy_ij = y_j − y_i (and inverses). The vertical analogue of
    structural.x_composition. Concept is taught in 1.1 (displacement as
    final minus initial position) regardless of axis; the y-axis
    materialises in free-fall problems (1.2) and beyond.
  curriculum: Α' Λυκείου — Κεφ. 1.1, Ευθύγραμμη Κίνηση
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/structural_laws.py::structural_y_composition_rules

---

- id: structural.segment_composition
  greek_name: Πρόσθετη σύνθεση πολλαπλών διαστημάτων
  description: >
    Multi-segment additive composition: total displacement (or duration)
    across two or more consecutive segments equals the sum of per-segment
    contributions. Covers axes dt, dx, dy, ds with per-span gating for
    inclined-frame ds (only when every segment in the span carries the
    inclined_plane tag).
  curriculum: Α' Λυκείου — Κεφ. 1.1, Ευθύγραμμη Κίνηση
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/structural_laws.py::structural_segment_composition_rules

# ───────────────────────────────────────────────────────────────────────
# Α' Λυκείου — Κεφ. 1.2, Δυναμική σε μία διάσταση
# ───────────────────────────────────────────────────────────────────────

---

- id: dynamics.weight_magnitude
  greek_name: Μέτρο βάρους
  description: >
    Definition of weight magnitude: w = m · g. Plus inverses solving for
    m or g given the other two quantities. Body-constant (independent of
    phase / segment).
  curriculum: Α' Λυκείου — Κεφ. 1.2, Δυναμική σε μία διάσταση
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/dynamics_laws.py::weight_magnitude_laws

---

- id: dynamics.weight_y
  greek_name: Συνιστώσα y του βάρους
  description: >
    Signed y-component of weight: wy = −m · g (with the +y-up world
    convention). Bridges weight magnitude with the world-frame vertical
    force balance. Per-segment scope.
  curriculum: Α' Λυκείου — Κεφ. 1.2, Δυναμική σε μία διάσταση
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/dynamics_laws.py::weight_y_laws

---

- id: dynamics.newton_axis
  greek_name: 2ος νόμος Νεύτωνα κατά άξονα
  description: >
    Newton's 2nd law applied per axis: f_net_axis = m · a_axis. Plus
    inverses solving for m or for a_axis given the other quantities.
    The 1st law (inertia) is the special case f_net_axis = 0 ⇒
    a_axis = 0, captured implicitly by this same family.
  curriculum: Α' Λυκείου — Κεφ. 1.2, Δυναμική σε μία διάσταση
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/dynamics_laws.py::newton_axis_laws

---

- id: dynamics.collinear_force_sum
  greek_name: Σύνθεση συγγραμμικών δυνάμεων κατά τον άξονα x
  description: >
    Net horizontal force as the algebraic sum of signed component forces:
    fnx = fx_friction (signed, included only on rough surfaces via the
    has_friction flag) + fx1 + fx2 + … Generated dynamically over the
    actual force indices present in the exercise; the friction term
    integrates with motion-direction tags (moving_right / moving_left).
  curriculum: Α' Λυκείου — Κεφ. 1.2, Δυναμική σε μία διάσταση
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/dynamics_laws.py::collinear_force_sum_rules

# ───────────────────────────────────────────────────────────────────────
# Α' Λυκείου — Κεφ. 1.3, Δυναμική στο επίπεδο
# ───────────────────────────────────────────────────────────────────────

---

- id: cross_body.newton_third_law
  greek_name: 3ος νόμος του Νεύτωνα (Δράση–Αντίδραση)
  description: >
    Component-wise action/reaction equality between an interacting pair:
    F_a_x = −F_b_x and F_a_y = −F_b_y for every NewtonThirdLawPair declared
    on the exercise. Always active when the pair exists — no tag gate.
  curriculum: Α' Λυκείου — Κεφ. 1.3, Δυναμική στο επίπεδο
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/interaction_rules.py::newton_third_law_linking_rules

---

- id: dynamics.force_decomposition
  greek_name: Σύνθεση και ανάλυση δυνάμεων στο επίπεδο
  description: >
    Per force index i, scalar↔vector bridge between magnitude/angle and
    Cartesian components: fxi = Fi·cos(th_Fi), fyi = Fi·sin(th_Fi), plus
    the four inverses solving for any of Fi, th_Fi, fxi, fyi (6 variants
    total). Per-segment scope. Mirrors projectile_launch_decomposition
    structurally — same six-variant pattern, applied to forces instead of
    velocities.
  curriculum: Α' Λυκείου — Κεφ. 1.3, Δυναμική στο επίπεδο
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/dynamics_laws.py::force_decomposition_rules

---

- id: flat.fy_force_sum
  greek_name: Σύνθεση δυνάμεων κατά τον κατακόρυφο άξονα y (επίπεδη επιφάνεια)
  description: >
    Net vertical force on a body resting on a horizontal surface:
    fny = n − w + Σ fyi (signed, +y up). Term list computed at
    rule-generation time from the segment's force indices. Replaces
    v2's hardcoded n = w shortcut: the BFS now derives n from a proper
    y-axis force balance that automatically accounts for the vertical
    components of external forces.
  curriculum: Α' Λυκείου — Κεφ. 1.3, Δυναμική στο επίπεδο
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/dynamics_laws.py::flat_fy_force_sum_rules

---

- id: flat.fy_equilibrium
  greek_name: Ισορροπία ομοεπίπεδων δυνάμεων κατά y (επίπεδη επιφάνεια)
  description: >
    Vertical equilibrium constraint fny = 0 on a body resting on a
    horizontal surface. Active when the segment carries the contact tag
    and does not have inclined_plane (the inclined perp axis handles
    that case) and does not have vertical_motion (reserved for future
    lift-off scenarios). Combines with flat.fy_force_sum to derive n.
  curriculum: Α' Λυκείου — Κεφ. 1.3, Δυναμική στο επίπεδο
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/dynamics_laws.py::flat_fy_equilibrium_rules

---

- id: dynamics.friction
  greek_name: Νόμος της τριβής
  description: >
    Magnitude relation between kinetic friction and the normal force:
    f = μ·n, plus inverses solving for μ or n. f is a positive magnitude;
    its signed x-axis component fx_friction is produced separately by the
    motion-direction-gated families flat.fx_friction_moving_right /
    flat.fx_friction_moving_left.
  curriculum: Α' Λυκείου — Κεφ. 1.3, Δυναμική στο επίπεδο
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/dynamics_laws.py::friction_scalar_laws

---

- id: flat.fx_friction_moving_right
  greek_name: Σήμανση τριβής όταν το σώμα κινείται προς τα δεξιά
  description: >
    Tag-gated by moving_right: fx_friction = −f. Combines with
    dynamics.friction (which provides the unsigned magnitude f) to give
    the BFS a signed friction term that flows into
    dynamics.collinear_force_sum.
  curriculum: Α' Λυκείου — Κεφ. 1.3, Δυναμική στο επίπεδο
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/dynamics_laws.py::flat_fx_friction_moving_right_rules

---

- id: flat.fx_friction_moving_left
  greek_name: Σήμανση τριβής όταν το σώμα κινείται προς τα αριστερά
  description: >
    Tag-gated by moving_left: fx_friction = +f. The mirror of
    flat.fx_friction_moving_right. The two are mutually exclusive — the
    LLM emits exactly one per rough-surface segment, never both.
  curriculum: Α' Λυκείου — Κεφ. 1.3, Δυναμική στο επίπεδο
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/dynamics_laws.py::flat_fx_friction_moving_left_rules

# Note on «2ος νόμος Νεύτωνα σε διανυσματική/αλγεβρική μορφή»: the
# vector-form Newton's 2nd law is realised as the per-axis family
# dynamics.newton_axis (introduced in Κεφ. 1.2 and reused here for the
# y-axis on planar problems). No new family is needed for v3.0 — the
# 2D treatment emerges from running dynamics.newton_axis on both axes
# together with flat.fy_force_sum / flat.fy_equilibrium above.

# ───────────────────────────────────────────────────────────────────────
# Α' Λυκείου — Κεφ. 2.1, Διατήρηση της Μηχανικής Ενέργειας
# ───────────────────────────────────────────────────────────────────────

---

- id: energy.kinetic_definition
  greek_name: Ορισμός κινητικής ενέργειας
  description: >
    Per-phase kinetic energy from speed: Ek = ½·m·vm². 3 variants —
    forward and inverses solving for m or vm. Unconditional, called per
    phase per body. Requires kinematics.velocity_magnitude_2d (or the
    inclined-frame analogue inclined_plane.velocity_magnitude_definition)
    to bridge from kinematic components to vm.
  curriculum: Α' Λυκείου — Κεφ. 2.1, Διατήρηση της Μηχανικής Ενέργειας
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/energy_laws.py::energy_kinetic_definition_rules

---

- id: energy.gravitational_pe_definition
  greek_name: Ορισμός βαρυτικής δυναμικής ενέργειας
  description: >
    Per-phase gravitational potential energy: Ug = m·g·y (with the
    +y-up world convention). 4 variants — forward and inverses solving
    for m, g, or y. Unconditional, per phase per body.
  curriculum: Α' Λυκείου — Κεφ. 2.1, Διατήρηση της Μηχανικής Ενέργειας
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/energy_laws.py::energy_gravitational_pe_definition_rules

---

- id: energy.mechanical_definition
  greek_name: Ορισμός μηχανικής ενέργειας
  description: >
    Per-phase mechanical energy as the sum of kinetic and gravitational
    potential energy: Em = Ek + Ug. 3 variants — forward and inverses
    solving for either Ek or Ug.
  curriculum: Α' Λυκείου — Κεφ. 2.1, Διατήρηση της Μηχανικής Ενέργειας
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/energy_laws.py::energy_mechanical_definition_rules

---

- id: energy.mechanical_conservation
  greek_name: Αρχή διατήρησης της μηχανικής ενέργειας
  description: >
    All-pairs mechanical-energy equality Em[phase_i] = Em[phase_j] within
    a contiguous run of conservative segments. A segment is conservative
    when its rule families include no_friction or free_flight (no
    dissipation) and no external indexed forces act on the body in that
    segment. 2 variants per pair. Generalises v2's energy.gravity_
    conservation family from free-flight only to any conservative regime
    (smooth incline, free fall, projectile).
  curriculum: Α' Λυκείου — Κεφ. 2.1, Διατήρηση της Μηχανικής Ενέργειας
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/energy_laws.py::energy_mechanical_conservation_rules

---

- id: energy.work_energy_theorem
  greek_name: Θεώρημα έργου-κινητικής ενέργειας
  description: >
    Per-segment work-energy theorem: W_net = Ek[end] − Ek[start]. 3
    variants — forward and inverses for either kinetic-energy endpoint.
    Unconditional per segment.
  curriculum: Α' Λυκείου — Κεφ. 2.1, Διατήρηση της Μηχανικής Ενέργειας
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/energy_laws.py::energy_work_energy_theorem_rules

---

- id: energy.work_gravity
  greek_name: Έργο του βάρους
  description: >
    Per-segment work done by gravity, equivalently expressed as
    W_gravity = Ug[start] − Ug[end] and as W_gravity = m·g·(y_start −
    y_end). 5 variants covering both forms and their inverses.
    Unconditional per segment.
  curriculum: Α' Λυκείου — Κεφ. 2.1, Διατήρηση της Μηχανικής Ενέργειας
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/energy_laws.py::energy_work_gravity_rules

---

- id: energy.work_friction_flat
  greek_name: Έργο τριβής σε επίπεδη επιφάνεια
  description: >
    Per-segment work done by kinetic friction on a horizontal surface:
    W_friction = fx_friction · dx. Tag-gated by moving_right or
    moving_left — the same tags that enable the friction-sign families
    flat.fx_friction_moving_right / flat.fx_friction_moving_left.
  curriculum: Α' Λυκείου — Κεφ. 2.1, Διατήρηση της Μηχανικής Ενέργειας
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/energy_laws.py::energy_work_friction_flat_rules

---

- id: energy.work_friction_inclined
  greek_name: Έργο τριβής σε κεκλιμένο επίπεδο
  description: >
    Per-segment work done by kinetic friction along an inclined slope:
    W_friction = fs_friction · ds. Tag-gated by sliding_down or
    sliding_up — the inclined-frame mirror of work_friction_flat.
  curriculum: Α' Λυκείου — Κεφ. 2.1, Διατήρηση της Μηχανικής Ενέργειας
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/energy_laws.py::energy_work_friction_inclined_rules

---

- id: energy.work_external_force_flat
  greek_name: Έργο εξωτερικής δύναμης σε επίπεδη επιφάνεια
  description: >
    Per force index i, per-segment work done by an external force on a
    flat surface: W_Fi = fxi · dx. Dynamically gated by force-index
    presence and absence of the inclined_plane tag. Free-flight segments
    are out of v3.0 scope (no surface-contact constraint, full 2D form
    fxi·dx + fyi·dy is deferred until that scenario enters scope).
  curriculum: Α' Λυκείου — Κεφ. 2.1, Διατήρηση της Μηχανικής Ενέργειας
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/energy_laws.py::energy_work_external_force_flat_rules

---

- id: energy.work_external_force_inclined
  greek_name: Έργο εξωτερικής δύναμης σε κεκλιμένο επίπεδο
  description: >
    Per force index i, per-segment work done by an external force in the
    slope frame: W_Fi = fsi · ds. Dynamically gated by force-index
    presence and the inclined_plane tag.
  curriculum: Α' Λυκείου — Κεφ. 2.1, Διατήρηση της Μηχανικής Ενέργειας
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/energy_laws.py::energy_work_external_force_inclined_rules

---

- id: energy.work_applied_sum
  greek_name: Άθροισμα έργων ασκούμενων δυνάμεων
  description: >
    Per-segment dynamic sum of indexed external-force works:
    W_applied = Σ W_Fi. Term list computed at rule-generation time from
    the segment's force indices. Provides a redundant pathway parallel
    to energy.work_net_sum so that exercises asking for the total
    applied work can solve without going through the gravity / friction
    terms.
  curriculum: Α' Λυκείου — Κεφ. 2.1, Διατήρηση της Μηχανικής Ενέργειας
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/energy_laws.py::energy_work_applied_sum_rules

---

- id: energy.work_net_sum
  greek_name: Άθροισμα έργου συνισταμένης (συντηρητικές + τριβή + ασκούμενες)
  description: >
    Per-segment dynamic sum: W_net = W_gravity + W_friction + Σ W_Fi.
    Term list assembled at rule-generation time by inspecting the
    segment's rule families (the friction term is included only when a
    friction-work family fires, the slope-vs-flat work-of-Fi term is
    selected by the inclined_plane tag) and the segment's force indices.
    Closes the work-energy chain end to end and unlocks the «Συντηρητικές
    δυνάμεις – Ισχύς» reasoning by giving the BFS a single net-work
    equation.
  curriculum: Α' Λυκείου — Κεφ. 2.1, Διατήρηση της Μηχανικής Ενέργειας
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/energy_laws.py::energy_work_net_sum_rules

# ───────────────────────────────────────────────────────────────────────
# Β' Λυκείου Προσανατολισμού — Κεφ. 1, Καμπυλόγραμμες κινήσεις
# ───────────────────────────────────────────────────────────────────────

---

- id: kinematics.projectile_launch_decomposition
  greek_name: Ανάλυση ταχύτητας στη βολή (οριζόντια / πλάγια)
  description: >
    At the launch phase only, scalar↔vector bridge between launch speed,
    angle, and velocity components: vx = vm·cos(th), vy = vm·sin(th),
    plus the four inverses (6 variants total). Confined to the launch
    phase because the launch direction makes the sign of the inverses
    unambiguous; at every other phase the kinematic chain provides
    signed vy/vx and the unsigned inverse vy = ±sqrt(vm² − vx²) is
    intentionally not emitted.
  curriculum: Β' Λυκείου Προσανατολισμού — Κεφ. 1, Καμπυλόγραμμες κινήσεις
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/core_laws.py::projectile_launch_decomposition_rules

---

- id: kinematics.velocity_magnitude_2d
  greek_name: Μέτρο ταχύτητας στο επίπεδο (Πυθαγόρειος δεσμός)
  description: >
    Per-phase forward-only Pythagorean identity: vm = sqrt(vx² + vy²),
    always ≥ 0. Required so the energy chain Ek → vm → vx/vy can close
    on flat-frame motion. The inverse direction (vm → vx or vm → vy) is
    sign-ambiguous and is intentionally not emitted — signed components
    arrive via the kinematic chain, the launch-phase decomposition, or
    the GROUND_IMPACT signed-fallback rule.
  curriculum: Β' Λυκείου Προσανατολισμού — Κεφ. 1, Καμπυλόγραμμες κινήσεις
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/derived_shortcuts.py::velocity_magnitude_2d_rules

# Ομαλή κυκλική κίνηση and Κεντρομόλος δύναμη: no canonical family in
# the v3.0 list (ARCHITECTURE.md §"Rule family naming convention"). The
# physics requires a new domain (provisionally `circular.*`) covering
# the centripetal acceleration definition (a_c = vm²/r), the centripetal
# Newton constraint (F_c = m·vm²/r), and the kinematic identity
# (vm = ω·r). Reserved for a future PR that adds both the rule
# generators and their canonical-list entries; until then exercises in
# this part of Κεφ. 1 cannot be solved by the v3 BFS.

# ───────────────────────────────────────────────────────────────────────
# Β' Λυκείου Προσανατολισμού — Κεφ. 2, Διατήρηση της Ορμής
# ───────────────────────────────────────────────────────────────────────

# Σύστημα — εσωτερικές/εξωτερικές δυνάμεις, Φαινόμενο της κρούσης,
# Ορμή — Δύναμη και μεταβολή ορμής, Αρχή διατήρησης της ορμής.
#
# No canonical families are declared for momentum / impulse in the v3.0
# rule-family list. Reserved for a future PR introducing a `momentum.*`
# domain — minimum scope: per-phase momentum definition (p = m·vm or
# component-wise px = m·vx, py = m·vy), per-segment impulse–momentum
# theorem (Δp = F_net · dt or J = Δp), and a system-level conservation
# family analogous to energy.mechanical_conservation but gated on
# «no external forces on the system between phase_i and phase_j»
# (zero-impulse runs). Collisions also require new collision events in
# `events.py` (ELASTIC, INELASTIC, PERFECTLY_INELASTIC). Until that
# work lands, exercises in this chapter cannot be solved by the v3 BFS.
```
