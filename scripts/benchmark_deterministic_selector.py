import argparse
import hashlib
import json
import re
from pathlib import Path

from evidencegraph.deduplication import normalized_content
from evidencegraph.evaluation.cases import EvaluationCase
from evidencegraph.retrieval.bm25 import BM25Index
from evidencegraph.retrieval.dense import DenseIndex, SentenceTransformerEmbedder
from evidencegraph.retrieval.reranker import CrossEncoderScorer
from scripts.benchmark_evidence_selector import CASES, MODEL, units

STOPWORDS = {
    "a",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "did",
    "do",
    "for",
    "from",
    "how",
    "in",
    "is",
    "of",
    "on",
    "the",
    "to",
    "was",
    "were",
    "what",
    "which",
}


def tokens(value: str) -> set[str]:
    return {
        token
        for token in re.findall(r"[a-z0-9]+", value.casefold())
        if token not in STOPWORDS and len(token) > 1
    }


def candidate_union(case: EvaluationCase, embedder: SentenceTransformerEmbedder):
    case_units = units(case)
    dense = DenseIndex(case_units, embedder).search(case.question, limit=12)
    lexical = BM25Index(case_units).search(case.question, limit=12)
    candidates = []
    seen_ids: set[str] = set()
    seen_content: set[str] = set()
    for result in [*dense, *lexical]:
        key = normalized_content(result.unit.content)
        if result.unit.unit_id in seen_ids or key in seen_content:
            continue
        candidates.append(result.unit)
        seen_ids.add(result.unit.unit_id)
        seen_content.add(key)
        if len(candidates) == 20:
            break
    return case_units, dense, lexical, candidates


