# Lessons learned — prototype_v3 build

> Rolling log of crystallized insights. Append as you go — **do NOT cram in the final week**.
> Each entry: 1–3 sentences, with PR/file/section reference.
> Later readers (v3.x team, future maintainers) read this from top to bottom — keep oldest at top, newest at bottom.

## Format

```
## YYYY-MM-DD — <short title> (PR-NN)

<1-3 sentences. What was non-obvious, what we now know, what we'd do differently.>

References: <file:line, ARCHITECTURE.md §X, etc.>
```

---

## Categories worth tagging

When writing entries, prepend one of:
- `[spec]` — something about the architecture spec was unclear or wrong
- `[tooling]` — pyproject/pytest/ruff/CI quirk
- `[testing]` — test pattern that worked / failed
- `[llm]` — LLM behaviour observation (prompt, retry, schema, cost)
- `[physics]` — physics edge case, sign convention, decomposition gotcha
- `[process]` — workflow / review / cadence insight
- `[performance]` — speed / memory / token budget surprise

---

## Entries

<!-- Newest at bottom. Append as you go. -->

## 2026-04-30 — [testing] BFS «exhaustive student paths» semantics produce more paths than naive intuition (PR-03)

A 4-rule diamond `(a→b1, a→b2, b1→c, b2→c)` produces **6 paths without dedup**, **4 with dedup** — not 2 as one might naively expect. The 4 «extra» paths come from the BFS legitimately exploring routes that compute the unused intermediate (e.g. `a→b1→a→b2→c`) before reaching the goal — these represent valid student approaches («I happened to compute b2 even though I only needed b1 for c»). Dedup collapses fingerprint-equivalent reorderings (`(ab1,ab2,b1c)` ≡ `(ab2,ab1,b1c)` since fingerprint is order-independent), reducing 6 → 4. This is the correct «every valid student-style path» semantics per ARCHITECTURE.md §"Teacher → Matcher Contract". When writing BFS tests, count by fingerprint-equivalence class, not by "routes a math textbook would draw."

References: `tests/path_discovery/test_discover_paths.py` `TestDiamond`, `cycle_detection.derivation_fingerprint`.

## 2026-04-30 — [testing] Ruff PLW0108 (`Lambda may be unnecessary`) is wrong when compute_fn is called as `**kwargs` (PR-03)

Ruff's `PLW0108` rule suggests inlining trivial lambdas like `lambda a: math.sqrt(a)` to a bare reference `math.sqrt`. **This breaks the BFS** because `compute_fn(**kwargs)` requires keyword-arg acceptance, and `math.sqrt` is positional-only. The lambda is mandatory infrastructure, not redundant syntax. Mitigation: `# noqa: PLW0108` on the offending line. Lesson: when porting v2 patterns that rely on `**kwargs` calling convention, ruff's "simplify" rules may suggest dangerous inlining — apply the rule only when the wrapped function accepts kwargs natively.

References: `tests/path_discovery/test_discover_paths.py:test_value_error_skips_step`.

## 2026-04-30 — [spec] Acceptance fixtures sometimes legitimately violate Stage 2 catalogue rules — relax to warning, not strict error (PR-05)

The `inclined_smooth` fixture has `["inclined_plane", "no_friction", "constant_acceleration", "sliding_down"]` — `sliding_down` on a no-friction segment. ARCHITECTURE.md §"Stage 2" line 3012 lists this as `tag_coherence_direction_requires_friction` and describes the effect as "no-op". Initial implementation treated it as a hard error; this blocked the fixture round-trip test. Resolution: downgrade severity to "warning" — the rule still surfaces the noisy spec to operators, but doesn't block valid fixtures. **Lesson**: when a spec catalogue rule and an authoritative fixture conflict and the spec describes the violation as "no-op" / "informational", warning severity is the correct mapping. Reserve error severity for cases where the catalogue says "rejected" / "invalid" / "wrong".

References: `parsed_exercise.py` `tag_coherence_direction_requires_friction` block, `inclined_smooth.parsed_exercise.json`, plan-deviations PR-05.

## 2026-04-30 — [pydantic] computed_field is included in model_dump but rejected by extra=forbid on reload (PR-05)

Pydantic v2's `model_dump_json()` includes `computed_field` properties by default. With `model_config = ConfigDict(extra="forbid")`, the dump can't be reloaded — the computed field appears as an extra input and is rejected. Mitigation: add a `model_validator(mode="before")` that strips computed-field keys from input dicts before Pydantic validates them. This preserves "computed_field is not an input" semantics while keeping dump/load round-trip symmetry. Test pin: `test_body_count_silently_stripped_from_inputs` + `test_fixture_round_trips_through_pydantic`.

References: `parsed_exercise.py` `_strip_computed_fields`, plan-deviations PR-05.

## 2026-04-30 — [tooling] Pre-commit's ruff `--fix` strips inline `# noqa` directives across reformats — globalize the ignore (PR-04b)

After PR-04 we hit `# noqa: PLC0415` and `# noqa: PLW0108` getting **silently stripped** by `ruff-format` and `ruff --fix` whenever the surrounding code reflows. This means inline noqa is fragile — every reformat that touches an adjacent line risks losing the marker. **Mitigation chosen**: when a rule fires for a *legitimate* pattern that we use repeatedly (lazy imports for optional deps, lambdas wrapping positional-only stdlib functions to satisfy `**kwargs` callers), promote the rule to the **global `.ruff.toml` `lint.ignore` list**. Both rules are stylistic preferences; their absence does not cause any real bug. Applied: `PLC0415` (in-function imports) and `PLW0108` (lambda may be unnecessary). Lesson: don't fight pre-commit auto-fixes with inline noqa for stylistic rules — globalize.

References: `.ruff.toml`, `prototype_v3/llm_core/anthropic_adapter.py:75`, `prototype_v3/tests/path_discovery/test_discover_paths.py:309`.

## 2026-04-30 — [testing] Architecture-guard tests use AST + filesystem walk, no module loading (PR-04b)

