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

**Open question** (does NOT block fixture; flagged for implementer): does `projectile_horizontal_motion_laws` emit a rule that produces `vx_end = vx_start`? If yes, `vx_impact = 0` is reachable and the energy path closes cleanly via the `GROUND_IMPACT` fallback. If the rule is omitted (because `vx_end = vx_start` is "trivial"), the energy path collapses into a kinematic path that just chains `vy_end` directly, and the energy strategy bucket loses its independent path. This was assumed `yes` in this fixture; verify during implementation.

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

**Open question for implementation review**: γ's `kinematic` strategy bucket depends on whether `energy.kinetic_definition` co-occurring with `kinematics.const_accel` triggers double-bucketing per the RQ-11 strategy bucketing rule ("if multiple buckets co-occur, the path counts once for each"). The fixture's `min_paths_per_strategy.kinematic ≥ 1` for γ assumes yes. If the strategy-bucketing implementation only counts the dominant bucket, this assumption needs to be reviewed when the BFS lands.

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
| `projectile_45deg` | `projectile_launch_decomposition_rules` 6 variants, `APEX` event, `SAME_LEVEL` event, multi-segment energy conservation | TODO |
| `inclined_smooth` | `inclined_plane_laws.py` whole module, slope-frame quantities (`vs`, `as`, `ds`), `inclined_plane.path_geometry` `ds↔dy` bridge, slope-frame energy conservation | TODO |
| `inclined_rough_up` | `sliding_up` tag, `fs_friction = +f` signed convention, `energy.work_friction_inclined`, work-energy theorem on dissipative segment | TODO |
| `multi_segment_friction` | Per-segment regime gating (the v2 `no_friction` global-exclude bug fix), `moving_right` tag, mixed regime sequence | TODO |
| `two_body_contact_flat` | `composite_system_newton_rules`, `newton_third_law_linking_rules`, `same_ax` relation, force indices 1/2 convention | TODO |
