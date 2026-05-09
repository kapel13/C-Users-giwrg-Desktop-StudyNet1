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
  status: reserved-for-v3.x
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
  status: reserved-for-v3.x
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
  status: reserved-for-v3.x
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
  status: reserved-for-v3.x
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

# ───────────────────────────────────────────────────────────────────────
# Β' Λυκείου — Δυναμική σε κεκλιμένο επίπεδο
# ───────────────────────────────────────────────────────────────────────

---

- id: inclined_plane.gravity_decomposition
  greek_name: Ανάλυση του βάρους σε άξονες κεκλιμένου επιπέδου
  description: >
    Per-segment scalar↔vector bridge between gravitational acceleration
    and its slope-frame components: gs = g·sin(phi), gn = g·cos(phi),
    plus inverses solving for any of g, phi, gs, gn (8 variants total).
    Foundation of slope-frame physics — feeds slope_force_sum and
    perp_force_sum.
  curriculum: Β' Λυκείου — Δυναμική σε κεκλιμένο επίπεδο
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/inclined_plane_laws.py::inclined_gravity_decomposition_rules

---

- id: inclined_plane.path_geometry
  greek_name: Γεωμετρία διαδρομής στο κεκλιμένο επίπεδο
  description: >
    Per-segment geometric bridge between slope-frame and world-frame
    displacements via the incline angle: ds, dn ↔ dx, dy through phi
    (6 variants). Lets the BFS reach world-frame y from slope-frame
    distance (and vice-versa), required by the energy chain on inclines
    (W_gravity needs dy, mechanical conservation needs y).
  curriculum: Β' Λυκείου — Δυναμική σε κεκλιμένο επίπεδο
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/inclined_plane_laws.py::inclined_path_geometry_rules

---

- id: inclined_plane.perp_force_sum
  greek_name: Σύνθεση δυνάμεων κατά την κάθετο στο κεκλιμένο επίπεδο
  description: >
    Per-segment net perpendicular-axis force on the slope:
    fnn = n − m·gn + Σ fni (signed, +n away from slope). Term list
    computed at rule-generation time from the segment's force indices.
    Slope-frame analogue of flat.fy_force_sum.
  curriculum: Β' Λυκείου — Δυναμική σε κεκλιμένο επίπεδο
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/inclined_plane_laws.py::inclined_perp_force_sum_rules

---

- id: inclined_plane.perp_equilibrium
  greek_name: Ισορροπία κατά την κάθετο στο κεκλιμένο επίπεδο
  description: >
    Zero-argument perpendicular-axis equilibrium fnn = 0, always active
    when the segment carries the inclined_plane tag (body stays on the
    surface). Combines with inclined_plane.perp_force_sum to derive the
    normal force n. Slope-frame analogue of flat.fy_equilibrium.
  curriculum: Β' Λυκείου — Δυναμική σε κεκλιμένο επίπεδο
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/inclined_plane_laws.py::inclined_perp_equilibrium_rules

---

- id: inclined_plane.newton_perp
  greek_name: 2ος νόμος Νεύτωνα κατά την κάθετο στο κεκλιμένο επίπεδο
  description: >
    Perpendicular-axis Newton's 2nd law on the slope: fnn = m·an_perp.
    Reserved for future scenarios where the body lifts off the surface
    (an_perp ≠ 0) — analogous to the role flat.newton_y plays for the
    flat-surface y-axis. v3.0 exercises always have perpendicular
    equilibrium so this family rarely fires; it exists for completeness
    and forward compatibility.
  curriculum: Β' Λυκείου — Δυναμική σε κεκλιμένο επίπεδο
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/inclined_plane_laws.py::inclined_newton_perp_rules

---

- id: inclined_plane.slope_force_sum
  greek_name: Άθροισμα δυνάμεων κατά μήκος του κεκλιμένου
  description: >
    Per-segment net force along the slope: fns = m·gs + fs_friction
    (signed, gated) + Σ fsi. The gravity term gs is always included
    (gravity always acts along the slope); fs_friction is included only
    when sliding_down or sliding_up gates one of inclined_plane.fs_
    friction_{down,up}; indexed slope force terms are added per force
    present in the segment.
  curriculum: Β' Λυκείου — Δυναμική σε κεκλιμένο επίπεδο
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/inclined_plane_laws.py::inclined_slope_force_sum_rules

