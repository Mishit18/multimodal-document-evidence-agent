"""Combine frozen adapter and deterministic-table numerical evaluations."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

from evidencegraph.numeric_policy import FROZEN_ADAPTER_POLICY, accept_generated_program

TARGET_ACCURACY = 0.90
MINIMUM_NUMERICAL_COVERAGE = 0.15


def minimum_answered(case_count: int) -> int:
    """Translate the normalized coverage floor into a suite-size-aware count."""

    return math.ceil(MINIMUM_NUMERICAL_COVERAGE * case_count)


def canonical_hash(path: Path) -> str:
    return hashlib.sha256(
        path.read_text(encoding="utf-8").replace("\r\n", "\n").encode()
    ).hexdigest()


def summarize(rows: list[dict[str, object]]) -> dict[str, object]:
    answered = [row for row in rows if row["disposition"] == "answered"]
    correct = sum(bool(row["correct"]) for row in answered)
    return {
        "cases": len(rows),
        "answered": len(answered),
        "correct": correct,
        "coverage": len(answered) / len(rows) if rows else 0.0,
        "numerical_accuracy": correct / len(answered) if answered else 0.0,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--adapter-report", type=Path, required=True)
    parser.add_argument("--table-report", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--evaluation-status",
        choices=("development_experiment", "locked_evaluation"),
        default="development_experiment",
    )
    args = parser.parse_args()
    adapter = json.loads(args.adapter_report.read_text(encoding="utf-8"))
    table = json.loads(args.table_report.read_text(encoding="utf-8"))
    dataset_hash = canonical_hash(args.cases)
    for name, report in (("adapter", adapter), ("table", table)):
        if report["dataset_sha256"] != dataset_hash:
            raise ValueError(f"{name} report dataset hash does not match cases")
        if report["status"] != args.evaluation_status:
            raise ValueError(f"{name} report has unexpected evaluation status")

    adapter_rows = []
    for row in adapter["rows"]:
        accepted = accept_generated_program(row)
        adapter_rows.append(
            {
                "case_id": row["case_id"],
                "component": "finqa_adapter",
                "disposition": "answered" if accepted else "abstained",
                "correct": bool(row["display_correct"]) if accepted else None,
            }
        )
    table_rows = [
        {
            "case_id": row["case_id"],
            "component": "tatqa_deterministic_table",
            "disposition": row["disposition"],
            "correct": bool(row.get("correct")) if row["disposition"] == "answered" else None,
        }
        for row in table["rows"]
    ]
    rows = [*adapter_rows, *table_rows]
    overall = summarize(rows)
    required_answers = minimum_answered(len(rows))
    suite_cases = len(args.cases.read_text(encoding="utf-8").splitlines())
    report = {
        "schema_version": 1,
        "status": args.evaluation_status,
        "dataset": args.cases.as_posix(),
        "dataset_sha256": dataset_hash,
        "suite_cases": suite_cases,
        "numerical_cases": len(rows),
        "frozen_policy": {
            "finqa_adapter": FROZEN_ADAPTER_POLICY.as_dict(),
            "tatqa": "deterministic_table_program returns a restricted executable program",
            "target_accuracy": TARGET_ACCURACY,
            "minimum_numerical_coverage": MINIMUM_NUMERICAL_COVERAGE,
            "minimum_answered": required_answers,
            "minimum_answered_rule": "ceil(minimum_numerical_coverage * numerical_cases)",
        },
        "finqa": summarize(adapter_rows),
        "tatqa": summarize(table_rows),
        "combined": overall,
        "suite_coverage": overall["answered"] / suite_cases,
        "four_fold_metrics": [summarize(rows[index::4]) for index in range(4)],
        "acceptance_passed": (
            float(overall["numerical_accuracy"]) >= TARGET_ACCURACY
            and float(overall["coverage"]) >= MINIMUM_NUMERICAL_COVERAGE
            and int(overall["answered"]) >= required_answers
        ),
        "source_reports": {
            "adapter": args.adapter_report.as_posix(),
            "adapter_sha256": canonical_hash(args.adapter_report),
            "table": args.table_report.as_posix(),
            "table_sha256": canonical_hash(args.table_report),
        },
        "rows": rows,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "rows"}, indent=2))


if __name__ == "__main__":
    main()
