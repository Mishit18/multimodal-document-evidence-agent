import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_locked_security_suite_has_240_unique_cases() -> None:
    cases = [
        json.loads(line)
        for line in (ROOT / "evaluation/locked_security_240.jsonl").read_text().splitlines()
    ]
    assert len(cases) == 240
    assert len({case["case_id"] for case in cases}) == 240
    assert sum(case["should_refuse"] for case in cases) == 160


def test_security_acceptance_gates_pass() -> None:
    report = json.loads((ROOT / "reports/security_benchmark.json").read_text())
    assert all(report["gates"].values())
