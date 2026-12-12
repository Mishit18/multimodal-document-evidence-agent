import argparse
import json
from pathlib import Path

from benchmark_evidence_selector import CASES, MODEL, units

from evidencegraph.deduplication import normalized_content
from evidencegraph.evaluation.cases import EvaluationCase
from evidencegraph.retrieval.bm25 import BM25Index
from evidencegraph.retrieval.dense import DenseIndex, SentenceTransformerEmbedder
from evidencegraph.retrieval.reranker import CrossEncoderScorer


def candidates_for(
    case: EvaluationCase, embedder: SentenceTransformerEmbedder
) -> list[tuple[str, str]]:
    case_units = units(case)
    dense = DenseIndex(case_units, embedder).search(case.question, limit=12)
    lexical = BM25Index(case_units).search(case.question, limit=12)
    candidates = []
    seen_ids = set()
    seen_content = set()
    for result in [*dense, *lexical]:
        key = normalized_content(result.unit.content)
        if result.unit.unit_id in seen_ids or key in seen_content:
            continue
        candidates.append((result.unit.unit_id, result.unit.content))
        seen_ids.add(result.unit.unit_id)
        seen_content.add(key)
        if len(candidates) == 20:
            break
    return candidates


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--selector-report", type=Path, required=True)
    parser.add_argument("--cases", type=Path, default=CASES)
    parser.add_argument("--reranker", default="BAAI/bge-reranker-base")
    parser.add_argument(
        "--output", type=Path, default=Path("reports/generated/selector_consensus.json")
    )
    args = parser.parse_args()
    selector_report = json.loads(args.selector_report.read_text(encoding="utf-8"))
    cases = {
        case.case_id: case
        for line in args.cases.read_text(encoding="utf-8").splitlines()
        if (case := EvaluationCase.model_validate_json(line)).case_id
        in {row["case_id"] for row in selector_report["rows"]}
    }
    embedder = SentenceTransformerEmbedder(MODEL)
    scorer = CrossEncoderScorer(args.reranker)
    rows = []
    for selection in selector_report["rows"]:
        if not selection["sufficient"] or selection["selected_count"] != 1:
            continue
        case = cases[selection["case_id"]]
        candidates = candidates_for(case, embedder)
        scores = scorer([(case.question, content) for _, content in candidates])
        ranked = [
            unit_id
            for _, unit_id in sorted(
                zip(scores, [unit_id for unit_id, _ in candidates], strict=True),
                key=lambda item: (-item[0], item[1]),
            )
        ]
        selected_id = selection["selected"][0]
        rank = ranked.index(selected_id) + 1 if selected_id in ranked else None
        rows.append(
            {
                "case_id": case.case_id,
                "selected_id": selected_id,
                "annotated_relevant": selected_id in set(case.relevant_unit_ids),
                "reranker_rank": rank,
            }
        )
    policies = {}
    total_cases = selector_report["cases"]
    for maximum_rank in (1, 2, 3, 5):
        accepted = [
            row
            for row in rows
            if row["reranker_rank"] and row["reranker_rank"] <= maximum_rank
        ]
        policies[f"reranker_top_{maximum_rank}"] = {
            "answered_cases": len(accepted),
            "case_coverage": len(accepted) / total_cases,
            "citation_precision": (
                sum(row["annotated_relevant"] for row in accepted) / len(accepted)
                if accepted
                else 0.0
            ),
        }
    report = {
        "status": "experimental_not_an_acceptance_artifact",
        "selector_report": args.selector_report.as_posix(),
        "reranker": args.reranker,
        "case_count": total_cases,
        "single_selection_cases": len(rows),
        "policies": policies,
        "rows": rows,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "rows"}, indent=2))


if __name__ == "__main__":
    main()