---

- id: inclined_plane.newton_slope
  greek_name: 2ος νόμος Νεύτωνα κατά μήκος του κεκλιμένου
  description: >
    Slope-axis Newton's 2nd law: fns = m·as. Plus inverses for m or as.
    Always active when the segment carries the inclined_plane tag.
    Closes the slope-frame dynamics chain together with
    inclined_plane.slope_force_sum.
  curriculum: Β' Λυκείου — Δυναμική σε κεκλιμένο επίπεδο
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/inclined_plane_laws.py::inclined_newton_slope_rules

---

- id: inclined_plane.slope_force_decomposition
  greek_name: Ανάλυση εξωτερικής δύναμης σε άξονες κεκλιμένου επιπέδου
  description: >
    Per force index i, per-segment scalar↔vector bridge between an
    external force's magnitude/angle and its slope-frame components:
    fsi, fni ↔ Fi, th_Fi (6 variants). Slope-frame analogue of
    dynamics.force_decomposition; feeds slope_force_sum and
    perp_force_sum on inclined segments.
  curriculum: Β' Λυκείου — Δυναμική σε κεκλιμένο επίπεδο
  status: reserved-for-v3.x
  introduced_in: v3.0
  defined_in: physics/domain/inclined_plane_laws.py::inclined_frame_force_decomposition_rules

---

- id: inclined_plane.fs_friction_down
  greek_name: Σήμανση τριβής όταν το σώμα ολισθαίνει προς τα κάτω
  description: >
    Tag-gated by sliding_down: fs_friction = +f (friction opposes
    downward slope motion → positive along the +s convention).
    Slope-frame analogue of flat.fx_friction_moving_left.
  curriculum: Β' Λυκείου — Δυναμική σε κεκλιμένο επίπεδο
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/inclined_plane_laws.py::inclined_fs_friction_down_rules

---

- id: inclined_plane.fs_friction_up
  greek_name: Σήμανση τριβής όταν το σώμα ολισθαίνει προς τα πάνω
  description: >
    Tag-gated by sliding_up: fs_friction = −f. Mirror of
    inclined_plane.fs_friction_down. Mutually exclusive — exactly one
    of the two is emitted per inclined rough-surface segment.
  curriculum: Β' Λυκείου — Δυναμική σε κεκλιμένο επίπεδο
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/inclined_plane_laws.py::inclined_fs_friction_up_rules

---

- id: inclined_plane.kinematics_const_accel
  greek_name: Ομαλά μεταβαλλόμενη κίνηση κατά μήκος του κεκλιμένου
  description: >
    Per-segment slope-frame constant-acceleration kinematic chain on
    (vs, as, ds): vs = vs0 + as·dt, ds = vs0·dt + ½·as·dt², vs² = vs0² +
    2·as·ds, plus inverses. Same physical content as
    kinematics.const_accel reparametrised onto the slope axis.
  curriculum: Β' Λυκείου — Δυναμική σε κεκλιμένο επίπεδο
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/inclined_plane_laws.py::inclined_kinematics_const_accel_laws

---

- id: inclined_plane.kinematics_uniform
  greek_name: Ομαλή κίνηση κατά μήκος του κεκλιμένου
  description: >
    Per-segment slope-frame uniform-velocity kinematics: ds = vs · dt
    with vs_end = vs_start. Slope-frame analogue of kinematics.uniform.
  curriculum: Β' Λυκείου — Δυναμική σε κεκλιμένο επίπεδο
  status: reserved-for-v3.x
  introduced_in: v3.0
  defined_in: physics/domain/inclined_plane_laws.py::inclined_kinematics_uniform_laws

---

