import argparse
import json
from pathlib import Path


def accepted(row: dict[str, object], threshold: float) -> bool:
    confidence = row.get("mean_token_log_probability")
    return (
        row.get("error") is None
        and row.get("response_is_program_consistent") is True
        and confidence is not None
        and float(confidence) >= threshold
    )


def metrics(rows: list[dict[str, object]], threshold: float) -> dict[str, object]:
    answers = [row for row in rows if accepted(row, threshold)]
    # FinQA's canonical answer can be rendered as a percentage even when the
    # generated program returns the equivalent ratio (for example, 24.69%
    # versus 0.2469).  ``display_correct`` applies that official answer
    # normalization.  Program/answer self-consistency remains an independent
    # prerequisite in ``accepted`` and must not be confused with correctness.
    correct = sum(bool(row["display_correct"]) for row in answers)
    return {
        "cases": len(rows),
        "answered": len(answers),
        "coverage": len(answers) / len(rows) if rows else 0.0,
        "numerical_accuracy": correct / len(answers) if answers else 0.0,
    }


def calibrate(
    rows: list[dict[str, object]],
    *,
    target: float = 0.9,
    minimum_answers: int = 10,
) -> float | None:
    thresholds = sorted(
        {
            round(float(row["mean_token_log_probability"]), 4)
            for row in rows
            if row.get("mean_token_log_probability") is not None
        }
    )
    feasible = []
    for threshold in thresholds:
        result = metrics(rows, threshold)
        if (
            int(result["answered"]) >= minimum_answers
            and float(result["numerical_accuracy"]) >= target
        ):
            feasible.append((int(result["answered"]), threshold))
    return max(feasible)[1] if feasible else None


def calibrate_across_folds(
    rows: list[dict[str, object]],
    *,
    fold_count: int = 4,
    target: float = 0.9,
    minimum_answers_per_fold: int = 3,
) -> float | None:
    thresholds = sorted(
        {
            round(float(row["mean_token_log_probability"]), 4)
            for row in rows
            if row.get("mean_token_log_probability") is not None
        }
    )
    folds = [rows[index::fold_count] for index in range(fold_count)]
    feasible = []
    for threshold in thresholds:
        results = [metrics(fold, threshold) for fold in folds]
        if (
            min(int(result["answered"]) for result in results) >= minimum_answers_per_fold
            and min(float(result["numerical_accuracy"]) for result in results) >= target
        ):
            feasible.append((sum(int(result["answered"]) for result in results), threshold))
    return max(feasible)[1] if feasible else None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--report", type=Path, default=Path("reports/generated/finqa_adapter_dev160.json")
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("reports/generated/finqa_adapter_confidence.json"),
    )
    args = parser.parse_args()
    source = json.loads(args.report.read_text(encoding="utf-8"))
    if source.get("status") != "development_experiment":
        raise ValueError("confidence calibration requires a completed development report")
    rows = list(source["rows"])
    calibration = rows[::2]
    validation = rows[1::2]
    threshold = calibrate(calibration)
    robust_threshold = calibrate_across_folds(rows)
    report = {
        "schema_version": 1,
        "status": "development_experiment",
        "source_report": args.report.as_posix(),
        "source_dataset": source["dataset"],
        "source_dataset_sha256": source["dataset_sha256"],
        "model": source["adapter_model"],
        "adapter_revision": source["adapter_revision"],
        "confidence_signal": "mean generated-token log probability",
        "acceptance_policy": (
            "valid execution, program/answer self-consistency, and confidence at least threshold"
        ),
        "target_accuracy": 0.9,
        "threshold": threshold,
        "calibration": metrics(calibration, threshold) if threshold is not None else None,
        "validation": metrics(validation, threshold) if threshold is not None else None,
        "four_fold_threshold": robust_threshold,
        "four_fold_metrics": (
            [metrics(rows[index::4], robust_threshold) for index in range(4)]
            if robust_threshold is not None
            else None
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