The 3 import-graph guards walk `*.py` files via `pathlib.rglob`, parse each with `ast.parse`, and check `ast.Import` / `ast.ImportFrom` nodes against forbidden prefixes. They **do not import** any of the modules they audit — this is intentional, so the guard catches `if TYPE_CHECKING:` violations (which never execute) and works on stub files that may have intentionally broken runtime behaviour. The guard runs in ~0.15s on the full Phase 1 codebase (well under the 2.0s budget). Synthetic regression tests plant a temp file with a known violation, run the guard, and assert the violation is reported — confirms the guard mechanism actually catches violations rather than passing trivially because nobody imports anything (false-positive immunity).

References: `prototype_v3/tests/architecture/test_import_graph.py` `_collect_imports`, `TestSyntheticRegressionGuard1Catches`.

## 2026-04-30 — [llm] Anthropic structured-output uses tool-use, not Pydantic-native parse (PR-04)

Unlike OpenAI's `client.beta.chat.completions.parse(response_format=PydanticModel)`, Anthropic's SDK has no Pydantic-native structured output API. The canonical pattern is **tool-use as structured-output mechanism**: define a synthetic tool whose `input_schema = PydanticModel.model_json_schema()`, force `tool_choice={"type":"tool","name":...}`, then read `response.content[<i>].input` as a dict and validate with `PydanticModel.model_validate(input_dict)`. The `LLMAdapter` Protocol stays unchanged (`parse_structured(messages, response_format) → BaseModel`); the translation lives entirely inside the adapter. Round-trip is deterministic when the Pydantic schema fits within Anthropic's tool input_schema constraints (currently no nested-discriminator gotchas observed).

References: `prototype_v3/llm_core/anthropic_adapter.py` `_build_tool` and `_extract_pydantic`, ARCHITECTURE.md §"Token / cost budget per exercise" (Anthropic pricing update).

## 2026-04-30 — [llm] Anthropic refusals come via `stop_reason="refusal"` or missing tool_use block (PR-04)

When the model declines to comply (content policy, ambiguous request, etc.), the response has `stop_reason="refusal"` and the content is text-only (no tool_use). The adapter MUST raise `ValueError` here rather than silently returning a stale model — otherwise the caller would treat the refusal as a successful extraction. Same handling when `stop_reason="end_turn"` and no tool_use block appears (model chose to chat instead of extract). Both cases tested in `tests/llm_core/test_anthropic_adapter.py::TestRefusalHandling`.

## 2026-04-30 — [tooling] Pre-commit's ruff-format strips inline `# noqa` comments on long lines (PR-04)

When pre-commit's `ruff-format` reformats a long line that contained `# noqa: PLW0108`, the noqa survives the format pass. But when format reflows the line into a different shape, the noqa CAN be lost if the noqa was on a reflowed continuation. Mitigation: keep noqa at the END of the same logical line. Caught during PR-04 acceptance after format auto-fix; re-added the noqa to recover ruff-clean state.

References: `tests/path_discovery/test_discover_paths.py:test_value_error_skips_step` — noqa preserved after the reformat by being at the end of a single-line statement.

## 2026-04-30 — [testing] BFS «exhaustive student paths» semantics produce more paths than naive intuition (PR-03)

The v3 stub files contain mathematical Unicode (`−`, `↔`, `→`) and Greek letters in docstrings — intentional and important for physics readability. Ruff's default config flags these as "ambiguous unicode" (RUF002 in docstrings, RUF001 in strings, RUF003 in comments). Initial PR-00 ruff run produced 22 false-positive errors. **Fix**: ignore RUF001/002/003 globally in `.ruff.toml`. The rules are designed for ASCII-only codebases; physics docs need Unicode and the v2 reference codebase uses it everywhere.

References: `.ruff.toml:42-45`, ARCHITECTURE.md uses `↔`, `−`, `Σ` extensively.

## 2026-04-30 — [physics] Variable-arity sums need closure factories, not lambdas (PR-08)

