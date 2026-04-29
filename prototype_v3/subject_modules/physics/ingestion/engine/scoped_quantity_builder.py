"""
physics/ingestion/engine/scoped_quantity_builder.py

STATUS: REWRITTEN in prototype_v3 (three-tier canonicalization policy
replaces v2's regime-based inference).

MOVED FROM: prototype_v2/llm_ingestion/engine/scoped_quantity_builder.py
(import path change: llm_ingestion → physics/ingestion).

What is REMOVED from v2:
  - `_2D_PROJECTILE_OVERRIDES` — mapped v0 → vm in `free_flight`
    context. Incorrect for horizontal launch (where v0 = vx) and free
    fall (where v0 = vy).
  - `_1D_OVERRIDES` — mapped v0 → vx in 1D context.
  - `_AMBIGUOUS_SYMBOLS` set and all regime-based inference logic.
    (v2 tried to guess from regime context; v3 makes this the LLM's
    job in Step 1 CoT, never the canonicalizer's job.)

What is NEW in v3 — three-tier canonicalization policy (C5 RESOLVED):
  CANONICAL_SET — accepted as-is; the canonical forms themselves
                  (vx, vy, vm, ax, ay, fx<i>, F<i>, th_F<i>, phi, th,
                  Ek, Ug, Em, W_gravity, W_friction, W_net, W_applied,
                  W_F<i>, fx_friction, fs_friction, fns, fnn, ds, vs,
                  as, an_perp, ...).
  SAFE_ALIASES  — silent 1:1 unambiguous mappings (θ→th, φ→phi, μ→mu,
                  K→Ek, U→Ug, E→Em, W_βάρους→W_gravity, W_τριβής→
                  W_friction, W_ολ→W_net, W_F_ολ→W_applied, ...).
                  No log, no warning — these are textbook short forms
                  whose canonical is unambiguous regardless of context.
  AMBIGUOUS_FORBIDDEN — hard-rejected (v, v0, u, a, fx without index,
                  F without index, W_F without index). Disambiguation
                  requires physics reasoning that lives in the LLM's
                  Step 1 CoT, not in the canonicalizer.

What is NEW in v3 — additional symbol mappings:
  - φ → phi, phi → phi  (incline angle aliases; distinct from theta/θ → th)
  - Energy / work canonical symbols registered in CANONICAL_SET
    plus their safe aliases.

What is NEW in v3 — scope binding:
  - Ek, Ug, Em → must be state-scoped; reject if segment-scoped
  - W_gravity, W_friction, W_net, W_applied, W_F<i> → must be
    segment-scoped; reject if state-scoped
  - phi → must be segment-scoped (incline angle changes per segment
    if body transitions surfaces)
  - th → must be state-scoped (projectile velocity angle at a phase)

API:
  canonicalize(symbol: str) -> str
      Returns canonical form, raises:
        - AmbiguousSymbol if in AMBIGUOUS_FORBIDDEN
        - UnknownSymbol if not in any tier
      Identity-returns indexed forms matching `f[xy]\\d+`, `F\\d+`,
      `th_F\\d+`, `fn\\d+`, `fs\\d+`, `W_F\\d+`.

  build_scoped_quantity(symbol, scope_info) -> QuantityRef
      Combines canonicalize() with scope (phase / segment / body
      constant / global) to produce a fully-scoped QuantityRef.

See ARCHITECTURE.md §`scoped_quantity_builder.py — v3 changes` and
"Canonicalization policy (C5 — RESOLVED)" for the full lists, the
disjoint-set rationale, and the «aliases live with their canonicals,
not with the LLM» principle.

Import changes (v2 → v3):
  Path moved from llm_ingestion/ to physics/ingestion/engine/.
  QuantityRef    ← shared_kernel.domain.quantity_ref
  AmbiguousSymbol, UnknownSymbol exception types: see exceptions.py
"""
