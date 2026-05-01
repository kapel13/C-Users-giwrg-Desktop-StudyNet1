"""Tests for `path_discovery/domain/path_dag.py` — partial-order metadata.

Per ARCHITECTURE.md §"PathDAG" + pr-details PR-13c.

Construction algorithm coverage:
  - Pass 1: produced-by index
  - Pass 2: dependency edges (need matches previous step's produced)
  - Pass 3: contributing-rules backward traversal from goal

Patterns tested:
  - Linear chain (A → B → C → goal)
  - Branching (A produces shared input; B and C both depend on it)
  - Fan-in (multiple producers feed final step)
  - All-orphan-then-goal (orphan steps + 1 contributing step)
  - Single-step path
  - Empty path (defensive)
"""

from __future__ import annotations

from prototype_v3.path_discovery.domain.path_dag import PathDAG, build_dag
from prototype_v3.path_discovery.domain.path_step import PathStep
from prototype_v3.shared_kernel.domain import QuantityRef, SolverState


# ----------------------------------------------------------------------
# Helpers — minimal Step / state builders
# ----------------------------------------------------------------------
def _state(*pairs: tuple[str, float]) -> SolverState:
    return SolverState(quantities={QuantityRef.from_render(k): v for k, v in pairs})


def _step(variant_id: str, produced: str, needs: tuple[str, ...] = (), value: float = 0.0) -> PathStep:
    return PathStep(
        variant_id=variant_id,
        family=variant_id.split("::", 1)[0],
        produced=QuantityRef.from_render(produced),
        produced_value=value,
        formula_text="",
        tags=(),
        rule_needs=tuple(QuantityRef.from_render(n) for n in needs),
    )


# ======================================================================
# PathDAG dataclass — frozen, fields, derived properties
# ======================================================================
class TestPathDAGDataclass:
    def test_default_empty(self) -> None:
        dag = PathDAG(
            rules=frozenset(),
            contributing_rules=frozenset(),
            dependencies={},
            explicit_inputs=frozenset(),
            implied_inputs=frozenset(),
        )
        assert dag.depth == 0
        assert dag.contributing_count == 0
        assert dag.orphan_count == 0
        assert dag.orphan_rules == frozenset()
        assert dag.initial_inputs == frozenset()  # derived property

    def test_orphan_separation(self) -> None:
        dag = PathDAG(
            rules=frozenset({"A", "B", "C"}),
            contributing_rules=frozenset({"A", "B"}),
            dependencies={},
            explicit_inputs=frozenset(),
            implied_inputs=frozenset(),
        )
        assert dag.depth == 3
        assert dag.contributing_count == 2
        assert dag.orphan_count == 1
        assert dag.orphan_rules == frozenset({"C"})


# ======================================================================
# build_dag — linear chain
# ======================================================================
class TestBuildDagLinearChain:
    def test_linear_three_step_chain(self) -> None:
        """A: m,g → wy. B: wy → ay (synthetic). C: ay → vy_final.
        wait — let's keep it simpler & physically meaningful:
        Step1 produces wy from initial m,g. Step2 produces vy from wy."""
        steps = (
            _step("R1", "wy|p0|p1|b1", needs=("m|b1", "g")),
            _step("R2", "vy|p1|b1", needs=("wy|p0|p1|b1",)),
        )
        initial_state = _state(("m|b1", 2.0), ("g", 10.0))
        goal = QuantityRef.from_render("vy|p1|b1")

        dag = build_dag(steps, initial_state, goal)

        assert dag.rules == {"R1", "R2"}
        assert dag.dependencies["R1"] == frozenset()  # m, g in initial → no deps
        assert dag.dependencies["R2"] == frozenset({"R1"})  # needs wy from R1
        assert dag.contributing_rules == {"R1", "R2"}
        assert dag.orphan_count == 0


# ======================================================================
# build_dag — branching pattern
# ======================================================================
class TestBuildDagBranching:
    def test_fan_out(self) -> None:
        """R1 produces gs. R2 and R3 both depend on gs (independent of each other)."""
        steps = (
            _step("R1", "gs|p0|p1|b1", needs=("g", "phi|p0|p1|b1")),
            _step("R2", "as|p0|p1|b1", needs=("gs|p0|p1|b1",)),
            _step("R3", "fns|p0|p1|b1", needs=("gs|p0|p1|b1", "fs_friction|p0|p1|b1")),
        )
        initial_state = _state(("g", 10.0), ("phi|p0|p1|b1", 30.0), ("fs_friction|p0|p1|b1", -2.0))
        goal = QuantityRef.from_render("as|p0|p1|b1")

        dag = build_dag(steps, initial_state, goal)

        assert dag.dependencies["R1"] == frozenset()
        assert dag.dependencies["R2"] == frozenset({"R1"})
        assert dag.dependencies["R3"] == frozenset({"R1"})
        # Goal is `as`, produced by R2. R3 (produces fns) is orphan.
        assert dag.contributing_rules == {"R1", "R2"}
        assert dag.orphan_rules == {"R3"}


