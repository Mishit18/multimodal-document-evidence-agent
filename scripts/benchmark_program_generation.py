import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

import httpx

from evidencegraph.contracts import ContentType, SourceIdentity
from evidencegraph.evaluation.cases import EvaluationCase
from evidencegraph.numeric import (
    evaluate_expression,
    evaluate_tatqa_program,
    numerically_equal,
)
from evidencegraph.parsing.models import ParsedUnit
from evidencegraph.program_generation import OllamaProgramGenerator
from evidencegraph.retrieval.bm25 import BM25Index


def parsed_units(case: EvaluationCase) -> list[ParsedUnit]:
    source = SourceIdentity(
        document_id=case.case_id,
        accession=case.case_id,
        source_url="https://github.com/Mishit18/multimodal-document-evidence-agent",
        sha256="0" * 64,
        retrieved_at=datetime.now(UTC),
    )
    return [
        ParsedUnit(
            unit_id=unit.unit_id,
            source=source,
            content_type=ContentType(unit.content_type),
            content=unit.content,
            element_index=index,
            metadata=unit.metadata,
        )
        for index, unit in enumerate(case.candidate_units)
    ]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--cases", type=Path, default=Path("evaluation/locked_financial_qa_320_v2.jsonl")
    )
    parser.add_argument("--limit", type=int)
    parser.add_argument("--model", default="qwen2.5:7b-instruct-q4_K_M")
    parser.add_argument(
        "--output", type=Path, default=Path("reports/program_generation_benchmark.json")
    )
    args = parser.parse_args()
    cases = [
        EvaluationCase.model_validate_json(line)
        for line in args.cases.read_text(encoding="utf-8").splitlines()
    ]
    if args.limit:
        cases = cases[: args.limit]
    generator = OllamaProgramGenerator(model=args.model)
    rows = []
    for case in cases:
        ranked = BM25Index(parsed_units(case)).search(case.question, limit=20)
        evidence = [(item.unit.unit_id, item.unit.content) for item in ranked]
        generated = None
        try:
            generated = generator.generate(
                question=case.question,
                evidence=evidence,
                source_dataset=case.source_dataset,
                answer_type=str(case.metadata.get("answer_type", "")),
            )
            if str(case.metadata.get("answer_type", "")) == "count":
                prediction = evaluate_tatqa_program(
                    generated.program, str(case.metadata.get("answer_type", ""))
                )
            else:
                prediction = evaluate_expression(generated.program)
            correct = numerically_equal(
                prediction,
                case.expected_answer,
                scale=str(case.metadata.get("scale", "")),
            )
            error = None
        except (ArithmeticError, KeyError, ValueError, IndexError, httpx.HTTPError) as exception:
            prediction = None
            correct = False
            error = str(exception)
        rows.append(
            {
                "case_id": case.case_id,
                "source": case.source_dataset,
                "program": generated.program if generated else None,
                "cited_unit_ids": list(generated.cited_unit_ids) if generated else [],
                "expected_answer": case.expected_answer,
                "prediction": str(prediction) if prediction is not None else None,
                "correct": correct,
                "error": error,
            }
        )
        print(json.dumps(rows[-1], sort_keys=True), flush=True)
    report = {
        "schema_version": 1,
        "status": "experimental_not_an_acceptance_artifact",
        "case_count": len(rows),
        "model": args.model,
        "accuracy": sum(row["correct"] for row in rows) / len(rows),
        "execution_coverage": sum(row["error"] is None for row in rows) / len(rows),
        "rows": rows,
    }
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