`collinear_force_sum_rules` and `flat_fy_force_sum_rules` emit a `compute_fn` whose
arity depends on the number of force terms — `lambda **kw: sum(kw[n] for n in names)`
suffers from Python's late-binding gotcha when generated inside a loop (`names` ends
up bound to the last loop iteration's value). Fix: factor each closure into a real
`def _make_unsigned_sum_fn(names): def fn(**kw): ...; return fn` factory at module
scope. The `names` tuple is captured by argument, immutable, and the factory is
reusable across both `dynamics_laws.py` and `structural_laws.py`. Same pattern works
for signed sums (`flat.fy_force_sum`'s `n - w + Σfyi`) — pass the per-term sign list
through the factory.

References: `dynamics_laws.py` `_make_unsigned_sum_fn` / `_make_signed_sum_fn`,
`structural_laws.py` `_make_unsigned_sum_fn` (mirror).

## 2026-04-30 — [spec] Spec's `dynamics.collinear_force_sum` "K+1" rule count is per the K terms, not K force_indices (PR-08)

Reading the spec literally: «`collinear_force_sum_rules(force_indices, ..., has_friction)` — N+1 rules where N = arity of the sum equation». The arity is the number of *terms in the equation*, not the number of `force_indices` passed in. With friction, terms = `len(force_indices) + 1` (the +1 is `fx_friction`); rules = `len(force_indices) + 2`. Confirmed via the test acceptance criterion «`(1,2)` + `has_friction=True` → 4 rules». Lesson: when spec says "K+1 variants per K-term sum", count terms after applying flags, not raw indices.

References: `dynamics_laws.py` `collinear_force_sum_rules`, ARCHITECTURE.md §"collinear_force_sum_rules".

## 2026-04-30 — [physics] `flat_fx_friction_*` inverse guard uses signed-input check, not zero-guard (PR-08)

The inverse `f = ±fx_friction` of the friction-component rules has a physically meaningful precondition: friction magnitude `f` must be ≥ 0. Under `moving_right`, the forward says `fx_friction = -f`, so the inverse `f = -fx_friction` is valid only when `fx_friction ≤ 0`. A positive `fx_friction` would imply `f < 0`, which contradicts the moving-right tag. Inverse guards therefore check the SIGN of the input (not just zero), and raise with a tag-specific message. This catches LLM-injected inconsistent values (e.g. teacher said "moving right" but typed `fx_friction=+5`) at compute time rather than letting them silently propagate as a negative friction magnitude downstream.

References: `dynamics_laws.py` `flat_fx_friction_moving_right_rules._f_from_fx_friction`, ARCHITECTURE.md §"Flat-surface x-axis friction".

## 2026-05-02 — [llm] Token-budget verification needs a real tokenizer, not a char heuristic (PR-15a)

PR-15a's `SYSTEM_PROMPT` had to fit under a 3.5K-token target with ~500-token headroom for PR-15b's 6 additional examples. The first complete draft hit ~12 000 chars and looked fine on a 4-chars-per-token rule of thumb (≈ 3 000 tokens), but tiktoken `cl100k_base` measured **3 893 tokens** — over the 3.5K target and dangerously close to the 4K hard cap. Greek-heavy mixed prompts run at ≈ 3.0 chars/token, not 4.0; bilingual content makes the heuristic unreliable in either direction. Trimmed verbose section headers and merged compact phrasing got it to 3 203 tokens (~300 tokens of headroom). The PR's char-based assertion (`< 14 000` for the 4K cap, `< 12 000` for the 3.5K target) is good enough as a smoke guard, but PR-23 should add a tokenizer-based CI check before PR-15b lands so the budget is enforced on the actual tokenizer the model uses.

References: `subject_modules/physics/ingestion/engine/prompt_builder.py` SYSTEM_PROMPT, `tests/physics/test_prompt_builder.py::TestSystemPromptStructure::test_under_3500_token_target_for_pr15a`, `pr-details.md §PR-15a` bullet 5 (token budget), `pr-details.md §PR-23` (CI guard).

## 2026-05-02 — [tooling] Frozen-dataclass field shape forces hashability discipline (PR-13e → PR-14)

`TagRuleEffect` (frozen dataclass) needed a new `preloaded_constants` field so each regime tag could declare what to inject into segment initial state. The natural shape was `dict[str, ConstantSpec]`, but adding a `dict` field made the dataclass unhashable (test `test_frozen_hashable` flipped red), which broke downstream code that put `TagRuleEffect` instances in sets / used them as dict keys. The fix is mechanical — `tuple[tuple[str, ConstantSpec], ...]` — but it's worth flagging because the test catch is what surfaces the issue. A frozen dataclass's hashability is "all fields hashable" by structural rule, and adding any mutable container silently breaks it; a single `test_frozen_hashable` per dataclass is cheap insurance against regression.

References: `subject_modules/physics/ingestion/engine/regime_rule_registry.py` `TagRuleEffect`, `tests/physics/test_regime_rule_registry.py::test_frozen_hashable`.

## 2026-05-02 — [spec] Three-tier canonicalization with module-import-time invariant (PR-14)

`scoped_quantity_builder.py` partitions every legal LLM-emitted symbol into three disjoint sets: `CANONICAL_SET` (identity), `SAFE_ALIASES` (silent rewrite — `K → Ek`, `W_βάρους → W_gravity`, etc.), and `AMBIGUOUS_FORBIDDEN` (hard reject — `v0`, `a`, `u`, bare `F`/`fx`/`fy` whose canonical depends on segment frame the canonicalizer can't see). The disjointness is asserted at module import via `_validate_disjoint_sets()` so a bad merge can never ship. The reason this was worth a dedicated invariant: in v2 the symbol mapper accumulated overrides as scenario-specific dicts (`_2D_PROJECTILE_OVERRIDES`, `_1D_OVERRIDES`) which silently flipped the canonical of `v0` based on regime context — a category error that caused subtle wrong-symbol bugs in horizontal-launch problems. Splitting "always-safe" from "ambiguous, force CoT to disambiguate" makes the contract loud and the invariant cheap.

References: `subject_modules/physics/ingestion/engine/scoped_quantity_builder.py` `CANONICAL_SET` / `SAFE_ALIASES` / `AMBIGUOUS_FORBIDDEN` / `_validate_disjoint_sets`, ARCHITECTURE.md §"Canonicalization policy (C5 — RESOLVED)", `pr-details.md §PR-14`.

## 2026-05-02 — [architecture] Build the contract before the implementation: matcher is post-v3.0 (M2 closure)

The four BFS-engine PRs that closed M2 (PR-13c eager dedup + PathDAG, PR-13d goal-relevance pruning, PR-13e smart-givens, PR-13e.1 inclined-plane) all targeted **matcher readiness** rather than matcher implementation. The matcher itself is explicitly out-of-scope for v3.0 per `implementation-plan.md` §7. Confusion almost crept in mid-cycle when the «next big feature» framing made it sound like the matcher should ship next; in fact every PathTree shape decision (orphan rules, contributing rules, partial-order dependencies, explicit-vs-implied input split) was already a pure contract decision — implementing the matcher in v3.0 would only have meant building a consumer for a contract that's perfectly serviceable as a future v3.x deliverable.

The pattern: when a feature splits cleanly into «producer» (path discovery, matcher contract) and «consumer» (matcher implementation), shipping just the producer + frozen contract first is more maintainable than shipping both at once. The contract becomes the test target — every PathTree gets validated against the four-tier feedback table even though no live matcher is verifying it. The matcher PR (v3.x) will then have a substantial empirical baseline of paths to test against.

Lesson: re-check scope every time you describe «what's next». If the original plan documented something as out-of-scope and you find yourself drafting an implementation review template for it, stop and re-confirm scope. The cost of a 2-minute scope check is much smaller than the cost of half-built code that has to be partially rolled back.

References: `implementation-plan.md` §7 (out-of-scope list), §"Matcher status — explicitly post-v3.0"; `ARCHITECTURE.md` §"Four-tier matcher feedback contract"; `pr-details.md` §PR-13c (matcher contract introduced) + §PR-13e (contract extended with explicit/implied split).

## 2026-05-01 — [architecture] Events and regime constants belong in givens, not steps (PR-13e deferred → smart-givens)

The residual M2 gap on `projectile_45deg.alpha` is **not a search-algorithm problem** — it's a rule-emission problem. Diagnostic of the one path that forward BFS does eventually find (under loose limits, ~6 min wall time, chain depth 17): the path has 16 contributing steps and 0 orphans. Of those 16, **seven are regime/event constants that no high-school student would write as derivation steps**:

- 4 free-flight constants (`ax = 0` and `ay = -g` for each of two segments) — students state these once as «αφού ελεύθερη πτώση» and never again.
- 1 apex event constant (`vy = 0` at apex) — student writes «στο μέγιστο ύψος» as a given, not as a step from a constraint rule.
- 1 same-level event constant (`Δy = 0` across launch→impact) — student writes «επιστρέφει στο έδαφος».
- 1 trivial composition (`Δy_apex_impact = -h`) — direct algebraic consequence of the previous, not a discrete step.

The BFS treats all 7 as separate firings, each adding a fingerprint and inflating the queue. This roughly doubles the chain depth on multi-segment projectile-style problems and pushes the depth-16 case past forward-BFS reach.

**Lesson**: when forward BFS can't find a path that the rule library mathematically supports, the temptation is to add a fallback algorithm (backward DFS, best-first, A\*). The architecturally cleaner fix is to ask «what is being emitted as a step that should have been a given?». Regime tags and phase events are by their nature **declarative constraints**, not derivation steps — they should live in the initial state, not in the BFS-fired chain. Moving them eliminates the search problem entirely instead of working around it.

This insight aborted the PR-13e backward DFS implementation in its GREEN-tests phase. The smart-givens refactor (sized as a future PR, scope: extend `regime_rule_registry` so tags declare preloaded constants alongside rule families) is now the planned fix. See `pr-details.md` §PR-13e (deferred entry) and `plan-deviations.md` PR-13e for the full reasoning trail.

## 2026-05-01 — [process] A workaround that will be obsoleted by the next PR is worse than honest deferral (PR-13e)

PR-13e was at GREEN-tests phase (14 unit tests passing, integration test failing on cartesian-product explosion) when it became clear that a deeper architectural fix (smart-givens preloading) would close the same gap with strictly better matcher feedback. The choice was: ship a degraded backward-DFS fallback now (single canonical Kahn's linearization, no orphan-augmented variants, ~150 LOC + schema v3 bump that the next PR would obsolete), or ship PR-13d cleanly with the gap clearly documented as deferred.

The deferral was the right call. Reasons:
1. **Architectural cleanliness**: a fallback that we know we will throw away is dead code on day one.
2. **Matcher feedback**: `paths_via_fallback=True` paths cap the matcher at 2/4-3/4 feedback dimensions. Smart-givens preserves full 4/4 across all fixtures.
3. **Git history**: «PR-13e: deferred → PR-15: smart-givens closes it» is one transition. «PR-13e: ship fallback → PR-15: smart-givens → PR-15a: remove fallback module → PR-15b: schema v4 to drop paths_via_fallback» is four transitions of churn.
4. **Risk**: a half-done backward-DFS module sitting in the codebase invites confusion («is this the canonical fallback or interim?») and bit-rot.

Lesson: when an interim solution is being designed because the «real» fix is too big to do today, sanity-check that the interim is not being pre-obsoleted. If the next PR will replace it, ship the gap as documented xfail and skip the interim. Documenting why we deferred is more valuable than shipping scaffolding.

References: `pr-details.md` §PR-13e (deferred), `plan-deviations.md` PR-13e (full implementation-aborted-at-GREEN narrative).

## 2026-05-01 — [process] Diagnose before designing — confirm rule-library state before scoping new rule families (PR-13d)

Post-PR-13c the M2 gate landed at 10/13 instead of the predicted 12/13. The two failing fixtures (`multi_segment_friction.alpha`, `projectile_45deg.alpha`) were initially relabelled "rule-library gaps" on the assumption that they needed cross-phase composition rules the library didn't have, and the next PR was scoped as new rule modules (`phase_propagation`, `span_aggregation`). Direct inspection of the active rule list — *before any code was written* — showed the cross-phase rules already exist: `kinematics.uniform::vel_end_equals_vel_start` covers the velocity preservation case, and `structural.segment_composition` already emits `dx|launch_0|impact_2 = dx|launch_0|apex_1 + dx|apex_1|impact_2`. Priming the BFS with the goal-producing rule's `needs` confirms the rule fires in 1 step. The actual bottleneck was BFS scalability — depth-14+ chains drowning in irrelevant short-prefix rule subsets — and the right fix is goal-relevance pruning, not new rule families.

Lesson: when a fixture returns "0 paths, no hang", the rule library's reachability claim deserves independent verification before any new rule is designed. A 15-line script that lists `r for r in rules if r.produces == goal` and primes BFS with the rule's needs is enough to distinguish "rule missing" from "rule present but unreachable under current BFS limits". Skipping that step nearly produced redundant code and would have left the real problem unfixed. The user's instinct to «check the rule library first» before approving the new modules saved a wasted PR.

References: pr-details.md §PR-13d, plan-deviations.md PR-13d entry.

## 2026-05-01 — [process] Document-first design for cross-cutting changes: PathDAG insight surfaced in chat (PR-13c)

The `PathDAG` design — keep all BFS-discovered paths (including orphan-augmented variants) and attach a partial-order DAG with contributing-vs-orphan classification — was not in any pre-existing spec. It emerged from a chat-level review where the user observed: (a) state-level dedup would collapse strategies and break the «every valid student-style path» semantic, (b) but lazy fingerprint dedup hangs on complex fixtures, (c) the resolution is eager fingerprint dedup + per-path DAG so the matcher gets enough information to distinguish redundant vs invalid student steps. The resulting design is a Pareto improvement: no path loss, bounded BFS queue, four-tier pedagogical feedback granularity, and zero implementation cost beyond a `frozenset` allocation per fire.

Lesson: when a design decision has cross-cutting implications (BFS engine + Path data model + persistence + future matcher contract), the documentation phase **before** implementation is non-negotiable. The user explicitly requested «κανε ενα καλο review» before code, and the resulting `ARCHITECTURE.md` + `pr-details.md` updates surfaced two implementation details (PathStep.rule_needs propagation, `Path.from_steps` signature change) that would have been easy to miss in a code-first approach.

References: ARCHITECTURE.md §"Eager dedup", §"PathDAG", pr-details.md §PR-13c, plan-deviations.md PR-13c entry.

## 2026-05-01 — [physics] Tag self-markers in registry: dispatcher contract requires explicit pass-through (PR-13)

The `skill_rules` dispatcher reads `"free_flight" in families`, `"no_friction" in families`, etc. — i.e. it expects regime tags to appear as RESOLVED FAMILY STRINGS, not just as regime tag inputs. Initially the registry mapped `free_flight` → projectile families only, omitting the tag itself. Result: dispatcher missed the `free_flight` flag, didn't emit projectile motion rules, BFS found 0 paths for free-fall fixtures. Fix: add the tag string itself to its own `includes` set (self-marker). Same pattern as `constant_acceleration_shared` and `projectile_launch` (both already had this). Lesson: when a dispatcher gates on tag strings, the registry MUST forward those strings as families — there is no implicit «tags pass through alongside families» channel in this architecture.

References: `regime_rule_registry.py` (free_flight, no_friction, inclined_plane self-markers), `skill_rules.all_physics_rules` (`is_inclined = "inclined_plane" in families`).

## 2026-05-01 — [physics] v3 free_flight tag was missing acceleration constraints (M2 gap) (PR-13)

ARCHITECTURE.md spec for `free_flight` says «existing v2 families (unchanged)» but v2's `projectile.constraint_horizontal_force_balance` and `_vertical_force_balance` (which produced `fnx = 0` and `fny = wy`) were silently dropped in v3 with no replacement. Result: BFS could derive `wy` and `Em` chain, but couldn't reach `ay` (since no rule said `ay = -g`), so projectile kinematic chain never fired. Discovered when M2 gate tests showed 0 paths for `free_fall_simple` despite all energy chain rules being present. Fix: added `projectile.free_flight_ax` (ay=0, zero-arg) and `projectile.free_flight_ay` (ay = -g, needs g) families in `core_laws.py`. Lesson: «existing v2 families (unchanged)» in the spec is unreliable when v3 broke a v2 family naming convention — always cross-check what v3 actually renames or drops, especially for foundational physics rules.

References: `core_laws.py::projectile_free_flight_acceleration_rules`, `regime_rule_registry.py` `free_flight` tag includes, plan-deviations PR-13.

## 2026-05-01 — [process] BFS path explosion on multi-segment fixtures is a real performance concern (PR-13)

Multi-segment / multi-body fixtures (`multi_segment_friction`, `two_body_contact_flat`, `projectile_45deg`) hit BFS path explosion: even with `max_queue_size=100` (forcing dedup activation immediately), tests don't terminate within minutes. Suggests the dedup mechanism alone isn't enough — the state space genuinely grows too fast for these complex exercises. Possible causes: (a) all-pairs structural composition rules add O(n²) emissions per axis, (b) Newton/weight/friction emit all-pairs internally too (PR-08 carried-over v2 convention), (c) energy.mechanical_conservation emits per spanning conservative run, (d) dedup fingerprints are computed per-derivation (frozenset of variant_ids) — not per-state, so different orderings of equivalent rule fires count as distinct. Lesson: the «every valid student-style path» semantics has an inherent exponential cost. The path-tree saturation mechanism was sized for ~80-200 paths per goal; complex fixtures may need the BFS engine to either (i) implement state-level dedup (frozenset of {ref: rounded_value}), or (ii) prioritize shorter chains, or (iii) cap rule emission preemptively (e.g. drop all-pairs Newton when per-pair Newton suffices). PR-13c will profile and decide.

References: `test_acceptance_fixtures.py::_KNOWN_M2_GAPS` (the 6 xfail cases), plan-deviations PR-13 «M2 gate partial close».

## 2026-05-01 — [process] Dispatcher splitting into per-frame helpers improves testability (PR-12)

The `all_physics_rules` dispatcher in skill_rules.py is the most complex code in the project — 30+ family checks, 5 distinct dispatch branches (flat / inclined / energy / structural / shared-accel partition). Initially planned as one giant function. Split into 3 inner helpers: `_dispatch_flat_segment`, `_dispatch_inclined_segment`, `_dispatch_energy_segment`. Each has a clear single responsibility (frame-specific or cross-cutting). The flat-vs-inclined branch in the main loop is now a 2-line if/else. Result: 100% coverage achieved with targeted single-flag tests (one test per gated family) — would have been miserable to test with one monolithic function.

References: `skill_rules.py::_dispatch_flat_segment / _dispatch_inclined_segment / _dispatch_energy_segment`.

## 2026-05-01 — [physics] Single-segment conservative run is NOT a no-op for energy conservation (PR-12)

Initial test assumption: «if only segment 2 is conservative (rough seg 1 blocks), no `energy.mechanical_conservation` rules emit.» Wrong. The conservative-run partitioning treats a single conservative segment as a 1-element run, and `energy_mechanical_conservation_rules(("phase_a", "phase_b"), body)` emits 2 rules (forward + reverse) for that 2-phase span. Physically correct: Em IS preserved across a smooth segment, regardless of what the previous segment did. The «blocking» property is that no conservation rule SPANS the rough segment — i.e., no rule like `Em[start] = Em[stop]` is emitted, only within-run rules like `Em[surface_change] = Em[stop]`. Lesson: when testing conservative-run partitioning, assert on the SPAN of emitted rules, not on their COUNT.

References: `skill_rules.py::all_physics_rules` (energy mechanical conservation loop), `test_skill_rules.py::test_friction_segment_blocks_conservation`.

## 2026-05-01 — [process] When in doubt about cross-cutting helper placement, search ARCHITECTURE.md first (PR-11)

PR-11's `composite_system_newton_rules` needed `_segment_force_indices` for internal/external force classification. Initial draft had it as a local private helper. Research-based search of ARCHITECTURE.md found §RQ-9 explicitly resolves placement to `skill_rules.py` (PR-12). Lesson: when adding a helper that LOOKS subject-specific but might be reused, grep for its name in ARCHITECTURE.md before deciding placement. Often the spec already answered the question. The cost of grepping = 30 seconds; the cost of refactoring later = a separate PR. Applied here as parametric injection (`segment_force_indices=None` arg with regex fallback) — PR-11 ships standalone, PR-12 plugs in canonical helper without breaking changes.

References: ARCHITECTURE.md §RQ-9 line ~3888, PR-11 plan-deviations entry, `interaction_rules.py::composite_system_newton_rules`.

## 2026-05-01 — [physics] `input_names=()` is for MULTI-BODY rules only, not all cross-body (PR-11)

Initial draft assumed all cross-body rules (N3 + encounter + composite) should use `input_names=()` for safety. Research showed only `composite_system_newton_rules` needs this — composite genuinely aggregates same-symbol quantities from different bodies (`m|b1`, `m|b2`, ...) where flat `m` keyword would collide. N3 linking has only 1 input per rule (one body's force), so `("f",)` is unambiguous. Encounter rules same: `("v",)` for the single value being copied. Lesson: «empty input_names» is a fallback for symbol-collision cases, not a blanket cross-body convention. Apply it sparingly so the architecture-contract test (`test_rule_kwargs_contract.py`) keeps tight allowlists.

References: ARCHITECTURE.md §IBD-2 «compute_fn kwargs convention», ARCHITECTURE.md §interaction_rules.py lines 1875-1879, PR-11 §6.1 review.

## 2026-05-01 — [physics] `W_applied` and `W_net` are intentionally redundant (PR-10)

`W_applied` (sum of external-force works) and `W_net` (total work including gravity + friction + external) are emitted as **separate** families with **no direct equation linking them**. This is by design (ARCHITECTURE.md line 1555): the BFS reaches `W_net` via two independent chains — one through individual `W_Fi` terms and one through `W_applied` — and dedup collapses fingerprint-equivalent paths. The redundancy is the point. Don't try to unify them under `W_net = W_gravity + W_friction + W_applied` — that would couple two families that should remain mathematically independent (e.g. teacher asks for `W_applied` directly even when no `W_net` exists in the exercise).

References: `energy_laws.py` `energy_work_applied_sum_rules` + `energy_work_net_sum_rules`, ARCHITECTURE.md §"Relation to W_net".

## 2026-05-01 — [physics] Atomic decomposition (RQ-5) survives BFS path explosion (PR-10)

The kinetic-energy chain in v3 is `Ek → vm → vx,vy` (3 hops) where v2 had a single `Ek = ½·m·vy²` shortcut. Concern: would the longer chain produce a path explosion? Empirically no — `derivation_fingerprint` (PR-03) treats path order as irrelevant, so all reorderings of the same rule set collapse to one path. Atomic decomposition adds rule-firing diversity (more chains the BFS can try) without inflating the final PathTree's path count for typical exercises. The size penalty is on rule-library construction time (12 families vs 1 in v2), which is paid once per exercise — milliseconds.

References: `energy_laws.py` (atomic decomposition principle pinned via `TestAtomicDecompositionRQ5`), `derivation_fingerprint` in `cycle_detection.py`.

## 2026-04-30 — [process] Closure-factory helpers extracted at the duplication threshold (PR-09 / PR-09b)

PR-08 introduced `_make_unsigned_sum_fn` and friends as module-private factories in `dynamics_laws.py`, then PR-08 duplicated unsigned pair into `structural_laws.py`, and PR-09 duplicated all four into `inclined_plane_laws.py` — third copy. The user-approved refactor rule is «extract when ≥4 modules use the helper, not before». Rather than wait for PR-10 (`energy_laws.py`) to be the silent fourth duplicator, the extraction was done as a small standalone refactor PR (PR-09b) so PR-10 starts with a clean slate. Result: 46 lines of duplicated code removed, factories live in `shared_kernel/domain/compute_fn_factories.py`, `safe_div` lives in `shared_kernel/domain/numeric.py`. Process lesson: when you can predict the next duplicator, extract one PR ahead — keeps the consumer PR focused on its actual feature work.

References: `shared_kernel/domain/compute_fn_factories.py` (new in PR-09b), plan-deviations PR-09b.

## 2026-04-30 — [physics] Slope-frame lambda for compute_fn cannot use `as` keyword in `*, ` form (PR-09)

`inclined_newton_slope_rules` produces `fns = m·as`. Python's `as` is a reserved keyword, so `lambda *, m, as: m * as` is a SyntaxError. Workarounds: (a) `lambda *, m, **kw: m * kw["as"]` — flexible but loses lint signal, (b) explicit `lambda **kw: kw["m"] * kw["as"]` — used here for slope rules. The `input_names` tuple still uses the literal string `"as"` to match the slope-frame symbol convention. Same workaround applies anywhere the kwarg key collides with a Python keyword (`as`, `is`, `in`, `for`, `if`, `class`, `def`, etc.).

References: `inclined_plane_laws.py` `inclined_newton_slope_rules`, ARCHITECTURE.md §"inclined_plane.newton_slope".

## 2026-04-30 — [physics] Promote private helpers when crossing module boundaries (PR-09)

Spec sometimes refers to a helper by its `_`-prefixed name and uses it across modules. When that happens, rename to public — importing a `_`-prefixed symbol from another module is a Python anti-pattern (signals "private, do not touch"). PR-09 promoted `core_laws._kinematics_1d_const_accel` → `core_laws.kinematics_1d_const_accel_parametric` and `_kinematics_1d_uniform` → `kinematics_1d_uniform_parametric`. Same name in spec, just without the leading underscore. Test imports update mechanically; no semantic change.

References: `core_laws.py` parametric helpers, `inclined_plane_laws.py` `inclined_kinematics_*_laws`, plan-deviations PR-09.

<!-- Example:
## 2026-05-03 — [physics] Inclined plane sign convention bites at φ=45° (PR-09)

The path-geometry bridge `dy = -ds·sin(phi)` is intuitive going up the slope, but at exactly φ=45°, `sin(45°) = cos(45°)` and a typo swapping `sin` for `cos` produces numerically identical fixture results — silently wrong. Catch was the φ=30° fixture, which has a 1.73× ratio and made the swap obvious.

References: physics/domain/inclined_plane_laws.py:142, ARCHITECTURE.md §"inclined_plane_laws.py — Path geometry bridge"
-->

## 2026-05-02 — [llm] Worked-example JSONs in prompts ship MINIFIED, not pretty-printed (PR-15b)

PR-15a's 3 worked examples were embedded as pretty-printed JSON (newlines + indentation) for human readability. Empirical measurement during PR-15b shows the whitespace tax is **~10 % of total tokens** (not 30–40 % as a naive «JSON minification can save 30 %» rule of thumb would suggest — Greek-heavy mixed prompts have less proportional whitespace per content unit than ASCII-only payloads). Concretely, with all 9 worked examples in the prompt:

- Pretty-printed: 16 194 chars / 7 059 tokens.
- Minified (no whitespace, `json.dumps(obj, separators=(',', ':'), ensure_ascii=False)`): 14 653 chars / 6 336 tokens.
- Reduction: 1 541 chars (9.5 %) / 723 tokens (10.2 %).

Empty-array drops add another ~120 tokens: omitting `"interactions":[]`, `"relations":[]`, `"newton_third_law_pairs":[]` from examples that don't use them (they're optional-with-default in the schema, so the LLM does not need to see them in every example). Combined: **6 215 tokens at PR-15b ship time, 844-token absolute saving (12.0 %) vs pretty-with-empty-arrays baseline**.

10 % is small enough that you could naively dismiss it as «no point bothering» — but it's load-bearing under cap pressure. Pre-PR-15b the prompt had 228 tokens of headroom under the 4 K cap; post-additions (6 fixture examples + 3 templates) it was 580 tokens over the 4.5 K re-baseline cap. The minification + empty-drop combo is what kept the cap raise from being even larger (would have needed 7 000+ instead of 6 500). When budget is tight, every percent compounds.

Lesson: when a worked example is in a system prompt that is sent on every call, the JSON's whitespace is a permanent recurring cost. Minify at definition time. Use a `_pretty_json_for_humans(name)` debug helper if needed for code review, but the production constant stays minified. **Don't trust generic «JSON minification saves X %» numbers — measure for your specific prompt with your tokenizer of record.** Greek+English+JSON has different whitespace ratios than pure-ASCII JSON-API payloads.

References: `subject_modules/physics/ingestion/engine/prompt_builder.py` (all 9 example JSONs minified inline), plan-deviations PR-15b «System-prompt token cap re-baselined» Step 4 measurement table (the empirical 7059→6336→6215 progression).

## 2026-05-02 — [tooling] Tokenizer measurements need version + context captured per-entry (PR-15b)

The PR-15a `lessons-learned.md` entry from earlier today claimed the system prompt measured 3203 tokens. The PR-15b implementation re-measured the same `SYSTEM_PROMPT` constant on the same day and got **3772 tokens** — 569 tokens (17.7%) higher. The discrepancy was never resolved: either the original measurement used a different tokenizer encoding (cl100k_base vs an older or model-specific encoding), a different tiktoken version (tokenizer rules can shift across releases), the measurement was taken before some uncatalogued post-PR-15a edit landed, or there was simple human/copy-paste error in the original log entry. The char-based smoke test (`< 14 000`) had passed comfortably the whole time, so no CI guard caught the drift.

Net effect: PR-15b's token-budget plan was built on the wrong baseline number, and the «800-token headroom» the spec claimed was actually 228 tokens. The downstream cascade was a re-baselining event mid-implementation and a much larger re-baseline at the end (4K → 6.5K).

Lesson: every lessons-learned entry that cites a tokenizer measurement MUST also cite (a) tokenizer library + version (`tiktoken 0.12.0`), (b) encoding name (`cl100k_base`), and (c) a way to reproduce (`from prompt_builder import SYSTEM_PROMPT; len(enc.encode(SYSTEM_PROMPT))`). Without these three, the number is unverifiable on read-back. Same discipline applies to character counts when they're load-bearing.

Future improvement: PR-23 architecture guard for token-budget should run the tokenizer in CI so a re-baseline event surfaces immediately on PR diff, not by a downstream PR's accidental re-measurement.

References: `lessons-learned.md` original entry «Token-budget verification needs a real tokenizer» (the entry being amended), plan-deviations PR-15b Step 1 measurement.

## 2026-05-03 — [process] When the spec self-contradicts, count references — the dominant interpretation usually wins (PR-18)

PR-18's file location had a 2-way contradiction in the spec itself:
ARCHITECTURE.md line 408 said `physics/ingestion/application/use_cases/generate_path_trees.py`
while ARCHITECTURE.md line 3606 (SOLVER_MODULES list) said
`prototype_v3.path_discovery.application.use_cases.generate_path_trees`. My
first instinct was to «pick the more architecturally clean location» —
which led me to recommend Option B (move to physics/ingestion). The
**actual** spec-true path emerged only after a comprehensive grep:
8 spec/code references said path_discovery, only 1 (line 408) said
physics/ingestion. The dominant interpretation was clearly path_discovery.

The «cleaner architecture» framing was misleading because the file was
ALREADY at path_discovery, the existing CLI consumer ALREADY imported
from there, and the `path_discovery/__init__.py` description ALREADY
documented it there. Moving would have created MORE drift, not less.

The fix: tighten Guard 1's scope to match the documented architectural
intent (the existing module-stub docstring literally said «the CI guards
explicitly account for the application layer» — but the implementation
hadn't followed through). Single-location structural fix that preserves
the critical invariant («BFS engine + data types stay subject-agnostic»)
and unblocks future application/ orchestrators transparently.

Lesson: when spec self-contradicts, do an exhaustive cross-reference
count BEFORE choosing. The dominant reference usually represents the
load-bearing interpretation; outliers are often paragraph-level drift
that crept in during edits. A 30-second grep saves a multi-PR file move.

References: `plan-deviations.md` PR-18 entry (full discovery + 8:1 ratio
+ resolution); `tests/architecture/test_import_graph.py`
(`GUARD1_PATH_DISCOVERY_EXEMPT_DIRS` constant + `_iter_guard1_files`
narrowed iterator + `test_application_layer_is_intentionally_exempt`
positive-case pin); ARCHITECTURE.md line 408 (now patched) + line 3606
(SOLVER_MODULES list, now annotated).

## 2026-05-02 — [testing] Reviewer-mode probing catches bugs that spec-driven tests miss (PR-17)

PR-17's acceptance criteria in pr-details exhaustively cover the documented cases of `harvest`'s confidence reinforce/decay logic — but only for the **single-existing-entry** scenario. The 30 spec-driven tests all passed; the implementation looked correct. A reviewer-mode probe through edge cases (running the same harvest sequence with multiple existing entries of mixed agreement) surfaced a real bug: the original implementation treated the entire batch as «disagreeing» whenever any disagreement existed, decaying agreeing entries that should have been reinforced.

Spec single-entry decomposition does not generalise unambiguously to multi-entry cases. The author has to make a per-entry-vs-batch-level decision; the spec doesn't specify which is correct. My first impl picked batch-level (treat the collision as «one event») without realising it; reviewer-mode caught the divergence by exercising the multi-entry path.

Lesson: even with strict TDD red-phase discipline, spec-driven tests have a coverage ceiling at «documented cases». Reviewer-mode is a separate pass that probes edge cases the spec authors did not anticipate. Both passes are necessary; neither replaces the other. For complex stateful methods (`harvest`, `merge`, `migrate`, etc.), schedule explicit reviewer-mode time after the spec-driven tests pass.

The reviewer-mode probe also caught a defensive issue (negative `top_k` falling into Python's negative-slice semantics — silent surprise instead of empty result). Single-line fix, but the test was missing.

References: `tests/physics/test_correction_store.py::TestMixedAgreeingAndDisagreeing`, `subject_modules/physics/ingestion/correction_store.py::PhysicsCorrectionStore.harvest` (per-entry handling block), `query_by_text` top_k clamp.

## 2026-05-02 — [process] Spec scope and spec cap can be internally inconsistent — measure before promising (PR-15b)

The PR-15b spec asked for «6 additional worked examples + RQ-15 corrections template + RQ-16 retry templates, total system prompt < 4K tokens». Empirically the 6 fixture-aligned examples alone cost ~3K tokens (avg 500 tokens each, range 411–982) — that exceeds the 4K cap before any rule text is in the prompt. The 4K cap was set in PR-15a era based on a token estimate that never measured what 6 fixture-shape examples actually cost.

The implementation flow: estimate (720 tokens) → first re-baseline (4500 cap) → empirical (3287 tokens, 4.5× over estimate) → re-baseline again (6500 cap, after measuring all four compression strategies). Two re-baselines in one PR is a smell. The smell points at the original spec writing, not at the implementation: nobody measured whether 6 fixture-aligned examples could actually fit in 4K before promising it.

Lesson: when a future PR's spec contains both a content scope («6 examples») and a budget («< 4K tokens»), measure a representative content unit BEFORE locking the budget. A single existing fixture's JSON serialized through tiktoken takes <30 seconds and gives a calibrated multiplier. Without that, the spec is asserting a relationship between two unmeasured quantities — and the spec author becomes a hostage to the eventual implementer's discovery that the math doesn't work.

Same principle applies to LOC estimates, but tokens are a sharper case because the cost is non-linear (lost-in-the-middle, cache breakpoints) rather than just labor-hours.

References: plan-deviations.md PR-15b «System-prompt token cap re-baselined» (the full Step 1–5 measurement audit), pr-details.md PR-15b §5 (the original «< 4K» that didn't survive contact with reality).

## 2026-05-10 — [physics] Pre-flight grep before extending shared-naming constants (PR-α)

PR-α extended `policies.py::ADDITIVE_SEGMENT_NAMES` with path-integral work quantities. The plan listed 7 candidate names from semantic intent (`W_friction`, `W_gravity`, `W_total`, `W_external`, `dEk`, `dU`, `dEm`). A 30-second grep across `subject_modules/physics/domain/` revealed only 4 actually existed in the library — and 2 of those had different names than the plan assumed (`W_net` not `W_total`, `W_applied` not `W_external`). The remaining 3 (`dEk`/`dU`/`dEm`) did not exist as named segment quantities at all — energy deltas are computed inline via `Ek_end - Ek_start`, not as standalone segment objects.

If we had just edited the constant per the plan, BFS would have searched for unreachable composition targets in 3 spans, silently wasting cycles and producing confusing «no producer» diagnostics later. The pre-flight grep prevented this entirely.

Lesson: when a plan says «extend X with these N names», treat the names as hypotheses, not declarations. Grep for each candidate against the actual library before editing. The §2.5 ritual's «pre-flight discovery» step exists for exactly this — it's not optional reading.

References: `findings/2026-05-10-rule-library-completeness-plan.md` §3.2.0 (Step 0 grep methodology), `plan-deviations.md` PR-α entry, commit `1a096af`.

## 2026-05-11 — [performance] Spec-correct rule emission can blow up BFS 34× if premises are unsatisfiable (PR-β)

PR-β added per-force `W_F<i>` multi-segment composition rules per plan §5.2 — injected via body-level union of force indices (`_extract_force_indices`). All unit tests passed; orchestrator emitted the expected rules. Acceptance suite ran in **8h 53m** vs the **15:41 PR-γ baseline** — a **34× regression** in a single PR.

Root cause: when force F<i> is absent in a sub-segment, post-PR-γ no `force_decomposition` rule emits there, so `W_F<i>|<absent-seg>|b<n>` has no producer chain. The composition rule `W_F<i>|p0|pN = Σ W_F<i>|p_k|p_{k+1}` has an unsatisfiable premise — but BFS doesn't know that ahead of time. It explored the dead end extensively for every spanning pair of every force-bearing fixture.

The fix: switch from body-level union to per-segment intersection. F<i> contributes a composition axis only if it is present in EVERY sub-segment. This is also semantically cleaner — composition is only useful when every term in the sum is derivable. With intersection gating, acceptance ran in **6:26 — faster than the pre-PR-β baseline** (force-bearing fixtures with single-segment-active forces skip the composition emission entirely).

Two compounding insights:
1. **Unit tests don't catch BFS explosion**. The unit tests in `test_per_force_composition.py` verified that the rules were emitted with correct structure. They said nothing about whether BFS could productively use those rules. Acceptance suite is where the «can BFS actually traverse this?» question gets answered, and it has to be run.
2. **Spec-correct ≠ BFS-friendly**. The union-based plan was structurally correct — composition rules ARE correct identities. The issue was that BFS explores those rules even when their premises can't be satisfied. The semantic that prevents this exploration (intersection) is also more correct: «only compose what's derivable».

Lesson for future rule-library work: when adding rules with conditional reachability, run acceptance suite as a smoke gate before declaring done. Unit tests verify *emission*; acceptance verifies *traversal*. They are not substitutes.

Also: the cleanest fix for unsatisfiable-premise rule classes is gating-at-emission. Adding rules and hoping BFS will skip them efficiently is a category mistake — BFS will explore everything reachable, including dead ends.

References: `findings/2026-05-10-rule-library-completeness-plan.md` §5.2 (original union-based spec), `plan-deviations.md` PR-β entry (the empirical pivot), commit `02ac541` (intersection implementation), `scripts/validate_lt4_block_on_floor.py` (end-to-end LT-4 validation that still passes with intersection gating).