# ======================================================================
# build_dag — fan-in (multiple deps converge)
# ======================================================================
class TestBuildDagFanIn:
    def test_two_inputs_to_one_step(self) -> None:
        """R1 produces fns. R2 produces m·as ratio. R3 needs both."""
        # Synthetic: R3 requires fns and m_eff (both produced by predecessors)
        steps = (
            _step("R1", "fns|p0|p1|b1", needs=("gs|p0|p1|b1",)),
            _step("R2", "m_eff|b1", needs=("m|b1",)),
            _step("R3", "as|p0|p1|b1", needs=("fns|p0|p1|b1", "m_eff|b1")),
        )
        initial_state = _state(("gs|p0|p1|b1", 5.0), ("m|b1", 2.0))
        goal = QuantityRef.from_render("as|p0|p1|b1")

        dag = build_dag(steps, initial_state, goal)

        assert dag.dependencies["R3"] == frozenset({"R1", "R2"})
        assert dag.contributing_rules == {"R1", "R2", "R3"}


# ======================================================================
# build_dag — all-orphan-then-goal
# ======================================================================
class TestBuildDagOrphans:
    def test_orphan_step_recognized(self) -> None:
        """R1 produces wy (never used). R2 produces vy from initial knowns."""
        steps = (
            _step("R1", "wy|p0|p1|b1", needs=("m|b1", "g")),
            _step("R2", "vy|p1|b1", needs=("vy_start|p0|b1", "ay|p0|p1|b1", "dt|p0|p1|b1")),
        )
        initial_state = _state(
            ("m|b1", 2.0),
            ("g", 10.0),
            ("vy_start|p0|b1", 0.0),
            ("ay|p0|p1|b1", -10.0),
            ("dt|p0|p1|b1", 2.0),
        )
        goal = QuantityRef.from_render("vy|p1|b1")

        dag = build_dag(steps, initial_state, goal)

        # R1 produces wy but nothing in the path consumes it → orphan
        assert dag.contributing_rules == {"R2"}
        assert dag.orphan_rules == {"R1"}
        assert dag.orphan_count == 1


# ======================================================================
# build_dag — single step
# ======================================================================
class TestBuildDagSingleStep:
    def test_single_contributing_step(self) -> None:
        steps = (_step("R1", "vy|p1|b1", needs=("vy|p0|b1", "ay|p0|p1|b1", "dt|p0|p1|b1")),)
        initial_state = _state(("vy|p0|b1", 0.0), ("ay|p0|p1|b1", -10.0), ("dt|p0|p1|b1", 2.0))
        goal = QuantityRef.from_render("vy|p1|b1")

        dag = build_dag(steps, initial_state, goal)

        assert dag.rules == {"R1"}
        assert dag.contributing_rules == {"R1"}
        assert dag.dependencies["R1"] == frozenset()


# ======================================================================
# build_dag — empty steps (defensive)
# ======================================================================
class TestBuildDagEmpty:
    def test_empty_path_returns_empty_dag(self) -> None:
        dag = build_dag((), SolverState(quantities={}), QuantityRef.from_render("vy|p1|b1"))
        assert dag.rules == frozenset()
        assert dag.contributing_rules == frozenset()
        assert dag.dependencies == {}
        assert dag.initial_inputs == frozenset()


# ======================================================================
# build_dag — initial_inputs population
# ======================================================================
class TestBuildDagInitialInputs:
    def test_initial_inputs_match_state(self) -> None:
        # Pre-PR-13e behaviour: when SolverState has no implied_keys, all
        # initial-state quantities are explicit_inputs.
        steps = (_step("R1", "vy|p1|b1", needs=("vy|p0|b1",)),)
        initial_state = _state(("m|b1", 2.0), ("g", 10.0), ("vy|p0|b1", 0.0))
        goal = QuantityRef.from_render("vy|p1|b1")

        dag = build_dag(steps, initial_state, goal)

        # Backward-compat derived property: initial_inputs is the union.
        assert dag.initial_inputs == frozenset({"m|b1", "g", "vy|p0|b1"})
        # PR-13e: split into explicit + implied.
        assert dag.explicit_inputs == frozenset({"m|b1", "g", "vy|p0|b1"})
        assert dag.implied_inputs == frozenset()


