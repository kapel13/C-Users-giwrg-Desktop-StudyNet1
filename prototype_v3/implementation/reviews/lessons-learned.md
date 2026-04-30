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

<!-- Example:
## 2026-05-03 — [physics] Inclined plane sign convention bites at φ=45° (PR-09)

The path-geometry bridge `dy = -ds·sin(phi)` is intuitive going up the slope, but at exactly φ=45°, `sin(45°) = cos(45°)` and a typo swapping `sin` for `cos` produces numerically identical fixture results — silently wrong. Catch was the φ=30° fixture, which has a 1.73× ratio and made the swap obvious.

References: physics/domain/inclined_plane_laws.py:142, ARCHITECTURE.md §"inclined_plane_laws.py — Path geometry bridge"
-->
