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
```
