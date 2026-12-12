from decimal import Decimal

from evidencegraph.evaluation.cases import CandidateUnit, EvaluationCase
from scripts.benchmark_program_generation import finqa_program_consistent_equal, oracle_evidence


def test_oracle_evidence_preserves_candidate_order_and_only_gold() -> None:
    case = EvaluationCase(
        case_id="case",
        source_dataset="fixture",
        source_revision="revision",
        task_type="numeric",
        question="What changed?",
        candidate_units=[
            CandidateUnit(unit_id="noise", content_type="text", content="Noise"),
            CandidateUnit(unit_id="header", content_type="table", content="Metric | 2024"),
            CandidateUnit(unit_id="gold-2", content_type="table", content="Revenue | 120"),
            CandidateUnit(unit_id="gold-1", content_type="table", content="Revenue | 100"),
        ],
        relevant_unit_ids=["gold-1", "gold-2"],
        expected_answer="20",
    )

    assert oracle_evidence(case) == [
        ("gold-2", "Revenue | 120"),
        ("gold-1", "Revenue | 100"),
    ]
    assert oracle_evidence(case, include_table_context=True) == [
        ("header", "Metric | 2024"),
        ("gold-2", "Revenue | 120"),
        ("gold-1", "Revenue | 100"),
    ]


def test_program_consistent_finqa_metric_normalizes_percent_scale() -> None:
    case = EvaluationCase(
        case_id="case",
        source_dataset="FinQA",
        source_revision="revision",
        task_type="numeric",
        question="What percentage changed?",
        candidate_units=[CandidateUnit(unit_id="gold", content_type="text", content="24.69%")],
        relevant_unit_ids=["gold"],
        expected_answer="0.2469",
        metadata={"display_answer": "24.69%"},
    )

    assert finqa_program_consistent_equal(Decimal("24.69"), case)
    assert finqa_program_consistent_equal(Decimal("0.2469"), case)
    assert not finqa_program_consistent_equal(Decimal("12.34"), case)
