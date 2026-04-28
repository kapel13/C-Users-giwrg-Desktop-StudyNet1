# Acceptance fixtures — author notes

This file records non-obvious decisions and discoveries that emerged while
authoring the 6 acceptance fixtures specified in RQ-11. Each note is grounded
in a specific fixture; cross-references are by `<fixture_id>`.

The notes are NOT runtime data — they live alongside the fixtures so that
future authors and implementers understand the reasoning, not the conclusions
alone.

---

## Cross-cutting conventions

### `vx = 0` is emitted explicitly when motion is vertical-only

When the Greek statement says «αφήνεται» / «ρίχνεται κατακόρυφα» (vertical
release / vertical drop / vertical throw), the LLM must emit `vx|<phase_0>|b1
= 0` as a known. The `FREE_FALL_DROP` event sets `vy_launch_phase = 0` but
does NOT constrain `vx` (events.py spec). Without explicit `vx = 0`, the BFS
cannot derive `vm = sqrt(vx² + vy²)` at the launch phase, which blocks both
the energy-conservation chain (needs `Ek_drop = ½·m·vm²`) and the
`GROUND_IMPACT` signed-`vy` fallback (needs `vm` and `vx` at impact).

This is by design — `FREE_FALL_DROP` is a y-axis-only event. Multi-axis
constraints belong in the `known` dictionary, extracted by the LLM from
the surface text.

### `expected_goal_value` sign conventions

Signed quantities follow the world frame: +y up, +x right, +s down the slope.
Free-fall `vy` at impact is **negative** (descending). Quoting the value as
`-24.494…` (not `+24.494…`) catches sign-convention regressions that
`min_paths_per_strategy` cannot.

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

**Open question** (does NOT block fixture; flagged for implementer): does `projectile_horizontal_motion_laws` emit a rule that produces `vx_end = vx_start`? If yes, `vx_impact = 0` is reachable and the energy path closes cleanly via the `GROUND_IMPACT` fallback. If the rule is omitted (because `vx_end = vx_start` is "trivial"), the energy path collapses into a kinematic path that just chains `vy_end` directly, and the energy strategy bucket loses its independent path. This was assumed `yes` in this fixture; verify during implementation.

**Strategy bucketing reminder**: per RQ-11, paths are bucketed by the highest-prefix family appearing in the path's steps. The kinematic path uses only `kinematics.*` and `structural.*` families → `kinematic` bucket. The energy path uses `energy.*` (+ `derived_shortcuts.*` + `events.*`) families → `energy` bucket. The `GROUND_IMPACT` event family does not have a clear domain prefix; it's bucketed with the path's dominant non-event family (`energy.*` here).

---

## Discoveries that should fold back into ARCHITECTURE.md

(Entries here represent feedback from fixture-writing that may indicate a
spec gap or ambiguity. Each is a candidate for a follow-up architecture PR.)

### D-1: `vx = 0` extraction discipline for vertical drops

The current prompt_builder spec (line ~2186-2233) does not explicitly
instruct the LLM to emit `vx = 0` for vertical-drop / vertical-throw
exercises. The LLM may correctly infer this from «αφήνεται» but the spec
should make it a hard rule, since the energy path and the `GROUND_IMPACT`
signed fallback both depend on `vx` being available.

**Suggested doc update**: add a bullet to prompt_builder "Rules that remain
in v3 prompt": *"For vertical-only motion («αφήνεται», «ρίχνεται
κατακόρυφα», «εκτοξεύεται κατακόρυφα»), emit `vx|<launch_phase>|b1 = 0`
as a known. The `FREE_FALL_DROP` / `HORIZ_LAUNCH` events constrain `vy`
only — `vx` is the LLM's responsibility to extract from the surface text."*

### D-2: Strategy bucketing rule for paths spanning event families

The RQ-11 `min_paths_per_strategy` definition specifies bucketing by
"the highest-prefix family", but `events.*` is not in the canonical domain
list (line ~2615: `kinematics, dynamics, flat, inclined_plane, energy,
structural, cross_body`). Paths that include event-family steps (e.g. the
`GROUND_IMPACT` signed `vy` fallback) need an explicit bucketing rule.

**Resolution adopted in this fixture**: event family steps are bucketed
with the path's dominant non-event family. **Suggested doc update**: add
this rule to the strategy-bucketing description in RQ-11.

---

## Per-fixture coverage matrix (filled in as fixtures are authored)

| Fixture | v3.0 architectural decision tested | Status |
|---|---|---|
| `free_fall_simple` | `free_flight` regime, `GROUND_IMPACT` signed fallback, atomic energy decomposition (no `Ek = ½·m·vy²` shortcut), `dy`-via-y-composition chain | DRAFT — needs author review |
| `projectile_45deg` | `projectile_launch_decomposition_rules` 6 variants, `APEX` event, `SAME_LEVEL` event, multi-segment energy conservation | TODO |
| `inclined_smooth` | `inclined_plane_laws.py` whole module, slope-frame quantities (`vs`, `as`, `ds`), `inclined_plane.path_geometry` `ds↔dy` bridge, slope-frame energy conservation | TODO |
| `inclined_rough_up` | `sliding_up` tag, `fs_friction = +f` signed convention, `energy.work_friction_inclined`, work-energy theorem on dissipative segment | TODO |
| `multi_segment_friction` | Per-segment regime gating (the v2 `no_friction` global-exclude bug fix), `moving_right` tag, mixed regime sequence | TODO |
| `two_body_contact_flat` | `composite_system_newton_rules`, `newton_third_law_linking_rules`, `same_ax` relation, force indices 1/2 convention | TODO |
