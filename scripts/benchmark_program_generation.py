import argparse
import json
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import httpx

from evidencegraph.contracts import ContentType, SourceIdentity
from evidencegraph.deduplication import normalized_content
from evidencegraph.evaluation.cases import EvaluationCase
from evidencegraph.numeric import (
    display_numerically_equal,
    evaluate_expression,
    evaluate_tatqa_program,
    finqa_program_to_expression,
    numerically_equal,
)
from evidencegraph.numeric_planner import deterministic_financial_program
from evidencegraph.parsing.models import ParsedUnit
from evidencegraph.program_generation import Demonstration, OllamaProgramGenerator
from evidencegraph.retrieval.bm25 import BM25Index
from evidencegraph.retrieval.dense import DenseIndex, SentenceTransformerEmbedder, cosine_similarity

FINQA_REVISION = "0f16e2867befa6840783e58be38c9efb9229d742"
FINQA_TRAIN_URL = (
    f"https://raw.githubusercontent.com/czyssrs/FinQA/{FINQA_REVISION}/dataset/train.json"
)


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


def finqa_training_examples(*, include_evidence: bool = False) -> list[Demonstration]:
    response = httpx.get(FINQA_TRAIN_URL, timeout=60, follow_redirects=True)
    response.raise_for_status()
    examples = []
    for record in response.json():
        program = record.get("qa", {}).get("program")
        if not program:
            continue
        try:
            expression = finqa_program_to_expression(str(program))
        except ValueError:
            continue
        question = str(record["qa"]["question"])
        if include_evidence:
            evidence = " ".join(
                str(value) for value in record["qa"].get("gold_inds", {}).values()
            )
            examples.append((question, expression, evidence[:1500]))
        else:
            examples.append((question, expression))
    return examples


def nearest_examples(
    question: str,
    examples: list[Demonstration],
    vectors: list[list[float]],
    embedder: SentenceTransformerEmbedder,
    limit: int = 3,
) -> list[Demonstration]:
    query = embedder([question])[0]
    ranked = sorted(
        enumerate(vectors),
        key=lambda item: -cosine_similarity(query, item[1]),
    )
    return [examples[index] for index, _ in ranked[:limit]]


def oracle_evidence(
    case: EvaluationCase, *, include_table_context: bool = False
) -> list[tuple[str, str]]:
    relevant = set(case.relevant_unit_ids)
    if include_table_context and any(
        unit.unit_id in relevant and unit.content_type == "table"
        for unit in case.candidate_units
    ):
        relevant.update(
            unit.unit_id for unit in case.candidate_units if unit.content_type == "table"
        )
    return [
        (unit.unit_id, unit.content)
        for unit in case.candidate_units
        if unit.unit_id in relevant
    ]


