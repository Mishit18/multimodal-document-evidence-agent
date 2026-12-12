import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
V3_SHA256 = "17eab53dd8b1bd2f63267526c9a6683034e04609713633e1f9ceceaf8684e4e9"


def test_numeric_executor_report_passes_held_out_v3_gate() -> None:
    report = json.loads((ROOT / "reports/numeric_executor_benchmark.json").read_text())

    assert report["dataset_sha256"] == V3_SHA256
    assert report["case_count"] == 246
    assert report["execution_coverage"] == 1.0
    assert report["accuracy_all_numeric"] >= 0.9
