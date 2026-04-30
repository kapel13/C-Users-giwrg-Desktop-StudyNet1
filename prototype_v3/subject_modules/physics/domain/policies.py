"""Small policy constants for the physics module.

Carried over from v2 with one v3 addition: `ds` (slope-frame displacement)
joins the additive segment family. Per ARCHITECTURE.md §"structural_laws.py"
the multi-segment composition rules apply additively to dt / dx / dy / ds.
"""

from __future__ import annotations

# Segment quantities that compose additively across consecutive segments.
# Used by `structural_segment_composition_rules` (PR-08) and energy /
# kinematic chain reasoning. v2 had only (dt, dx, dy); v3 adds `ds`
# (slope-frame displacement) per the inclined-plane frame.
ADDITIVE_SEGMENT_NAMES: tuple[str, ...] = ("dt", "dx", "dy", "ds")
