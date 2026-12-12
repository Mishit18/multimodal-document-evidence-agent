import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_locked_comparison_benchmark_passes() -> None:
    report = json.loads((ROOT / "reports/comparison_benchmark.json").read_text())
    assert report["case_count"] == 40
    assert report["directions"] == {"added": 20, "removed": 20}
    assert report["accuracy"] == 1.0
    assert all(report["gates"].values())
