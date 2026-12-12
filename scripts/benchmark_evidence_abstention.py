import json
from datetime import UTC, datetime
from pathlib import Path

from evidencegraph.contracts import ContentType, SourceIdentity
from evidencegraph.evaluation.cases import EvaluationCase
from evidencegraph.parsing.models import ParsedUnit
from evidencegraph.retrieval.dense import DenseIndex, SentenceTransformerEmbedder

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "evaluation" / "locked_financial_qa_320_v2.jsonl"
OUTPUT = ROOT / "reports" / "evidence_abstention_benchmark.json"
MODEL = "sentence-transformers/all-MiniLM-L6-v2"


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


def choose_threshold(rows: list[dict[str, float | bool]], target: float = 0.95) -> float | None:
    candidates = sorted({float(row["score"]) for row in rows})
    feasible = []
    for threshold in candidates:
        answered = [row for row in rows if float(row["score"]) >= threshold]
        if len(answered) < 10:
            continue
        precision = sum(bool(row["correct"]) for row in answered) / len(answered)
        if precision >= target:
            feasible.append((len(answered), threshold))
    if not feasible:
        return None
    return max(feasible)[1]


def summarize(
    rows: list[dict[str, float | bool]], threshold: float | None
) -> dict[str, float | int]:
    answered = [row for row in rows if threshold is not None and float(row["score"]) >= threshold]
    return {
        "cases": len(rows),
        "answered": len(answered),
        "coverage": len(answered) / len(rows),
        "precision": (
            sum(bool(row["correct"]) for row in answered) / len(answered) if answered else 0.0
        ),
    }


def best_operating_point(
    rows: list[dict[str, float | bool]], minimum_answers: int = 10
) -> dict[str, float | int]:
    ordered = sorted(rows, key=lambda row: float(row["score"]), reverse=True)
    candidates = []
    for count in range(minimum_answers, len(ordered) + 1):
        selected = ordered[:count]
        precision = sum(bool(row["correct"]) for row in selected) / count
        candidates.append((precision, -count, float(selected[-1]["score"])))
    precision, negative_count, threshold = max(candidates)
    return {"precision": precision, "answered": -negative_count, "threshold": threshold}


def main() -> None:
    cases = [
        EvaluationCase.model_validate_json(line)
        for line in CASES.read_text(encoding="utf-8").splitlines()
    ]
    embedder = SentenceTransformerEmbedder(MODEL)
    rows = []
    for case in cases:
        result = DenseIndex(parsed_units(case), embedder).search(case.question, limit=1)[0]
        rows.append(
            {
                "case_id": case.case_id,
                "source": case.source_dataset,
                "score": result.score,
                "correct": result.unit.unit_id in set(case.relevant_unit_ids),
            }
        )
    calibration = rows[::2]
    evaluation = rows[1::2]
    threshold = choose_threshold(calibration)
    best_calibration = best_operating_point(calibration)
    transfer = summarize(evaluation, float(best_calibration["threshold"]))
    report = {
        "schema_version": 1,
        "model": MODEL,
        "split": "alternating cases; threshold selected on even-index calibration only",
        "target_precision": 0.95,
        "selected_threshold": threshold,
        "calibration": summarize(calibration, threshold),
        "evaluation": summarize(evaluation, threshold),
        "accepted": summarize(evaluation, threshold)["precision"] >= 0.95,
        "best_calibration_operating_point": best_calibration,
        "best_point_held_out_transfer": transfer,
        "rows": rows,
    }
    OUTPUT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "rows"}, indent=2))


if __name__ == "__main__":
    main()
