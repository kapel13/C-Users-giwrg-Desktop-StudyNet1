"""Small policy constants for the physics module.

Carried over from v2 with v3 additions:
- `ds` (slope-frame displacement) for the inclined-plane frame (v3 baseline).
- Path-integral work quantities (PR-α 2026-05-10): `W_friction`, `W_gravity`,
  `W_net`, `W_applied`. Per LT-5 (block-on-floor exercise) the BFS could not
  compose total work over multi-segment spans without these.

Per ARCHITECTURE.md §"structural_laws.py" the multi-segment composition rules
apply additively to every name in `ADDITIVE_SEGMENT_NAMES`.
"""

from __future__ import annotations

# Segment quantities that compose additively across consecutive segments.
# Used by `structural_segment_composition_rules` and energy / kinematic
# chain reasoning.
ADDITIVE_SEGMENT_NAMES: tuple[str, ...] = (
    # Kinematic axes (v2 + v3 ds):
    "dt",
    "dx",
    "dy",
    "ds",
    # Path-integral work quantities (PR-α 2026-05-10, closes LT-5 partial):
    "W_friction",
    "W_gravity",
    "W_net",
    "W_applied",
)
