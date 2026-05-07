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

from prototype_v3.path_discovery.domain.path_dag import (
    ActivationContext,
    PathDAG,
    RuleNode,
    build_dag,
)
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


def _empty_activation() -> ActivationContext:
    return ActivationContext(
        contributing_prereqs=frozenset(),
        orphan_prereqs=frozenset(),
        explicit_inputs_needed=frozenset(),
        implied_inputs_needed=frozenset(),
        contributing_layer_min=0,
    )


def _stub_node(rule_id: str, *, role: str = "contributing") -> RuleNode:
    """Skeleton RuleNode for shape-only tests (no semantics asserted)."""
    return RuleNode(
        rule_id=rule_id,
        family="",
        formula_text="",
        role="contributing" if role == "contributing" else "orphan",
        produces=f"q_{rule_id}|p|b1",
        consumes=(),
        activation=_empty_activation(),
        alternative_activations=(),
        feeds_into=frozenset(),
    )


# ======================================================================
# PathDAG dataclass — frozen, fields, derived properties
# ======================================================================
class TestPathDAGDataclass:
    def test_default_empty(self) -> None:
        # Default-constructed PathDAG has no nodes; all derived properties
        # report 0 / empty. The default_factory fields make the no-arg
        # constructor valid.
        dag = PathDAG()
        assert dag.depth == 0
        assert dag.contributing_count == 0
        assert dag.orphan_count == 0
        assert dag.orphan_rules == frozenset()
        assert dag.initial_inputs == frozenset()  # derived property
        # Backward-compat properties: rules/dependencies derive from nodes.
        assert dag.rules == frozenset()
        assert dag.dependencies == {}

    def test_orphan_separation(self) -> None:
        # Three rules in `nodes`, two in `contributing_rules` → 1 orphan.
        # Derived properties (depth, contributing_count, orphan_count,
        # orphan_rules) work off the new shape.
        dag = PathDAG(
            nodes={
                "A": _stub_node("A"),
                "B": _stub_node("B"),
                "C": _stub_node("C", role="orphan"),
            },
            contributing_rules=frozenset({"A", "B"}),
        )
        assert dag.depth == 3
        assert dag.contributing_count == 2
        assert dag.orphan_count == 1
        assert dag.orphan_rules == frozenset({"C"})
        # Backward-compat: `rules` matches `nodes.keys()`.
        assert dag.rules == frozenset({"A", "B", "C"})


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