# ======================================================================
# build_dag — explicit_inputs vs implied_inputs split (PR-13e)
# ======================================================================
class TestBuildDagExplicitVsImplied:
    def test_implied_keys_in_state_split_into_implied_inputs(self) -> None:
        # SolverState has 3 explicit + 2 implied.
        from prototype_v3.shared_kernel.domain import SolverState

        explicit = {
            QuantityRef.from_render("m|b1"): 2.0,
            QuantityRef.from_render("g"): 10.0,
            QuantityRef.from_render("vy|p0|b1"): 14.14,
        }
        implied = {
            QuantityRef.from_render("ax|p0|p1|b1"): 0.0,
            QuantityRef.from_render("ay|p0|p1|b1"): -10.0,
        }
        state = SolverState(
            quantities={**explicit, **implied},
            implied_keys=frozenset(implied.keys()),
        )
        steps = (_step("R1", "vy|p1|b1", needs=("vy|p0|b1",)),)
        goal = QuantityRef.from_render("vy|p1|b1")

        dag = build_dag(steps, state, goal)

        assert dag.explicit_inputs == frozenset({"m|b1", "g", "vy|p0|b1"})
        assert dag.implied_inputs == frozenset({"ax|p0|p1|b1", "ay|p0|p1|b1"})
        # Derived property = union of the two
        assert dag.initial_inputs == dag.explicit_inputs | dag.implied_inputs

    def test_explicit_implied_disjoint(self) -> None:
        # Invariant: explicit_inputs ∩ implied_inputs = ∅. The build_dag
        # algorithm produces them by construction (set difference).
        from prototype_v3.shared_kernel.domain import SolverState

        ref_implied = QuantityRef.from_render("ax|p0|p1|b1")
        state = SolverState(
            quantities={
                QuantityRef.from_render("m|b1"): 2.0,
                ref_implied: 0.0,
            },
            implied_keys=frozenset({ref_implied}),
        )
        steps = ()
        goal = QuantityRef.from_render("nonexistent|b1")
        dag = build_dag(steps, state, goal)
        assert dag.explicit_inputs.isdisjoint(dag.implied_inputs)

    def test_initial_inputs_property_is_union(self) -> None:
        # Backward-compat derived property always returns explicit ∪ implied.
        from prototype_v3.shared_kernel.domain import SolverState

        explicit_ref = QuantityRef.from_render("m|b1")
        implied_ref = QuantityRef.from_render("ax|p0|p1|b1")
        state = SolverState(
            quantities={explicit_ref: 2.0, implied_ref: 0.0},
            implied_keys=frozenset({implied_ref}),
        )
        dag = build_dag(
            steps=(),
            initial_state=state,
            goal=QuantityRef.from_render("nonexistent|b1"),
        )
        assert dag.initial_inputs == frozenset({"m|b1", "ax|p0|p1|b1"})


# ======================================================================
# build_dag — goal not produced (defensive)
# ======================================================================
class TestBuildDagGoalNotInPath:
    def test_unreachable_goal_no_contributing(self) -> None:
        """If goal not produced by any step, contributing_rules is empty."""
        steps = (_step("R1", "wy|p0|p1|b1", needs=("m|b1",)),)
        initial_state = _state(("m|b1", 2.0))
        goal = QuantityRef.from_render("vy|p1|b1")  # not produced

        dag = build_dag(steps, initial_state, goal)

        assert dag.rules == {"R1"}
        assert dag.contributing_rules == frozenset()
        assert dag.orphan_rules == {"R1"}


# ======================================================================
# Path.from_steps — integration with Path constructor
# ======================================================================
class TestPathFromSteps:
    def test_from_steps_eagerly_builds_dag(self) -> None:
        from prototype_v3.path_discovery.domain.path import Path

        steps = (_step("R1", "vy|p1|b1", needs=("vy|p0|b1",)),)
        initial_state = _state(("vy|p0|b1", 0.0))
        goal = QuantityRef.from_render("vy|p1|b1")

        path = Path.from_steps(steps, initial_state, goal)

        assert path.dag is not None
        assert path.dag.rules == {"R1"}
        assert path.dag.contributing_rules == {"R1"}

    def test_direct_construction_leaves_dag_none(self) -> None:
        from prototype_v3.path_discovery.domain.path import Path

        path = Path(steps=(_step("R1", "x|p0|b1"),))
        assert path.dag is None
