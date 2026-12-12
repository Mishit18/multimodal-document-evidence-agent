import argparse
import hashlib
import json
from pathlib import Path

from evidencegraph.evaluation.cases import EvaluationCase
from evidencegraph.numeric import evaluate_expression, numerically_equal
from evidencegraph.numeric_planner import deterministic_table_program


def summarize(rows: list[dict[str, object]]) -> dict[str, object]:
    answered = [row for row in rows if row["disposition"] == "answered"]
    correct = sum(bool(row["correct"]) for row in answered)
    citation_correct = sum(bool(row["citation_correct"]) for row in answered)
    return {
        "cases": len(rows),
        "answered": len(answered),
        "correct": correct,
        "coverage": len(answered) / len(rows) if rows else 0.0,
        "accuracy": correct / len(answered) if answered else 0.0,
        "citation_precision": citation_correct / len(answered) if answered else 0.0,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--cases",
        type=Path,
        default=Path("evaluation/development_financial_qa_320_corrected.jsonl"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("reports/generated/tatqa_table_planner.json"),
    )
    parser.add_argument(
        "--evaluation-status",
        choices=("development_experiment", "locked_evaluation"),
        default="development_experiment",
    )
    args = parser.parse_args()
    case_text = args.cases.read_text(encoding="utf-8").replace("\r\n", "\n")
    cases = [EvaluationCase.model_validate_json(line) for line in case_text.splitlines()]
    cases = [
        case
        for case in cases
        if case.source_dataset == "TAT-QA"
        and case.metadata.get("answer_type") in {"arithmetic", "count"}
    ]
    rows = []
    for case in cases:
        evidence = [(unit.unit_id, unit.content) for unit in case.candidate_units]
        generated = deterministic_table_program(case.question.casefold(), evidence)
        if generated is None:
            rows.append({"case_id": case.case_id, "disposition": "abstained"})
            continue
        try:
            prediction = evaluate_expression(generated.program)
            correct = numerically_equal(
                prediction,
                case.expected_answer,
                scale=str(case.metadata.get("scale", "")),
            )
            error = None
        except (ArithmeticError, ValueError) as exception:
            prediction = None
            correct = False
            error = str(exception)
        row = {
            "case_id": case.case_id,
            "disposition": "answered",
            "program": generated.program,
            "cited_unit_ids": list(generated.cited_unit_ids),
            "prediction": str(prediction) if prediction is not None else None,
            "correct": correct,
            "citation_correct": set(generated.cited_unit_ids) <= set(case.relevant_unit_ids),
            "error": error,
        }
        rows.append(row)
        print(json.dumps(row), flush=True)
    report = {
        "schema_version": 1,
        "status": args.evaluation_status,
        "dataset": args.cases.as_posix(),
        "dataset_sha256": hashlib.sha256(case_text.encode()).hexdigest(),
        "scope": "TAT-QA arithmetic and count cases",
        **summarize(rows),
        "four_fold_metrics": [summarize(rows[index::4]) for index in range(4)],
        "rows": rows,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "rows"}, indent=2))


if __name__ == "__main__":
    main()
