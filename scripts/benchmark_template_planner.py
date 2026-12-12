import argparse
import hashlib
import json
from decimal import Decimal
from pathlib import Path

from evidencegraph.evaluation.cases import EvaluationCase
from evidencegraph.numeric import display_numerically_equal, evaluate_expression, numerically_equal
from evidencegraph.numeric_planner import deterministic_financial_program


def program_consistent(prediction: Decimal, case: EvaluationCase) -> bool:
    if case.source_dataset == "TAT-QA":
        return numerically_equal(
            prediction,
            case.expected_answer,
            scale=str(case.metadata.get("scale", "")),
        )
    candidates = [prediction]
    if "%" in str(case.metadata.get("display_answer", "")):
        candidates.append(prediction / Decimal(100))
    return any(numerically_equal(value, case.expected_answer) for value in candidates)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--cases",
        type=Path,
        default=Path("evaluation/development_financial_qa_320_corrected.jsonl"),
    )
    parser.add_argument(
        "--output", type=Path, default=Path("reports/generated/template_planner.json")
    )
    args = parser.parse_args()
    case_text = args.cases.read_text(encoding="utf-8").replace("\r\n", "\n")
    cases = [EvaluationCase.model_validate_json(line) for line in case_text.splitlines()]
    rows = []
    for case in cases:
        evidence = [(unit.unit_id, unit.content) for unit in case.candidate_units]
        generated = deterministic_financial_program(case.question, evidence)
        if generated is None:
            rows.append({"case_id": case.case_id, "disposition": "abstained"})
            continue
        try:
            prediction = evaluate_expression(generated.program)
            display_correct = (
                display_numerically_equal(
                    prediction, str(case.metadata.get("display_answer", case.expected_answer))
                )
                if case.source_dataset == "FinQA"
                else numerically_equal(
                    prediction,
                    case.expected_answer,
                    scale=str(case.metadata.get("scale", "")),
                )
            )
            consistent = program_consistent(prediction, case)
            error = None
        except (ArithmeticError, KeyError, ValueError, IndexError) as exception:
            prediction = None
            display_correct = False
            consistent = False
            error = str(exception)
        relevant = set(case.relevant_unit_ids)
        citation_correct = all(unit_id in relevant for unit_id in generated.cited_unit_ids)
        row = {
            "case_id": case.case_id,
            "disposition": "answered",
            "program": generated.program,
            "cited_unit_ids": generated.cited_unit_ids,
            "prediction": str(prediction) if prediction is not None else None,
            "display_correct": display_correct,
            "program_consistent_correct": consistent,
            "citation_correct": citation_correct,
            "error": error,
        }
        rows.append(row)
        print(json.dumps(row), flush=True)
    answered = [row for row in rows if row["disposition"] == "answered"]
    report = {
        "schema_version": 1,
        "status": "development_experiment",
        "dataset": args.cases.as_posix(),
        "dataset_sha256": hashlib.sha256(case_text.encode()).hexdigest(),
        "cases": len(rows),
        "answered": len(answered),
        "coverage": len(answered) / len(rows),
        "display_accuracy": sum(bool(row["display_correct"]) for row in answered)
        / len(answered)
        if answered
        else 0.0,
        "program_consistent_accuracy": sum(
            bool(row["program_consistent_correct"]) for row in answered
        )
        / len(answered)
        if answered
        else 0.0,
        "citation_precision": sum(bool(row["citation_correct"]) for row in answered)
        / len(answered)
        if answered
        else 0.0,
        "execution_coverage": sum(row["error"] is None for row in answered) / len(answered)
        if answered
        else 0.0,
        "rows": rows,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "rows"}, indent=2))


if __name__ == "__main__":
    main()
