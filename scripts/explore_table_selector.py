"""Calibrate a label-free selector for deterministic table programs."""

from __future__ import annotations

import argparse
import itertools
import json
import re
from pathlib import Path

from evidencegraph.evaluation.cases import EvaluationCase

STOPWORDS = {"and", "amount", "for", "from", "in", "of", "the", "to", "what", "was"}
RULE_TYPES = ("average", "change", "percentage_change", "difference", "ratio")


def tokens(value: str) -> set[str]:
    return {
        token
        for token in re.findall(r"[a-z0-9]+", value.casefold())
        if len(token) > 1 and token not in STOPWORDS
    }


def rule_type(question: str) -> str:
    value = question.casefold()
    if "average" in value:
        return "average"
    if "percentage change" in value:
        return "percentage_change"
    if "difference between" in value:
        return "difference"
    if "ratio of" in value or "proportion of" in value:
        return "ratio"
    return "change"


def enrich(
    rows: list[dict[str, object]], cases: dict[str, EvaluationCase]
) -> list[dict[str, object]]:
    enriched = []
    for row in rows:
        if row["disposition"] != "answered":
            continue
        case = cases[str(row["case_id"])]
        candidates = {unit.unit_id: unit for unit in case.candidate_units}
        coverages = []
        for unit_id in row["cited_unit_ids"]:
            unit = candidates[str(unit_id)]
            label = unit.content.split("|", 1)[0]
            label_tokens = tokens(label)
            coverages.append(
                len(label_tokens & tokens(case.question)) / len(label_tokens)
                if label_tokens
                else 0.0
            )
        enriched.append(
            {
                **row,
                "rule_type": rule_type(case.question),
                "minimum_label_coverage": min(coverages, default=0.0),
                "question_years": len(set(re.findall(r"\b(?:19|20)\d{2}\b", case.question))),
            }
        )
    return enriched


def accepts(row: dict[str, object], policy: dict[str, object]) -> bool:
    if row["rule_type"] not in policy["allowed_rule_types"]:
        return False
    if float(row["minimum_label_coverage"]) < float(policy["minimum_label_coverage"]):
        return False
    if policy["average_requires_explicit_years"] and row["rule_type"] == "average":
        return int(row["question_years"]) >= 1
    return True


def metrics(rows: list[dict[str, object]], policy: dict[str, object]) -> dict[str, object]:
    answered = [row for row in rows if accepts(row, policy)]
    correct = sum(bool(row["correct"]) for row in answered)
    return {
        "cases": len(rows),
        "answered": len(answered),
        "accuracy": correct / len(answered) if answered else 0.0,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    cases = {
        case.case_id: case
        for case in (
            EvaluationCase.model_validate_json(line)
            for line in args.cases.read_text(encoding="utf-8").splitlines()
        )
    }
    source = json.loads(args.report.read_text(encoding="utf-8"))
    rows = enrich(list(source["rows"]), cases)
    folds = [rows[index::4] for index in range(4)]
    candidates = []
    diagnostics = []
    type_sets = [
        combination
        for length in range(1, len(RULE_TYPES) + 1)
        for combination in itertools.combinations(RULE_TYPES, length)
    ]
    for allowed, coverage, average_years in itertools.product(
        type_sets,
        (0.0, 0.25, 0.5, 0.75, 1.0),
        (False, True),
    ):
        policy = {
            "allowed_rule_types": allowed,
            "minimum_label_coverage": coverage,
            "average_requires_explicit_years": average_years,
        }
        fold_metrics = [metrics(fold, policy) for fold in folds]
        if min(int(result["answered"]) for result in fold_metrics) >= 3:
            diagnostics.append(
                {"policy": policy, "overall": metrics(rows, policy), "folds": fold_metrics}
            )
        if min(int(result["answered"]) for result in fold_metrics) < 5:
            continue
        if min(float(result["accuracy"]) for result in fold_metrics) < 0.9:
            continue
        candidates.append(
            {"policy": policy, "overall": metrics(rows, policy), "folds": fold_metrics}
        )
    candidates.sort(
        key=lambda item: (
            -int(item["overall"]["answered"]),
            -min(float(fold["accuracy"]) for fold in item["folds"]),
        )
    )
    diagnostics.sort(
        key=lambda item: (
            -min(float(fold["accuracy"]) for fold in item["folds"]),
            -int(item["overall"]["answered"]),
        )
    )
    by_rule = {
        kind: metrics(
            rows,
            {
                "allowed_rule_types": (kind,),
                "minimum_label_coverage": 0.0,
                "average_requires_explicit_years": False,
            },
        )
        for kind in RULE_TYPES
    }
    report = {
        "schema_version": 1,
        "status": "development_experiment",
        "cases": args.cases.as_posix(),
        "source_report": args.report.as_posix(),
        "answered_rows": len(rows),
        "by_rule": by_rule,
        "feasible_policies": len(candidates),
        "best": candidates[0] if candidates else None,
        "top_diagnostics": diagnostics[:10],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
