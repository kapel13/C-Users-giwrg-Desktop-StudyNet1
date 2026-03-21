"""
Core dataclasses and typed structures for the BFS path discovery engine.

Design:
- State is a thin wrapper around dict[str, float] with deterministic signature
- SkillVariant carries an explicit compute_fn callable — the formula math
  lives in skill_rules.py, engine.py only invokes it
- PathStep / Path are lightweight trace containers for debugging and validation
- ExerciseCase is a controlled test fixture, not a parser
- PathTree is a minimal result container
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable, Optional


# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------

@dataclass
class State:
    """Known quantities at a point in the solution.

    Internally a dict[str, float] mapping quantity symbol to numeric value.
    Supports deterministic signature generation for cycle-control logic.
    """

    quantities: dict[str, float] = field(default_factory=dict)

    # -- query helpers --

    def has(self, name: str) -> bool:
        return name in self.quantities

    def has_all(self, names: list[str] | tuple[str, ...]) -> bool:
        return all(name in self.quantities for name in names)

    def get(self, name: str) -> float:
        return self.quantities[name]

    # -- immutable derivation --

    def with_quantity(self, name: str, value: float) -> State:
        """Return a NEW state with one added quantity (immutable)."""
        new_q = {**self.quantities, name: value}
        return State(quantities=new_q)

    # -- signature for visited / cycle control --

    def signature(self) -> str:
        """Deterministic, sorted string representation of known quantity names.

        Used for branch-local cycle control. Only names matter for cycle
        detection (two states with the same known set are equivalent for
        expansion purposes within a single branch).
        """
        return ",".join(sorted(self.quantities.keys()))

    def __contains__(self, name: str) -> bool:
        return name in self.quantities

    def __repr__(self) -> str:
        items = ", ".join(f"{k}={v}" for k, v in sorted(self.quantities.items()))
        return f"State({items})"


# ---------------------------------------------------------------------------
# ComputeFn type alias
# ---------------------------------------------------------------------------

# A compute function receives the required numeric inputs (as keyword args)
# and returns exactly one produced numeric value.
# Example: lambda *, v0, a, t: v0 + a * t
ComputeFn = Callable[..., float]


# ---------------------------------------------------------------------------
# SkillVariant
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class SkillVariant:
    """One solve-for-target variant of a formula.

    Contract:
    - engine.py calls compute_fn with keyword arguments matching `needs`
    - compute_fn returns exactly one float (the produced quantity)
    - skill_rules.py defines compute_fn; engine.py never defines formula math
    """

    id: str                         # stable id, e.g. "kin_vel_solve_t"
    skill_code: str                 # family, e.g. "kinematics.velocity"
    name: str                       # human-readable, e.g. "v = v₀ + a·t → solve t"
    formula_text: str               # formula label, e.g. "t = (v - v₀) / a"
    needs: tuple[str, ...]          # required quantity symbols, normalized/sorted
    produces: str                   # exactly one quantity symbol
    compute_fn: ComputeFn           # executable — receives needs, returns produces
    description: str = ""           # optional short description

    def __repr__(self) -> str:
        return f"SkillVariant({self.id}: {self.needs} → {self.produces})"


# ---------------------------------------------------------------------------
# PathStep
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class PathStep:
    """One application of a SkillVariant on a specific state.

    Captures enough for later validation / debugging.
    """

    variant_id: str                 # which variant was applied
    skill_code: str                 # family for grouping
    produced: str                   # quantity symbol produced
    produced_value: float           # computed numeric value
    used_inputs: dict[str, float]   # prerequisite values consumed
    formula_text: str = ""          # e.g. "s = (v² - v₀²) / (2·a)"
    variant_name: str = ""          # e.g. "v² = v₀² + 2·a·s → solve s"

    def __repr__(self) -> str:
        return f"Step({self.variant_id}: {self.produced}={self.produced_value})"


# ---------------------------------------------------------------------------
# Path
# ---------------------------------------------------------------------------

@dataclass
class Path:
    """Ordered list of PathSteps forming one complete solution route.

    Metadata fields let later layers mark path quality without
    implementing scoring logic here.
    """

    steps: list[PathStep] = field(default_factory=list)
    optimal_candidate: bool = False
    valid_suboptimal: bool = False
    label: str = ""                 # optional prototype label, e.g. "energy path"

    @property
    def length(self) -> int:
        return len(self.steps)

    @property
    def variant_chain(self) -> list[str]:
        """List of variant ids in order — useful for assertions."""
        return [s.variant_id for s in self.steps]

    @property
    def signature(self) -> str:
        """Compact string signature: variant ids joined by ' -> '."""
        return " -> ".join(self.variant_chain)

    @property
    def method_chain(self) -> str:
        """Human-readable method: skill families joined by ' → '.

        Example: 'kinematics.velocity → kinematics.displacement'
        """
        return " → ".join(s.skill_code for s in self.steps)

    @property
    def formula_chain(self) -> str:
        """Formula texts joined by ' → '.

        Example: 't = (v - v₀) / a → s = v₀·t + ½·a·t²'
        """
        return " → ".join(s.formula_text for s in self.steps if s.formula_text)

    @property
    def goal_value(self) -> Optional[float]:
        """Value produced by the last step, if any."""
        return self.steps[-1].produced_value if self.steps else None

    def __repr__(self) -> str:
        chain = " → ".join(s.variant_id for s in self.steps)
        tag = " [optimal]" if self.optimal_candidate else ""
        return f"Path({chain}{tag})"


# ---------------------------------------------------------------------------
# ExerciseCase
# ---------------------------------------------------------------------------

@dataclass
class ExerciseCase:
    """One controlled prototype exercise for validating the engine.

    Scoping fields (scenario-aware rule admissibility):
    - scenario_id: selects default allowed skill families from the scenario catalog
    - allowed_skill_codes: extra skill families allowed for this specific exercise
    - allowed_variant_ids: extra individual variants allowed for this specific exercise

    Resolution semantics:
    - If all three are empty → all variants are allowed (backward-compatible)
    - If scenario_id is set → use scenario baseline
    - Final allowed set = scenario baseline PLUS explicit exercise additions
    - Subtraction/exclusion is NOT supported yet
    """

    id: str
    title: str
    description: str
    givens: dict[str, float]
    goal: str                           # single target quantity symbol
    expected_value: Optional[float] = None
    expected_path_signatures: list[str] = field(default_factory=list)
    notes: str = ""

    # -- scenario-aware scoping --
    scenario_id: str = ""
    allowed_skill_codes: tuple[str, ...] = ()
    allowed_variant_ids: tuple[str, ...] = ()

    def initial_state(self) -> State:
        """Convenience: build a State from givens."""
        return State(quantities=dict(self.givens))

    @property
    def has_scope(self) -> bool:
        """True if any scoping field is set."""
        return bool(self.scenario_id or self.allowed_skill_codes
                     or self.allowed_variant_ids)


# ---------------------------------------------------------------------------
# DiscoveryStats
# ---------------------------------------------------------------------------

@dataclass
class DiscoveryStats:
    """Counters collected during BFS discovery for observability."""

    compute_exceptions: int = 0
    non_finite_results: int = 0
    depth_pruned: int = 0
    successful_paths_found: int = 0
    dead_end_paths: int = 0
    depth_pruned_paths: int = 0
    pending_paths_when_stopped: int = 0
    paths_limit_hit: bool = False
    variants_applied: int = 0
    nodes_expanded: int = 0


# ---------------------------------------------------------------------------
# PathTree
# ---------------------------------------------------------------------------

@dataclass
class PathTree:
    """Simple container for discovered paths and root metadata."""

    goal: str
    givens: dict[str, float]
    paths: list[Path] = field(default_factory=list)
    truncated_by_depth: bool = False
    truncated_by_paths: bool = False
    stats: DiscoveryStats = field(default_factory=DiscoveryStats)

    @property
    def is_complete(self) -> bool:
        """True if the search explored the full space without hitting limits."""
        return not (self.truncated_by_depth or self.truncated_by_paths)

    @property
    def path_count(self) -> int:
        return len(self.paths)

    @property
    def optimal_paths(self) -> list[Path]:
        return [p for p in self.paths if p.optimal_candidate]

    @property
    def suboptimal_paths(self) -> list[Path]:
        return [p for p in self.paths if p.valid_suboptimal]

    def __repr__(self) -> str:
        return f"PathTree(goal={self.goal!r}, paths={self.path_count})"
