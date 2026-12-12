import pytest

from evidencegraph.evaluation.cases import CandidateUnit, EvaluationCase
from scripts.benchmark_finqa_adapter import parse_program, user_prompt


def test_adapter_prompt_preserves_context_table_and_question() -> None:
    case = EvaluationCase(
        case_id="case",
        source_dataset="FinQA",
        source_revision="revision",
        task_type="numeric",
        question="What changed?",
        candidate_units=[
            CandidateUnit(unit_id="text", content_type="text", content="Revenue increased."),
            CandidateUnit(unit_id="header", content_type="table", content="metric | 2024"),
            CandidateUnit(unit_id="row", content_type="table", content="revenue | 120"),
        ],
        relevant_unit_ids=["row"],
        expected_answer="120",
    )
    prompt = user_prompt(case)
    assert "- Revenue increased." in prompt
    assert "| metric | 2024 |" in prompt
    assert "| --- | --- |" in prompt
    assert prompt.endswith("Question: What changed?")


def test_adapter_response_parser_requires_program_line() -> None:
    assert parse_program("PROGRAM: divide(4, 2)\nANSWER: 2") == "divide(4, 2)"
    with pytest.raises(ValueError, match="PROGRAM"):
        parse_program("ANSWER: 2")
