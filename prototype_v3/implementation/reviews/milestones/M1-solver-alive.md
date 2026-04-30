---
status: complete
date: 2026-04-30
reviewers: [user, claude-opus-4-7]
outcome: pass
phase_closing: Phase 1 — Foundation
prs_included: PR-00, PR-01, PR-02, PR-03, PR-04, PR-04b
---

# Milestone M1 — Solver alive — Review

> Template source: `implementation-instructions.md §6.2`

## Pass criteria (from `implementation-plan.md §"Milestone gates"`)

- [x] `discover_paths` runs end-to-end on a hand-built `SolverState` + handful of `RuleVariant`s
  → `tests/path_discovery/test_discover_paths.py::TestTrivialChain::test_two_rule_chain_finds_one_path` (PR-03)
- [x] Returns a `PathTree` with at least one `Path`
  → Same test asserts `len(tree.paths) == 1` with a 2-step Path
- [x] No physics-domain imports in `path_discovery/`
  → `tests/architecture/test_import_graph.py::TestGuard1PathDiscoverySubjectAgnostic` enforces (PR-04b)

## Health checks

- [x] `tests/architecture/test_import_graph.py` green on `main`
  → 17/17 architecture tests pass; 3 synthetic-regression tests confirm the guards catch violations rather than passing trivially
- [x] Coverage threshold met for Phase 1 scope (≥ 80% on `shared_kernel/`, `path_discovery/`, `llm_core/`)
  → **100% on all three roots** (326 statements, 80 branches, 0 partial)
- [x] No `# TODO` or `pass`-only bodies in production code
  → grep for `# TODO\|^\s*pass\s*$` in Phase 1 modules returns zero hits
- [x] No `# type: ignore` without justification
  → 1 instance in `tests/path_discovery/test_discover_paths.py` for `cfg.max_paths = 999` (FrozenInstanceError test); justified inline

## Plan feasibility re-check

- Estimated effort for Phase 2: 5 weeks (per `implementation-plan.md §3`)
- Calibrated effort based on Phase 1 actuals: see Phase 1 retro for LOC ratios. Production-code LOC actual vs estimate ~1.6× across PR-01..PR-04b. **Phase 2 estimate stays 5 weeks but with higher variance** — the Phase 1 ratio reflects docstring-heavy stub-replacement which won't recur in Phase 2 (Phase 2 ships new physics modules, not stub-fills).
- ARCHITECTURE.md drift discovered:
  - §3186 `SOLVER_MODULES` lists `goal_reaching` (deleted in PR-03 per documented deviation)
  - §3198 `LLM_CORE_MODULES` lists `openai_adapter` (PR-04 ships `anthropic_adapter` instead)
  - §RQ-8 BootstrapSettings field rename (`openai_api_key` → `llm_api_key`) and default-model change (`gpt-4o` → `claude-opus-4-7`) — **applied inline in PR-04**
  - §"Token / cost budget" rewritten for Opus 4.7 pricing — **applied inline in PR-04**
  - The 3186/3198 stale module lists are illustrative («e.g. these»), not exhaustive — PR-04b implementation discovers modules via filesystem walk per pr-details note 3. No code change needed; documented in `plan-deviations.md`.

## Outcome

- [x] **Pass** — Phase 2 opens
- [ ] Conditional pass — fix list with deadline
- [ ] Fail — Phase 1 reopens, root cause investigation

## Notes / decisions logged

- **Phase 1 duration**: ~3 hours of focused implementation time (not the «1 week» from the plan; calendar week 1 elapsed but actual hands-on time was a single focused session). This is single-engineer + AI assistant pace; do not extrapolate to Phase 2 since Phase 2 is much larger (5 weeks of work, not a single session).
- **Anthropic-first switch in PR-04**: production target confirmed as `claude-opus-4-7`. OpenAI deferred to v3.x. Cost table updated (~6× OpenAI; cost-reduction levers documented).
- **Workflow upgrade mid-phase**: after PR-02 the user enforced strict TDD + per-PR review. PR-03/PR-04/PR-04b followed the upgraded workflow with §6.1 templates and chat-level review approval before each commit. Quality observably improved (caught 3 wrong test expectations in PR-03 via TDD that would have shipped as bugs under code-first).
- **Tests pin BFS exhaustive semantics explicitly**: diamond produces 6 paths without dedup, 4 with dedup (PR-03 lessons). This pin will catch any future BFS optimization that incorrectly collapses pedagogically-distinct paths.
- **Architecture invariants live from PR-04b** (5 weeks before §RQ-8 / Phase 2 modules exist). Empty-codebase tolerance per spec note 4 — guards grow naturally as modules are added.
- **All 4 plan deviations sanctioned**: 1 explicit (delete goal_reaching.py), 1 approved-by-user (Anthropic-first), 2 implicit (numeric.py shipped in PR-03, Reading B backoff). All logged with rationales.
- **Lesson surfaced about pre-commit + ruff fix interaction**: inline `# noqa` on stylistic rules gets stripped during reformat. Mitigation: globalize the ignore for legitimate patterns (PLC0415, PLW0108).
- **No conditional-pass items**, no fail items. Phase 2 is fully unblocked.
