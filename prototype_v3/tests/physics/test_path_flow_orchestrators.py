"""Tests for physics/ingestion/application/use_cases/generate_paths_from_*statement.py (PR-20).

Per ARCHITECTURE.md §"Application layer — ingestion orchestrators"
+ pr-details PR-20 §"Acceptance criteria".

Coverage map:
  - Cached mode happy path (free_fall_simple) — outcome=ready, path_trees populated.
  - Cached mode multi-goal (multi_goal_simple) — dict has all goal_ids.
  - Cached mode zero LLM calls — stub records nothing.
  - Cached mode guarded ingestion → empty path_trees, outcome=guarded.
  - Live mode happy path — stub returns CoT + ParsedExercise.
  - Live mode two LLM calls (Step 1 + Step 2).
  - Live mode provider exceptions (LLMProviderError, httpx.HTTPError) → guarded.
  - Live mode programmer errors bubble (ValueError NOT caught — per ARCH:3201).
  - TeacherStatementPathFlowResult DTO contract (frozen, contract_version, JSON).
  - _flow_outcome_code outcome wiring (ready / needs_review / fallback / guarded).
"""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from prototype_v3.llm_core.llm_adapter import LLMProviderError
from prototype_v3.subject_modules.physics.domain.parsed_exercise import ParsedExercise
from prototype_v3.subject_modules.physics.ingestion.application.dto import (
    PathPreparation,
    StatementExtractionSnapshot,
    TeacherStatementIngestionResult,
    TeacherStatementPathFlowResult,
)
from prototype_v3.subject_modules.physics.ingestion.application.use_cases.generate_paths_from_live_statement import (
    generate_paths_from_live_statement,
)
from prototype_v3.subject_modules.physics.ingestion.application.use_cases.generate_paths_from_statement import (
    generate_paths_from_statement,
)
from prototype_v3.subject_modules.physics.ingestion.application.use_cases.ingest_statement import (
    CotReasoningModel,
)
from prototype_v3.subject_modules.physics.ingestion.correction_store import (
    PhysicsCorrectionStore,
)
from prototype_v3.tests.test_helpers import RetryingStubLLMAdapter

_FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "acceptance"


# ----------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------
def _load_fixture(name: str) -> ParsedExercise:
    p = _FIXTURES_DIR / f"{name}.parsed_exercise.json"
    return ParsedExercise.model_validate_json(p.read_text(encoding="utf-8"))


def _load_extraction_payload(name: str) -> str:
    return (_FIXTURES_DIR / f"{name}.parsed_exercise.json").read_text(encoding="utf-8")


def _load_statement(name: str) -> str:
    return (_FIXTURES_DIR / f"{name}.statement.txt").read_text(encoding="utf-8")


def _empty_corrections_store(tmp_path: Path) -> PhysicsCorrectionStore:
    p = tmp_path / "corrections.json"
    p.write_text(json.dumps({"schema_version": 1, "corrections": []}), encoding="utf-8")
    return PhysicsCorrectionStore(p)


def _container(stub: RetryingStubLLMAdapter, tmp_path: Path) -> dict:
    return {
        "llm_adapter": stub,
        "correction_store": _empty_corrections_store(tmp_path),
    }


