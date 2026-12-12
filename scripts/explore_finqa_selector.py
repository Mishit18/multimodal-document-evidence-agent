"""Search a small, label-free FinQA acceptance-policy family on development data."""

from __future__ import annotations

import argparse
import json
import re
from itertools import product
from pathlib import Path

OPERATION = re.compile(r"(?:^|,\s*)([a-z_]+)\(")


def program_features(row: dict[str, object]) -> tuple[int, frozenset[str]]:
    program = str(row.get("program") or "")
    matches = OPERATION.findall(program)
    return len(matches), frozenset(matches)


def accepts(row: dict[str, object], policy: dict[str, object]) -> bool:
    confidence = row.get("mean_token_log_probability")
    if (
        row.get("error") is not None
        or row.get("response_is_program_consistent") is not True
        or confidence is None
        or float(confidence) < float(policy["confidence_threshold"])
    ):
        return False
    steps, operations = program_features(row)
    if not 1 <= steps <= int(policy["max_steps"]):
        return False
    if int(row.get("generated_tokens") or 0) > int(policy["max_generated_tokens"]):
        return False
    if policy["exclude_compacted"] and row.get("context_compacted") is True:
        return False
    allowed = policy["allowed_operations"]
    return allowed == "all" or operations <= set(allowed)


def metrics(rows: list[dict[str, object]], policy: dict[str, object]) -> dict[str, object]:
    answered = [row for row in rows if accepts(row, policy)]
    correct = sum(bool(row["display_correct"]) for row in answered)
    return {
        "cases": len(rows),
        "answered": len(answered),
        "accuracy": correct / len(answered) if answered else 0.0,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source = json.loads(args.report.read_text(encoding="utf-8"))
    rows = list(source["rows"])
    thresholds = sorted({round(float(row["mean_token_log_probability"]), 4) for row in rows})
    operation_families: list[str | tuple[str, ...]] = [
        "all",
        ("add", "subtract", "multiply", "divide"),
        ("add", "subtract"),
        ("multiply", "divide"),
        ("add",),
        ("subtract",),
        ("multiply",),
        ("divide",),
    ]
    candidates = []
    folds = [rows[index::4] for index in range(4)]
    for threshold, max_steps, max_tokens, exclude_compacted, operations in product(
        thresholds,
        (1, 2, 3),
        (20, 25, 30, 35, 45, 64),
        (False, True),
        operation_families,
    ):
        policy = {
            "confidence_threshold": threshold,
            "max_steps": max_steps,
            "max_generated_tokens": max_tokens,
            "exclude_compacted": exclude_compacted,
            "allowed_operations": operations,
        }
        fold_metrics = [metrics(fold, policy) for fold in folds]
        if min(int(item["answered"]) for item in fold_metrics) < 3:
            continue
        if min(float(item["accuracy"]) for item in fold_metrics) < 0.9:
            continue
        overall = metrics(rows, policy)
        candidates.append({"policy": policy, "overall": overall, "folds": fold_metrics})
    candidates.sort(
        key=lambda item: (
            -int(item["overall"]["answered"]),
            -min(float(fold["accuracy"]) for fold in item["folds"]),
            -float(item["policy"]["confidence_threshold"]),
        )
    )
    report = {
        "schema_version": 1,
        "status": "development_experiment",
        "source_report": args.report.as_posix(),
        "policy_family": {
            "confidence_thresholds": len(thresholds),
            "max_steps": [1, 2, 3],
            "max_generated_tokens": [20, 25, 30, 35, 45, 64],
            "exclude_compacted": [False, True],
            "operation_families": operation_families,
            "minimum_answers_per_fold": 3,
            "minimum_accuracy_per_fold": 0.9,
        },
        "feasible_policies": len(candidates),
        "best": candidates[0] if candidates else None,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