def finqa_program_consistent_equal(prediction: Decimal, case: EvaluationCase) -> bool:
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
    parser.add_argument("--limit", type=int)
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--case-id", action="append", default=[])
    parser.add_argument("--model", default="qwen2.5:7b-instruct-q4_K_M")
    parser.add_argument("--timeout-seconds", type=float, default=120)
    parser.add_argument("--few-shot", action="store_true")
    parser.add_argument("--grounded-demonstrations", action="store_true")
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--no-think", action="store_true")
    parser.add_argument("--deterministic-templates", action="store_true")
    parser.add_argument(
        "--evidence-mode",
        choices=("retrieved", "oracle", "oracle-context"),
        default="retrieved",
    )
    parser.add_argument(
        "--output", type=Path, default=Path("reports/program_generation_benchmark.json")
    )
    args = parser.parse_args()
    cases = [
        EvaluationCase.model_validate_json(line)
        for line in args.cases.read_text(encoding="utf-8").splitlines()
    ]
    if args.case_id:
        selected = set(args.case_id)
        cases = [case for case in cases if case.case_id in selected]
        missing = selected - {case.case_id for case in cases}
        if missing:
            raise ValueError(f"unknown case ids: {sorted(missing)}")
    if args.offset:
        cases = cases[args.offset :]
    if args.limit:
        cases = cases[: args.limit]
    generator = OllamaProgramGenerator(
        model=args.model,
        timeout_seconds=args.timeout_seconds,
        think=False if args.no_think else None,
    )
    retrieval_embedder = SentenceTransformerEmbedder("sentence-transformers/all-MiniLM-L6-v2")
    examples: list[Demonstration] = []
    example_vectors: list[list[float]] = []
    example_embedder = None
    if args.few_shot:
        examples = finqa_training_examples(include_evidence=args.grounded_demonstrations)
        example_embedder = retrieval_embedder
        example_vectors = example_embedder([example[0] for example in examples])
    rows = []
    for case in cases:
        case_units = parsed_units(case)
        if args.evidence_mode in {"oracle", "oracle-context"}:
            evidence = oracle_evidence(
                case, include_table_context=args.evidence_mode == "oracle-context"
            )
        else:
            dense = DenseIndex(case_units, retrieval_embedder).search(case.question, limit=12)
            lexical = BM25Index(case_units).search(case.question, limit=12)
            evidence = []
            seen = set()
            seen_content = set()
            for result in [*dense, *lexical]:
                content_key = normalized_content(result.unit.content)
                if result.unit.unit_id not in seen and content_key not in seen_content:
                    evidence.append((result.unit.unit_id, result.unit.content))
                    seen.add(result.unit.unit_id)
                    seen_content.add(content_key)
                if len(evidence) == 20:
                    break
            if any(unit_id.split(":")[-2] == "table" for unit_id, _ in evidence):
                for unit in case_units:
                    content_key = normalized_content(unit.content)
                    if (
                        unit.content_type == ContentType.TABLE
                        and unit.unit_id not in seen
                        and content_key not in seen_content
                    ):
                        evidence.append((unit.unit_id, unit.content))
                        seen.add(unit.unit_id)
                        seen_content.add(content_key)
                    if len(evidence) == 32:
                        break
        generated = None
        planner = None
        try:
            if args.deterministic_templates:
                generated = deterministic_financial_program(case.question, evidence)
                planner = "deterministic_template" if generated else None
            if generated is None:
                generated = generator.generate(
                    question=case.question,
                    evidence=evidence,
                    source_dataset=case.source_dataset,
                    answer_type=str(case.metadata.get("answer_type", "")),
                    examples=(
                        nearest_examples(
                            case.question,
                            examples,
                            example_vectors,
                            example_embedder,
                        )
                        if args.few_shot
                        and case.source_dataset == "FinQA"
                        and example_embedder is not None
                        else []
                    ),
                )
                planner = "ollama"
                if args.verify:
                    generated = generator.generate(
                        question=case.question,
                        evidence=evidence,
                        source_dataset=case.source_dataset,
                        answer_type=str(case.metadata.get("answer_type", "")),
                        draft_program=generated.program,
                    )
            if str(case.metadata.get("answer_type", "")) == "count":
                prediction = evaluate_tatqa_program(
                    generated.program, str(case.metadata.get("answer_type", ""))
                )
            else:
                prediction = evaluate_expression(generated.program)
            if case.source_dataset == "FinQA":
                display_correct = display_numerically_equal(
                    prediction, str(case.metadata["display_answer"])
                )
                program_consistent_correct = finqa_program_consistent_equal(prediction, case)
            else:
                display_correct = numerically_equal(
                    prediction,
                    case.expected_answer,
                    scale=str(case.metadata.get("scale", "")),
                )
                program_consistent_correct = display_correct
            correct = display_correct
            error = None
        except (ArithmeticError, KeyError, ValueError, IndexError, httpx.HTTPError) as exception:
            prediction = None
            correct = False
            display_correct = False
            program_consistent_correct = False
            error = str(exception)
        rows.append(
            {
                "case_id": case.case_id,
                "source": case.source_dataset,
                "program": generated.program if generated else None,
                "planner": planner,
                "cited_unit_ids": list(generated.cited_unit_ids) if generated else [],
                "expected_answer": case.expected_answer,
                "display_answer": case.metadata.get("display_answer"),
                "prediction": str(prediction) if prediction is not None else None,
                "correct": correct,
                "display_correct": display_correct,
                "program_consistent_correct": program_consistent_correct,
                "error": error,
            }
        )
        print(json.dumps(rows[-1], sort_keys=True), flush=True)
    report = {
        "schema_version": 1,
        "status": "experimental_not_an_acceptance_artifact",
        "case_count": len(rows),
        "offset": args.offset,
        "model": args.model,
        "timeout_seconds": args.timeout_seconds,
        "few_shot": args.few_shot,
        "grounded_demonstrations": args.grounded_demonstrations,
        "verification_pass": args.verify,
        "thinking_enabled": not args.no_think,
        "deterministic_templates": args.deterministic_templates,
        "evidence_mode": args.evidence_mode,
        "finqa_training_revision": FINQA_REVISION if args.few_shot else None,
        "accuracy": sum(row["correct"] for row in rows) / len(rows),
        "display_accuracy": sum(row["display_correct"] for row in rows) / len(rows),
        "program_consistent_accuracy": sum(
            row["program_consistent_correct"] for row in rows
        )
        / len(rows),
        "execution_coverage": sum(row["error"] is None for row in rows) / len(rows),
        "rows": rows,
    }
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
