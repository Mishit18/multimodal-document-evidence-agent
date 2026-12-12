import argparse
import hashlib
import json
import random
import re
from dataclasses import dataclass
from pathlib import Path

import httpx

from scripts.build_locked_benchmarks import (
    TATQA_REVISION,
    TATQA_URL,
    relevant_table_units,
    table_units,
)

FINQA_REVISION = "0f16e2867befa6840783e58be38c9efb9229d742"
FINQA_TRAIN_URL = (
    f"https://raw.githubusercontent.com/czyssrs/FinQA/{FINQA_REVISION}/dataset/train.json"
)
BASE_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"
BASE_REVISION = "233902d25c440f23af6f7d6e94d2946bac0bee0a"
TATQA_TRAIN_URL = TATQA_URL.format(split="train")


@dataclass
class TrainingExample:
    texts: list[str]
    label: float


def token_set(value: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", value.casefold()))


def candidates(record: dict) -> list[tuple[str, str]]:
    texts = [*record["pre_text"], *record["post_text"]]
    rows = [" | ".join(map(str, row)) for row in record["table"]]
    return [
        *[(f"text_{index}", text) for index, text in enumerate(texts)],
        *[(f"table_{index}", row) for index, row in enumerate(rows)],
    ]


def build_examples(
    records: list[dict], *, negatives_per_question: int, seed: int
) -> list[TrainingExample]:
    rng = random.Random(seed)
    examples = []
    for record in records:
        question = str(record["qa"]["question"])
        gold_ids = set(record["qa"].get("gold_inds", {}))
        units = candidates(record)
        positives = [(unit_id, text) for unit_id, text in units if unit_id in gold_ids]
        if not positives:
            continue
        question_tokens = token_set(question)
        negatives = [(unit_id, text) for unit_id, text in units if unit_id not in gold_ids]
        rng.shuffle(negatives)
        negatives.sort(
            key=lambda unit: len(question_tokens & token_set(unit[1])), reverse=True
        )
        for _, text in positives:
            examples.append(TrainingExample(texts=[question, text], label=1.0))
        for _, text in negatives[:negatives_per_question]:
            examples.append(TrainingExample(texts=[question, text], label=0.0))
    rng.shuffle(examples)
    return examples


def build_tatqa_examples(
    records: list[dict], *, negatives_per_question: int, seed: int
) -> list[TrainingExample]:
    rng = random.Random(seed)
    examples = []
    for document_index, record in enumerate(records):
        prefix = f"tatqa:{document_index}"
        paragraphs = {
            paragraph["uid"]: (f"{prefix}:paragraph:{paragraph['uid']}", paragraph["text"])
            for paragraph in record["paragraphs"]
        }
        tables = table_units(prefix, record["table"]["table"])
        units = [*paragraphs.values(), *[(unit.unit_id, unit.content) for unit in tables]]
        for question in record["questions"]:
            gold_ids = {
                paragraphs[uid][0]
                for uid in question.get("rel_paragraphs", [])
                if uid in paragraphs
            }
            if question.get("answer_from") in {"table", "table-text"}:
                gold_ids.update(relevant_table_units(question, tables))
            positives = [(unit_id, text) for unit_id, text in units if unit_id in gold_ids]
            if not positives:
                continue
            question_text = str(question["question"])
            question_tokens = token_set(question_text)
            negatives = [(unit_id, text) for unit_id, text in units if unit_id not in gold_ids]
            rng.shuffle(negatives)
            negatives.sort(
                key=lambda unit: len(question_tokens & token_set(unit[1])), reverse=True
            )
            examples.extend(
                TrainingExample(texts=[question_text, text], label=1.0)
                for _, text in positives
            )
            examples.extend(
                TrainingExample(texts=[question_text, text], label=0.0)
                for _, text in negatives[:negatives_per_question]
            )
    rng.shuffle(examples)
    return examples


def main() -> None:
    import torch
    from sentence_transformers import CrossEncoder
    from torch.utils.data import DataLoader
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-model", default=BASE_MODEL)
    parser.add_argument("--limit-records", type=int)
    parser.add_argument("--negatives-per-question", type=int, default=4)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--epochs", type=int, default=1)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--datasets", nargs="+", choices=("finqa", "tatqa"), default=["finqa", "tatqa"]
    )
    parser.add_argument(
        "--output", type=Path, default=Path("data/models/financial-reranker")
    )
    parser.add_argument(
        "--report", type=Path, default=Path("reports/generated/reranker_training.json")
    )
    args = parser.parse_args()
    random.seed(args.seed)
    torch.manual_seed(args.seed)
    examples = []
    sources = []
    record_count = 0
    if "finqa" in args.datasets:
        response = httpx.get(FINQA_TRAIN_URL, timeout=120, follow_redirects=True)
        response.raise_for_status()
        records = response.json()
        if args.limit_records:
            records = records[: args.limit_records]
        examples.extend(
            build_examples(
                records,
                negatives_per_question=args.negatives_per_question,
                seed=args.seed,
            )
        )
        record_count += len(records)
        sources.append(
            {
                "dataset": "FinQA",
                "url": FINQA_TRAIN_URL,
                "revision": FINQA_REVISION,
                "sha256": hashlib.sha256(response.content).hexdigest(),
                "records": len(records),
            }
        )
    if "tatqa" in args.datasets:
        response = httpx.get(TATQA_TRAIN_URL, timeout=120, follow_redirects=True)
        response.raise_for_status()
        records = response.json()
        if args.limit_records:
            records = records[: args.limit_records]
        examples.extend(
            build_tatqa_examples(
                records,
                negatives_per_question=args.negatives_per_question,
                seed=args.seed + 1,
            )
        )
        record_count += len(records)
        sources.append(
            {
                "dataset": "TAT-QA",
                "url": TATQA_TRAIN_URL,
                "revision": TATQA_REVISION,
                "sha256": hashlib.sha256(response.content).hexdigest(),
                "records": len(records),
            }
        )
    random.Random(args.seed).shuffle(examples)
    loader = DataLoader(examples, shuffle=True, batch_size=args.batch_size)
    model = CrossEncoder(
        args.base_model,
        revision=BASE_REVISION if args.base_model == BASE_MODEL else None,
        num_labels=1,
        max_length=256,
    )
    warmup_steps = max(1, int(len(loader) * args.epochs * 0.1))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    model.fit(
        train_dataloader=loader,
        epochs=args.epochs,
        warmup_steps=warmup_steps,
        output_path=str(args.output),
        save_best_model=False,
        show_progress_bar=True,
    )
    model.save(str(args.output))
    weights_path = args.output / "model.safetensors"
    report = {
        "schema_version": 1,
        "status": "development_training_artifact",
        "base_model": args.base_model,
        "base_revision": BASE_REVISION if args.base_model == BASE_MODEL else None,
        "sources": sources,
        "records": record_count,
        "examples": len(examples),
        "positive_examples": sum(example.label == 1.0 for example in examples),
        "negative_examples": sum(example.label == 0.0 for example in examples),
        "negatives_per_question": args.negatives_per_question,
        "epochs": args.epochs,
        "batch_size": args.batch_size,
        "seed": args.seed,
        "device": str(model.model.device),
        "output": args.output.as_posix(),
        "weights_sha256": (
            hashlib.sha256(weights_path.read_bytes()).hexdigest()
            if weights_path.is_file()
            else None
        ),
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