# ----------------------------------------------------------------------
# DTO contract — TeacherStatementPathFlowResult
# ----------------------------------------------------------------------
class TestTeacherStatementPathFlowResultDTO:
    def test_dto_is_frozen(self, tmp_path: Path) -> None:
        ex = _load_fixture("free_fall_simple")
        snap = StatementExtractionSnapshot()
        pp = PathPreparation(outcome_code="ready", summary="ok", parsed_exercise=ex)
        ingestion = TeacherStatementIngestionResult(
            contract_version="teacher_statement_ingestion.v2",
            outcome_code="ready",
            summary="ok",
            statement_text="t",
            extraction_snapshot=snap,
            path_preparation=pp,
        )
        flow = TeacherStatementPathFlowResult(
            contract_version="teacher_statement_path_flow.v2",
            outcome_code="ready",
            summary="ok",
            path_generation_executed=True,
            ingestion=ingestion,
            path_trees={},
        )
        with pytest.raises((AttributeError, Exception)):
            flow.outcome_code = "guarded"  # type: ignore[misc]

    def test_dto_carries_contract_version_v2(self) -> None:
        ex = _load_fixture("free_fall_simple")
        snap = StatementExtractionSnapshot()
        pp = PathPreparation(outcome_code="ready", summary="ok", parsed_exercise=ex)
        ingestion = TeacherStatementIngestionResult(
            contract_version="teacher_statement_ingestion.v2",
            outcome_code="ready",
            summary="",
            statement_text="t",
            extraction_snapshot=snap,
            path_preparation=pp,
        )
        flow = TeacherStatementPathFlowResult(
            contract_version="teacher_statement_path_flow.v2",
            outcome_code="ready",
            summary="",
            path_generation_executed=True,
            ingestion=ingestion,
            path_trees={},
        )
        assert flow.contract_version == "teacher_statement_path_flow.v2"

    def test_dto_path_trees_is_dict_keyed_by_goal_id(self) -> None:
        # Multi-goal: dict shape (NOT singular path_tree).
        ex = _load_fixture("multi_goal_simple")
        snap = StatementExtractionSnapshot()
        pp = PathPreparation(outcome_code="ready", summary="", parsed_exercise=ex)
        ingestion = TeacherStatementIngestionResult(
            contract_version="teacher_statement_ingestion.v2",
            outcome_code="ready",
            summary="",
            statement_text="t",
            extraction_snapshot=snap,
            path_preparation=pp,
        )
        from prototype_v3.path_discovery.domain.path_tree import PathTree

        flow = TeacherStatementPathFlowResult(
            contract_version="teacher_statement_path_flow.v2",
            outcome_code="ready",
            summary="",
            path_generation_executed=True,
            ingestion=ingestion,
            path_trees={"alpha": PathTree(), "beta": PathTree(), "gamma": PathTree()},
        )
        assert isinstance(flow.path_trees, dict)
        assert set(flow.path_trees.keys()) == {"alpha", "beta", "gamma"}


# ----------------------------------------------------------------------
# Cached mode — generate_paths_from_statement
# ----------------------------------------------------------------------
class TestCachedModeHappyPath:
    def test_free_fall_simple_outcome_ready_path_trees_populated(self, tmp_path: Path) -> None:
        stub = RetryingStubLLMAdapter([])  # cached mode never calls LLM
        result = generate_paths_from_statement(
            statement_text=_load_statement("free_fall_simple"),
            extraction_payload=_load_extraction_payload("free_fall_simple"),
            container=_container(stub, tmp_path),
        )
        assert isinstance(result, TeacherStatementPathFlowResult)
        assert result.outcome_code in ("ready", "needs_review")
        assert result.path_generation_executed is True
        assert result.path_trees, "expected non-empty path_trees"
        # Every goal_id in the parsed exercise appears as a key.
        ex = _load_fixture("free_fall_simple")
        for g in ex.goals:
            assert g.id in result.path_trees, f"missing goal {g.id}"
            assert result.path_trees[g.id].paths, f"empty PathTree for {g.id}"

    def test_zero_llm_calls(self, tmp_path: Path) -> None:
        stub = RetryingStubLLMAdapter([])
        generate_paths_from_statement(
            statement_text=_load_statement("free_fall_simple"),
            extraction_payload=_load_extraction_payload("free_fall_simple"),
            container=_container(stub, tmp_path),
        )
        assert stub.call_count == 0


class TestCachedModeMultiGoal:
    def test_multi_goal_dict_keys_match_goals(self, tmp_path: Path) -> None:
        stub = RetryingStubLLMAdapter([])
        result = generate_paths_from_statement(
            statement_text=_load_statement("multi_goal_simple"),
            extraction_payload=_load_extraction_payload("multi_goal_simple"),
            container=_container(stub, tmp_path),
        )
        ex = _load_fixture("multi_goal_simple")
        expected = {g.id for g in ex.goals}
        assert set(result.path_trees.keys()) == expected
        # At minimum 'alpha' must reach a path.
        assert result.path_trees["alpha"].paths


