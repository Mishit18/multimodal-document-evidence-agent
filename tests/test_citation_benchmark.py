import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCK_SHA256 = "f2924f6bebd0a459cd98a1fdb6d76684bc23dad104fbd39f3799febbe32b57af"
SEMANTIC_LOCK_SHA256 = "2b1da3ba8d9dc682b5ea89a1e5991e9ad33c735ef646d47d9857638bf554a2b8"


def test_citation_report_covers_locked_financial_suite() -> None:
    report = json.loads((ROOT / "reports/citation_benchmark.json").read_text())
    assert report["case_count"] == 320
    assert report["dataset_sha256"] == LOCK_SHA256
    assert report["total_citations"] > 0
    assert report["citation_integrity_precision"] >= 0.95
    assert 0 <= report["gold_evidence_precision"] <= 1


def test_semantic_citation_report_passes_fresh_locked_suite() -> None:
    report = json.loads((ROOT / "reports/semantic_citation_benchmark.json").read_text())
    assert report["status"] == "locked_evaluation"
    assert report["evaluated_once"] is True
    assert report["case_count"] == 320
    assert report["dataset_sha256"] == SEMANTIC_LOCK_SHA256
    assert report["answered"] >= 10
    assert report["correct_citations"] == report["answered"]
    assert report["citation_precision"] >= 0.95
    assert report["passed"] is True
