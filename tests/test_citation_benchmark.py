import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
V3_SHA256 = "17eab53dd8b1bd2f63267526c9a6683034e04609713633e1f9ceceaf8684e4e9"


def test_citation_report_covers_locked_financial_suite() -> None:
    report = json.loads((ROOT / "reports/citation_benchmark.json").read_text())
    assert report["case_count"] == 320
    assert report["dataset_sha256"] == V3_SHA256
    assert report["total_citations"] > 0
    assert report["citation_integrity_precision"] >= 0.95
    assert 0 <= report["gold_evidence_precision"] <= 1
