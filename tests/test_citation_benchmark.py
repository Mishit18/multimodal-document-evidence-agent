import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_citation_report_covers_locked_financial_suite() -> None:
    report = json.loads((ROOT / "reports/citation_benchmark.json").read_text())
    assert report["case_count"] == 320
    assert report["total_citations"] > 0
    assert report["citation_integrity_precision"] >= 0.95
    assert 0 <= report["gold_evidence_precision"] <= 1
