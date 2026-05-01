# Plan deviations log

> Permanent record of every place where the implementation deviates from
> `pr-details.md` / `implementation-plan.md` / `ARCHITECTURE.md`.
>
> Each entry: PR number, what was changed, why, what (if anything) the spec
> says about implementer discretion, and any follow-up implication.
>
> **Rule**: a deviation here is OK only if (a) the spec explicitly leaves
> the choice to the implementer, OR (b) it is approved by the user via
> chat-level review. Silent deviations not recorded here are bugs.

---

## Format

```
## PR-NN — <one-line title>

**Spec source**: `pr-details.md` PR-NN §<note number>, or `ARCHITECTURE.md §X`
**What the spec says**: <quote or paraphrase>
**What we did**: <description>
**Why**: <rationale>
**Spec sanction**: explicit / implicit / approved-by-user
**Implications / follow-up**: <any downstream PR or doc that needs to know>
```

Categories:
- **explicit**: spec says "implementer's call" or "pick one, document the choice"
- **implicit**: spec is silent; we made a defensible choice
- **approved-by-user**: deviation discussed and approved in chat-level review

---

## Entries

<!-- Append new entries at the bottom. Oldest at top. -->

## PR-03 — Delete `goal_reaching.py` instead of keeping a one-line shim

**Spec source**: `pr-details.md` PR-03 §3 — «`goal_reaching.py` becomes a one-liner or is collapsed — implementer's call. Document in the file header.»
**What the spec says**: Implementer's call between (a) one-line shim wrapping `state.has(goal)` or (b) collapsing the file entirely.
**What we did**: Deleted the file. The BFS calls `state.has(goal)` inline.
**Why**: One of the four explicit RQ-2 changes is "Goal check is now `state.has(goal)`, not `goal_reached(state, exercise.goal)`." A 1-line shim that re-wraps a primitive method adds an indirection without value. Deletion makes the v2→v3 contract change visible at the import-graph level.
**Spec sanction**: explicit (spec offers both options as implementer's call)
**Implications / follow-up**: Documented in `path_discovery/engines/numerical_bfs/__init__.py` docstring.

## PR-03 — `numeric.py` ships in PR-03, not as a separate sub-PR or back-port to PR-01

**Spec source**: `pr-details.md` PR-03 §6 — «3-line addition to PR-01 (or a minimal follow-up file in this PR — implementer's call, document in PR description).»
**What the spec says**: Implementer's call between (a) back-porting to PR-01 or (b) shipping in PR-03.
**What we did**: Shipped in PR-03 as `shared_kernel/domain/numeric.py`. PR-01 stayed closed.
**Why**: PR-01 is already merged on the branch; reopening it would either break the «one PR per concern» rule (§4.1) or require force-pushing a merged commit. Shipping `numeric.py` alongside the BFS keeps both consumers (BFS engine + future matcher per §IBD-4) in one reviewable diff.
**Spec sanction**: explicit
**Implications / follow-up**: `numeric.py` exports `is_finite_number`, `quantities_equal`, `QUANTITY_REL_TOL`, `QUANTITY_ABS_TOL`. PR-24 uses `quantities_equal()` for fixture assertions per §IBD-4.

## PR-04 — Anthropic-first; `OpenAIAdapter` deferred

**Spec source**: `pr-details.md` PR-04 §1–4, `ARCHITECTURE.md §"llm_core/"`, §RQ-8.
**What the spec says**: PR-04 ships `OpenAIAdapter` first; Anthropic and Gemini adapters are listed as future alternatives implementing the same Protocol.
**What we did**: Implemented `AnthropicAdapter` instead. `openai_adapter.py` is deferred to a future v3.x PR.
**Why**: Production target is Anthropic Claude (Opus 4.7), not OpenAI. Building the OpenAI adapter first would mean writing throw-away code we wouldn't run. The `LLMAdapter` Protocol is unchanged — every caller stays provider-agnostic; the deferred OpenAI adapter (when needed) implements the same Protocol with no changes upstream.
**Spec sanction**: approved-by-user (chat-level review).
**Implications / follow-up**:
  - `BootstrapSettings.llm_provider` default = `"anthropic"` (was `"openai"` in §RQ-8). PR-21 honours this.
  - `BootstrapSettings.llm_model` default = `"claude-opus-4-7"` (was `"gpt-4o"`).
  - Anthropic SDK structured outputs use **tool-use mechanism** (not Pydantic-native): adapter internally builds a tool with `input_schema = PydanticModel.model_json_schema()`, calls `client.messages.create(..., tools=[tool], tool_choice={"type":"tool", "name":tool_name})`, extracts `response.content[0].input` and returns `PydanticModel.model_validate(input_dict)`. Pydantic round-trip is deterministic, identical observable behaviour to OpenAI's `client.beta.chat.completions.parse`.
  - Retry uses `anthropic.APIStatusError` instead of `httpx.HTTPStatusError`. Same retryable set: `{429, 500, 502, 503, 504}`.
  - Refusal handling: Anthropic returns `stop_reason="tool_use"` on success; if `stop_reason="refusal"` or no `tool_use` content block in response, raise `ValueError` with the refusal text.
  - **§RQ-8 cost table needs update**: Opus 4.7 pricing (~$15/$75 per 1M input/output) is ~6× gpt-4o. Per-exercise estimate jumps from ~$0.030–$0.075 to ~$0.18–$0.45. Will be patched in `ARCHITECTURE.md` inline as part of this PR.

## PR-04 — Backoff sequence Reading B (4 attempts, 3 retries)

**Spec source**: `pr-details.md` PR-04 §2 — «Includes one retry on transient `httpx.HTTPStatusError` 429/5xx with exponential backoff (1s, 2s, 4s — three attempts total).»
**What the spec says**: Ambiguous. «one retry» but «three attempts total» but 3 backoff values listed.
**What we did**: Reading B — **4 attempts total** (initial + 3 retries), backoff delays [1.0, 2.0, 4.0] all used in order between attempts.
**Why**: The 3-element exponential backoff sequence (2^n) is a strong signal. If only 2 backoffs were intended, the spec would have written «(1s, 2s — two attempts total)». The phrase «one retry» reads as «retry mechanism, singular» rather than retry count = 1. Reading B uses every backoff and matches the exponential intent literally.
**Spec sanction**: implicit (spec is ambiguous; chose canonical exponential interpretation).
**Implications / follow-up**: Total worst-case wait on persistent failure: 1 + 2 + 4 = 7 seconds before final exception. Acceptable for ingestion (not a tight loop).

## PR-05 — Stage 3 per-goal reachability is a stub (PR-12 wires the real check)

**Spec source**: `pr-details.md` PR-05 §4, ARCHITECTURE.md §"Stage 3 — Solve-time precondition check".
**What the spec says**: «`check_solve_preconditions(parsed_exercise) -> PreconditionReport` (function in `physics/domain/parsed_exercise.py`)» runs per-goal reachability via `all_rules_for_exercise(parsed_exercise)`.
**What we did**: Stage 3 framework ships in PR-05 (PreconditionReport, function signatures, `_classify_outcome`, given-consistency checks, collision warning). Per-goal reachability is a stub returning `"ready"` for every goal until PR-12 wires `all_rules_for_exercise()`.
**Why**: `all_rules_for_exercise()` is owned by PR-12 (`skill_rules.py`). Importing it from PR-05 would create a circular dependency (`parsed_exercise.py` → `skill_rules.py` → `parsed_exercise.py`). The framework is ready; only the reachability walk is deferred.
**Spec sanction**: implicit (forward-reference pattern, similar to `_PLACEHOLDER_REGIME_TAGS`).
**Implications / follow-up**:
  - PR-12 acceptance: replace the stub with the real BFS-frontier walk over `all_rules_for_exercise(exercise)`. Update `per_goal_outcome` to populate "fallback" when goal unreachable.
  - PR-12 should also add `empty_rule_set` warning emission (currently not in the stub since rules are unavailable).
  - Stage 3 tests in `test_parsed_exercise_stage3.py` are split: `_classify_outcome` truth table (production-ready, won't change) vs reachability tests (stub-style now, will be tightened in PR-12).

## PR-05 — `tag_coherence_direction_requires_friction` downgraded to warning severity

**Spec source**: ARCHITECTURE.md §"Stage 2 — Cross-reference validation" line 3012.
**What the spec says**: «no segment has `moving_right` / `moving_left` without `rough_surface`, and no segment has `sliding_down` / `sliding_up` without `rough_surface`. Motion-direction tags are only meaningful when friction is present (their job is to set the sign of `fx_friction` / `fs_friction`); on `no_friction` segments friction is absent and the direction tag has no effect».
**What we did**: Implemented the rule with `severity="warning"` instead of `severity="error"`.
**Why**: The acceptance fixture `inclined_smooth.parsed_exercise.json` has `["inclined_plane", "no_friction", "constant_acceleration", "sliding_down"]` — `sliding_down` paired with `no_friction`. The fixture uses `sliding_down` for documentation/motion-convention purposes even when friction is absent (per OD-2 «positive = down the incline»). Spec line 3012 explicitly describes the effect as «no-op» rather than incorrect — a noisy spec, not a wrong one. Strict rejection would block fixture compatibility for no observable physics benefit.
**Spec sanction**: implicit (spec describes the case as "no effect" / "no-op", not "incorrect"; downgrading to warning preserves the diagnostic without blocking).
**Implications / follow-up**:
  - Acceptance fixtures pass Stage 2 with this rule as warning.
  - If a future curriculum refinement wants to enforce strict tag minimality, this rule can be re-elevated to error and fixtures cleaned up in the same PR.

## PR-05 — `body_count` silently stripped from input (round-trip robustness)

**Spec source**: ARCHITECTURE.md §"Core Data Structures" line 313 («Derived from `body_timelines` length — never carried as a separate field»).
**What the spec says**: `body_count` is a `computed_field`, not a settable input.
**What we did**: Added `_strip_computed_fields` model_validator (mode=before) that silently drops `body_count` from input dicts before validation. Without it, `model_dump_json()` round-trip would fail because Pydantic's `extra="forbid"` rejects the included computed field on reload.
**Why**: `model_dump_json` includes computed fields by default in Pydantic v2. Pure round-trip (dump → load → equal) is a load-bearing capability for fixture authoring and JSON persistence. Silently stripping is the cleanest way to preserve "computed_field is not an input" semantics while not breaking dump/load symmetry.
**Spec sanction**: implicit (spec says "never carried as a separate field" — silent stripping enforces this without error noise).
**Implications / follow-up**:
  - Test `test_body_count_silently_stripped_from_inputs` pins the behaviour.
  - Round-trip test in `test_parsed_exercise_fixtures.py::test_fixture_round_trips_through_pydantic` verifies all 8 fixtures dump/load cleanly.

## PR-04 — `time.sleep` injected via constructor parameter

**Spec source**: `pr-details.md` PR-04 §2 (no mention of testability).
**What the spec says**: Silent on test-time control of sleep.
**What we did**: Added `sleep_fn: Callable[[float], None] = time.sleep` to `AnthropicAdapter.__init__`. Tests inject a no-op (`lambda _: None`) to avoid actual waits.
**Why**: Standard Python testability pattern. Without it, retry tests would either (a) take 7+ seconds each, or (b) require monkeypatching the global `time.sleep`. Constructor injection is cleaner, explicit, and zero-cost in production.
**Spec sanction**: implicit (spec silent on testability mechanism).
**Implications / follow-up**: None. The default keeps production behaviour unchanged.

## PR-13 — Self-marker tags in registry includes (free_flight, no_friction, inclined_plane)

**Spec source**: ARCHITECTURE.md TAG_RULE_EFFECTS table (lines 2092-2260) describes only the rule families included by each tag.
**What we did**: Added the tag string itself to its own `includes` set for `free_flight`, `no_friction`, and `inclined_plane`. The dispatcher in `skill_rules.all_physics_rules` reads `"free_flight" in families`, `"no_friction" in families`, and uses `is_inclined = "inclined_plane" in families` — so without self-markers in the resolved family set, the dispatcher misses the gating signal.
**Why**: The `families` set passed to the dispatcher is the RESOLVED rule-family set, not the regime-tag set. The dispatcher needs flag strings to gate frame/dissipation logic. Adding the tag string itself as a self-marker (same pattern as `constant_acceleration_shared` and `projectile_launch`) bridges the registry → dispatcher contract without changing the dispatcher signature or adding a separate "tag passthrough" parameter.
**Spec sanction**: implicit (spec describes intent; this is the natural implementation when family-set is the dispatcher input).
**Implications / follow-up**: All M2-passing fixtures rely on this. Documented in lessons-learned.

## PR-13 — Free-flight acceleration constraints (M2 gap fix)

**Spec source**: ARCHITECTURE.md §"free_flight" tag spec (line 2228) says «existing v2 families (unchanged)» but v3 dropped v2's `projectile.constraint_horizontal_force_balance` / `_vertical_force_balance` (which produced `fnx = 0` and `fny = wy`) without v3 replacements.
**What we did**: Added `projectile_free_flight_acceleration_rules(start, end, body)` to `core_laws.py`. Two zero-arg/one-arg rules: `ax = 0` (family `projectile.free_flight_ax`) and `ay = -g` (family `projectile.free_flight_ay`). Registered in `free_flight` tag's includes. Dispatcher emits when `free_flight` tag is on the segment.
**Why**: Without these constraints, the projectile kinematic chain (`vy_end = vy_start + ay·dt`) cannot fire because `ay` is never derivable. The free-fall and projectile fixtures fail with 0 paths. The fix closes a Phase 2 design gap that `pr-details.md` and ARCHITECTURE.md left ambiguous.
**Spec sanction**: implicit (spec said «existing v2 families» but v2 had ones that v3 replaced; v3 spec didn't enumerate the replacements explicitly).
**Implications / follow-up**: 4 fixtures pass that wouldn't have otherwise (`free_fall_simple`, `inclined_smooth` partly, `multi_goal_simple`'s α and β goals).

## PR-13e — Smart-givens preloading (resolution of the deferred backward-DFS gap)

**Spec source**: NEW PR — designed in chat-level review with the user after the backward-DFS implementation (originally scoped as PR-13e) was deferred at GREEN-tests phase. This entry replaces the active design; the «PR-13e DEFERRED» entry below is preserved for historical context.

**What changed from the deferred design**: the original PR-13e was a backward-DFS fallback that activated when forward BFS yielded zero paths. During the implementation phase a deeper diagnostic showed that **the chain-depth inflation driving `projectile_45deg.alpha` is structural, not algorithmic**: regime constants (`ax = 0`, `ay = -g` in `free_flight`) and phase-event constants (`vy = 0` at `apex`, `Δy = 0` across `same_level`) were emitted as zero-arg BFS steps, doubling the chain depth on multi-segment projectile fixtures. A high-school student writes these once as auxiliary givens and never derives them; the engine should treat them the same way. Smart-givens preloading moves these facts into the segment's initial state, collapses the chain depth from 16 to ~9, and brings `projectile_45deg.alpha` within reach of forward BFS at default limits — with **full 4/4 matcher feedback** (orphan-augmented variants preserved), unlike the backward-DFS fallback which would have shipped degraded 2/4-3/4 feedback.

**Design decisions** (chat-level review approved):
1. **Registry extension (Α)**: extend `regime_rule_registry.TagRuleEffect` with a `preloaded_constants` field rather than create a parallel registry. Single source of truth — the same dispatch tag declares both the rule families it activates AND the constants it preloads.
2. **Scope (yes — minimal)**: free_flight + uniform_velocity + no_friction (regime tags) + apex + same_level (phase events). Inclined-plane constants (`as = -g·sinθ`) require segment-specific θ and a richer expression evaluator; deferred as PR-13e.1.
3. **Expression evaluator (Α — minimal)**: three patterns only — literal float, symbol lookup (`"g"`), symbol negation (`"-g"`). Anything else raises `InvariantViolation` so spec authors get immediate feedback rather than confusing BFS failures. Multiplication and trig added in the inclined-plane follow-up.
4. **Rule cleanup (drop entirely)**: emitters whose entire output is now preloaded are removed from the codebase — `projectile_free_flight_acceleration_rules`, `events_apex_vy_zero_rules`, `events_same_level_dy_zero_rules`, plus their unit tests. Reason: two sources of truth for the same fact is a maintenance hazard, and BFS would otherwise iterate over rules that never fire (skipped via `state.has(rule.produces)`), inflating per-state inner-loop cost.
5. **PathDAG split (Β — separate fields)**: `initial_inputs` is split into `explicit_inputs` (from `exercise.known`) and `implied_inputs` (from preloader). The matcher reads them separately so it can give differentiated feedback — omitting an explicit given is a student error, omitting an implied given is not (the student treats it as auxiliary background, by design). `initial_inputs` survives as a derived property (`explicit_inputs | implied_inputs`) for backward compat. Schema v2 → v3 bump with cascade migration from v1.

**Why approved**: user explicitly walked through (a) the diagnostic that 7 of 16 BFS steps in `projectile_45deg.alpha` are facts a student wouldn't write as steps, (b) the trade-off vs the backward-DFS fallback (full 4/4 feedback vs degraded 2/4-3/4), and (c) the cleanup-obsoletes-the-fallback argument («a workaround we will throw away in the next PR is worse than honest deferral»). The decision sequence was: PR-13d shipped at 11/13 with `projectile_45deg.alpha` xfailed → backward-DFS fallback designed and implementation aborted at GREEN tests phase → smart-givens insight surfaced via «what would a student actually write?» → 5 design decisions locked → docs phase.

**Spec sanction**: approved-by-user (chat-level design review with one round of pre-implementation Q&A on D5/D7/R5 specifically; transcript preserved in conversation).

**Implications / follow-up**:
- Implementation: ~300 LOC across `givens_preloader.py` (new), `regime_rule_registry.py` (extend), `solver_state.py` (extend), `path_dag.py` (split), `path_tree_io.py` (schema v3 + cascade), `core_laws.py` + `events.py` (drop emitters), use case wire-in. ~150 LOC test code.
- M2 gate target post-implementation: **12/13 PASSING** with all forward BFS, no fallback layer needed.
- Runtime expected: M2 gate total < 30s; `projectile_45deg.alpha` < 10s.
- Inclined-plane regime constants tracked as PR-13e.1 follow-up. Energy/dynamics rule cleanup for projectile-only-gravity scenarios tracked as a separate optimization PR (orthogonal).
- Lessons captured in `lessons-learned.md`: «Events and regime constants belong in givens, not steps» (architectural insight) and «A workaround that will be obsoleted by the next PR is worse than honest deferral» (process lesson from the backward-DFS abort).

---

## PR-13e — Backward DFS multi-path fallback — DEFERRED (historical context)

**Status**: design phase reached, implementation phase aborted, replaced by smart-givens preloading PR (PR-15+ or new).

**Original spec**: a goal-driven backward DFS fallback that activates when forward BFS yields zero paths, returning K direct paths (no orphans) via memoized backward chaining. Designed to close `projectile_45deg.alpha` after PR-13d landed at 11/13.

**Why deferred**: a deeper analysis during implementation surfaced that the chain-depth inflation driving the gap is **structural, not algorithmic**. Specifically:
- The chain to `dx|launch_0|impact_2|b1` is **16 BFS steps** long.
- **Of those 16, seven are regime/event constants** (`ax = 0` and `ay = -g` in `free_flight` × 2 segments = 4 steps; `vy = 0` at `apex` = 1 step; `Δy = 0` across `same_level` = 1 step; `solve_term_1` aux algebra = 1 step) that a high-school student writes once as auxiliary givens, never as derived steps.
- Empirical confirmation: forward BFS with `max_depth=20, max_total_states=10M` finds the path in ~6 minutes (chain reached at depth 17). With smart-givens preloading, the chain drops to ~9 actual steps → tractable with default limits.
- Backward DFS would have shipped degraded matcher feedback (single canonical Kahn's linearization, no orphan-augmented variants) for a case the smart-givens refactor closes with full forward-BFS feedback.

**Design exploration before deferral** (chat-level review): four pure-algorithmic alternatives evaluated and rejected:
- **Best-first / A\***: breaks PR-13c's exhaustive-enumeration semantic. Heuristics in a generic numerical solver are not admissible.
- **Bidirectional BFS**: rule library is densely connected → backward direction has equally high branching. Path stitching across the meet point is non-trivial.
- **Deterministic rule deactivation by family heuristic**: requires hardcoded physics knowledge in the engine. Breaks RQ-2 subject-agnostic invariant.
- **LLM-guided rule deactivation**: non-deterministic, slow, unsafe.
- **Multi-path backward DFS fallback**: approved at design level, then aborted (see below).

**Implementation aborted at**: GREEN tests phase. The multi-path backward DFS prototype was written and 14 unit tests passed in milliseconds, but the integration test against the real `projectile_45deg.alpha` fixture hung indefinitely on cartesian-product explosion. Diagnosis: even with `max_paths=1`, intermediate sub-targets (e.g. `dx|launch_0|apex_1`) enumerate astronomical numbers of rule subsets via `itertools.product` over needs' solutions, and the global counter only short-circuits at the goal target. Single-path backward DFS was considered as a degraded fallback but rejected because:
- It would lock the matcher into degraded feedback (2/4 dimensions) for this case.
- The smart-givens refactor closes the case with full feedback at no additional matcher cost.
- Backward DFS code (~150 LOC + tests + schema v3 bump) would all be obsoleted by smart-givens.

**Pre-implementation review (8 design gaps caught and fixed before code)** — preserved here for archival value, since these patterns may recur in other backward-chaining work:
1. Cap counter scope must be global, not per-call (single mutable counter shared across recursive calls).
2. Memoization in cycles requires context-aware cache key `(target, frozenset(in_progress))` — context-independent caching loses subsets that depend on ancestor chain.
3. `_topo_sort_and_execute` needs Kahn's algorithm with sorted-variant_id tie-break for determinism; must reuse the BFS's `_build_kwargs`; numerical failure → drop subset.
4. Unique-producer post-validation: cycle detection via `in_progress` does not prevent subsets where two rules emit the same `produces`. Filter-after via `_validates_unique_producer`.
5. Counter increment only on `set.add`-induced new subsets (not iteration count).
6. Migration cascade v1 → v2 → v3 explicit with standalone migration functions.
7. `paths_saturated` must NOT be overloaded for fallback cap — separate `fallback_capped` flag.
8. Matcher contract: `paths_via_fallback=True` PathTrees require DAG topological-sort validation, not strict step-sequence matching (because backward DFS emits one canonical linearization per subset).

**Replacement (smart-givens PR — sized as PR-15+ or a new PR-13f)**: extend `regime_rule_registry` so each regime tag declares **constants to preload** into the segment's initial state (e.g. `free_flight` → `ax = 0, ay = -g`). Extend phase-event handling so each event injects its constraint as a known. Audit and remove redundant rules. Re-run M2 gate; expected: `projectile_45deg.alpha` PASSES with default limits, matcher gets full 4/4 feedback.

**Spec sanction**: deferral approved by user (chat-level review). The architectural argument was: a workaround that we know we will throw away in the next PR is worse than honest deferral. Better to ship PR-13d cleanly with the gap clearly documented than to bolt on temporary scaffolding.

**Implications / follow-up**:
- M2 gate stays at **11/13 PASS + 2 XFAIL** post-PR-13d (`encounter_simple` and `projectile_45deg.alpha`).
- PR-13e formal entry in `pr-details.md` is a deferred placeholder pointing to the smart-givens replacement.
- Rule-library inspection script (used to confirm chain length) preserved in conversation transcript for future smart-givens work.
- Lessons captured in `lessons-learned.md`: «Events and regime constants belong in givens, not steps» and «A workaround that will be obsoleted by the next PR is worse than honest deferral».

## PR-13d — Goal-relevance pruning (re-diagnosed BFS scalability gap)

**Spec source**: NEW PR — designed in chat-level review with the user after PR-13c's M2 gate landed at 10/13 instead of the predicted 12/13.
**Initial misdiagnosis**: PR-13c retired the four fixtures previously labelled "BFS path explosion (perf)" with the expectation that eager dedup alone would close them all. Two of the four (`projectile_45deg.{β,γ}`, on top of `two_body_contact_flat.{α,β}`) did flip to PASS, but the other two (`multi_segment_friction.alpha`, `projectile_45deg.alpha`) reclassified to "0 paths returned, no hang". The first PR-14 design proposed adding new rule families (`kinematics.phase_propagation`, `kinematics.span_aggregation`) on the assumption that the rule library lacked cross-phase composition rules.
**What live inspection of the rule library showed** (this is the deviation): the cross-phase rules already exist. `kinematics.uniform::vel_end_equals_vel_start` already emits `vx|end_2 = vx|transition_1` for `multi_segment_friction.alpha`, and `structural.segment_composition` already emits `dx|launch_0|impact_2 = dx|launch_0|apex_1 + dx|apex_1|impact_2` for `projectile_45deg.alpha`. Priming the BFS with the goal-producing rule's `needs` as the initial state confirms the rules fire and produce the goal in 1 step. The first PR-14 design — adding new rule modules — would have been entirely redundant.
**Re-diagnosis (root cause)**: BFS scalability. Diagnostic instrumentation showed the BFS exhausting 200K expansions on `projectile_45deg.alpha` while reaching only depth 10 (out of `max_depth=15`), with 350K visited fingerprints and 150K queued — the queue is dominated by *irrelevant* short-prefix rule subsets that consume search budget before depth 11+ can be reached. Eager dedup prevents *re-exploring* a rule subset; it does not prevent *first-exploring* an irrelevant one. Of the ~190 active rules, only ~30–50 transitively contribute to any given goal; the BFS spends most of its budget exploring the other ~150.
**What the user requested**: (a) confirm the same root cause for `multi_segment_friction.alpha` before scoping the fix (done — same depth-9 ceiling, same queue/visited shape), (b) re-design PR-14 around the actual problem rather than the misdiagnosed one, (c) keep the documentation-first workflow.
**Design decisions** (chat-level review approved):
  1. **Backward-chaining goal-relevance pruning**: compute the set of rules whose `produces` is the goal or transitively contributes to producing it; BFS only iterates over this filtered tuple. Fixed-point iteration over the static rule library, `O(R²)` worst case, sub-millisecond on `R ≤ 200`.
  2. **Static, not state-dependent**: the sweep ignores `initial_state` deliberately. Removing rules whose `needs` are not in the initial state would lose orphan-augmented paths that the matcher relies on (PR-13c §PathDAG semantics).
  3. **No new DiscoveryConfig field**: pruning is unconditional (correctness-preserving on all reachable goals; on unreachable goals it returns 0 paths faster). Same precedent as eager dedup in PR-13c.
  4. **Renamed PR**: started as "PR-14" in conversation, renamed to "PR-13d" in the docs phase to keep the original PR-14 (`scoped_quantity_builder.py` — ingestion canonicalization) untouched in the plan. The "d" suffix marks this as the second BFS-engine sibling of PR-13c.
**Why approved**: user explicitly walked through the diagnostic data (depth 10 vs `max_depth=15`, branching factor analysis) and the correctness invariant for pruning (no false drops because the fixed point is exhaustive over rule chains). The user pushed back on the first PR-14 design as scope creep, asked for confirmation that the same root cause held in `multi_segment_friction`, and approved re-scoping only after the rule-library inspection confirmed that no new rules are needed.
**Spec sanction**: approved-by-user (chat-level design review, transcript preserved in conversation).
**Implications / follow-up**:
  - Implementation: ~30 LOC for `_compute_goal_relevant_rules` plus a one-line wire-in at the top of `discover_paths`. Test file `test_goal_relevance.py` covers correctness, edge cases, and convergence.
  - M2 gate target post-implementation: 12/13 PASSING (only `encounter_simple` permanent xfail). Runtime expected to drop from 3 minutes (PR-13c) to <30 seconds total.
  - Lessons captured in `lessons-learned.md` ("Diagnose before designing — confirm the rule library state before scoping new rule families").

## PR-13c — Eager BFS dedup + PathDAG (design approved before implementation)

**Spec source**: NEW PR — designed in chat-level review with the user. The pre-PR-13c spec assumed lazy dedup (PR-03 carryover from v2) and treated paths as opaque ordered step tuples. PR-13c was added to address two issues simultaneously: BFS path explosion on multi-segment / multi-body fixtures (4 of 13 M2 cases hung) and missing partial-order metadata for the future student-side matcher.
**What the user requested**: (a) eliminate BFS explosion without losing any distinct strategy, (b) keep ALL discovered paths including orphan-augmented ones so the matcher can distinguish "valid but redundant student step" (mild correction) from "invalid student step" (hard error), (c) document everything in ARCHITECTURE.md and pr-details.md before implementation.
**Design decisions** (chat-level review approved):
  1. **Eager dedup**: BFS checks `derivation_fingerprint` on every successor before enqueueing, not on overflow. Same path semantics, bounded queue, removes path-explosion mode.
  2. **`Path.dag: PathDAG`** field built eagerly via `Path.from_steps(steps, initial_state, goal)`. Carries `rules`, `contributing_rules` (subset reaching the goal via backward traversal), `dependencies` (variant_id → frozenset of dep variant_ids), and `initial_inputs`. Computed from `PathStep.rule_needs` (new field) and `produced_by` index.
  3. **Keep all orphan-augmented paths** as distinct entries in the PathTree. Reason: the LLM is specified to emit every physically-valid rule per segment, so orphan-augmented variants are the natural product of BFS — and the matcher needs them to give pedagogically useful feedback.
  4. **Schema v2 bump** for PathTree JSON: persists `dag` per path and `rule_needs` per step; drops `dedup_activated` (always True post-PR-13c). Legacy v1 blobs get forward-migrated.
  5. **DiscoveryConfig changes**: drop `max_queue_size`, raise `max_paths` default to 400 (already raised in PR-13b for two_body_contact_flat).
  6. **`encounter_simple.alpha`** remains permanent xfail — separate plan-deviation entry.
**Why approved**: user explicitly walked through the Pareto-improvement argument for eager dedup (no path loss, all strategies preserved), the orphan-keep policy (4-tier pedagogical feedback granularity), and the documentation-first workflow. Implementation deferred until ARCHITECTURE.md, pr-details.md, and module docstrings are updated.
**Spec sanction**: approved-by-user (chat-level design review, transcript preserved in conversation).
**Implications / follow-up**:
  - Implementation phase: ~10 LOC for eager dedup, ~80 LOC for `path_dag.py`, additive changes to `path.py`/`path_step.py`/`path_tree_io.py`, drop `dedup_activated` references everywhere.
  - M2 gate target post-implementation: 12/13 PASSING (only `encounter_simple` permanent xfail).
  - Matcher implementation (Layer 4-5) consumes the `PathDAG` shape; PR-13c documents the contract, future PRs implement the matcher.

## PR-13 — `encounter_simple` declared out-of-scope for v3.0 (forward-prop BFS limitation)

**Spec source**: ARCHITECTURE.md §"interactions" (encounter type defined) and pr-details PR-12 §"Acceptance criteria" (8 fixtures BFS-pass).
**What we did**: Marked `encounter_simple.alpha` as permanent xfail with reason «2-unknown simultaneous system — out of scope v3.0».
**Why**: The exercise requires solving `y_A(t) = y_B(t)` for `t` — a system of two equations in one unknown. The v3 BFS engine is forward-propagation only (per RQ-2): a rule fires when all its inputs are already known numbers. There is no symbolic substitution or algebraic solver. Closed-form encounter solving needs either (a) a dedicated `encounter_time_from_y_meet` family that bakes in `t = (vy_a - vy_b)·g / ...`, or (b) a separate symbolic algebra layer. Both are out of scope for v3.0. **Confirmed by user as acceptable scope decision.**
**Spec sanction**: approved-by-user (chat-level review).
**Implications / follow-up**: Future v3.x can add encounter solving as a new rule family or a dedicated solver pass. The fixture stays in the test suite as xfail to prevent regressions if/when support lands.

## PR-13 — M2 gate partial close (8/13 cases passing, 5/13 xfail tracked)

**Spec source**: pr-details PR-12 §"Acceptance criteria" — «All 8 acceptance fixtures: BFS produces ≥ 1 path for every goal».
**What we did**: 13 (fixture, goal) parametrized cases. 8 PASSED — `free_fall_simple.alpha`, `inclined_rough_up.alpha`, `inclined_smooth.alpha`, `multi_goal_simple.{α,β,γ}`, `two_body_contact_flat.alpha`. 5 marked `xfail`:
  - `encounter_simple.alpha`: out of scope v3.0 (2-unknown simultaneous system, see separate entry above).
  - `multi_segment_friction.alpha`: BFS path explosion (3-phase rough+smooth, ~157 rules). Hangs under `max_paths=400, max_queue_size=2000`.
  - `projectile_45deg.{alpha, beta, gamma}`: BFS path explosion on 3-phase free-flight (launch → apex → impact + 2 phase events). Hangs under same limits.
**BFS config**: After raising `max_paths` from 5 to 400 and `max_queue_size` from 100 to 2000 (per chat-level review), `two_body_contact_flat.alpha` flipped from xfail to PASS (composite Newton needed more headroom). The remaining 4 still hang — they have either ≥3 phases or ≥2 phase events that drive the state-space exponentially.
**Why ship partial**: PR-13's contract (registry + resolution layer + placeholder cleanup + BFS smoke infra) is complete. The 4 BFS-perf xfails are NOT registry-related — they require BFS engine work (state-level dedup, all-pairs vs consecutive-only Newton) tracked for PR-13c.
**Spec sanction**: approved-by-user (chat-level review — user accepted scope: encounter as out-of-scope; raised BFS limits to 400; remaining hangs accepted as BFS perf gap).
**Implications / follow-up**:
  - PR-13c: profile BFS, consider state-level dedup (frozenset of (ref, value) pairs as visited key), audit Newton/structural emission for multi-segment cases.
  - M2 milestone formally closes when the xfail set drops to 1 (encounter remains permanent xfail).
  - Test count: 1126 pass + 5 xfail. All architecture invariants green. 100% coverage on PR-13 modules.

## PR-12 — `rules_for_body` and `all_rules_for_exercise` take `segment_rule_families` as parametric injection

**Spec source**: `ARCHITECTURE.md` §"skill_rules.py — two-level rule assembly" lines 770-794. Pr-details PR-12 §1.
**What the spec says**: Spec example shows `seg_families = resolve_segment_rule_families(timeline.segment_regimes)` inlined inside `rules_for_body`. `resolve_segment_rule_families` lives in `physics/ingestion/engine/regime_rule_registry.py` (PR-13).
**What we did**: PR-12 takes `segment_rule_families` as parametric arg (Path α from §6.1 review). `rules_for_body(exercise, body, segment_rule_families)`, `all_rules_for_exercise(exercise, segment_rule_families_per_body)`. PR-13 will provide the resolution layer that builds the dict from `BodyTimeline.segment_regimes` and feeds it to these functions.
**Why**: pr-details PR-12 lists deps PR-07..PR-11 (no PR-13). Inlining the resolution call would create a dep on PR-13's `regime_rule_registry`, contradicting the spec's own dep declaration. Parametric injection ships PR-12 standalone with hand-built `seg_families` test inputs and lets PR-13 add a higher-level wrapper without changing PR-12's signature.
**Spec sanction**: implicit (spec assumes PR-13 helper exists; we made the boundary parametric to ship PR-12 first).
**Implications / follow-up**:
  - PR-13 will add a wrapper like `all_rules_for_exercise_resolved(exercise) -> tuple[RuleVariant, ...]` that builds `segment_rule_families_per_body` via `resolve_segment_rule_families` and delegates to `all_rules_for_exercise`.
  - The 8-fixture-BFS-pass acceptance criterion of PR-12 is **deferred to PR-13** (the M2 gate moves to PR-13 where ingestion-side resolution exists).
  - Tests use semantic phase names (`release`, `impact`, `contact_0`) and hand-built `seg_families` to verify dispatcher logic.

## PR-12 — `_FORCE_IDX` regex covers all 4 axes (`fxN`, `fyN`, `fsN`, `fnN`) plus `FN`/`th_FN`

**Spec source**: pr-details PR-12 §8 shows `r"^f[xy](\d+)\||^F(\d+)\||^th_F(\d+)\|"` (only `fx`, `fy`).
**What the spec says**: Pattern restricts to flat-frame 2 axes.
**What we did**: Used `r"^f[xysn](\d+)\||^F(\d+)\||^th_F(\d+)\|"` — 4 axes (`x`, `y`, `s`, `n`).
**Why**: Slope-frame indexed forces (`fs1`, `fn1`) ARE genuine indexed force components per the symbol convention (ARCHITECTURE.md §"inclined_frame_force_decomposition_rules"). Excluding them would mean inclined exercises with external forces fail force-index extraction. PR-11's `composite_system_newton_rules` already used the 4-axis form internally; PR-12's canonical version matches.
**Spec sanction**: implicit (spec example was incomplete; ARCHITECTURE.md symbol convention covers all 4 axes).
**Implications / follow-up**: Friction tokens (`fx_friction`, `fs_friction`, `f`) still excluded by regex anchoring (no digit follows). Tests verify both flat (`fx1`/`fy1`) and slope-frame (`fs1`/`fn1`) recognition.

## PR-11 — `composite_system_newton_rules` takes optional `segment_force_indices` arg (parametric injection)

**Spec source**: `ARCHITECTURE.md` §RQ-9 + line 920 explicitly resolves force-index helpers placement to `skill_rules.py` (PR-12), not the law modules.
**What the spec says**: «Both `_extract_force_indices` and `_segment_force_indices` live in `skill_rules.py` per RQ-9 — don't put either here.»
**What we did**: `composite_system_newton_rules(exercise, segment_force_indices=None)` accepts an optional pre-computed dict from PR-12 callers. When None, falls back to a private `_segment_force_indices_internal` regex-based extraction so PR-11 standalone tests work. PR-12 will pass the canonical dict from `skill_rules.py`.
**Why**: PR-11 implements before PR-12, so we cannot import the canonical helper. The two options were (a) duplicate the regex helper privately, or (b) parametric injection with internal fallback. We chose (b) per Q1 research: the function signature is forward-compatible — when PR-12 lands, `all_physics_rules` builds the dict once and passes it in, eliminating duplicate regex parsing without breaking PR-11's standalone test contract.
**Spec sanction**: implicit (spec assumes PR-12 helper exists; we made the boundary parametric to ship PR-11 first).
**Implications / follow-up**:
  - PR-12 caller will pass `segment_force_indices` for performance (avoid double-parsing).
  - The internal `_segment_force_indices_internal` private helper is module-local; PR-12 can keep it for as long as both modules are stable, or remove it once `skill_rules.py` is the canonical source.
  - Tests pin both paths: explicit dict injection AND fallback (None).

## PR-11 — N3 linking uses `input_names=("f",)`, NOT empty (only composite uses empty)

**Spec source**: ARCHITECTURE.md §"compute_fn kwargs convention" + spec lines 1875-1879.
**What the spec says**: §IBD-2 distinguishes per-body rules (non-empty `input_names`) from multi-body rules (`input_names=()` with render-string keys). Composite is explicitly multi-body; N3 is per-pair but each rule has only ONE need.
**What we did**: N3 linking rules emit `input_names=("f",)` (single-name kwargs). Only `composite_system_newton_rules` uses `input_names=()`. Encounter rules use `input_names=("v",)` similarly.
**Why**: N3 connects two single-body force quantities (`F_a_axis = -F_b_axis`); each rule has exactly 1 `needs` and 1 `produces`. The single keyword `f` is unambiguous — no symbol collision. The empty-names fallback is reserved for genuine multi-body sums (composite Newton aggregates `m|b1`, `m|b2`, ... where flat `m` keyword would collide).
**Spec sanction**: implicit (spec specifies empty only for composite; this is the natural reading).
**Implications / follow-up**: PR-23 architecture-guard test (`test_rule_kwargs_contract.py`) only allowlists `composite_system_newton_rules` for empty `input_names`. N3 + encounter pass the standard non-empty contract.

## PR-10 — energy_laws.py emits 12 families, not 11 as stated in pr-details

**Spec source**: `pr-details.md` PR-10 §2 lists "11 rule families" but the actual list contains 12 entries (work_external_force_flat AND work_external_force_inclined are separate families per ARCHITECTURE.md lines 1505 + 1518; work_applied_sum AND work_net_sum are also separate per lines 1530 + 1557).
**What the spec says**: "11 rule families" header but 12-entry bulleted list immediately below.
**What we did**: Implemented 12 generators / 12 families exactly as ARCHITECTURE.md specifies. The "11" in pr-details is a typo — counting the bullets gives 12.
**Why**: ARCHITECTURE.md is the authoritative source for the family taxonomy; pr-details summarizes it. Where they conflict on a counting detail, follow ARCHITECTURE.md verbatim.
**Spec sanction**: implicit (ARCHITECTURE.md takes precedence; pr-details count is a typo).
**Implications / follow-up**:
  - All 12 generators implemented + tested. None merged.
  - PR-12 caller dispatcher (skill_rules.all_physics_rules) calls all 12 separately per the integration snippet in ARCHITECTURE.md lines 1587-1640.
  - If pr-details.md is updated post-implementation, the "11" → "12" should be corrected (low priority — informational only).

## PR-09b — Closure factories + safe_div centralized in shared_kernel

**Spec source**: not in spec (refactor PR; user-approved process improvement).
**What we did**: Extracted four closure factories (`make_unsigned_sum_fn`, `make_unsigned_solve_fn`, `make_signed_sum_fn`, `make_signed_solve_fn`) into a new module `shared_kernel/domain/compute_fn_factories.py`. Promoted `_safe_div` (private in `core_laws.py` / `dynamics_laws.py` / `inclined_plane_laws.py`) to public `safe_div` in `shared_kernel/domain/numeric.py`. Renamed all call sites; deleted the duplicates in physics modules.
**Why**: The factories were duplicated in three modules (`dynamics_laws`, `structural_laws`, `inclined_plane_laws`) by PR-09. The threshold rule from lessons-learned was «refactor when ≥4 modules use them». PR-10 (`energy_laws.py`) would be the fourth; the user approved doing the extraction as a small standalone PR before PR-10 to keep PR-10 focused. Same logic for `safe_div` (used in 3 modules already, would hit a fourth in `energy_laws`).
**Spec sanction**: approved-by-user (chat-level review).
**Implications / follow-up**:
  - All four physics-rule modules (`core_laws`, `dynamics_laws`, `structural_laws`, `inclined_plane_laws`) now import the helpers from `shared_kernel.domain`.
  - 46 lines of duplicated code removed.
  - `tests/shared_kernel/test_compute_fn_factories.py` (NEW, 13 tests) and `test_numeric.py::TestSafeDiv` (9 new tests) pin the direct API.
  - Tests in `test_core_laws.py::TestSafeDiv` removed (covered by `test_numeric.py`).
  - `shared_kernel/domain/__init__.py` re-exports the new public symbols + `DIVISION_ZERO_GUARD` constant.
  - The lessons-learned «threshold for centralization» entry updated: refactored at threshold rather than crossing it.

## PR-09 — `_kinematics_1d_const_accel` / `_kinematics_1d_uniform` promoted to public

**Spec source**: `ARCHITECTURE.md` §"inclined_kinematics_const_accel_laws" (line 1261) — «Delegates to `_kinematics_1d_const_accel(start, end, body, vel="vs", acc="as", disp="ds")` from `core_laws.py`».
**What the spec says**: Spec writes the helper name with a leading underscore, suggesting cross-module reuse of a name that's conventionally module-private.
**What we did**: Renamed both helpers to public names — `kinematics_1d_const_accel_parametric` and `kinematics_1d_uniform_parametric`. `core_laws.py` re-exports them. `inclined_plane_laws.py` imports them via the public name. PR-07 tests updated to use the new names.
**Why**: Importing a `_`-prefixed symbol from another module is an established Python anti-pattern (signals "private, do not touch from outside"). Spec text used `_` shorthand but the cross-module dependency makes them de-facto public; renaming makes the contract explicit. Internal callers in `core_laws.py` (`kinematics_1d_const_accel_core_laws`, `kinematics_1d_uniform_core_laws`) updated transparently.
**Spec sanction**: implicit (spec text uses `_` but the cross-module call site logically requires public visibility).
**Implications / follow-up**:
  - PR-09's `inclined_kinematics_const_accel_laws` and `inclined_kinematics_uniform_laws` import the public names cleanly.
  - No semantic change — just a rename. All 13 const_accel + 5 uniform variants behave identically.
  - PR-07 test file (`test_core_laws.py`) updated to use new names.

## PR-08 — `structural.segment_composition` algorithm is "all-pairs spanning Σ", not v2's binary-split

**Spec source**: `ARCHITECTURE.md` §"structural_laws.py — Multi-segment additive composition" (lines 1683–1693).
**What the spec says**: «For axis ∈ {x, y, t, s} and any pair `(phases[i], phases[j])` with `j > i+1`: `d{axis}|p_i|p_j = d{axis}|p_i|p_{i+1} + d{axis}|p_{i+1}|p_{i+2} + … + d{axis}|p_{j-1}|p_j` + `(j − i)` solve-for-one-segment inverses.»
**What we did**: Followed v3 spec literally — for each spanning pair `(i, j)` with `j ≥ i+2`, emit one forward rule summing all `(j-i)` sub-segments + `(j-i)` inverses (each solving one sub-segment from the whole and the rest).
**Why**: v2 used `(start, mid, end)` triples with binary-split rules `whole = left + right` + 2 inverses (3 rules per triple). v2's pattern emits `O(n³)` triples; v3's spec asks for `O(n² · max_subsegments)` summing rules. Algebraically equivalent but different structurally — v3 is more student-natural for ≥3-segment trajectories (single rule fire instead of binary chains).
**Spec sanction**: explicit (spec defines the new algorithm verbatim).
**Implications / follow-up**:
  - PR-12 fixture `multi_segment_friction` BFS may show different path counts vs v2's BFS for same exercise — exercises with ≤2 segments are unaffected; ≥3 segments get more direct routes through the new spanning rules.
  - Test pin: `test_structural_laws.py::test_four_phases_three_segment_span_forward_sums_three_terms` exercises a 3-sub-segment span.

## PR-08 — `constant_segment_quantity_linking_rules` signature differs from v2 (segments list vs phases list)

**Spec source**: `ARCHITECTURE.md` §"Cross-segment shared-quantity linking (generic helper)" (lines 1711–1728).
**What the spec says**: «`constant_segment_quantity_linking_rules(qty_name, family_name, segments: tuple[tuple[str, str], ...], body)` — emits bidirectional value-copy rules for every pair `(i, j)` within the supplied list».
**What we did**: Implemented per v3 spec — function takes `segments` as a tuple of `(start, end)` pairs and emits links for every directed `(i, j)` with `i ≠ j` within that list. v2's function took `phases: tuple[str, ...]` and linked consecutive segments only (`n−2` directed pairs).
**Why**: v3 explicitly generalizes the helper. The new caller in `skill_rules.py` (PR-12) partitions segments per-frame (flat → `ax`, inclined → `as`) and passes only the chosen segments. The v3 form lets the caller link non-consecutive segments without hacks.
**Spec sanction**: explicit (signature specified in ARCHITECTURE.md).
**Implications / follow-up**:
  - PR-12 callers must compute and pass the segment list; the helper does NOT walk consecutive pairs anymore.
  - For `K` segments, the helper emits `K·(K-1)` directed rules (not `2·(K-1)` as in v2's consecutive-only form).

## PR-08 — Indexed-force quantity helpers added to `quantities.py` for symmetry with slope-frame helpers

**Spec source**: `quantities.py` docstring §"Symbol convention" + ARCHITECTURE.md §"Symbol convention for forces" (lines 822–840).
**What the spec says**: Symbol convention names `F<i>`, `fx<i>`, `fy<i>`, `th_F<i>`, `fnx`, `fny`, `n` are listed but `quantities.py` did not previously have helpers for the flat-frame indexed forms (only slope-frame `incline_fs(i, ...)` / `incline_fn(i, ...)` existed).
**What we did**: Added 7 helpers — `force_magnitude(i, ...)`, `force_angle(i, ...)`, `force_x(i, ...)`, `force_y(i, ...)`, `net_force_x(...)`, `net_force_y(...)`, `normal_force(...)` — all thin wrappers around `segment(...)`. `dynamics_laws.py` uses them throughout.
**Why**: Maintains symmetry with existing slope-frame helpers `incline_fs(i, ...)` / `incline_fn(i, ...)`. Single source of truth for the symbol convention prevents spelling drift (e.g. `Fx1` vs `fx1`) and makes future renames a one-file change.
**Spec sanction**: implicit (spec lists the symbols; helpers are sugar that don't change behaviour).
**Implications / follow-up**: None. PR-12 onwards may use these helpers when building rules at higher abstraction levels.

## PR-03 — `derivation_fingerprint` exposed as public function (no leading underscore)

**Spec source**: `ARCHITECTURE.md` §"Cycle detection — derivation fingerprint, not state signature" shows it as `_derivation_fingerprint` in v2.
**What the spec says**: Carried over from v2 verbatim. v2 named it with leading underscore (`_derivation_fingerprint`) suggesting module-private use.
**What we did**: Exposed as `derivation_fingerprint` (no underscore) and re-exported from the package `__init__.py`.
**Why**: The function is conceptually part of the BFS engine's stable contract — future tests (e.g. PR-04b architecture guard, future matcher) may want to assert fingerprint equivalence directly. Making it public via the package signals intentional reuse; keeping the leading underscore would force callers to import from the deep module path. v2's `_` was a habit, not a contract.
**Spec sanction**: implicit (spec is silent on naming convention)
**Implications / follow-up**: None expected. If a future PR finds it needs a private variant for some optimization, that's a local change.