- id: inclined_plane.velocity_magnitude_definition
  greek_name: Μέτρο ταχύτητας στο κεκλιμένο (vm = sqrt(vs²))
  description: >
    Per-phase forward-only identity vm = sqrt(vs²) on inclined motion.
    The body is constrained to the slope, so total speed equals the
    absolute value of the slope-frame signed velocity (no perpendicular
    component, guaranteed by inclined_plane.perp_equilibrium). Closes
    the energy chain on inclines — without it, Ek ← vm has no path to
    reach vs.
  curriculum: Β' Λυκείου — Δυναμική σε κεκλιμένο επίπεδο
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/inclined_plane_laws.py::inclined_velocity_magnitude_definition_rules

---

- id: inclined_plane.velocity_sign_down
  greek_name: Πρόσημο ταχύτητας στο κεκλιμένο (κίνηση προς τα κάτω)
  description: >
    Tag-gated by sliding_down: vs = +vm (with the +s-down convention).
    Provides the inverse direction vm → vs unambiguously when motion
    direction is known. Required so the energy chain can flow both ways
    between vm and vs.
  curriculum: Β' Λυκείου — Δυναμική σε κεκλιμένο επίπεδο
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/inclined_plane_laws.py::inclined_velocity_sign_down_rules

---

- id: inclined_plane.velocity_sign_up
  greek_name: Πρόσημο ταχύτητας στο κεκλιμένο (κίνηση προς τα πάνω)
  description: >
    Tag-gated by sliding_up: vs = −vm. Mirror of
    inclined_plane.velocity_sign_down; the two are mutually exclusive.
  curriculum: Β' Λυκείου — Δυναμική σε κεκλιμένο επίπεδο
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/inclined_plane_laws.py::inclined_velocity_sign_up_rules

# ───────────────────────────────────────────────────────────────────────
# Cross-segment / multi-body linking — δεν ανήκουν σε ένα κεφάλαιο
# ───────────────────────────────────────────────────────────────────────
#
# These families do not teach a new physical law; they encode structural
# linking between segments of the same body or between bodies that share
# an axis. They are activated by exercise structure (RelationSpec
# entries, NewtonThirdLawPair entries, multi-segment shared-acceleration
# tags), not by a curriculum chapter. Multiple chapters reuse them
# («Δυναμική στο επίπεδο» for two-body contact, «Διατήρηση της Ορμής»
# for collision linking once the momentum domain ships, «Δυναμική στο
# κεκλιμένο» for shared-incline pairs, etc.). They are tagged
# `curriculum: TBD` so the curriculum-filter UI can either group them
# under a meta-section or assign them per consuming chapter at runtime.

---

- id: cross_body.composite_system_newton
  greek_name: 2ος νόμος Νεύτωνα στο σύνθετο σύστημα σωμάτων
  description: >
    For each connected component of bodies linked by both a
    NewtonThirdLawPair and a same_ax (or same_as) RelationSpec on the
    same segment, sums the external forces of all bodies in the
    component and emits Σ F_external = (Σ m_i) · a_common (plus
    solve-for-one-unknown inverses). Internal action/reaction forces
    are excluded from the sum. Primary deadlock-breaker for two-body
    contact problems where per-body Newton equations are circularly
    coupled.
  curriculum: TBD
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/interaction_rules.py::composite_system_newton_rules

---

- id: cross_body.encounter_linking
  greek_name: Δεσμοί συνάντησης (ίδια θέση / ίδιος χρόνος)
  description: >
    Bidirectional value-copy rules for positional / temporal RelationSpec
    kinds: same_x (x[body_a, phase_a] = x[body_b, phase_b]), same_y,
    same_dt. Generated per RelationSpec so the BFS can propagate the
    equality in either direction. Used by encounter / catch-up scenarios.
  curriculum: TBD
  status: reserved-for-v3.x
  introduced_in: v3.0
  defined_in: physics/domain/encounter_rules.py::encounter_linking_rules

---

- id: cross_body.shared_acceleration
  greek_name: Κοινή επιτάχυνση μεταξύ σωμάτων
  description: >
    Bidirectional value-copy rules from same_ax (flat axis) or same_as
    (slope axis) RelationSpec entries: ax / as is equated across two
    bodies on the indicated segments. Also consumed by the composite
    Newton generator as the second edge condition for rigid-unit motion.
  curriculum: TBD
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/encounter_rules.py::encounter_linking_rules

