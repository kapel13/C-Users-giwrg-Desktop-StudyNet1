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

<!-- Example:
## 2026-05-03 — [physics] Inclined plane sign convention bites at φ=45° (PR-09)

The path-geometry bridge `dy = -ds·sin(phi)` is intuitive going up the slope, but at exactly φ=45°, `sin(45°) = cos(45°)` and a typo swapping `sin` for `cos` produces numerically identical fixture results — silently wrong. Catch was the φ=30° fixture, which has a 1.73× ratio and made the swap obvious.

References: physics/domain/inclined_plane_laws.py:142, ARCHITECTURE.md §"inclined_plane_laws.py — Path geometry bridge"
-->
