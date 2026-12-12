import pytest

from evidencegraph.evaluation.cases import CandidateUnit, EvaluationCase
from scripts.build_locked_benchmarks import relevant_table_units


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