---

- id: cross_body.shared_speed
  greek_name: Κοινό μέτρο ταχύτητας μεταξύ σωμάτων
  description: >
    Bidirectional value-copy rule from same_vm RelationSpec: vm[body_a,
    phase_a] = vm[body_b, phase_b]. Used in scenarios where two bodies
    arrive with the same speed at a common phase (e.g. perfectly
    inelastic collision endpoint, once the momentum domain ships).
  curriculum: TBD
  status: reserved-for-v3.x
  introduced_in: v3.0
  defined_in: physics/domain/encounter_rules.py::encounter_linking_rules

---

- id: cross_body.shared_incline
  greek_name: Κοινή γωνία κεκλιμένου επιπέδου μεταξύ σωμάτων
  description: >
    Bidirectional value-copy rule from same_phi RelationSpec: phi is
    equated between each body's unique inclined segment. Stage 2
    guarantees each referenced body has exactly one inclined segment so
    the lookup is unambiguous; the restriction is intentional for v3.0
    scope and matches the Greek-curriculum reality.
  curriculum: TBD
  status: reserved-for-v3.x
  introduced_in: v3.0
  defined_in: physics/domain/encounter_rules.py::encounter_linking_rules

---

- id: kinematics.constant_acceleration_link_x
  greek_name: Ισότητα οριζόντιας επιτάχυνσης σε διαδοχικά τμήματα
  description: >
    Cross-segment ax equality emitted when the constant_acceleration_
    shared tag is present on ≥2 flat segments of the same body: ax is
    equated pairwise across all segments in the shared run. Lets the
    BFS propagate a single computed acceleration value to every
    segment that physically shares it.
  curriculum: TBD
  status: reserved-for-v3.x
  introduced_in: v3.0
  defined_in: physics/domain/structural_laws.py::constant_segment_quantity_linking_rules

---

- id: kinematics.constant_acceleration_link_s
  greek_name: Ισότητα επιτάχυνσης κατά μήκος κεκλιμένου σε διαδοχικά τμήματα
  description: >
    Cross-segment as equality emitted when the constant_acceleration_
    shared tag is present on ≥2 inclined segments of the same body.
    Slope-frame mirror of kinematics.constant_acceleration_link_x;
    same generator helper, different quantity name.
  curriculum: TBD
  status: reserved-for-v3.x
  introduced_in: v3.0
  defined_in: physics/domain/structural_laws.py::constant_segment_quantity_linking_rules

# ───────────────────────────────────────────────────────────────────────
# Reserved families (no current curriculum mapping)
# ───────────────────────────────────────────────────────────────────────

---

- id: flat.newton_y
  greek_name: 2ος νόμος Νεύτωνα κατά y σε επίπεδη επιφάνεια
  description: >
    Per-segment vertical Newton's 2nd law on a flat surface:
    fny = m·ay. Reserved for future scenarios where the body lifts off
    the horizontal surface (vertical_motion tag — e.g. a ball on a
    spring board, a body launched vertically while still in contact).
    No v3.0 acceptance exercise activates this family; it is documented
    here so the operational artifact mirrors the canonical list 1-to-1
    and so future curriculum work can flip the status to chapter-mapped
    `active` without renaming.
  curriculum: TBD
  status: reserved
  introduced_in: v3.0
  defined_in: physics/domain/dynamics_laws.py::flat_newton_y_rules

---

# ───────────────────────────────────────────────────────────────────────
# PR-25a — Active runtime families added for catalogue completeness
# ───────────────────────────────────────────────────────────────────────

- id: dynamics.newton_x
  greek_name: 2ος νόμος Νεύτωνα κατά x
  description: >
    Per-segment Newton's 2nd law on the x-axis: fnx = m·ax. Generic
    axis-scoped variant emitted alongside dynamics.newton_y; together they
    cover full 2D Newton dispatch.
  curriculum: TBD
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/dynamics_laws.py::newton_axis_laws

---

