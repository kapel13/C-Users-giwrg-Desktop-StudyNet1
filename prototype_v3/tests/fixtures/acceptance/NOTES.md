# Acceptance fixtures — author notes

This file records non-obvious decisions and discoveries that emerged while
authoring the 6 acceptance fixtures specified in RQ-11. Each note is grounded
in a specific fixture; cross-references are by `<fixture_id>`.

The notes are NOT runtime data — they live alongside the fixtures so that
future authors and implementers understand the reasoning, not the conclusions
alone.

---

## Cross-cutting conventions

### Initial conditions are emitted to `known`, not via events

For motion restricted to a single axis at the launch phase, the LLM emits
the zero (or fixed) components in `known` directly. There is **no**
`HORIZ_LAUNCH` or `FREE_FALL_DROP` event — these were removed from
`PhysicsEvent` (see ARCHITECTURE.md "v2 Reference Notes — Why `HORIZ_LAUNCH`
and `FREE_FALL_DROP` are not in `PhysicsEvent`").

Concrete cases:
- Vertical drop («αφήνεται», «ρίχνεται κατακόρυφα»):
  emit `vx|<launch>|b1 = 0` AND `vy|<launch>|b1 = 0`.
- Vertical throw with initial speed `v₀`:
  emit `vx|<launch>|b1 = 0` AND `vy|<launch>|b1 = ±v₀` (sign follows direction).
- Horizontal launch with speed `v₀`:
  emit `vy|<launch>|b1 = 0` AND `vx|<launch>|b1 = v₀`.
- Oblique launch (handled separately): emit `vm|<launch>|b1` and
  `th|<launch>|b1`; `projectile_launch_decomposition_rules` derives `vx`
  and `vy` automatically.

Without these explicit emissions, the BFS cannot derive `vm = sqrt(vx² + vy²)`
at launch (blocks the energy chain) and the `GROUND_IMPACT` signed-`vy`
fallback `vy = -sqrt(vm² − vx²)` cannot fire (blocks the ballistic-impact
closure).

### `expected_goal_value` sign conventions

Signed quantities follow the world frame: +y up, +x right, +s down the slope.
Free-fall `vy` at impact is **negative** (descending). Quoting the value as
`-24.494…` (not `+24.494…`) catches sign-convention regressions that
`min_paths_per_strategy` cannot.

### Multi-goal fixtures (`expected_paths.json` is keyed by `goal_id`)

Every fixture's `expected_paths.json` is a top-level dict keyed by
`goal_id` (matching `parsed_exercise.json`'s `goals[*].id`). Even
single-question fixtures use this shape — the alpha goal is just the
only key. CI fixture validator enforces the 1:1 correspondence between
goal ids in the parsed exercise and goal ids in the expected paths.

### `must_not_contain_rule_families` is the v2-shortcut guard

Every fixture lists the v2 shortcuts that should never appear in v3 output:
- `rough_surface.constraint_normal_horizontal` (v2 `n = w` shortcut)
- `rough_surface.constraint_horizontal_net_force` (v2 `fnx = fx − f` shortcut)
- `energy.gravity_conservation` (v2 monolithic energy family, replaced by
  decomposed `energy.{kinetic,gravitational_pe,mechanical}_definition` +
  `energy.mechanical_conservation`)

Even on fixtures unrelated to friction (e.g. `free_fall_simple`), these
guards are listed so a future regression where the v2 shortcuts get
accidentally re-introduced fires across multiple fixtures.

---

## `free_fall_simple` — notes

**Numerical answer**: `vy_impact = -sqrt(2 · g · y_drop) = -sqrt(2 · 10 · 30) = -sqrt(600) ≈ -24.494897…`

**Sign rationale**: at impact, the body is descending (negative y-velocity in the +y-up convention). The kinematic chain `vy_end = vy_start − g · dt` produces this sign naturally (vy_start = 0, g = 10 > 0, dt > 0 → vy_end < 0). The `GROUND_IMPACT` signed fallback `vy = -sqrt(vm² − vx²)` produces the same sign by construction (always negative).

**Initial conditions emission**: `vx|drop_0|b1 = 0` AND `vy|drop_0|b1 = 0` are both emitted in `known`. There is no `FREE_FALL_DROP` event (removed — see D-3). The phase id `drop_0` is a semantic name following the `<descriptor>_<index>` convention; the descriptor does not need to map to a `PhysicsEvent` value.

**Path counting** (estimate, will be refined post-implementation):

- **Kinematic path** (1 expected): chain through `dt`. Sequence:
  1. `y|drop_0|b1=30`, `y|impact_1|b1=0` (event `GROUND_IMPACT`) → `dy|drop_0|impact_1|b1 = -30` via `structural.y_composition`.
  2. `dy = vy_start·dt − ½·g·dt²` with `vy_start = 0` → `dt = sqrt(-2·dy/g) = sqrt(6)` (positive root, kinematic time always > 0).
  3. `vy_end = vy_start − g·dt = -10·sqrt(6) ≈ -24.495` (signed correctly).

  Note: the form `vy_end² = vy_start² − 2·g·dy` produces `vy_end² = 600`, but the inverse rule `vy_end = ±sqrt(vy_end²)` is **not** emitted at non-launch phases (OQ-1) — sign is ambiguous, so this rule does not contribute a kinematic path on its own. The signed result must come through the `dt`-chain.

- **Energy path** (1 expected): chain through `Em` conservation.
  1. `vx_drop=0`, `vy_drop=0` → `vm_drop = 0` (via `derived_shortcuts.kinematics.velocity_magnitude_2d` forward).
  2. `m, vm_drop → Ek_drop = 0` (via `energy.kinetic_definition`).
  3. `m, g, y_drop → Ug_drop = 600 J` (via `energy.gravitational_pe_definition`).
  4. `Ek_drop, Ug_drop → Em_drop = 600 J` (via `energy.mechanical_definition`).
  5. `Em_drop → Em_impact = 600 J` (via `energy.mechanical_conservation`; segment is `free_flight`, no external forces).
  6. `m, g, y_impact=0 → Ug_impact = 0` (via `energy.gravitational_pe_definition`).
  7. `Em_impact, Ug_impact → Ek_impact = 600 J` (via `energy.mechanical_definition`, inverse).
  8. `Ek_impact, m → vm_impact = sqrt(2·600/2) = sqrt(600)` (via `energy.kinetic_definition`, inverse).
  9. `vm_impact, vx_impact → vy_impact = -sqrt(vm² − vx²)` (via `events.GROUND_IMPACT` signed fallback). `vx_impact = 0` reachable from `projectile_horizontal_motion` (`vx_end = vx_start = 0`).

**Why `min_paths` is `1` per strategy and not higher**: the BFS likely emits multiple variant chains within each strategy (e.g. different inverse orderings of the same kinematic set), but the minimum guaranteed-distinct paths per strategy is 1. The `>=` semantics of `min_paths_per_strategy` (RQ-11 contract) means under-estimating is safe; the test still passes if BFS finds more.

**Resolved — yes, emitted** (was: does `projectile_horizontal_motion_laws` produce `vx_end = vx_start`?). Per ARCHITECTURE.md §`core_laws.py`, projectile horizontal motion is uniform motion in `vx` (no horizontal force in free flight). The natural implementation delegates to the parametric `_kinematics_1d_uniform(start, end, body, vel="vx", disp="dx")` helper, which the spec documents as emitting `vel_end = vel_start` (and reverse) precisely so the BFS can derive `vel_end` even when `dt`/`dx` are not yet known. Therefore `projectile_horizontal_motion_laws` emits `vx_end = vx_start` and the energy path closes via `GROUND_IMPACT` as assumed in this fixture. Family attribution (`kinematics.uniform` is now confirmed as a separate registered family per B4 — see `multi_segment_friction` notes for the resolution).

**Strategy bucketing reminder**: per RQ-11, paths are bucketed by the highest-prefix family appearing in the path's steps. The kinematic path uses only `kinematics.*` and `structural.*` families → `kinematic` bucket. The energy path uses `energy.*` (+ `derived_shortcuts.*` + `events.*`) families → `energy` bucket. The `GROUND_IMPACT` event family does not have a clear domain prefix; it's bucketed with the path's dominant non-event family (`energy.*` here).

---

## `multi_goal_simple` — notes

**Purpose**: this fixture exists **specifically to exercise the multi-goal architecture**. The physics is intentionally identical to `free_fall_simple` (same body, same height, same g) — what differs is the **structure of the question**: three sub-questions (α, β, γ) on a single statement, producing three `GoalSpec` entries in the `goals` list.

The fixture validates that:
1. A single `ParsedExercise` carries multiple goals correctly.
2. Each goal generates an independent `PathTree`, keyed by `goal.id`.
3. The shared `known` dict is reused across all three BFS runs.
4. The `expected_paths.json` is keyed by `goal_id`, with the 1:1 correspondence enforced by the fixture validator (CI gate per RQ-11).

**Why same physics as `free_fall_simple` and not something more elaborate**: separating concerns. `free_fall_simple` validates the physics chain (energy conservation + signed `vy` at impact). `multi_goal_simple` validates the **multi-goal contract** — adding new physics on top would muddy what's being tested if the fixture fails.

**The three sub-questions**:

- **α — `vy|impact_1|b1`**: identical to `free_fall_simple`'s sole goal. Expected `-sqrt(2·g·h) = -√600 ≈ -24.494…` (negative, descending).
- **β — `dt|drop_0|impact_1|b1`** (segment-scoped): time of flight. From the kinematic chain `dy = vy_start·dt + ½·ay·dt²` with `vy_start=0`, `ay=-g`, `dy=-30`: `dt = sqrt(-2·dy/g) = sqrt(6) ≈ 2.449…` (positive — kinematic time). Reachable via the `kinematics.const_accel` family alone; no energy chain involved.
- **γ — `Ek|impact_1|b1`**: kinetic energy at impact. Expected `m·g·h = 2·10·30 = 600 J`. Reachable via two strategies:
  - **Energy** (most direct): `Em` conservation `Em_drop = Em_impact = 0 + m·g·h = 600 J`; then `Ek_impact = Em_impact − Ug_impact = 600 − 0 = 600 J`.
  - **Kinematic→Ek**: derive `vy_impact` (as in goal α), then `vm_impact = sqrt(vx² + vy²) = sqrt(600)`, then `Ek = ½·m·vm² = 600 J`. This chain is bucketed as `kinematic` because the dominant family is `kinematics.const_accel`; the closing `energy.kinetic_definition` step does not change the bucket since `energy.*` and `kinematics.*` co-occur and the path counts once for each.

**Per-goal min_paths_per_strategy expectations (conservative lower bounds)**:
- α: `kinematic ≥ 1`, `energy ≥ 1` (same as `free_fall_simple`)
- β: `kinematic ≥ 1` (no energy strategy needed for time-of-flight)
- γ: `kinematic ≥ 1`, `energy ≥ 1` (both reachable; the energy path is the natural one)

**Design decision recorded**: the LLM emits `Ek|impact_1|b1` as goal γ (per the prompt rule "When to emit energy/work quantities at all" — emit when the statement explicitly asks). It is **not** a derived intermediate; it is the surface-level question. Without this rule the LLM might omit the goal and just provide α / β, missing γ entirely.

**Resolved — RQ-11 contractual** (was: does double-bucketing apply to γ when `energy.kinetic_definition` co-occurs with `kinematics.const_accel`?). Same answer as `projectile_45deg` γ (see resolution further below in this file): RQ-11 explicitly states "if multiple buckets co-occur, the path counts once for each". The bucketer must implement double-bucketing; this fixture's `kinematic ≥ 1` for γ relies on it.

---

## `projectile_45deg` — notes

**Numerical answers**:
- α: `dx|launch_0|impact_2|b1 = 40 m`
- β: `dt|launch_0|impact_2|b1 = 2·sqrt(2) ≈ 2.8284271 s`
- γ: `y|apex_1|b1 = 10 m`

All exact: `vx_launch = vy_launch = vm·cos(45°) = 10·sqrt(2)`. APEX gives `vy|apex_1 = 0` ⇒ `dt|launch_0|apex_1 = sqrt(2)`. SAME_LEVEL gives `dy|launch_0|impact_2 = 0` ⇒ `dt_total = 2·sqrt(2)`. Range follows from uniform horizontal motion (`ax = 0` in projectile).

**Initial-conditions emission**: `vm|launch_0|b1 = 20` and `th|launch_0|b1 = 45` are emitted directly to `known`; `vx`, `vy` are NOT pre-emitted at launch — they come from `projectile_launch_decomposition_rules` (the canonical 6-variant family for oblique launches per cross-cutting bullet "Oblique launch" in this NOTES.md). Without `vm`/`th` in `known`, the decomposition rules have nothing to decompose and the BFS deadlocks at launch.

**Why `SAME_LEVEL` on `impact_2` and not `GROUND_IMPACT`**: the v3 `phase_events` schema is `dict[str, str]` — exactly one event per phase. `SAME_LEVEL` is the architecturally distinctive event for symmetric-level oblique launch (per ARCHITECTURE.md §RQ-11 row), so this fixture is the one place to exercise its constraint `dy|launch_0|impact_2|b1 = 0`. `GROUND_IMPACT` is already exercised in `free_fall_simple`. The structural rule `structural.y_composition` still derives `y|impact_2|b1 = 0` from `y|launch_0|b1 = 0` and `dy = 0`, so impact-level information is not lost.

**Why `y|launch_0|b1 = 0` is in `known`**: the energy chain for goal γ needs `Ug` at launch and at apex. `y_launch = 0` plants the reference level (per `energy.gravitational_pe_definition` doc — choice of origin is part of the problem statement). Without it, `Em|launch_0` cannot be computed and the energy strategy bucket for γ is empty.

**Strategy bucketing expectations** (lower bounds — `>=` semantics per RQ-11):
- α (`dx`): kinematic-only path via `projectile_launch_decomposition` (vx_launch from vm, th) + `kinematics.const_accel` (uniform horizontal: dx = vx · dt_total) + the `dt_total` chain via `SAME_LEVEL` + const_accel on vy. Bucket: `kinematic`. No clean energy-only derivation of `dx`.
- β (`dt`): kinematic-only via `projectile_launch_decomposition` + `kinematics.const_accel` chained by `SAME_LEVEL`. Bucket: `kinematic`.
- γ (`y_apex`): two independent paths.
  1. **Kinematic**: const_accel `dy = vy_launch·dt − ½·g·dt²` with `dt = sqrt(2)` from APEX, then `y|apex_1 = y|launch_0 + dy = 10 m`.
  2. **Energy**: `Em|launch_0 = Ek_launch + Ug_launch = ½·2·400 + 0 = 400 J`. `energy.mechanical_conservation` fires across `launch_0 → apex_1` (segment is `free_flight` AND has no external indexed forces — both gating conditions met per ARCHITECTURE.md §`regime_rule_registry.py` "Extended existing tags for mechanical energy conservation"). At apex, `vy = 0` (APEX) and `vx = vx_launch` (uniform horizontal const_accel with ax=0), so `vm|apex_1 = sqrt(vx²) = 10·sqrt(2)`, `Ek|apex_1 = 200 J`, `Ug|apex_1 = 200 J`, `y|apex_1 = Ug/(m·g) = 10 m`.

**`must_contain` does not list event families** (`events.APEX`, `events.SAME_LEVEL`): events are pass-through for bucketing per RQ-11 D-2 resolution. Listing them in `must_contain` would be redundant and would conflate event-family-as-step-presence (BFS-internal) with strategy-bucketing (architectural). Same convention as `free_fall_simple` (which also omits `events.GROUND_IMPACT` from must_contain).

**`must_not_contain` includes `energy.gravity_conservation`** (v2 monolithic `½mv² + mgy` family): this fixture is the first to add the v2 energy-shortcut guard alongside the v2 rough-surface shortcuts. `free_fall_simple` and `multi_goal_simple` were retroactively updated to include the same guard for cross-fixture consistency.

**Resolved — RQ-11 contractual** (was: open question on double-bucketing for goal γ). Per ARCHITECTURE.md §RQ-11 `min_paths_per_strategy` definition: "if multiple buckets co-occur, the path counts once for each". The fixture's `kinematic ≥ 1, energy ≥ 1` for γ relies on this rule; the bucketer must implement it. No fixture change. Implementer note: this is a unit-test target for the strategy bucketer (`tests/path_discovery/test_strategy_buckets.py` or similar).

**Resolved — convention** (was: should `kinematics.velocity_magnitude_2d` be in γ's `must_contain`?). **Omit.** Pattern: `must_contain` lists architecturally significant families that are likely to silently disappear in a regression; bridge/identity families (`velocity_magnitude_2d`, `inclined_plane.velocity_magnitude_definition`, structural composition) are already enforced indirectly because their absence breaks the goal-reachability chain on which `expected_goal_value` depends. Same pattern across `multi_goal_simple` γ, `inclined_smooth` α, `inclined_rough_up` α (see resolutions below). Add only if a future regression actually slips past `expected_goal_value` — not preemptively.

---

## `inclined_smooth` — notes

**Numerical answer**: `vs|base_1|b1 = +sqrt(40) ≈ 6.324555320336759 m/s`

**Sign rationale** (critical for this fixture): `vs` is the **signed** slope-frame velocity. OD-2 fixes `+s` as down the slope, so a body sliding down the slope must have `vs > 0`. The `expected_goal_value` is therefore `+6.3246`, **not** the unsigned magnitude `6.3246` (which would be the value of `vm|base_1|b1`). A regression that flipped the sign of `inclined_plane.velocity_sign_down` (the `vs = +vm` rule, gated by `sliding_down` per ARCHITECTURE.md §`inclined_plane_laws.py` "velocity_magnitude_rules" subsection) would surface here as a failed `expected_goal_value` check while `min_paths_per_strategy` still passes — exactly the kind of bug the pinned signed value catches.

**Why both `y|top_0|b1 = 2` and `y|base_1|b1 = 0` are in `known`**: the energy strategy for goal α requires `Ug` at both phases. `h = ds·sin(phi) = 4·sin(30°) = 2 m` is the height of the top above the base; choosing the base as the `y = 0` reference plants `y|top_0 = +2` and `y|base_1 = 0`. Per `energy.gravitational_pe_definition` (ARCHITECTURE.md §`energy_laws.py` "energy_gravitational_pe_definition_rules"), the LLM is responsible for emitting `y` values at each phase using the stated reference level. Without these emissions, `Em|top_0` cannot be computed and the energy strategy bucket is empty — collapsing the test to a single newton-only path.

**Why `vs|top_0|b1 = 0` and not `vx`/`vy`**: on `inclined_plane` segments, the v3 architecture uses slope-frame state quantities (`vs`, `as`, `ds`) and explicitly excludes the world-frame horizontal kinematic families (per ARCHITECTURE.md §`regime_rule_registry.py` "New tag: `inclined_plane`" — `kinematics.const_accel` is in the tag's `excludes` set). The slope-frame counterpart is `inclined_plane.kinematics_const_accel`. Emitting `vx` or `vy` at top would be wrong-frame for this regime and would not feed any rule in this segment.

**Strategy bucketing expectations** (lower bounds — `>=` semantics per RQ-11):
- α has two independent paths, both bucketed (and double-counting allowed when buckets co-occur per RQ-11 D-2):
  1. **Newton path** — `inclined_plane.gravity_decomposition` (gs = g·sin(phi) = 5, gn = g·cos(phi)) + `inclined_plane.slope_force_sum` (fns = m·gs = 10, no friction term, no external indexed forces) + `inclined_plane.newton_slope` (as = fns/m = 5) + `inclined_plane.kinematics_const_accel` (vs² = vs0² + 2·as·ds = 40) + `inclined_plane.velocity_magnitude_definition` and `inclined_plane.velocity_sign_down` for sign closure (vs = +sqrt(40)). All families are `inclined_plane.*` ⇒ `newton` bucket per RQ-11 strategy bucketing rules.
  2. **Energy path** — `energy.kinetic_definition` (Ek_top = 0 from vm_top = 0 via `inclined_plane.velocity_magnitude_definition` forward `vm = sqrt(vs²) = 0`) + `energy.gravitational_pe_definition` (Ug_top = m·g·y_top = 40) + `energy.mechanical_definition` (Em_top = 40) + `energy.mechanical_conservation` (segment is `no_friction` AND has no external indexed forces — both gating conditions met per ARCHITECTURE.md §`regime_rule_registry.py` "Extended existing tags for mechanical energy conservation") + `energy.gravitational_pe_definition` and `energy.mechanical_definition` inverse for Ek_base = 40 + `energy.kinetic_definition` inverse (vm_base = sqrt(40)) + `inclined_plane.velocity_sign_down` (vs_base = +vm_base). Co-occurring `energy.*` and `inclined_plane.*` ⇒ counts in both `energy` and `newton` buckets per RQ-11 D-2.

**`must_contain` rationale**: lists the architecturally significant families that the BFS **must** exercise — the slope-frame Newton chain (`gravity_decomposition` + `path_geometry` + `kinematics_const_accel` + `velocity_magnitude_definition`) and the full atomic energy decomposition (`mechanical_conservation` + `kinetic_definition` + `gravitational_pe_definition` + `mechanical_definition`). The `slope_force_sum` and `newton_slope` families are **not** listed — leaving room for a future shortcut (e.g. "smooth incline ⇒ as = g·sin(phi) directly") to land without breaking the test.

**`must_not_contain` notes**: the cross-cutting v2-shortcut guards (`rough_surface.*`, `energy.gravity_conservation`) suffice. We do **not** add `energy.mechanical_conservation` to the deny-list — this segment is genuinely conservative (smooth + free of external indexed forces), so the conservation rule **should** fire. That guard is reserved for dissipative-segment fixtures (`inclined_rough_up`, `multi_segment_friction` segment 1).

**Resolved — goal-quantity enforces** (was: should `inclined_plane.velocity_sign_down` be in `must_contain`?). **Omit.** The goal quantity is `vs|base_1|b1` (signed slope velocity, OD-2). The BFS reaches it only by firing `inclined_plane.velocity_sign_down` (the `vs = +vm` rule on `sliding_down`); any path that produced this exact symbol must have used the family. The goal-reachability check + signed `expected_goal_value = +sqrt(40)` together pin the rule's firing without listing it explicitly. Same pattern as `inclined_rough_up` (`velocity_magnitude_definition`).

---

## `inclined_rough_up` — notes

**Numerical answer**: `ds|launch_0|stop_1|b1 = −50/(5+√3) ≈ −7.427157255525279 m`

Exact form: `ds = −50/(5+√3) = −25·(5−√3)/11`. The `25·(5−√3)/11` rationalised form is what surfaces if the BFS does symbolic simplification before evaluating; the floating-point value is the same.

**Sign rationale (the whole point of the fixture)**: per OD-2, `+s` is **down** the slope, so a body moving up the slope has `vs < 0` and travels `ds < 0`. The initial velocity 10 m/s up the slope is therefore `vs|launch_0 = −10`, and the displacement to the stopping point is `ds < 0`. The `expected_goal_value = −7.4272` (signed, negative) is what catches:
- LLM regression: «extracted `ds` as unsigned distance `+7.4272`» — a very common bug because Greek statements always say "διανύει απόσταση" (a magnitude), not signed displacement.
- Solver regression: `inclined_plane.fs_friction_up` accidentally returning `−f` instead of `+f` (which would flip the sign of the slope-force-sum and produce `ds = +7.4272`).
- Tag regression: a `sliding_up` segment that accidentally fires `inclined_plane.fs_friction_down` instead.

**`fs_friction` sign for `sliding_up`** (per ARCHITECTURE.md §`inclined_plane_laws.py` "Slope axis" / "Friction sign rules"): the body moves in `−s`, friction opposes motion ⇒ friction acts in `+s` ⇒ `fs_friction = +f` (positive). Combined with `slope_force_sum`: `fns = m·gs + fs_friction` (both contributions in `+s`, both positive). Then `as = fns/m = +(g·sin(φ) + μ·g·cos(φ))` — positive deceleration that brings the upward-moving body to rest, then in principle reverses it (out of scope for this fixture; the segment ends at `stop_1`).

**Why `vs|stop_1|b1 = 0` is in `known`**: the «στιγμιαία ακινητοποίηση» (momentary stop) is a defining boundary condition. There is **no** `STOP` event in `PhysicsEvent` (the enum is restricted to `APEX`, `GROUND_IMPACT`, `SAME_LEVEL` per D-3) — initial/boundary conditions like this are emitted directly to `known` per the D-1 cross-cutting bullet. Without this emission, the goal `ds|launch_0|stop_1` is underdetermined: the BFS has no closure on the upper end of the kinematic relation `vs² = vs0² + 2·as·ds`.

**Why `energy.mechanical_conservation` is in `must_not_contain` here but not in `inclined_smooth`**: this segment is **dissipative** — `rough_surface` is in the regime tags and `dynamics.friction` fires (`f = μ·n > 0`). Per ARCHITECTURE.md §`regime_rule_registry.py` "Extended existing tags for mechanical energy conservation", `energy.mechanical_conservation` is gated by (a) `no_friction` OR `free_flight` AND (b) zero external indexed forces. Condition (a) fails here. The deny-list catches a regression where the gating accidentally lets the rule fire on dissipative segments — which would silently produce wrong answers (e.g. `½·m·vs0² = m·g·h` ignoring friction work, giving `ds ≈ −10 m` instead of `−7.43 m`).

**The correct energy chain on a dissipative segment** is **work-energy theorem**, not mechanical conservation:
- `energy.work_energy_theorem`: `W_net = Ek_end − Ek_start`
- `energy.work_net_sum` (atomic decomposition): `W_net = W_gravity + W_friction` (no external indexed forces ⇒ no `W_Fi` term)
- `energy.work_gravity`: `W_gravity = −m·g·dy` (with `dy = −ds·sin(φ)` via `inclined_plane.path_geometry`, so `W_gravity = +m·g·ds·sin(φ)`; for `ds < 0`, `W_gravity < 0` — gravity does negative work as the body climbs ✓)
- `energy.work_friction_inclined`: `W_friction = fs_friction · ds = (+f)·(negative ds) < 0` (dissipative — friction does negative work; see ARCHITECTURE.md §`energy_laws.py` "Work of friction on an inclined surface" for sign cancellation across `sliding_up`/`sliding_down`)
- `energy.kinetic_definition`: `Ek = ½·m·vm²` at both phases, with `vm` reached via `inclined_plane.velocity_magnitude_definition` (`vm = sqrt(vs²)`)

**Numerical sanity (energy cross-check)**:
- `Ek_launch = ½·2·10² = 100 J`, `Ek_stop = 0` ⇒ `ΔEk = −100 J`
- `n = m·g·cos(30°) = 10√3 ≈ 17.32 N`, `f = μ·n = 2√3 ≈ 3.464 N`
- `dy = −ds·sin(30°) = −(−7.4272)·0.5 = +3.7136 m` (body climbed)
- `W_gravity = −2·10·3.7136 ≈ −74.272 J` ✓ (negative, gravity opposes climb)
- `W_friction = (+2√3)·(−7.4272) ≈ −25.728 J` ✓ (dissipative)
- `W_net = −100 J` ✓ matches `ΔEk`

**Strategy bucketing expectations** (lower bounds — `>=` semantics per RQ-11):
- α has two independent paths, both bucketed (and double-counting allowed when buckets co-occur per RQ-11 D-2):
  1. **Newton path** — `inclined_plane.gravity_decomposition` + `inclined_plane.perp_force_sum` + `inclined_plane.perp_equilibrium` (n = m·gn) + `dynamics.friction` (f = μ·n) + `inclined_plane.fs_friction_up` (fs_friction = +f) + `inclined_plane.slope_force_sum` (fns = m·gs + fs_friction) + `inclined_plane.newton_slope` (as = fns/m) + `inclined_plane.kinematics_const_accel` (vs² = vs0² + 2·as·ds, solve for `ds`). Mix of `inclined_plane.*` and `dynamics.*` ⇒ all bucket as `newton` per RQ-11 strategy bucketing rules.
  2. **Energy path** — work-energy theorem chain as detailed above. Co-occurring `energy.*` and `inclined_plane.*` (the `path_geometry` and `velocity_magnitude_definition` bridges) ⇒ counts in both `energy` and `newton` buckets per RQ-11 D-2.

**`must_contain` rationale**: lists the architecturally significant families that the BFS **must** exercise — the slope-frame Newton chain (`gravity_decomposition` + `fs_friction_up` + `kinematics_const_accel` + `dynamics.friction`) and the dissipative energy chain (`work_friction_inclined` + `work_energy_theorem` + `work_gravity` + `kinetic_definition`). The choice of `fs_friction_up` over the symmetric `fs_friction_down` is the key sign-discriminator — listing it explicitly catches a regression where `sliding_up` accidentally activates the wrong friction-sign rule.

**Resolved — goal-quantity enforces** (was: should `inclined_plane.velocity_magnitude_definition` be in `must_contain`?). **Omit.** The energy path needs `vm` to compute `Ek = ½·m·vm²`, and on inclined segments the only bridge from `vs` to `vm` is `inclined_plane.velocity_magnitude_definition`. The goal quantity (`ds|launch_0|stop_1|b1`) plus the signed `expected_goal_value = −7.4272…` together force the energy chain to close through this bridge if the energy strategy bucket is to count. Same pattern as `inclined_smooth` (`velocity_sign_down`).

---

## `multi_segment_friction` — notes

**Numerical answer**: `vx|end_2|b1 = +sqrt(7) ≈ 2.6457513110645907 m/s`

**Why this fixture exists** (the architectural raison d'être): this is the **#1 v2 correctness bug fix**. In v2, `resolve_rule_families_from_segments()` resolved rule families by computing `union(includes) − union(excludes)` across **all** segments globally. With a multi-segment exercise like this one, `no_friction` (in segment 2's tags) would exclude `flat.fx_friction_*` from the unified rule pool — including segment 1, which actually has friction. Result: BFS treats both segments as smooth, computes `ax = 0` everywhere, and returns `vx_end = vx_start = 5 m/s`.

The v3 fix (per ARCHITECTURE.md Design Goal #4 and §RQ-11 row): rule families resolved **per segment** via `resolve_segment_rule_families()`, never globally. Each segment carries its own activated rule set; `no_friction` on segment 2 has zero effect on segment 1. The buggy `resolve_rule_families_from_segments()` is **not** ported to v3 (see ARCHITECTURE.md §`regime_rule_registry.py` end-of-section bullets, which explicitly mark `resolve_rule_families_from_segments()` as «not written»).

**The regression-failure value**: if per-segment gating breaks, BFS returns `5.0` instead of `2.6458`. The pinned `expected_goal_value = 2.6457513110645907` evaluated via `quantities_equal()` (per `ARCHITECTURE.md §IBD-4`, `rel_tol=1e-6`, `abs_tol=1e-9`) produces a clean fail — `5.0` differs from `2.6458` by ~89% relative, far exceeding both tolerances. This is the canonical regression test for the bug.

**Initial conditions**:
- `vx|start_0|b1 = 5`, `vy|start_0|b1 = 0` — body moves horizontally to the right. Both components are emitted to `known` per the cross-cutting rule (vertical-only OR horizontal launch emits both components).
- `y|start_0|b1 = 0`, `y|transition_1|b1 = 0`, `y|end_2|b1 = 0` — flat horizontal motion with reference `y = 0` at the contact plane. Required for `dy = 0` per segment, which makes `W_gravity = 0` (essential for the energy chain to close cleanly without intermediate height calculations) and lets `flat.fy_equilibrium` fire (per ARCHITECTURE.md §`dynamics_laws.py` "flat_fy_equilibrium_rules": gated on `contact` AND no `inclined_plane` AND no `vertical_motion`).

**Why `contact` is in BOTH segments' tags**: the `contact` tag activates `flat.fy_force_sum` + `flat.fy_equilibrium` which produce `n` (the normal force) per ARCHITECTURE.md §`regime_rule_registry.py` "Extended `contact` tag for flat-surface y-axis force balance". Without `contact`, the BFS cannot derive `n` ⇒ cannot derive `f = μ·n` (via `dynamics.friction`) ⇒ cannot derive `fx_friction = −f` (via `flat.fx_friction_moving_right`) ⇒ segment 1's friction physics is unreachable. Even on the smooth segment 2, `contact` is appropriate because the body still rests on a surface — there is just no friction.

**Why `moving_right` only on segment 1, not on segment 2**: per ARCHITECTURE.md §`dynamics_laws.py` "Flat-surface x-axis friction" (paragraph on mutually-exclusive `moving_right`/`moving_left` tags), motion-direction tags are **mutually exclusive — exactly one per rough flat segment**. They are emitted **only on `rough_surface` segments**, not on `no_friction` segments where the friction sign is irrelevant. Segment 2 has `no_friction` ⇒ no motion-direction tag.

**Why both `kinematics.const_accel` AND `kinematics.uniform` are in `must_contain`**: this is the **per-segment gating discriminator**. The two segments have different regimes — segment 1 is `constant_acceleration` (decelerating from friction), segment 2 is `uniform_velocity` (smooth, no force ⇒ ax = 0). Each segment's rule pool must include the regime-appropriate kinematic family.
- If BFS only emits `kinematics.const_accel` (treating both segments uniformly), the per-segment gating is **partially** broken — segment 2 should fire `kinematics.uniform` but doesn't.
- If BFS only emits `kinematics.uniform`, segment 1's `vx² = vx0² + 2·ax·dx` relation cannot fire (uniform doesn't have an `ax` term) and the kinematic chain breaks at the transition.

Listing both in `must_contain` forces the BFS to fire **different** kinematic rules on the **two different segments**, which is exactly what per-segment gating is supposed to enable.

**Why `energy.mechanical_conservation` is in `must_contain` (not deny)**: segment 2 is conservative (`no_friction` AND zero external indexed forces), so `energy.mechanical_conservation` **should** fire on segment 2's pair `(transition_1, end_2)`. Per ARCHITECTURE.md §`regime_rule_registry.py` "Extended existing tags for mechanical energy conservation", the conservation rule is gated **per-segment**, not globally — so even though segment 1 is dissipative, segment 2 is allowed to use conservation. This is the **mirror-image** test of the per-segment gating: just as `flat.fx_friction_moving_right` must fire on segment 1 (despite segment 2 being no_friction), `energy.mechanical_conservation` must fire on segment 2 (despite segment 1 being rough). The fixture exercises the gating in **both directions**.

**Numerical derivation**:
- **Segment 1 (rough)**:
  - `flat.fy_force_sum` + `flat.fy_equilibrium` (with `fy1 = 0`, no external vertical force): `fny = n − w = 0` ⇒ `n = m·g = 20 N`.
  - `dynamics.friction`: `f = μ·n = 0.3·20 = 6 N`.
  - `flat.fx_friction_moving_right`: `fx_friction = −f = −6 N` (signed, opposing `+x` motion).
  - `dynamics.collinear_force_sum` (with friction term, no external indexed forces): `fnx = fx_friction = −6 N`.
  - `dynamics.newton_axis`: `ax = fnx/m = −3 m/s²`.
  - `kinematics.const_accel`: `vx² = vx0² + 2·ax·dx = 25 + 2·(−3)·3 = 25 − 18 = 7` ⇒ `vx|transition_1 = +sqrt(7) ≈ 2.6458` (positive — body still moves right at the transition).
- **Segment 2 (smooth, uniform)**:
  - `kinematics.uniform`: `vx|end_2 = vx|transition_1 = sqrt(7)` (no acceleration ⇒ velocity unchanged).
  - **Cross-check via energy**: segment is conservative. `Ek|transition_1 = ½·2·7 = 7 J = Ek|end_2` (conservation, `dy = 0` so `Ug` doesn't change either). `vx|end_2 = sqrt(2·7/2) = sqrt(7)` ✓.

**Energy path verification** (full chain through both segments):
- `Ek|start_0 = ½·m·vx0² = 25 J`.
- Segment 1: `W_friction = fx_friction · dx = (−6)·3 = −18 J`. `W_gravity = −m·g·dy = 0` (dy=0). `W_net = −18 J`.
- `energy.work_energy_theorem` on seg 1: `ΔEk = W_net = −18 J` ⇒ `Ek|transition_1 = 25 − 18 = 7 J` ⇒ `vm|transition_1 = sqrt(7)`. With `vy = 0` (uniformly horizontal), `vx|transition_1 = sqrt(vm² − vy²) = sqrt(7)` ✓.
- Segment 2: `energy.mechanical_conservation` fires (conservative). `Em|transition_1 = 7 + 0 = 7 J = Em|end_2` ⇒ `Ek|end_2 = 7 J` ⇒ `vx|end_2 = sqrt(7)` ✓.

**Strategy bucketing expectations** (lower bounds — `>=` semantics per RQ-11):
- α has two independent paths, both bucketed (and double-counting allowed when buckets co-occur per RQ-11 D-2):
  1. **Newton path** — `flat.*` (fy_force_sum, fy_equilibrium, fx_friction_moving_right) + `dynamics.*` (friction, collinear_force_sum, newton_axis) + `kinematics.const_accel` (seg 1) + `kinematics.uniform` (seg 2). Mix of `flat.*`, `dynamics.*`, and `kinematics.*` ⇒ counts in `newton` AND `kinematic` buckets.
  2. **Energy path** — `energy.*` (work_friction_flat, work_energy_theorem, kinetic_definition, mechanical_conservation) + bridges from `flat.*`, `dynamics.*`, `kinematics.*`. Co-occurring multiple buckets ⇒ counts in `energy`, `newton`, AND `kinematic`.
- Conservative `min_paths_per_strategy = {"newton": 1, "energy": 1}` — the `kinematic` bucket is **not** required, leaving room for solver implementations that bucket strictly by dominant family.

**`must_contain` rationale**: lists the architecturally significant families that the BFS **must** exercise — the full Newton chain on the rough segment (`flat.fy_force_sum` + `flat.fy_equilibrium` + `dynamics.friction` + `flat.fx_friction_moving_right` + `dynamics.collinear_force_sum` + `dynamics.newton_axis` + `kinematics.const_accel`), the `kinematics.uniform` family on the smooth segment, and the energy chain through both segments (`energy.work_friction_flat` + `energy.work_energy_theorem` + `energy.kinetic_definition` + `energy.mechanical_conservation`). The two key per-segment-gating discriminators — `flat.fx_friction_moving_right` (must fire on seg 1 despite seg 2 being `no_friction`) and `energy.mechanical_conservation` (must fire on seg 2 despite seg 1 being `rough_surface`) — are both explicitly listed.

**`must_not_contain` rationale**: same default v2-shortcut guards as the prior fixtures. We do **not** add `energy.mechanical_conservation` to the deny-list here — it must fire on segment 2 (see above). The per-segment gating means the rule's presence in **at least one** segment's rule pool is correct; only its presence in segment 1 would be a regression, but the rule-family-presence check is over the entire PathTree, not per-segment, so we cannot deny it globally without breaking the segment-2 chain.

**Resolved — separate family** (B4, was: is `kinematics.uniform` a registered family or a special case of `const_accel(ax=0)`?). **Separate family.** Per ARCHITECTURE.md §"core_laws.py — parametric kinematic primitives" → "Family attribution" subsection: `_kinematics_1d_uniform` emits rules with `family="kinematics.uniform"` distinct from `kinematics.const_accel`. The decision matches the curriculum (Α' Λυκείου Κεφ. 1.1 vs 1.2 are different chapters), the inclined-plane precedent (`inclined_plane.kinematics_uniform` already separate), and the matcher's skill-discrimination needs. This fixture's `must_contain_rule_families: ["kinematics.const_accel", "kinematics.uniform"]` is therefore well-founded — segment 1 (`constant_acceleration` tag) emits `kinematics.const_accel` rules, segment 2 (`uniform_velocity` tag) emits `kinematics.uniform` rules; the assertion catches a regression where the per-segment gating collapses both segments to a single family.

---

## `two_body_contact_flat` — notes

**Numerical answers**:
- α: `ax|start_0|end_1|b1 = 4.0 m/s²`
- β: `F1|start_0|end_1|b2 = 8.0 N`

These match the worked example in ARCHITECTURE.md §`interaction_rules.py` "Worked example — body A pushes body B (F on A)" verbatim — this fixture is the executable form of that documented example.

**Force-index convention (the architectural decision under test)** — per ARCHITECTURE.md §`prompt_builder.py` "Rules that remain in v3 prompt" → "Force indices on interaction forces":
- `F1|...|b1` = the **external applied force** on A (the «hand push» in physical terms): magnitude 20 N, angle 0° (horizontal, in `+x`).
- `F2|...|b1` = the **interaction force** that B exerts on A (Newton-third reaction): magnitude unknown (BFS solves), angle 180° (horizontal, opposing motion). Pre-emitting `th_F2|b1 = 180` is essential — without the angle the BFS cannot decompose `F2` into `fx2`, and the body-A Newton equation cannot close.
- `F1|...|b2` = the **interaction force** that A exerts on B: magnitude unknown (= goal β), angle 0° (horizontal, along motion). On B, this is `F1` (not `F2`) because B has no external applied force — the interaction is its only force, and per ARCHITECTURE.md §`prompt_builder.py` "Force indices on interaction forces" «if a body has ONLY an interaction force, that force is index 1».
- Note that `F1` and `F2` are **per-body indices** — `F1|b1` ≠ `F1|b2`. They are different scoped quantities. The N3 pair `force_index_a=2, force_index_b=1` links `F2|b1` to `F1|b2` by matching index slots, not by a global force registry.

**Why `interactions: []` and not an `InteractionSpec`**: per the canonical taxonomy, `InteractionSpec(kind="encounter"/"overtake"/"collision")` describes **discrete events** at a specific phase checkpoint — bodies meeting, passing, colliding. Sustained contact pushing is **not** an encounter; it is a coupling that holds across an entire segment. The right encoding for sustained contact is the combination `RelationSpec(kind="same_ax", ...)` + `NewtonThirdLawPair(...)`, both covering the same segment. This is the **two-edge condition** documented in ARCHITECTURE.md §`interaction_rules.py` "Generator 2 — composite_system_newton_rules" → algorithm step "Step 1: build undirected graph": composite-Newton emission requires both an N3 pair AND a `same_ax`/`same_as` relation on the same segment. Either alone is insufficient.

**Why both `BodyTimeline`s have identical phase names (`start_0`, `end_1`)**: per Stage 2 validator rule #9 (ARCHITECTURE.md §`interaction_rules.py` algorithm comment "validated in Stage 2 to appear in BOTH body_a's and body_b's timelines"), the `segment` tuple in a `NewtonThirdLawPair` must appear in both `body_a`'s and `body_b`'s timelines. Bodies are allowed independent phase names (per OD-4) but in this fixture they share — this is the simplest schema that satisfies the validator and matches the physical situation (both bodies at the same checkpoints in time).

**Why `same_ax` and not `same_as`**: per ARCHITECTURE.md §`encounter_rules.py` `RelationSpec.kind` table, `same_ax` is the world-frame (flat) version, `same_as` the slope-frame version. Both bodies are on flat horizontal ground ⇒ `same_ax`. Using `same_as` would be a frame mismatch (no inclined plane present) and would fail the connected-component detection.

**Numerical derivation (the worked example)**:
- **Composite system detection**: bodies {1, 2} form a connected component because (i) the N3 pair `(start_0, end_1, body_a=1, body_b=2)` covers the segment, AND (ii) the `same_ax` relation covers the same segment with body_a=1, body_b=2. Both edge conditions met ⇒ `composite_system_newton_rules` emits the composite Newton equation.
- **External-vs-internal classification** (per ARCHITECTURE.md §`interaction_rules.py` "Internal vs external classification" paragraph): any force whose `force_index` appears in an N3 pair where both bodies are in the component is **internal**. Here `F2|b1` and `F1|b2` are linked by the N3 pair ⇒ both internal (cancel in composite). `F1|b1` is **not** in any N3 pair ⇒ external. Result: `external_forces = {F1|b1 = 20 N at 0°}`, `Σm = 3 + 2 = 5 kg`.
- **Goal α**: `dynamics.force_decomposition` on b1: `fx1|b1 = F1·cos(0°) = +20`. `cross_body.composite_system_newton` (representative body = min(component) = b1): `ax|...|b1 = sum(external_fx) / Σm = 20/5 = 4 m/s²` ✓.
- **Goal β** (chain through body 2):
  - `cross_body.shared_acceleration` (from `same_ax`): `ax|...|b2 = ax|...|b1 = 4`.
  - `dynamics.newton_axis` on b2: `fnx|b2 = m_B · ax|b2 = 2·4 = 8`.
  - `dynamics.collinear_force_sum` on b2 (no friction, only F1): `fnx|b2 = fx1|b2` ⇒ `fx1|b2 = 8`.
  - `dynamics.force_decomposition` inverse on b2: `F1|b2 = fx1|b2 / cos(th_F1|b2) = 8/1 = 8 N` ✓.

**Cross-check via body 1 isolation** (an independent path also generates β):
- `dynamics.newton_axis` on b1: `fnx|b1 = m_A · ax|b1 = 3·4 = 12`.
- `dynamics.collinear_force_sum` on b1: `fnx|b1 = fx1|b1 + fx2|b1` ⇒ `fx2|b1 = 12 − 20 = −8` (signed, opposing motion as expected).
- `dynamics.force_decomposition` inverse on b1: `F2|b1 = fx2|b1 / cos(th_F2|b1) = −8 / cos(180°) = −8/(−1) = +8 N` ✓.
- N3 pair sanity: `fx_action + fx_reaction = fx1|b2 + fx2|b1 = 8 + (−8) = 0` ✓.

**Strategy bucketing expectations** (lower bounds — `>=` semantics per RQ-11):
- α: composite Newton path uses `cross_body.composite_system_newton` + `dynamics.force_decomposition`. Bucket coverage: `cross_body` (from `cross_body.*`) AND `newton` (from `dynamics.*`) per RQ-11 D-2 double-bucketing. `min_paths_per_strategy = {"cross_body": 1, "newton": 1}` is met by this single path.
- β: there are **two** independent paths, both bucketed in `cross_body` and `newton`:
  1. **Composite + body-2 isolation**: composite ⇒ `ax|b1` ⇒ `cross_body.shared_acceleration` ⇒ `ax|b2` ⇒ `dynamics.newton_axis` on b2 ⇒ `fx1|b2` ⇒ `dynamics.force_decomposition` ⇒ `F1|b2`. Mix of `cross_body.*` and `dynamics.*` ⇒ both buckets.
  2. **Body-1 isolation + N3 link**: composite ⇒ `ax|b1` ⇒ `dynamics.newton_axis` on b1 (with N3-derived `fx2|b1`) ⇒ `cross_body.newton_third_law` linking ⇒ `fx1|b2 = −fx2|b1 = 8` ⇒ `dynamics.force_decomposition` ⇒ `F1|b2`. Mix of `cross_body.*` (`composite_system_newton`, `newton_third_law`) and `dynamics.*` ⇒ both buckets.

  The two paths are independently valid and the BFS should find both. `min_paths_per_strategy = {"cross_body": 1, "newton": 1}` is the conservative minimum (1 path, double-counted).

**`must_contain` rationale (different per goal)**:
- **α** lists only `cross_body.composite_system_newton` and `dynamics.force_decomposition`. The `cross_body.shared_acceleration` family is **deliberately omitted** here: that rule fires `ax|b2 = ax|b1` only **after** `ax|b1` is found, so it is not in the path **leading to** the α goal. Per RQ-11 contract («every family ID listed here must appear in at least one PathStep across **this goal's** PathTree»), including it would cause a false failure even when the test correctly passes. The `cross_body.newton_third_law` family is similarly omitted — it's used in path #2 of β (cross-checking through body 1), not in α's path.
- **β** lists the full chain: `cross_body.composite_system_newton` (to derive `ax`), `cross_body.shared_acceleration` (to propagate `ax|b1 → ax|b2`), `cross_body.newton_third_law` (the alternative chain through body 1), `dynamics.newton_axis` (Newton's 2nd law on the per-body level), `dynamics.collinear_force_sum` (sum of fx components), `dynamics.force_decomposition` (the F↔fx,fy bridge). All six are demonstrably in at least one of β's two paths.

**Resolved — convention** (was: should `flat.fy_force_sum` / `flat.fy_equilibrium` be in `must_contain`?). **Omit.** These families fire as side-effects on both bodies' segments (`contact` tag present, no `inclined_plane`) but derive `n|b1` / `n|b2` which are not needed for α or β (smooth surfaces, no friction in the chain). `must_contain` lists families on the goal-leading path; pure side-effect families are excluded. Matches α-side convention.

**Resolved — single rule per axis** (was: does `cross_body.composite_system_newton` produce single or multiple rule variants per component?). Per ARCHITECTURE.md §`interaction_rules.py` "Generator 2 — composite_system_newton_rules" (Step 5 of the algorithm): **one** Newton equation per axis, keyed to `rep_body = min(component)` plus its inverses (one per external force, one per mass). No per-body composite duplicates. The fixture's `min_paths_per_strategy.cross_body ≥ 1` is consistent with both possible implementations, but the spec is unambiguous on single-keyed.

---

## `encounter_simple` — notes

**Purpose**: this fixture exists **specifically to exercise the encounter machinery** — `InteractionSpec` → `RelationSpec` mapping in `mappers.py`, the `cross_body.encounter_linking` rule family, and the bidirectional `same_dt` linking that comes from `shared_time_from`. Without a fixture that emits an `InteractionSpec`, the mapper code path is untested and the `axes` / `shared_time_from` field semantics drift unverified.

**Numerical answer**: `dt|drop_0|meet_1|b1 = 1.0 s`

Exact derivation: body A starts at `y = 20`, `vy = 0`; body B starts at `y = 0`, `vy = +20`. Both in free fall: `y_A(t) = 20 − 5t²`, `y_B(t) = 20t − 5t²`. Same-height encounter: `20 − 5t² = 20t − 5t²` ⇒ `20 = 20t` ⇒ `t = 1 s`. The `−5t²` terms cancel because both bodies share the same gravitational acceleration; this makes the linear-algebra solve clean and the `expected_goal_value = 1.0` insensitive to floating-point precision.

**Why two `BodyTimeline`s with different phase names (`drop_0` vs `launch_0`)**: each body has its own narrative of motion (A drops, B launches upward) and the LLM names phases per-body per OD-4 («bodies are allowed independent phase names»). The `InteractionSpec` reconciles them by mapping each body to its own phase id at the encounter point: `body_phases = {1: "meet_1", 2: "meet_1"}`. The `meet_1` name happens to coincide between the two bodies — that is acceptable but not required (the validator checks that each body's `body_phases[i]` is in body `i`'s timeline; cross-body name overlap is irrelevant).

**Why `axes=["y"]` and not `["x", "y"]`**: both bodies have `vx = 0` and no horizontal kinematics. The encounter is genuinely 1D in `y`. Adding `same_x` would emit a vacuous rule (`x|meet_1|b1 ↔ x|meet_1|b2`) where neither side ever has a value — the BFS would never fire it but the rule pool is bloated unnecessarily. The mapper spec (see §`mappers.py` `to_parsed_exercise` axes-handling) accepts axes-restricted encounters; this is the canonical case.

**Why `shared_time_from` is set**: the statement says «Την ίδια στιγμή», which is the trigger for `shared_time_from = {1: "drop_0", 2: "launch_0"}` per the prompt rule. This produces `RelationSpec(kind="same_dt", body_a=1, body_b=2, phase_a="drop_0", phase_b="launch_0", end_phase_a="meet_1", end_phase_b="meet_1")` — the cross-body bridge that lets the BFS chain `dt|launch_0|meet_1|b2 ↔ dt|drop_0|meet_1|b1`. Without it, the two bodies' `dt` quantities are independent and the goal cannot close: solving body A's kinematics gives `dt_A` (using `dy_A = -20`, `vy_A = 0`, `g`), solving body B's kinematics gives `dt_B` (using `vy_B = 0` at meeting, `vy_B_initial = 20`, `g`), and without `same_dt` the BFS has no way to assert `dt_A = dt_B = 1` jointly. The encounter's defining property is that the two times **must** be equal.

**Why no `phase_events`**: «meet_1» is not a member of `PhysicsEvent` — it is a cross-body interaction marker handled via `InteractionSpec`, not a single-body observable event. Per the OQ-2 resolution: «multi-body constraints are not `PhysicsEvent`. They are expressed via `InteractionSpec`».

**Strategy bucketing expectations** (lower bounds — `>=` semantics per RQ-11):
- α has at least two paths bucketed across `kinematic` and `cross_body`:
  1. **Per-body kinematic chain** — body A: `kinematics.const_accel` solving `dy_A = vy_start·dt − ½·g·dt²` with `dy_A = y_A_meet − 20` from `structural.y_composition`. Body B: same family with `dy_B = y_B_meet − 0`. The `same_y` linking rule (`cross_body.encounter_linking`) ties the two `y_meet` values; `same_dt` ties the two `dt` values. Mix of `kinematics.*`, `structural.*`, `cross_body.*` ⇒ bucketed in `kinematic` AND `cross_body` per RQ-11 D-2 double-bucketing.
  2. **Direct same_dt closure** — once body A's kinematic chain produces `dt_A = 1`, the `cross_body.encounter_linking` `same_dt` rule produces `dt_B`. The path includes `kinematics.const_accel` + `cross_body.encounter_linking` (+ `structural.*` bridges). Same buckets.
- Energy strategy is **not** required (`min_paths_per_strategy` does not list `energy`). Both segments are conservative (free_flight, no external indexed forces) so `energy.mechanical_conservation` could fire, but the goal is `dt`, not a velocity/energy quantity — the energy chain reaches `Ek` but cannot close the time-of-meeting on its own without the kinematic chain anyway. Listing `energy ≥ 1` would be over-strict; omitting it leaves room for the implementation to find or skip energy paths transparently.

**`must_contain` rationale**: lists the architecturally significant families:
- `kinematics.const_accel` — both bodies' free-flight motion uses it
- `cross_body.encounter_linking` — emitted by `encounter_linking_rules` for both `same_y` and `same_dt`; this is the family the fixture is built to exercise
- `structural.y_composition` — bridges `dy ↔ y_start, y_end` for body A (and trivially body B); without it the kinematic chain cannot reach `dy` from the given absolute positions

**`must_not_contain` rationale**: cross-cutting v2-shortcut guards (`rough_surface.*`, `energy.gravity_conservation`). We do **not** add `cross_body.composite_system_newton` to the deny-list — the bodies are not in contact and no N3 pair exists, so `composite_system_newton_rules` will produce no rules naturally; no need to enforce its absence.

**Validator coverage**: this fixture exercises Stage 2 cross-reference checks specific to the encounter pipeline:
- `unknown_body_in_interaction` (would fire if `body_phases` referenced body 3)
- `unknown_phase_in_interaction` (would fire if `body_phases[1] = "meet_2"` which is not in body 1's timeline)
- `shared_time_from` validation (validator rule 9) — the per-body start phases must be valid
- `unknown_phase_in_relation` (after mapper conversion) — the produced `RelationSpec`s' phase fields must resolve

These are not regression tests in this fixture (the fixture is well-formed) but the offline fixture validator (`scripts/validate_fixtures.py`) does exercise them on every CI run — a future malformed fixture would surface here.

---

## Discoveries that should fold back into ARCHITECTURE.md

(Entries here represent feedback from fixture-writing that may indicate a
spec gap or ambiguity. Each is a candidate for a follow-up architecture PR.)

### D-1: Initial conditions emit to `known`, not via events — RESOLVED

**Original observation**: prompt_builder did not explicitly require
`vx = 0` emission for vertical drops; the LLM might correctly infer it,
but the spec did not enforce it.

**Strengthened during review**: the user pointed out that `FREE_FALL_DROP`
and `HORIZ_LAUNCH` were redundant events (both produced `vy_launch = 0`,
the same constraint, achievable by direct `known` emission). Removed both
from `PhysicsEvent`.

**Resolution**: prompt_builder now requires direct `known` emission for
all initial-condition components (full bullet folded into "Rules that
remain in v3 prompt"). `PhysicsEvent` is reserved for observable physical
events during motion (`APEX`, `GROUND_IMPACT`, `SAME_LEVEL`).

**Architecture changes**: see ARCHITECTURE.md
- `events.py — PhysicsEvent enum and constraints` (enum trimmed)
- `prompt_builder.py — Rules that remain in v3 prompt` (new bullet)
- `v2 Reference Notes — Why HORIZ_LAUNCH and FREE_FALL_DROP are not in PhysicsEvent` (rationale)

### D-2: Strategy bucketing rule for paths spanning event families — RESOLVED

The RQ-11 `min_paths_per_strategy` definition specifies bucketing by
"the highest-prefix family", but `events.*` is not in the canonical domain
list. Paths that include event-family steps (e.g. the `GROUND_IMPACT`
signed-`vy` fallback) need an explicit bucketing rule.

**Resolution**: event-family steps are passed through transparently and
the path is bucketed by its dominant non-event family. A path that closes
via `GROUND_IMPACT` after deriving `vm` from energy conservation is an
*energy* path that happens to use an event-based final step, not a separate
"events" strategy.

**Architecture change**: see ARCHITECTURE.md `RQ-11 expected_paths.json
schema` description, `min_paths_per_strategy` field clarification.

### D-3: `HORIZ_LAUNCH` / `FREE_FALL_DROP` removed from `PhysicsEvent` — RESOLVED

**Observation** (raised by user during fixture review of `free_fall_simple`):
`FREE_FALL_DROP` and `HORIZ_LAUNCH` produced the **same** constraint
(`vy_launch_phase = 0`) and were structurally indistinguishable from
emitting that quantity in `known` directly. They were initial-condition
markers dressed up as events. Real events (`APEX`, `GROUND_IMPACT`,
`SAME_LEVEL`) name observable physical moments with constraints the BFS
would otherwise be unable to derive — these two named neither.

**Resolution**: removed both from `PhysicsEvent`. Initial conditions emit
directly to `known`. See D-1 for the LLM-side discipline. The fix tightens
the `PhysicsEvent` abstraction (events are now genuinely "things that
happen during motion") and removes a v2-era redundancy.

### D-4: ParsedExercise becomes multi-goal (`goals: list[GoalSpec]`) — RESOLVED

**Observation** (raised by user mid-fixture cycle): real Greek high-school
exercises typically carry 2–4 sub-questions per statement (α, β, γ, ...).
The original `unknown: str` schema forced one ParsedExercise per
sub-question — paying for N LLM extractions on what is structurally one
exercise.

**Resolution**: `ParsedExercise.unknown: str` replaced with
`goals: list[GoalSpec]`. One `GoalSpec` per sub-question. The orchestrator
runs one BFS per goal from a shared base state plus per-goal `extra_known`,
returning `dict[goal_id, PathTree]`. Multi-question support without
multiple LLM extractions.

**Architecture changes**: see ARCHITECTURE.md
- `Multi-goal exercises` top-level section (full design rationale)
- `Core Data Structures` → `GoalSpec`, `ParsedExercise.goals`
- RQ-7 → `generate_path_trees` returning dict
- RQ-3 → shared base state + per-goal merge of `extra_known`
- RQ-9 → force indices extracted across all goals
- RQ-11 → `expected_paths.json` keyed by goal_id
- Stage 2 → 5 new error codes (`invalid_goal_quantity`, `duplicate_goal_id`,
  `empty_goals_list`, `invalid_goal_id_format`, `goal_extra_known_overrides_known`)
- Stage 3 → per-goal reachability + aggregate `_classify_outcome`
- Stage 4 → `build_gap_report` returns `dict[goal_id, GapReport]`
- DTOs → contract version bump v1 → v2; `path_tree` → `path_trees`
- Matcher contract → `TeacherOracle.path_trees: dict[str, PathTree]`
- Prompt builder → multi-goal extraction rule + per-goal `extra_known` semantics

**Fixture impact**: every fixture's `expected_paths.json` is now keyed by
`goal_id`. Single-question fixtures use a single key (e.g. `"alpha"`).
The `free_fall_simple` fixture migrated as part of this commit.

---

## Per-fixture coverage matrix (filled in as fixtures are authored)

| Fixture | v3.0 architectural decision tested | Status |
|---|---|---|
| `free_fall_simple` | `free_flight` regime, `GROUND_IMPACT` signed fallback, atomic energy decomposition (no `Ek = ½·m·vy²` shortcut), `dy`-via-y-composition chain | DRAFT — needs author review |
| `multi_goal_simple` | Multi-goal architecture: single ParsedExercise → 3 GoalSpecs (α: vy, β: dt, γ: Ek), 3 independent PathTrees, shared rule library, expected_paths.json keyed by goal_id, `Ek` emission as goal | DRAFT — needs author review |
| `projectile_45deg` | `projectile_launch_decomposition_rules` 6 variants, `APEX` event, `SAME_LEVEL` event, multi-segment energy conservation | DRAFT — needs author review |
| `inclined_smooth` | `inclined_plane_laws.py` whole module, slope-frame quantities (`vs`, `as`, `ds`), `inclined_plane.path_geometry` `ds↔dy` bridge, slope-frame energy conservation | DRAFT — needs author review |
| `inclined_rough_up` | `sliding_up` tag, `fs_friction = +f` signed convention, `energy.work_friction_inclined`, work-energy theorem on dissipative segment | DRAFT — needs author review |
| `multi_segment_friction` | Per-segment regime gating (the v2 `no_friction` global-exclude bug fix), `moving_right` tag, mixed regime sequence | DRAFT — needs author review |
| `two_body_contact_flat` | `composite_system_newton_rules`, `newton_third_law_linking_rules`, `same_ax` relation, force indices 1/2 convention | DRAFT — needs author review |
| `encounter_simple` | `InteractionSpec(type="encounter")` mapper conversion → `same_y` + `same_dt` `RelationSpec`s, `cross_body.encounter_linking` rule family, `shared_time_from` bidirectional time linking, two-body-different-phases timeline schema, vertical 1D encounter physics | DRAFT — needs author review |