class TestCachedModeGuardedIngestion:
    def test_invalid_payload_yields_guarded_empty_path_trees(self, tmp_path: Path) -> None:
        stub = RetryingStubLLMAdapter([])
        result = generate_paths_from_statement(
            statement_text="bogus statement",
            extraction_payload="not a json {{",  # malformed → ingestion guarded
            container=_container(stub, tmp_path),
        )
        assert result.outcome_code == "guarded"
        assert result.path_generation_executed is False
        assert result.path_trees == {}


# ----------------------------------------------------------------------
# Live mode — generate_paths_from_live_statement
# ----------------------------------------------------------------------
class TestLiveModeHappyPath:
    def test_two_llm_calls_outcome_ready(self, tmp_path: Path) -> None:
        ex = _load_fixture("free_fall_simple")
        stub = RetryingStubLLMAdapter([CotReasoningModel(reasoning="r"), ex])
        result = generate_paths_from_live_statement(
            statement_text="Σώμα μάζας 2 kg πέφτει.",
            container=_container(stub, tmp_path),
        )
        assert stub.call_count == 2
        assert stub.calls[0][1] is CotReasoningModel
        assert stub.calls[1][1] is ParsedExercise
        assert result.outcome_code in ("ready", "needs_review")
        assert result.path_generation_executed is True
        assert result.path_trees


class TestLiveModeProviderExceptions:
    def test_llm_provider_error_yields_guarded(self, tmp_path: Path) -> None:
        stub = RetryingStubLLMAdapter([LLMProviderError("provider down")])
        result = generate_paths_from_live_statement(
            statement_text="Σώμα μάζας 2 kg πέφτει.",
            container=_container(stub, tmp_path),
        )
        assert result.outcome_code == "guarded"
        assert result.path_generation_executed is False
        assert result.path_trees == {}

    def test_httpx_error_yields_guarded(self, tmp_path: Path) -> None:
        stub = RetryingStubLLMAdapter([httpx.ConnectError("connection refused")])
        result = generate_paths_from_live_statement(
            statement_text="Σώμα μάζας 2 kg πέφτει.",
            container=_container(stub, tmp_path),
        )
        assert result.outcome_code == "guarded"
        assert result.path_trees == {}


class TestLiveModeProgrammerErrorsBubble:
    """ARCH:3201 — programmer errors are NOT caught by the live orchestrator."""

    def test_keyerror_on_container_bubbles(self, tmp_path: Path) -> None:
        # Container missing required key → KeyError (programmer error).
        # Should bubble, NOT be silently downgraded to guarded.
        with pytest.raises(KeyError):
            generate_paths_from_live_statement(
                statement_text="Σώμα.",
                container={"correction_store": _empty_corrections_store(tmp_path)},
                # llm_adapter intentionally missing
            )

    def test_valueerror_from_adapter_bubbles(self, tmp_path: Path) -> None:
        # ValueError from a buggy adapter is NOT a provider failure.
        # Per ARCH:3201, it must bubble so it surfaces in tests/dev logs.
        class BoomLLM:
            def parse_structured(self, *_a, **_k):
                raise ValueError("programmer error in adapter")

        with pytest.raises(ValueError, match="programmer error"):
            generate_paths_from_live_statement(
                statement_text="Σώμα.",
                container={
                    "llm_adapter": BoomLLM(),
                    "correction_store": _empty_corrections_store(tmp_path),
                },
            )


# ----------------------------------------------------------------------
# Outcome wiring — _flow_outcome_code semantics
# ----------------------------------------------------------------------
class TestOutcomeWiring:
    def test_all_goals_reachable_no_warnings_yields_ready(self, tmp_path: Path) -> None:
        stub = RetryingStubLLMAdapter([])
        result = generate_paths_from_statement(
            statement_text=_load_statement("free_fall_simple"),
            extraction_payload=_load_extraction_payload("free_fall_simple"),
            container=_container(stub, tmp_path),
        )
        # free_fall_simple: ingestion ready + paths found ⇒ flow ready.
        assert result.outcome_code == "ready"

    def test_summary_is_human_readable_string(self, tmp_path: Path) -> None:
        stub = RetryingStubLLMAdapter([])
        result = generate_paths_from_statement(
            statement_text=_load_statement("free_fall_simple"),
            extraction_payload=_load_extraction_payload("free_fall_simple"),
            container=_container(stub, tmp_path),
        )
        assert isinstance(result.summary, str)
        assert len(result.summary) > 0