- id: dynamics.newton_y
  greek_name: 2ος νόμος Νεύτωνα κατά y
  description: >
    Per-segment Newton's 2nd law on the y-axis: fny = m·ay. Y-axis
    counterpart of dynamics.newton_x.
  curriculum: TBD
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/dynamics_laws.py::newton_axis_laws

---

- id: events.ground_impact
  greek_name: Συμβάν πρόσκρουσης στο έδαφος
  description: >
    Phase-event rule: at a phase tagged with ground_impact, asserts y = 0
    plus signed-vy fallback for the impact moment. Emitted whenever a
    body's phase_events maps a phase to GROUND_IMPACT.
  curriculum: TBD
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/events.py::_ground_impact_rules

---

- id: projectile.angle_from_vx_vm
  greek_name: Γωνία από vx και μέτρο ταχύτητας
  description: >
    Inverse trig relation: θ = acos(vx / vm). Gives the launch / motion
    angle when the horizontal component vx and total magnitude vm are known.
  curriculum: TBD
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/core_laws.py::projectile_horizontal_motion_laws

---

- id: projectile.angle_from_vy_vm
  greek_name: Γωνία από vy και μέτρο ταχύτητας
  description: >
    Inverse trig relation: θ = asin(vy / vm). Vertical-component
    counterpart of projectile.angle_from_vx_vm.
  curriculum: TBD
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/core_laws.py::projectile_vertical_motion_laws

---

- id: projectile.decomposition_horizontal
  greek_name: Ανάλυση οριζόντιας συνιστώσας στην εκτόξευση
  description: >
    Horizontal launch-decomposition: vx = vm · cos(θ). Applied at the
    launch phase when angle and magnitude are given.
  curriculum: TBD
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/core_laws.py::projectile_launch_decomposition_rules

---

- id: projectile.decomposition_vertical_launch
  greek_name: Ανάλυση κατακόρυφης συνιστώσας στην εκτόξευση
  description: >
    Vertical launch-decomposition: vy = vm · sin(θ). Vertical counterpart
    of projectile.decomposition_horizontal.
  curriculum: TBD
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/core_laws.py::projectile_launch_decomposition_rules

---

- id: projectile.displacement_update_x
  greek_name: Ενημέρωση οριζόντιας θέσης
  description: >
    Horizontal-axis displacement update: dx = vx · dt (constant vx σε
    projectile motion, since ax = 0 horizontally).
  curriculum: TBD
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/core_laws.py::projectile_horizontal_motion_laws

---

- id: projectile.displacement_update_y
  greek_name: Ενημέρωση κατακόρυφης θέσης
  description: >
    Vertical-axis displacement update under gravity: dy = vy·dt − ½·g·dt².
  curriculum: TBD
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/core_laws.py::projectile_vertical_motion_laws

---

- id: projectile.inverse_magnitude_vm_from_vx
  greek_name: Μέτρο ταχύτητας από vx
  description: >
    Magnitude derived from horizontal component: vm = vx / cos(θ).
    Inverse of projectile.decomposition_horizontal.
  curriculum: TBD
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/core_laws.py::projectile_horizontal_motion_laws

---

- id: projectile.inverse_magnitude_vm_from_vy
  greek_name: Μέτρο ταχύτητας από vy
  description: >
    Magnitude derived from vertical component: vm = vy / sin(θ).
    Inverse of projectile.decomposition_vertical_launch.
  curriculum: TBD
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/core_laws.py::projectile_vertical_motion_laws

---

- id: projectile.velocity_update_x
  greek_name: Ενημέρωση οριζόντιας ταχύτητας
  description: >
    Horizontal velocity stays constant στο projectile motion: vx_end = vx_start.
  curriculum: TBD
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/core_laws.py::projectile_horizontal_motion_laws

---

- id: projectile.velocity_update_y
  greek_name: Ενημέρωση κατακόρυφης ταχύτητας
  description: >
    Vertical velocity update under gravity: vy_end = vy_start − g·dt.
  curriculum: TBD
  status: active
  introduced_in: v3.0
  defined_in: physics/domain/core_laws.py::projectile_vertical_motion_laws
```
