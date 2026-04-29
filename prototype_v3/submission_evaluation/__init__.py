"""
submission_evaluation — Evaluate student submission against teacher paths.

STATUS: Deferred — requires v3-specific redesign. Placeholder only (RQ-6).
SOURCE: prototype_v2/submission_evaluation/

The v2 modules cannot work with v3's semantic phase names, new quantities
(vs, as, ds, fns, fnn, phi), dynamic force indexing (fx1 not fx), and
multi-body timelines. They are explicitly out of scope for v3.0 (teacher
side). The student-side cycle starts after the teacher pipeline is
implemented and validated; redesign happens then per the matcher contract
in ARCHITECTURE.md §"Teacher → Matcher Contract" and the hybrid resolution
boundaries in §"Hybrid resolution — what's locked NOW vs what's still open".
"""