# ======================================================================
# PR-DAG-1 — Rich DAG model (RuleNode + ActivationContext + merge_dags)
# ======================================================================
class TestRichDAGModel:
    """Pins the Sprint 3 PR-DAG-1 binding spec (§14 of unified plan).

    Coverage:
      - `RuleNode.role` classification (contributing vs orphan)
      - `RuleNode.all_routes` disjunction iteration
      - `_dedupe_routes` keeps only pairwise-incomparable routes
      - `merge_dags` preserves contributing core, unions orphans, accumulates
        alternative ActivationContext routes
      - `consumes_from` carries quantity-level edge labels
      - Backward-compat `rules` / `dependencies` properties
      - JSON round-trip via path_tree_io
    """

    def test_rulenode_role_contributing_vs_orphan(self) -> None:
        # R1 produces wy (orphan — nothing consumes it). R2 produces the goal.
        steps = (
            _step("R1", "wy|p0|p1|b1", needs=("m|b1", "g")),
            _step("R2", "vy|p1|b1", needs=("vy|p0|b1",)),
        )
        initial_state = _state(("m|b1", 2.0), ("g", 10.0), ("vy|p0|b1", 0.0))
        goal = QuantityRef.from_render("vy|p1|b1")

        dag = build_dag(steps, initial_state, goal)

        assert dag.nodes["R1"].role == "orphan"
        assert dag.nodes["R2"].role == "contributing"
        # Orphan rules separated by role match orphan_rules property.
        assert dag.orphan_rules == frozenset({"R1"})

    def test_activation_context_disjunction_evaluation(self) -> None:
        # Hand-craft a RuleNode with 2 alternative routes; verify all_routes
        # returns the canonical + alternatives concatenated. Disjunction is
        # the *interpretation* of all_routes — any one satisfying its
        # conjunction activates the rule (matcher contract).
        route_a = ActivationContext(
            contributing_prereqs=frozenset({"R_a"}),
            orphan_prereqs=frozenset(),
            explicit_inputs_needed=frozenset({"g"}),
            implied_inputs_needed=frozenset(),
            contributing_layer_min=0,
        )
        route_b = ActivationContext(
            contributing_prereqs=frozenset({"R_b"}),
            orphan_prereqs=frozenset(),
            explicit_inputs_needed=frozenset({"m|b1"}),
            implied_inputs_needed=frozenset(),
            contributing_layer_min=0,
        )
        node = RuleNode(
            rule_id="R_target",
            family="kinematics.uniform",
            formula_text="x = v·t",
            role="contributing",
            produces="x|p1|b1",
            consumes=("v|p0|b1",),
            activation=route_a,
            alternative_activations=(route_b,),
            feeds_into=frozenset(),
        )
        # Disjunction iteration: matcher iterates all_routes.
        assert node.all_routes == (route_a, route_b)
        # Pinned binding: alternative_activations is a tuple, not a list.
        assert isinstance(node.alternative_activations, tuple)

    def test_dedupe_routes_keeps_only_incomparable(self) -> None:
        # Three routes:
        #   A: prereqs {r1}
        #   B: prereqs {r1, r2}      → dominated by A (A is the minimal route)
        #   C: prereqs {r3}          → disjoint from A and B
        # _dedupe_routes should keep {A, C} and drop B.
        from prototype_v3.path_discovery.domain.path_dag import _dedupe_routes

        a = ActivationContext(frozenset({"r1"}), frozenset(), frozenset(), frozenset(), 0)
        b = ActivationContext(frozenset({"r1", "r2"}), frozenset(), frozenset(), frozenset(), 0)
        c = ActivationContext(frozenset({"r3"}), frozenset(), frozenset(), frozenset(), 0)

        deduped = _dedupe_routes((a, b, c))

        assert len(deduped) == 2
        assert a in deduped
        assert c in deduped
        assert b not in deduped

    def test_merge_dags_preserves_contributing_core(self) -> None:
        # Two PathDAGs with same contributing_rules but different orphans.
        # merge_dags(A, B).contributing_rules must equal A.contributing_rules.
        from prototype_v3.path_discovery.domain.path_dag import merge_dags

        # DAG A — contributing R1, no orphans.
        steps_a = (_step("R1", "vy|p1|b1", needs=("vy|p0|b1",)),)
        state = _state(("vy|p0|b1", 0.0))
        goal = QuantityRef.from_render("vy|p1|b1")
        dag_a = build_dag(steps_a, state, goal)

        # DAG B — same contributing core (R1) plus a different orphan (R_orphan).
        steps_b = (
            _step("R1", "vy|p1|b1", needs=("vy|p0|b1",)),
            _step("R_orphan", "wy|p0|p1|b1", needs=("vy|p0|b1",)),
        )
        dag_b = build_dag(steps_b, state, goal)

        merged = merge_dags(dag_a, dag_b)

        assert merged.contributing_rules == dag_a.contributing_rules
        assert merged.contributing_rules == frozenset({"R1"})

    def test_merge_dags_unions_orphans(self) -> None:
        # Two DAGs with same contributing core but different orphan rules.
        # The merged DAG must contain orphan nodes from BOTH DAGs.
        from prototype_v3.path_discovery.domain.path_dag import merge_dags

        state = _state(("vy|p0|b1", 0.0), ("m|b1", 2.0))
        goal = QuantityRef.from_render("vy|p1|b1")

        steps_a = (
            _step("R1", "vy|p1|b1", needs=("vy|p0|b1",)),
            _step("R_orphan_a", "qa|p0|p1|b1", needs=("m|b1",)),
        )
        dag_a = build_dag(steps_a, state, goal)

        steps_b = (
            _step("R1", "vy|p1|b1", needs=("vy|p0|b1",)),
            _step("R_orphan_b", "qb|p0|p1|b1", needs=("m|b1",)),
        )
        dag_b = build_dag(steps_b, state, goal)

        merged = merge_dags(dag_a, dag_b)

        assert "R1" in merged.nodes
        assert "R_orphan_a" in merged.nodes
        assert "R_orphan_b" in merged.nodes
        assert merged.nodes["R_orphan_a"].role == "orphan"
        assert merged.nodes["R_orphan_b"].role == "orphan"

    def test_consumes_from_quantity_level_edges(self) -> None:
        # R1 produces wy. R2 consumes wy → consumes_from[R2]["wy|..."] == "R1".
        steps = (
            _step("R1", "wy|p0|p1|b1", needs=("m|b1", "g")),
            _step("R2", "vy|p1|b1", needs=("wy|p0|p1|b1",)),
        )
        initial_state = _state(("m|b1", 2.0), ("g", 10.0))
        goal = QuantityRef.from_render("vy|p1|b1")

        dag = build_dag(steps, initial_state, goal)

        # R2's edge is labeled with the quantity render string.
        assert dag.consumes_from["R2"]["wy|p0|p1|b1"] == "R1"
        # R1 has no producer-edges (its needs are all initial inputs).
        assert dag.consumes_from["R1"] == {}
        # feeds_into is the inverse: R1 feeds R2.
        assert dag.nodes["R1"].feeds_into == frozenset({"R2"})

    def test_path_dag_backward_compat_rules_property(self) -> None:
        # Pre-PR-DAG-1 callers used `dag.rules` (set of variant_ids) and
        # `dag.dependencies[rid]` (frozenset of producer rule_ids). Both
        # must continue to work as @property derivations.
        steps = (
            _step("R1", "wy|p0|p1|b1", needs=("m|b1",)),
            _step("R2", "vy|p1|b1", needs=("wy|p0|p1|b1",)),
        )
        initial_state = _state(("m|b1", 2.0))
        goal = QuantityRef.from_render("vy|p1|b1")
        dag = build_dag(steps, initial_state, goal)

        # `rules` returns nodes.keys() as frozenset.
        assert dag.rules == frozenset({"R1", "R2"})
        # `dependencies` returns flat producer-rule sets per consumer.
        assert dag.dependencies["R1"] == frozenset()  # R1 has only initial-input needs
        assert dag.dependencies["R2"] == frozenset({"R1"})  # R2 consumes wy from R1

    def test_merge_dags_raises_on_fingerprint_mismatch(self) -> None:
        # Pin spec §14.E precondition: fingerprint equality is REQUIRED.
        # The defensive InvariantViolation prevents silent core corruption
        # from a future mis-wired caller (e.g., PR-BFS-1 forgetting to
        # fingerprint-check before calling merge_dags).
        import pytest

        from prototype_v3.path_discovery.domain.path_dag import merge_dags
        from prototype_v3.shared_kernel.domain import InvariantViolation

        state = _state(("vy|p0|b1", 0.0))
        goal = QuantityRef.from_render("vy|p1|b1")
        # Two DAGs with genuinely different contributing cores.
        dag_a = build_dag(
            (_step("R_a", "vy|p1|b1", needs=("vy|p0|b1",)),),
            state,
            goal,
        )
        dag_b = build_dag(
            (_step("R_b", "vy|p1|b1", needs=("vy|p0|b1",)),),
            state,
            goal,
        )
        # Sanity: cores differ.
        assert dag_a.contributing_rules != dag_b.contributing_rules

        with pytest.raises(InvariantViolation, match="fingerprints differ"):
            merge_dags(dag_a, dag_b)

    def test_contributing_layer_min_is_max_over_prereqs(self) -> None:
        # Pin spec §14.A:1015 — `contributing_layer_min` for a rule R equals
        # `max(layer_of(p) for p in contributing_prereqs)`, NOT min. This is
        # a regression-pin from post-implementation review (commit a280911
        # had min, fixed by this commit).
        #
        # Construct a fan-in topology:
        #   R_root produces q_a from initial input g            → layer 0
        #   R_mid  produces q_b from q_a                        → layer 1
        #   R_leaf produces q_c from initial input m|b1         → layer 0
        #   R_goal produces vy|p1|b1 from q_b AND q_c           → fan-in from
        #                                                          layers {1, 0}
        # `R_goal.activation.contributing_layer_min` MUST be 1 (max), not 0 (min).
        steps = (
            _step("R_root", "qa|p|b1", needs=("g",)),
            _step("R_mid", "qb|p|b1", needs=("qa|p|b1",)),
            _step("R_leaf", "qc|p|b1", needs=("m|b1",)),
            _step("R_goal", "vy|p1|b1", needs=("qb|p|b1", "qc|p|b1")),
        )
        initial_state = _state(("g", 10.0), ("m|b1", 2.0))
        goal = QuantityRef.from_render("vy|p1|b1")
        dag = build_dag(steps, initial_state, goal)

        # All 4 rules are contributing (every produces lies on the goal chain).
        assert dag.contributing_rules == frozenset(
            {"R_root", "R_mid", "R_leaf", "R_goal"}
        )
        # Sanity: prereq layers
        assert dag.nodes["R_root"].activation.contributing_layer_min == 0
        assert dag.nodes["R_leaf"].activation.contributing_layer_min == 0
        assert dag.nodes["R_mid"].activation.contributing_layer_min == 0  # only R_root, layer 0
        # The crux: R_goal has prereqs {R_mid (layer 1), R_leaf (layer 0)}.
        # max → 1; min would have given 0.
        assert dag.nodes["R_goal"].activation.contributing_layer_min == 1, (
            "Expected layer_min == 1 (max over prereq layers per §14.A:1015); "
            "got R_goal.activation.contributing_layer_min = "
            f"{dag.nodes['R_goal'].activation.contributing_layer_min}. "
            "Algorithm regressed to min — this is the bug fixed in PR-DAG-1 review."
        )

    def test_path_dag_json_roundtrip(self) -> None:
        # PathDAG.from_json(dag.to_json()) must equal the original DAG.
        # The `dag` field is dataclass-equal when all fields are equal,
        # so this test pins both the dump and load halves of v4 schema.
        import json

        from prototype_v3.path_discovery.domain.path import Path
        from prototype_v3.path_discovery.domain.path_tree import PathTree
        from prototype_v3.path_discovery.domain.path_tree_io import (
            dump_path_trees,
            load_path_trees,
        )

        # Build a non-trivial DAG via build_dag — exercises every passes 1-6.
        steps = (
            _step("R1", "wy|p0|p1|b1", needs=("m|b1", "g")),
            _step("R2", "vy|p1|b1", needs=("vy|p0|b1", "wy|p0|p1|b1")),
        )
        initial_state = _state(("m|b1", 2.0), ("g", 10.0), ("vy|p0|b1", 0.0))
        goal = QuantityRef.from_render("vy|p1|b1")
        path = Path.from_steps(steps, initial_state, goal)
        tree = PathTree(paths=(path,))

        blob = dump_path_trees(exercise_id="rt", path_trees={"alpha": tree})
        # Round-trip through actual JSON serialization (covers Greek + ints
        # + nested dicts).
        json_str = json.dumps(blob, ensure_ascii=False)
        loaded = load_path_trees(json.loads(json_str))

        assert loaded["alpha"] == tree
        loaded_dag = loaded["alpha"].paths[0].dag
        assert loaded_dag is not None
        assert loaded_dag == path.dag
