import pytest

from evidencegraph.evaluation.cases import CandidateUnit, EvaluationCase
from scripts.benchmark_finqa_adapter import (
    parse_answer,
    parse_program,
    render_prompt,
    user_prompt,
    write_checkpoint,
)


class TokenizerStub:
    def apply_chat_template(self, messages, **_kwargs):
        return "\n".join(message["content"] for message in messages)

    def __call__(self, value, **_kwargs):
        return type("Tokens", (), {"input_ids": value.split()})()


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
    assert parse_answer("PROGRAM: divide(4, 2)\nANSWER: 2") == "2"
    assert parse_answer("PROGRAM: divide(4, 2)") is None
    with pytest.raises(ValueError, match="PROGRAM"):
        parse_program("ANSWER: 2")


def test_adapter_prompt_compaction_preserves_table_and_question_without_gold_labels() -> None:
    case = EvaluationCase(
        case_id="case",
        source_dataset="FinQA",
        source_revision="revision",
        task_type="numeric",
        question="What was revenue in 2024?",
        candidate_units=[
            CandidateUnit(
                unit_id="noise",
                content_type="text",
                content="unrelated disclosure " * 100,
            ),
            CandidateUnit(
                unit_id="useful",
                content_type="text",
                content="Revenue increased during 2024.",
            ),
            CandidateUnit(unit_id="header", content_type="table", content="metric | 2024"),
            CandidateUnit(unit_id="row", content_type="table", content="revenue | 120"),
        ],
        relevant_unit_ids=["row"],
        expected_answer="120",
    )
    rendered, token_count, compacted = render_prompt(TokenizerStub(), case, max_input_tokens=300)
    assert compacted is True
    assert token_count <= 300
    assert "Revenue increased during 2024." in rendered
    assert "unrelated disclosure" not in rendered
    assert "| revenue | 120 |" in rendered
    assert rendered.endswith("Question: What was revenue in 2024?")


def test_adapter_checkpoint_is_atomic_and_resumable(tmp_path) -> None:
    output = tmp_path / "benchmark.json"
    rows = [{"case_id": "case", "program": "divide(4, 2)"}]
    configuration = {"prompt_id": "pinned", "offset": 0}
    write_checkpoint(output, rows, configuration=configuration)
    saved = __import__("json").loads(output.read_text())
    assert saved["status"] == "partial_checkpoint"
    assert saved["prompt_id"] == "pinned"
    assert saved["rows"] == rows
    assert not output.with_suffix(".json.tmp").exists()
