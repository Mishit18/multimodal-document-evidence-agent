import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path

from evidencegraph.contracts import ContentType, SourceIdentity
from evidencegraph.deduplication import normalized_content
from evidencegraph.evaluation.cases import EvaluationCase
from evidencegraph.evidence_selection import OllamaEvidenceSelector
from evidencegraph.parsing.models import ParsedUnit
from evidencegraph.retrieval.bm25 import BM25Index
from evidencegraph.retrieval.dense import DenseIndex, SentenceTransformerEmbedder

CASES = Path("evaluation/development_financial_qa_320_corrected.jsonl")
MODEL = "sentence-transformers/all-MiniLM-L6-v2"


def units(case: EvaluationCase) -> list[ParsedUnit]:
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


def build_report(
    *,
    rows: list[dict[str, object]],
    model: str,
    think: bool | None,
    cases_path: Path,
    target_case_count: int,
    candidate_limit: int = 20,
) -> dict[str, object]:
    correct = sum(int(row["correct_selected"]) for row in rows)
    selected_count = sum(int(row["selected_count"]) for row in rows)
    gold_count = sum(int(row["gold_count"]) for row in rows)
    single_selection_rows = [
        row for row in rows if row["sufficient"] and row["selected_count"] == 1
    ]
    correct_single_selections = sum(
        int(row["correct_selected"]) for row in single_selection_rows
    )
    return {
        "status": (
            "experimental_not_an_acceptance_artifact"
            if len(rows) == target_case_count
            else "partial_checkpoint"
        ),
        "model": model,
        "think": think,
        "dataset": cases_path.as_posix(),
        "dataset_sha256": hashlib.sha256(
            cases_path.read_text(encoding="utf-8").replace("\r\n", "\n").encode()
        ).hexdigest(),
        "cases": len(rows),
        "target_case_count": target_case_count,
        "candidate_limit": candidate_limit,
        "citation_precision": correct / selected_count if selected_count else 0.0,
        "evidence_recall": correct / gold_count if gold_count else 0.0,
        "single_selection_policy": {
            "answered_cases": len(single_selection_rows),
            "case_coverage": len(single_selection_rows) / len(rows) if rows else 0.0,
            "citation_precision": (
                correct_single_selections / len(single_selection_rows)
                if single_selection_rows
                else 0.0
            ),
        },
        "rows": rows,
    }


def write_checkpoint(output: Path, report: dict[str, object]) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(output.suffix + ".tmp")
    temporary.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    temporary.replace(output)


def select_case(
    selector: OllamaEvidenceSelector,
    case: EvaluationCase,
    candidates: list[ParsedUnit],
) -> dict[str, object]:
    selection = selector.select(
        case.question, [(unit.unit_id, unit.content) for unit in candidates]
    )
    gold = set(case.relevant_unit_ids)
    selected = set(selection.evidence_ids)
    return {
        "case_id": case.case_id,
        "selected": list(selection.evidence_ids),
        "gold": case.relevant_unit_ids,
        "sufficient": selection.sufficient,
        "correct_selected": len(selected & gold),
        "selected_count": len(selected),
        "gold_count": len(gold),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int)
    parser.add_argument("--cases", type=Path, default=CASES)
    parser.add_argument("--model", default="qwen2.5:7b-instruct-q4_K_M")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--no-think", action="store_true")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--candidate-limit", type=int, default=20)
    parser.add_argument(
        "--output", type=Path, default=Path("reports/generated/selector_smoke.json")
    )
    args = parser.parse_args()
    if args.workers < 1:
        raise ValueError("workers must be at least one")
    if not 1 <= args.candidate_limit <= 20:
        raise ValueError("candidate-limit must be between one and twenty")
    cases = [
        EvaluationCase.model_validate_json(line)
        for line in args.cases.read_text(encoding="utf-8").splitlines()
    ]
    if args.limit:
        cases = cases[: args.limit]
    target_case_count = len(cases)
    rows = []
    if args.resume and args.output.exists():
        checkpoint = json.loads(args.output.read_text(encoding="utf-8"))
        if checkpoint.get("model") != args.model:
            raise ValueError("checkpoint model does not match requested model")
        if checkpoint.get("candidate_limit", 20) != args.candidate_limit:
            raise ValueError("checkpoint candidate limit does not match requested limit")
        rows = list(checkpoint.get("rows", []))
    completed_ids = {str(row["case_id"]) for row in rows}
    embedder = SentenceTransformerEmbedder(MODEL)
    think = False if args.no_think else None
    selector = OllamaEvidenceSelector(model=args.model, think=think)
    futures = {}
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        for case in cases:
            if case.case_id in completed_ids:
                continue
            case_units = units(case)
            dense = DenseIndex(case_units, embedder).search(case.question, limit=12)
            lexical = BM25Index(case_units).search(case.question, limit=12)
            candidates = []
            seen = set()
            seen_content = set()
            for result in [*dense, *lexical]:
                content_key = normalized_content(result.unit.content)
                if result.unit.unit_id not in seen and content_key not in seen_content:
                    candidates.append(result.unit)
                    seen.add(result.unit.unit_id)
                    seen_content.add(content_key)
                if len(candidates) == args.candidate_limit:
                    break
            future = executor.submit(select_case, selector, case, candidates)
            futures[future] = case.case_id

        failures = []
        for future in as_completed(futures):
            try:
                row = future.result()
            except Exception as error:  # noqa: BLE001 - preserve all successful checkpoints
                failures.append((futures[future], error))
                continue
            rows.append(row)
            print(json.dumps(row), flush=True)
            write_checkpoint(
                args.output,
                build_report(
                    rows=rows,
                    model=args.model,
                    think=think,
                    cases_path=args.cases,
                    target_case_count=target_case_count,
                    candidate_limit=args.candidate_limit,
                ),
            )
    if failures:
        failed_ids = ", ".join(case_id for case_id, _ in failures)
        raise RuntimeError(f"selector failed for {len(failures)} cases: {failed_ids}")


if __name__ == "__main__":
    main()
