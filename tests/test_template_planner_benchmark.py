from decimal import Decimal

from evidencegraph.evaluation.cases import CandidateUnit, EvaluationCase
from scripts.benchmark_template_planner import program_consistent


def test_template_program_metric_accepts_percent_scale() -> None:
    case = EvaluationCase(
        case_id="case",
        source_dataset="FinQA",
        source_revision="revision",
        task_type="numeric",
        question="What percentage changed?",
        candidate_units=[CandidateUnit(unit_id="gold", content_type="text", content="25%")],
        relevant_unit_ids=["gold"],
        expected_answer="0.25",
        metadata={"display_answer": "25%"},
    )
    assert program_consistent(Decimal("25"), case)


def test_template_program_metric_applies_tatqa_scale() -> None:
    case = EvaluationCase(
        case_id="case",
        source_dataset="TAT-QA",
        source_revision="revision",
        task_type="numeric",
        question="What percentage changed?",
        candidate_units=[CandidateUnit(unit_id="gold", content_type="table", content="x | 25")],
        relevant_unit_ids=["gold"],
        expected_answer="25",
        metadata={"scale": "percent"},
    )
    assert program_consistent(Decimal("0.25"), case)
