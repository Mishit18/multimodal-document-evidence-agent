import argparse
import hashlib
import json
from pathlib import Path

from evidencegraph.evaluation.cases import EvaluationCase
from evidencegraph.numeric import (
    evaluate_tatqa_program,
    execute_finqa_program,
    numerically_equal,
    parse_number,
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--cases", type=Path, default=Path("evaluation/locked_financial_qa_320_v2.jsonl")
    )
    parser.add_argument(
        "--output", type=Path, default=Path("reports/numeric_executor_benchmark.json")
    )
    args = parser.parse_args()
    cases = [
        EvaluationCase.model_validate_json(line)
        for line in args.cases.read_text(encoding="utf-8").splitlines()
    ]
    rows = []
    for case in cases:
        if not case.expected_program:
            continue
        try:
            parse_number(case.expected_answer)
        except ValueError:
            continue
        try:
            if case.source_dataset == "FinQA":
                predicted = execute_finqa_program(
                    case.expected_program,
                    table_rows=[
                        unit.content
                        for unit in case.candidate_units
                        if unit.content_type == "table"
                    ],
                )
            else:
                predicted = evaluate_tatqa_program(
                    case.expected_program,
                    str(case.metadata.get("answer_type", "")),
                )
            correct = numerically_equal(
                predicted,
                case.expected_answer,
                scale=str(case.metadata.get("scale", "")),
            )
            error = None
        except (ArithmeticError, ValueError) as exc:
            predicted = None
            correct = False
            error = str(exc)
        rows.append(
            {
                "case_id": case.case_id,
                "source": case.source_dataset,
                "program": case.expected_program,
                "predicted": str(predicted) if predicted is not None else None,
                "expected": case.expected_answer,
                "correct": correct,
                "error": error,
            }
        )
    executable = [row for row in rows if row["error"] is None]
    report = {
        "schema_version": 1,
        "dataset": args.cases.as_posix(),
        "dataset_sha256": hashlib.sha256(
            args.cases.read_text(encoding="utf-8").replace("\r\n", "\n").encode()
        ).hexdigest(),
        "case_count": len(rows),
        "execution_coverage": len(executable) / len(rows),
        "accuracy_all_numeric": sum(row["correct"] for row in rows) / len(rows),
        "accuracy_executable": sum(row["correct"] for row in executable) / len(executable),
        "rows": rows,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "rows"}, indent=2))


if __name__ == "__main__":
    main()
