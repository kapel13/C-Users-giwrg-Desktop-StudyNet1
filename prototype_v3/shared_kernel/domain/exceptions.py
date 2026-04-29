"""
Shared exceptions for prototype_v3.

STATUS: EXTENDED in prototype_v3 (v2 base classes carried over;
new exception types added for canonicalizer and cross-frame N3).

What is CARRIED OVER from v2:
  - PrototypeV3Error   (renamed from PrototypeV2Error; base class)
  - InvariantViolation (raised by ValueObject contract checks,
                        QuantityRef.from_render on malformed input,
                        SolverState invariant breaks)

What is NEW in v3:
  - AmbiguousSymbol      raised by scoped_quantity_builder.canonicalize()
                         when LLM emits a symbol in AMBIGUOUS_FORBIDDEN
                         (`v`, `v0`, `u`, `a`, `fx` without index, `F`
                         without index, `W_F` without index). The LLM
                         must disambiguate in Step 1 (CoT); the
                         canonicalizer never infers physics meaning
                         from regime tags. See §"Canonicalization
                         policy (C5 — RESOLVED)".

  - UnknownSymbol        raised when an LLM-emitted symbol is not in
                         any of CANONICAL_SET / SAFE_ALIASES /
                         AMBIGUOUS_FORBIDDEN, and does not match any
                         indexed force / work pattern. Indicates either
                         an LLM hallucination (extraction bug) or a
                         missing canonical entry (codebase bug).

  - ConfigurationError   raised by interaction_rules generators when
                         configuration is out-of-scope for v3.0 (e.g.
                         cross-frame N3 pair where body_a is in flat
                         frame and body_b is in inclined frame). See
                         §`interaction_rules.py` "Frame mismatch" and
                         CD-2.

SOURCE: prototype_v2/shared_kernel/domain/exceptions.py
"""
