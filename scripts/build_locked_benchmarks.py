import argparse
import re
from pathlib import Path
from typing import Any

import httpx

from evidencegraph.evaluation.cases import CandidateUnit, EvaluationCase

FINQA_REVISION = "0f16e2867befa6840783e58be38c9efb9229d742"
TATQA_REVISION = "870accc41953dcde885aabeb963d94aabdc0fbc3"
FINQA_URL = (
    f"https://raw.githubusercontent.com/czyssrs/FinQA/{FINQA_REVISION}/dataset/{{split}}.json"
)
TATQA_URL = (
    "https://raw.githubusercontent.com/NExTplusplus/TAT-QA/"
    f"{TATQA_REVISION}/dataset_raw/tatqa_dataset_{{split}}.json"
)


def normalized(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def table_units(prefix: str, table: list[list[str]]) -> list[CandidateUnit]:
    return [
        CandidateUnit(
            unit_id=f"{prefix}:table:{index}",
            content_type="table",
            content=" | ".join(map(str, row)),
            metadata={"row_index": index},
        )
        for index, row in enumerate(table)
    ]


def relevant_table_units(question: dict[str, Any], tables: list[CandidateUnit]) -> list[str]:
    evidence_text = " ".join(
        [
            question.get("derivation", ""),
            str(question.get("answer", "")),
        ]
    )
    evidence_numbers = set(re.findall(r"-?\d+(?:\.\d+)?", evidence_text.replace(",", "")))
    question_terms = {
        term for term in re.findall(r"[a-z0-9]+", question["question"].lower()) if len(term) >= 3
    }
    scored: list[tuple[int, str]] = []
    for unit in tables:
        content = unit.content.lower().replace(",", "")
        numeric_matches = sum(number in content for number in evidence_numbers)
        lexical_matches = len(question_terms & set(re.findall(r"[a-z0-9]+", content)))
        scored.append((numeric_matches * 10 + lexical_matches, unit.unit_id))
    best = max((score for score, _ in scored), default=0)
    return [unit_id for score, unit_id in scored if score == best and score > 0]


def finqa_cases(
    records: list[dict[str, Any]],
    limit: int,
    selected_case_ids: set[str] | None = None,
    split: str = "dev",
) -> list[EvaluationCase]:
    cases = []
    for document_index, record in enumerate(records):
        case_id = f"finqa-{split}-{document_index:04d}"
        if selected_case_ids is not None and case_id not in selected_case_ids:
            continue
        prefix = f"finqa:{document_index}"
        candidates = [
            CandidateUnit(
                unit_id=f"{prefix}:text:{index}",
                content_type="text",
                content=text,
            )
            for index, text in enumerate([*record["pre_text"], *record["post_text"]])
            if normalized(text) not in {"", "."}
        ]
        candidates.extend(table_units(prefix, record["table"]))
        relevant = [f"{prefix}:table:{index}" for index in record["qa"].get("ann_table_rows", [])]
        relevant.extend(f"{prefix}:text:{index}" for index in record["qa"].get("ann_text_rows", []))
        candidate_ids = {unit.unit_id for unit in candidates}
        for gold_key in record["qa"].get("gold_inds", {}):
            match = re.fullmatch(r"(text|table)_(\d+)", gold_key)
            if match:
                relevant.append(f"{prefix}:{match.group(1)}:{match.group(2)}")
        relevant = [unit_id for unit_id in relevant if unit_id in candidate_ids]
        if not relevant:
            gold_values = [
                normalized(value) for value in record["qa"].get("gold_inds", {}).values()
            ]
            relevant = [
                unit.unit_id
                for unit in candidates
                if any(
                    gold in normalized(unit.content) or normalized(unit.content) in gold
                    for gold in gold_values
                )
            ]
        if not relevant:
            continue
        case = EvaluationCase(
            case_id=case_id,
            source_dataset="FinQA",
            source_revision=FINQA_REVISION,
            task_type="financial_numerical_reasoning",
            question=record["qa"]["question"],
            candidate_units=candidates,
            relevant_unit_ids=sorted(set(relevant)),
            expected_answer=str(record["qa"].get("exe_ans", record["qa"]["answer"])),
            expected_program=record["qa"].get("program"),
            metadata={"display_answer": record["qa"]["answer"]},
        )
        case.validate_gold()
        cases.append(case)
        if len(cases) == limit:
            break
    return cases


def tatqa_cases(
    records: list[dict[str, Any]],
    limit: int,
    selected_case_ids: set[str] | None = None,
    split: str = "dev",
) -> list[EvaluationCase]:
    cases = []
    for document_index, record in enumerate(records):
        prefix = f"tatqa:{document_index}"
        paragraphs = {
            paragraph["uid"]: CandidateUnit(
                unit_id=f"{prefix}:paragraph:{paragraph['uid']}",
                content_type="text",
                content=paragraph["text"],
                metadata={"order": paragraph["order"]},
            )
            for paragraph in record["paragraphs"]
        }
        tables = table_units(prefix, record["table"]["table"])
        candidates = [*paragraphs.values(), *tables]
        for question in record["questions"]:
            case_id = f"tatqa-{split}-{question['uid']}"
            if selected_case_ids is not None and case_id not in selected_case_ids:
                continue
            relevant = [
                paragraphs[uid].unit_id
                for uid in question.get("rel_paragraphs", [])
                if uid in paragraphs
            ]
            if question.get("answer_from") in {"table", "table-text"}:
                relevant.extend(relevant_table_units(question, tables))
            if not relevant:
                continue
            case = EvaluationCase(
                case_id=case_id,
                source_dataset="TAT-QA",
                source_revision=TATQA_REVISION,
                task_type="hybrid_table_text_reasoning",
                question=question["question"],
                candidate_units=candidates,
                relevant_unit_ids=sorted(set(relevant)),
                expected_answer=str(question["answer"]),
                expected_program=question.get("derivation"),
                metadata={
                    "answer_type": question.get("answer_type"),
                    "answer_from": question.get("answer_from"),
                    "scale": question.get("scale"),
                },
            )
            case.validate_gold()
            cases.append(case)
            if len(cases) == limit:
                return cases
    return cases


def fetch_json(url: str) -> Any:
    response = httpx.get(url, timeout=60, follow_redirects=True)
    response.raise_for_status()
    return response.json()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--per-dataset", type=int, default=160)
    parser.add_argument("--offset-per-dataset", type=int, default=0)
    parser.add_argument("--split", choices=("train", "dev", "test"), default="dev")
    parser.add_argument("--ignore-base-lock", action="store_true")
    parser.add_argument("--exclude-lock", type=Path, action="append", default=[])
    parser.add_argument(
        "--output", type=Path, default=Path("evaluation/locked_financial_qa_320_v2.jsonl")
    )
    parser.add_argument(
        "--base-lock", type=Path, default=Path("evaluation/locked_financial_qa_320.jsonl")
    )
    args = parser.parse_args()
    selected: set[str] | None = None
    if args.base_lock.exists() and not args.ignore_base_lock:
        selected = {
            EvaluationCase.model_validate_json(line).case_id
            for line in args.base_lock.read_text(encoding="utf-8").splitlines()
        }
    excluded = {
        EvaluationCase.model_validate_json(line).case_id
        for path in args.exclude_lock
        for line in path.read_text(encoding="utf-8").splitlines()
    }
    extra = len(excluded)
    finqa_all = finqa_cases(
            fetch_json(FINQA_URL.format(split=args.split)),
            args.per_dataset + args.offset_per_dataset + extra,
            selected,
            args.split,
        )
    finqa = [
        case
        for case in finqa_all[args.offset_per_dataset :]
        if case.case_id not in excluded
    ][: args.per_dataset]
    tatqa_all = tatqa_cases(
            fetch_json(
                TATQA_URL.format(split="test_gold" if args.split == "test" else args.split)
            ),
            args.per_dataset + args.offset_per_dataset + extra,
            selected,
            args.split,
        )
    tatqa = [
        case
        for case in tatqa_all[args.offset_per_dataset :]
        if case.case_id not in excluded
    ][: args.per_dataset]
    cases = [*finqa, *tatqa]
    expected = args.per_dataset * 2
    if len(cases) != expected:
        raise RuntimeError(f"expected {expected} cases, built {len(cases)}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    payload = "\n".join(case.model_dump_json() for case in cases) + "\n"
    args.output.write_text(payload, encoding="utf-8")
    print(f"wrote {len(cases)} locked cases to {args.output}")


if __name__ == "__main__":
    main()