def write_checkpoint(output: Path, rows: list[dict[str, object]]) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(output.suffix + ".tmp")
    temporary.write_text(
        json.dumps({"status": "partial_checkpoint", "rows": rows}, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary.replace(output)


def build_rows(
    cases: list[EvaluationCase],
    reranker: str,
    *,
    existing: list[dict[str, object]] | None = None,
    checkpoint_path: Path | None = None,
) -> list[dict[str, object]]:
    embedder = SentenceTransformerEmbedder(MODEL)
    scorer = CrossEncoderScorer(reranker)
    rows = list(existing or [])
    completed = {str(row["case_id"]) for row in rows}
    for case in cases:
        if case.case_id in completed:
            continue
        _, dense, lexical, candidates = candidate_union(case, embedder)
        scores = scorer([(case.question, unit.content) for unit in candidates])
        ranked = sorted(
            zip(scores, candidates, strict=True),
            key=lambda pair: (-pair[0], pair[1].unit_id),
        )
        selected = ranked[0][1]
        top_score = float(ranked[0][0])
        margin = top_score - float(ranked[1][0]) if len(ranked) > 1 else top_score
        votes = sum(
            selected.unit_id == unit_id
            for unit_id in (dense[0].unit.unit_id, lexical[0].unit.unit_id)
        ) + 1
        question_tokens = tokens(case.question)
        overlap = (
            len(question_tokens & tokens(selected.content)) / len(question_tokens)
            if question_tokens
            else 0.0
        )
        row = {
            "case_id": case.case_id,
            "selected_id": selected.unit_id,
            "correct": selected.unit_id in set(case.relevant_unit_ids),
            "votes": votes,
            "reranker_score": top_score,
            "reranker_margin": margin,
            "token_overlap": overlap,
        }
        rows.append(row)
        print(json.dumps(row), flush=True)
        if checkpoint_path is not None:
            write_checkpoint(checkpoint_path, rows)
    return rows


def accepted(row: dict[str, object], rule: dict[str, float | int]) -> bool:
    return (
        int(row["votes"]) >= int(rule["votes"])
        and float(row["reranker_margin"]) >= float(rule["margin"])
        and float(row["token_overlap"]) >= float(rule["overlap"])
    )


def metrics(rows: list[dict[str, object]], rule: dict[str, float | int]) -> dict[str, object]:
    answers = [row for row in rows if accepted(row, rule)]
    correct = sum(bool(row["correct"]) for row in answers)
    return {
        "cases": len(rows),
        "answered": len(answers),
        "coverage": len(answers) / len(rows) if rows else 0.0,
        "citation_precision": correct / len(answers) if answers else 0.0,
    }


def calibrate(rows: list[dict[str, object]]) -> dict[str, float | int] | None:
    margins = sorted({round(float(row["reranker_margin"]), 3) for row in rows})
    overlaps = sorted({round(float(row["token_overlap"]), 2) for row in rows})
    feasible = []
    for votes in (2, 3):
        for margin in margins:
            for overlap in overlaps:
                rule = {"votes": votes, "margin": margin, "overlap": overlap}
                result = metrics(rows, rule)
                if result["answered"] >= 10 and result["citation_precision"] >= 0.95:
                    feasible.append((int(result["answered"]), votes, margin, overlap))
    if not feasible:
        return None
    _, votes, margin, overlap = max(feasible)
    return {"votes": votes, "margin": margin, "overlap": overlap}


def calibrate_across_folds(
    rows: list[dict[str, object]], fold_count: int = 4
) -> dict[str, float | int] | None:
    margins = sorted({round(float(row["reranker_margin"]), 3) for row in rows})
    overlaps = sorted({round(float(row["token_overlap"]), 2) for row in rows})
    folds = [rows[index::fold_count] for index in range(fold_count)]
    feasible = []
    for votes in (2, 3):
        for margin in margins:
            for overlap in overlaps:
                rule = {"votes": votes, "margin": margin, "overlap": overlap}
                results = [metrics(fold, rule) for fold in folds]
                if (
                    min(int(result["answered"]) for result in results) >= 3
                    and min(float(result["citation_precision"]) for result in results) >= 0.95
                ):
                    feasible.append(
                        (
                            sum(int(result["answered"]) for result in results),
                            min(float(result["citation_precision"]) for result in results),
                            votes,
                            margin,
                            overlap,
                        )
                    )
    if not feasible:
        return None
    _, _, votes, margin, overlap = max(feasible)
    return {"votes": votes, "margin": margin, "overlap": overlap}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", type=Path, default=CASES)
    parser.add_argument("--reranker", default="BAAI/bge-reranker-base")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--frozen-votes", type=int)
    parser.add_argument("--frozen-margin", type=float)
    parser.add_argument("--frozen-overlap", type=float)
    parser.add_argument(
        "--output", type=Path, default=Path("reports/generated/deterministic_selector.json")
    )
    args = parser.parse_args()
    cases = [
        EvaluationCase.model_validate_json(line)
        for line in args.cases.read_text(encoding="utf-8").splitlines()
    ]
    existing = []
    if args.resume and args.output.exists():
        existing = list(json.loads(args.output.read_text(encoding="utf-8")).get("rows", []))
    rows = build_rows(
        cases,
        args.reranker,
        existing=existing,
        checkpoint_path=args.output,
    )
    frozen_values = (args.frozen_votes, args.frozen_margin, args.frozen_overlap)
    if any(value is not None for value in frozen_values) and not all(
        value is not None for value in frozen_values
    ):
        raise ValueError("all frozen rule parameters must be provided together")
    frozen_rule = (
        {
            "votes": args.frozen_votes,
            "margin": args.frozen_margin,
            "overlap": args.frozen_overlap,
        }
        if all(value is not None for value in frozen_values)
        else None
    )
    calibration = rows[::2]
    validation = rows[1::2]
    rule = None if frozen_rule else calibrate(calibration)
    robust_rule = None if frozen_rule else calibrate_across_folds(rows)
    report = {
        "status": "locked_evaluation" if frozen_rule else "development_experiment",
        "dataset": args.cases.as_posix(),
        "dataset_sha256": hashlib.sha256(
            args.cases.read_text(encoding="utf-8").replace("\r\n", "\n").encode()
        ).hexdigest(),
        "reranker": args.reranker,
        "split": (
            "single frozen-policy evaluation"
            if frozen_rule
            else "alternating calibration and validation cases"
        ),
        "frozen_rule": frozen_rule,
        "frozen_metrics": metrics(rows, frozen_rule) if frozen_rule else None,
        "rule": rule,
        "calibration": metrics(calibration, rule) if rule else None,
        "validation": metrics(validation, rule) if rule else None,
        "four_fold_rule": robust_rule,
        "four_fold_metrics": (
            [metrics(rows[index::4], robust_rule) for index in range(4)]
            if robust_rule
            else None
        ),
        "rows": rows,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "rows"}, indent=2))


if __name__ == "__main__":
    main()
