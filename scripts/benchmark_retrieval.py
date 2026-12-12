import argparse
import hashlib
import json
import statistics
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from evidencegraph.contracts import ContentType, SourceIdentity
from evidencegraph.evaluation.cases import EvaluationCase
from evidencegraph.parsing.models import ParsedUnit
from evidencegraph.retrieval.bm25 import BM25Index
from evidencegraph.retrieval.dense import DenseIndex, SentenceTransformerEmbedder
from evidencegraph.retrieval.hybrid import reciprocal_rank_fusion
from evidencegraph.retrieval.metrics import ndcg_at_k, recall_at_k, reciprocal_rank
from evidencegraph.retrieval.reranker import CrossEncoderScorer, rerank


def load_cases(path: Path) -> list[EvaluationCase]:
    return [
        EvaluationCase.model_validate_json(line)
        for line in path.read_text(encoding="utf-8").splitlines()
    ]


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


def metrics(ids: list[str], gold: set[str]) -> dict[str, float]:
    return {
        "precision_at_1": float(bool(ids) and ids[0] in gold),
        "recall_at_10": recall_at_k(ids, gold, 10),
        "mrr": reciprocal_rank(ids, gold),
        "ndcg_at_10": ndcg_at_k(ids, gold, 10),
    }


def aggregate(rows: list[dict[str, Any]]) -> dict[str, float]:
    return {
        metric: statistics.fmean(row[metric] for row in rows)
        for metric in ("precision_at_1", "recall_at_10", "mrr", "ndcg_at_10", "latency_ms")
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--cases", type=Path, default=Path("evaluation/locked_financial_qa_320_v2.jsonl")
    )
    parser.add_argument("--limit", type=int)
    parser.add_argument("--dense-model", default="sentence-transformers/all-MiniLM-L6-v2")
    parser.add_argument("--reranker", default="cross-encoder/ms-marco-MiniLM-L-6-v2")
    parser.add_argument("--output", type=Path, default=Path("reports/retrieval_benchmark.json"))
    args = parser.parse_args()
    cases = load_cases(args.cases)
    if args.limit:
        cases = cases[: args.limit]
    embedder = SentenceTransformerEmbedder(args.dense_model)
    scorer = CrossEncoderScorer(args.reranker)
    per_method: dict[str, list[dict[str, Any]]] = {
        "bm25": [],
        "dense": [],
        "hybrid": [],
        "reranked": [],
    }
    for case in cases:
        units = parsed_units(case)
        gold = set(case.relevant_unit_ids)
        started = time.perf_counter()
        lexical = BM25Index(units).search(case.question, limit=20)
        lexical_ms = (time.perf_counter() - started) * 1000
        started = time.perf_counter()
        dense = DenseIndex(units, embedder).search(case.question, limit=20)
        dense_ms = (time.perf_counter() - started) * 1000
        started = time.perf_counter()
        hybrid = reciprocal_rank_fusion([lexical, dense], limit=20)
        hybrid_ms = (time.perf_counter() - started) * 1000
        started = time.perf_counter()
        reranked = rerank(case.question, hybrid, scorer, limit=10)
        reranked_ms = (time.perf_counter() - started) * 1000
        outputs = {
            "bm25": (lexical, lexical_ms),
            "dense": (dense, dense_ms),
            "hybrid": (hybrid, hybrid_ms),
            "reranked": (reranked, reranked_ms),
        }
        for method, (results, latency_ms) in outputs.items():
            ids = [result.unit.unit_id for result in results]
            per_method[method].append(
                {
                    "case_id": case.case_id,
                    **metrics(ids, gold),
                    "latency_ms": latency_ms,
                }
            )
    summary = {method: aggregate(rows) for method, rows in per_method.items()}
    report = {
        "schema_version": 1,
        "dataset": args.cases.as_posix(),
        "dataset_sha256": hashlib.sha256(
            args.cases.read_text(encoding="utf-8").replace("\r\n", "\n").encode()
        ).hexdigest(),
        "case_count": len(cases),
        "dense_model": args.dense_model,
        "reranker": args.reranker,
        "summary": summary,
        "reranker_ndcg_delta_vs_hybrid": (
            summary["reranked"]["ndcg_at_10"] - summary["hybrid"]["ndcg_at_10"]
        ),
        "cases": per_method,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"case_count": len(cases), "summary": summary}, indent=2))


if __name__ == "__main__":
    main()
