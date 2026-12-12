import hashlib
from pathlib import Path

import pytest

from evidencegraph.evaluation.cases import CandidateUnit, EvaluationCase
from scripts.build_locked_benchmarks import relevant_table_units

ROOT = Path(__file__).resolve().parents[1]


def test_locked_case_requires_present_gold_evidence() -> None:
    case = EvaluationCase(
        case_id="case-1",
        source_dataset="fixture",
        source_revision="abc",
        task_type="retrieval",
        question="What changed?",
        candidate_units=[CandidateUnit(unit_id="u1", content_type="text", content="Revenue")],
        relevant_unit_ids=["missing"],
        expected_answer="Revenue",
    )
    with pytest.raises(ValueError, match="absent"):
        case.validate_gold()


def test_locked_case_accepts_valid_gold() -> None:
    case = EvaluationCase(
        case_id="case-1",
        source_dataset="fixture",
        source_revision="abc",
        task_type="retrieval",
        question="What changed?",
        candidate_units=[CandidateUnit(unit_id="u1", content_type="text", content="Revenue")],
        relevant_unit_ids=["u1"],
        expected_answer="Revenue",
    )
    case.validate_gold()


def test_table_gold_uses_derivation_and_question_terms() -> None:
    tables = [
        CandidateUnit(unit_id="revenue", content_type="table", content="Revenue | 120 | 100"),
        CandidateUnit(unit_id="cost", content_type="table", content="Cost | 80 | 75"),
    ]
    question = {
        "question": "What was the percentage change in revenue?",
        "answer": "20%",
        "derivation": "(120-100)/100",
    }
    assert relevant_table_units(question, tables) == ["revenue"]


def test_v2_lock_has_expected_digest_and_case_count() -> None:
    path = ROOT / "evaluation/locked_financial_qa_320_v2.jsonl"
    assert len(path.read_text(encoding="utf-8").splitlines()) == 320
    canonical = path.read_text(encoding="utf-8").replace("\r\n", "\n").encode()
    assert hashlib.sha256(canonical).hexdigest() == (
        "f7a0566630e436f3a7ac2ee3bd462c5bdb58cd36e24995fdb153904379b83bad"
    )


def test_v3_acceptance_lock_has_expected_digest_and_case_count() -> None:
    path = ROOT / "evaluation/locked_financial_qa_320_v3.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 320
    assert sum('"source_dataset":"FinQA"' in line for line in lines) == 160
    assert sum('"source_dataset":"TAT-QA"' in line for line in lines) == 160
    canonical = path.read_text(encoding="utf-8").replace("\r\n", "\n").encode()
    assert hashlib.sha256(canonical).hexdigest() == (
        "17eab53dd8b1bd2f63267526c9a6683034e04609713633e1f9ceceaf8684e4e9"
    )
