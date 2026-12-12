import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCK_SHA256 = "f2924f6bebd0a459cd98a1fdb6d76684bc23dad104fbd39f3799febbe32b57af"


def test_numeric_executor_report_passes_held_out_v4_gate() -> None:
    report = json.loads((ROOT / "reports/numeric_executor_benchmark.json").read_text())

    assert report["dataset_sha256"] == LOCK_SHA256
    assert report["case_count"] == 246
    assert report["execution_coverage"] == 1.0
    assert report["accuracy_all_numeric"] >= 0.9


def test_end_to_end_numeric_report_passes_held_out_v8_gate() -> None:
    report = json.loads((ROOT / "reports/numeric_benchmark.json").read_text())

    assert report["status"] == "locked_evaluation"
    assert report["dataset_sha256"] == (
        "d20469eba6b8a8765bc6dbc14102584c91400e1103971a655aa2589556d11c87"
    )
    assert report["suite_cases"] == 320
    assert report["combined"]["numerical_accuracy"] >= 0.9
    assert report["combined"]["coverage"] >= 0.15
    assert report["acceptance_passed"] is True


def test_retrieval_report_passes_held_out_v4_gates() -> None:
    report = json.loads((ROOT / "reports/retrieval_benchmark.json").read_text())

    assert report["dataset_sha256"] == LOCK_SHA256
    assert report["case_count"] == 320
    assert report["reranker"] == "BAAI/bge-reranker-base"
    assert report["summary"]["reranked"]["recall_at_10"] >= 0.85
    assert report["reranker_ndcg_delta_vs_hybrid"] > 0


def test_acceptance_audit_is_internally_consistent() -> None:
    report = json.loads((ROOT / "reports/acceptance_audit.json").read_text())
    blocked = [
        row["requirement"]
        for row in report["requirements"]
        if row["status"] == "blocked"
    ]

    assert report["total"] == len(report["requirements"])
    assert report["passed"] + len(blocked) == report["total"]
    assert report["blockers"] == blocked
    assert report["overall_ready"] is (not blocked)


def test_numeric_label_audit_uses_program_consistent_target() -> None:
    report = json.loads((ROOT / "reports/numeric_label_audit.json").read_text())

    assert len(report["datasets"]) == 2
    assert all(
        row["gold_program_normalized_answer_agreement"] == 1.0
        for row in report["datasets"]
    )
    assert all(row["display_conflict_count"] > 0 for row in report["datasets"])


def test_tatqa_table_planner_result_remains_development_only() -> None:
    report = json.loads(
        (ROOT / "reports/tatqa_table_planner_development.json").read_text()
    )
    assert report["status"] == "development_experiment"
    assert report["scope"]["numeric_cases"] == 88
    assert report["strict_table_policy"]["answered"] == 37
    assert report["strict_table_policy"]["program_consistent_accuracy"] == 1.0
    assert all(
        fold["accuracy"] == 1.0
        for fold in report["strict_table_policy"]["four_fold_metrics"]
    )
    assert report["decision"].startswith("retain as a selective ensemble")
