"""PR-07 proof-of-life integration smoke test.

Per pr-details PR-07 acceptance #5 + plan-deviations PR-03 §3.

Single rule generator + BFS engine integration. De-risks the
BFS↔rule-generator contract before PR-08 piles on top. Caught failure
here = wrong RuleVariant shape, wrong compute_fn kwargs convention,
or wrong QuantityRef.render() consumption.

No fixture infrastructure, no LLM, no full physics library.
"""

from __future__ import annotations

from prototype_v3.path_discovery.engines.numerical_bfs import discover_paths
from prototype_v3.shared_kernel.domain import QuantityRef, SolverState
from prototype_v3.subject_modules.physics.domain.core_laws import (
    kinematics_1d_const_accel_core_laws,
)


def test_pr07_proof_of_life_const_accel_chain() -> None:
    """Hand-crafted const-accel exercise: derive vx_end from (vx_start, ax, dt).

    State known: vx0=0 m/s, ax=10 m/s², dt=2 s.
    Goal: vx1 = 0 + 10·2 = 20 m/s.
    """
    body = 1
    rules = kinematics_1d_const_accel_core_laws("p0", "p1", body)

    initial_state = SolverState(
        quantities={
            QuantityRef(name="vx", phase="p0", body=body): 0.0,
            QuantityRef(name="ax", phase="p0", end_phase="p1", body=body): 10.0,
            QuantityRef(name="dt", phase="p0", end_phase="p1", body=body): 2.0,
        }
    )
    goal = QuantityRef(name="vx", phase="p1", body=body)

    tree = discover_paths(initial_state, goal, rules)

    assert len(tree.paths) >= 1, "BFS should find at least one path to vx_end"
    # First path's last step should produce vx_end = 20
    final_step = tree.paths[0].steps[-1]
    assert final_step.produced == goal
    assert final_step.produced_value == 20.0
