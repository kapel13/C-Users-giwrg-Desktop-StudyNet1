"""
prototype_v3 — Multi-subject educational platform.

Inspired by prototype_v2 (physics-only) but redesigned to support
multiple subjects (physics, math, ...) with shared solver infrastructure.

Key architectural changes from v2:
─────────────────────────────────
1. shared_kernel/domain gains 3 generic solver primitives:
   - RuleVariant   (moved from subject_modules/physics/domain/rule_models.py)
   - QuantityRef   (moved from subject_modules/physics/domain/quantity_ref.py)
   - SolverState   (moved from subject_modules/physics/domain/state.py)

2. path_discovery/engine → path_discovery/engines/numerical_bfs/
   + placeholder path_discovery/engines/symbolic/ for future sympy solver

3. llm_ingestion/ split into:
   - llm_core/                          (generic: OpenAI adapter, correction store)
   - subject_modules/physics/ingestion/ (physics-specific: prompt, parser, regimes)

4. Each subject module is a self-contained bounded context:
   subject_modules/<subject>/
     domain/     ← rules, scenarios, quantities
     engine/     ← validators, selectors
     ingestion/  ← LLM parsing pipeline (subject-specific)

5. exercise/fixtures/ organized per subject:
   exercise/fixtures/physics/

Dependency graph (v3):
  BFS solver        → shared_kernel only        (subject-agnostic ✓)
  symbolic solver   → shared_kernel only        (subject-agnostic ✓)
  llm_core          → nothing                   (pure infra ✓)
  physics domain    → shared_kernel             ✓
  physics ingestion → llm_core + physics/domain ✓
  math (future)     → shared_kernel             ✓
"""
