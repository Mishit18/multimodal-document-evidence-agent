import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from evidencegraph.evaluation.cases import EvaluationCase
from evidencegraph.numeric import (
    display_numerically_equal,
    execute_finqa_program,
    numerically_equal,
    parse_number,
)

DEFAULT_DATASETS = [
    Path("evaluation/development_financial_qa_320_corrected.jsonl"),
    Path("evaluation/locked_financial_qa_320_v4.jsonl"),
]


def audit_dataset(path: Path) -> dict[str, Any]:
    cases = [
        EvaluationCase.model_validate_json(line)
        for line in path.read_text(encoding="utf-8").splitlines()
    ]
    rows = []
    for case in cases:
        if case.source_dataset != "FinQA" or not case.expected_program:
            continue
        try:
            parse_number(case.expected_answer)
        except ValueError:
            continue
        result = execute_finqa_program(
            case.expected_program,
            table_rows=[
                unit.content for unit in case.candidate_units if unit.content_type == "table"
            ],
        )
        normalized_match = numerically_equal(result, case.expected_answer)
        display_answer = str(case.metadata.get("display_answer", ""))
        try:
            display_match = display_numerically_equal(result, display_answer)
        except ValueError:
            display_match = None
        rows.append(
            {
                "case_id": case.case_id,
                "question": case.question,
                "gold_program": case.expected_program,
                "program_result": str(result),
                "normalized_answer": case.expected_answer,
                "display_answer": display_answer,
                "normalized_match": normalized_match,
                "display_match": display_match,
            }
        )
    normalized_matches = sum(row["normalized_match"] for row in rows)
    display_rows = [row for row in rows if row["display_match"] is not None]
    display_matches = sum(bool(row["display_match"]) for row in display_rows)
    return {
        "dataset": path.as_posix(),
        "dataset_sha256": hashlib.sha256(
            path.read_text(encoding="utf-8").replace("\r\n", "\n").encode()
        ).hexdigest(),
        "finqa_numeric_cases": len(rows),
        "gold_program_normalized_answer_agreement": normalized_matches / len(rows),
        "numeric_display_answers": len(display_rows),
        "gold_program_display_answer_agreement": display_matches / len(display_rows),
        "display_conflict_count": len(display_rows) - display_matches,
        "display_conflicts": [row for row in display_rows if not row["display_match"]],
    }


def markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Numerical label audit",
        "",
        "This audit executes each FinQA gold program and compares its result separately with the",
        "normalized benchmark answer and the human-facing display answer.",
        "",
        (
            "| Dataset | Cases | Program/normalized agreement | "
            "Program/display agreement | Conflicts |"
        ),
        "|---|---:|---:|---:|---:|",
    ]
    for dataset in report["datasets"]:
        lines.append(
            f"| `{dataset['dataset']}` | {dataset['finqa_numeric_cases']} | "
            f"{dataset['gold_program_normalized_answer_agreement']:.4f} | "
            f"{dataset['gold_program_display_answer_agreement']:.4f} | "
            f"{dataset['display_conflict_count']} |"
        )
    lines.extend(
        [
            "",
            "The deterministic executor gate uses the normalized answer that is consistent with",
            "the executable gold program. Display-answer agreement is reported separately. These",
            "conflicts mean FinQA display labels cannot be treated as an unqualified end-to-end",
            "program-generation oracle without explicit adjudication.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, action="append")
    parser.add_argument(
        "--output", type=Path, default=Path("reports/numeric_label_audit.json")
    )
    parser.add_argument(
        "--markdown", type=Path, default=Path("reports/NUMERIC_LABEL_AUDIT.md")
    )
    args = parser.parse_args()
    datasets = [audit_dataset(path) for path in (args.dataset or DEFAULT_DATASETS)]
    report = {"schema_version": 1, "datasets": datasets}
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    args.markdown.write_text(markdown(report), encoding="utf-8")
    summary = [
        {key: value for key, value in row.items() if key != "display_conflicts"}
        for row in datasets
    ]
    print(json.dumps({"datasets": summary}, indent=2))


if __name__ == "__main__":
    main()
