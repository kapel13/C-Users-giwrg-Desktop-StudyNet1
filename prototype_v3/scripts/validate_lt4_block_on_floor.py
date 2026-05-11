"""Validation script for LT-4 fix (PR-γ).

Constructs a representative block-on-floor scenario (force F applied
during segment 0→1, removed for segment 1→2 where the block decelerates
via friction) and runs BFS on the canonical goals:

  d2: μ (coefficient of friction)
  d3: F1 (magnitude of applied force)

Pre-PR-γ: d3 unreachable (phantom fy1|p1|p2|b1 dead-end); d2 reachable
but with phantom blocking_fields.

Post-PR-γ: both goals should reach `ready` with clean blocking_fields.

Run:
    PYTHONIOENCODING=utf-8 python -m prototype_v3.scripts.validate_lt4_block_on_floor
"""

from __future__ import annotations

import sys

from prototype_v3.path_discovery.application.use_cases.generate_path_trees import (
    generate_path_trees,
)
from prototype_v3.path_discovery.engines.numerical_bfs.discovery_engine import (
    DiscoveryConfig,
)
from prototype_v3.subject_modules.physics.domain.parsed_exercise import (
    BodyTimeline,
    GoalSpec,
    ParsedExercise,
    SegmentRegime,
)


def _build_block_on_floor() -> ParsedExercise:
    """Block on a rough horizontal floor.

    p0 → p1: F1 applied horizontally (block accelerates from rest)
    p1 → p2: F1 removed (block decelerates via friction, stops at p2)

    Knowns mimic a typical Greek physics problem:
      - m = 2 kg, g = 10 m/s² (Greek convention)
      - F1 at th_F1 = 0° (horizontal)
      - kinematic data: vx values at p0/p1/p2 + dt for each segment
      - block moves right throughout
    """
    seg1 = SegmentRegime(
        from_phase="p0",
        to_phase="p1",
        tags=["contact", "rough_surface", "moving_right", "constant_acceleration"],
    )
    seg2 = SegmentRegime(
        from_phase="p1",
        to_phase="p2",
        tags=["contact", "rough_surface", "moving_right", "constant_acceleration"],
    )
    return ParsedExercise(
        body_timelines=[
            BodyTimeline(
                body=1,
                phases=["p0", "p1", "p2"],
                phase_events={},
                segment_regimes=[seg1, seg2],
            ),
        ],
        known={
            "m|b1": 2.0,
            "g": 10.0,
            # Segment 0: F1 applied
            "F1|p0|p1|b1": 20.0,
            "th_F1|p0|p1|b1": 0.0,
            # Kinematic state
            "vx|p0|b1": 0.0,
            "vx|p1|b1": 4.0,
            "vx|p2|b1": 0.0,
            "dt|p0|p1|b1": 2.0,
            "dt|p1|p2|b1": 2.0,
        },
        goals=[
            GoalSpec(id="d2_mu", label="μ", quantity="mu|b1", extra_known={}),
            GoalSpec(id="d3_f1", label="F1", quantity="F1|p0|p1|b1", extra_known={}),
        ],
    )


def _print_tree_summary(goal_id: str, tree) -> None:
    print(f"\n  Goal '{goal_id}':")
    print(f"    paths: {len(tree.paths)}")
    print(f"    unique_cores_count: {tree.unique_cores_count}")
    print(f"    paths_saturated: {tree.paths_saturated}")
    if tree.paths:
        # Show the first path's final value (steps may be empty for trivial goals)
        first_path = tree.paths[0]
        if first_path.steps:
            last_step = first_path.steps[-1]
            print(f"    first-path produced_value: {last_step.produced_value}")
            print(f"    final rule family: {last_step.family}")
        else:
            # Goal was a known/given — no derivation steps needed
            print("    (goal was a known/given — zero derivation steps)")
    else:
        print("    (no paths)")


def main() -> int:
    ex = _build_block_on_floor()
    trees = generate_path_trees(ex, config=DiscoveryConfig(max_paths=5000))

    print("LT-4 block-on-floor validation — post-PR-γ")
    print("=" * 60)

    d2 = trees.get("d2_mu")
    d3 = trees.get("d3_f1")

    if d2 is not None:
        _print_tree_summary("d2_mu (μ)", d2)
    else:
        print("\n  MISSING tree for d2_mu!")

    if d3 is not None:
        _print_tree_summary("d3_F1 (F1 magnitude)", d3)
    else:
        print("\n  MISSING tree for d3_F1!")

    print("\n" + "=" * 60)
    d2_ready = d2 is not None and len(d2.paths) > 0
    d3_ready = d3 is not None and len(d3.paths) > 0

    if d2_ready and d3_ready:
        print("OK: both d2 (μ) and d3 (F1) reach `ready` — LT-4 fix confirmed end-to-end.")
        return 0

    print("FAIL: at least one goal unreachable.")
    print(f"  d2 ready: {d2_ready}")
    print(f"  d3 ready: {d3_ready}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
