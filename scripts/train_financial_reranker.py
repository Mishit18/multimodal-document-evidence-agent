import argparse
import hashlib
import json
import random
import re
from pathlib import Path

import httpx
import torch
from sentence_transformers import CrossEncoder, InputExample
from torch.utils.data import DataLoader

FINQA_REVISION = "0f16e2867befa6840783e58be38c9efb9229d742"
FINQA_TRAIN_URL = (
    f"https://raw.githubusercontent.com/czyssrs/FinQA/{FINQA_REVISION}/dataset/train.json"
)
BASE_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"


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
) -> list[InputExample]:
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
            examples.append(InputExample(texts=[question, text], label=1.0))
        for _, text in negatives[:negatives_per_question]:
            examples.append(InputExample(texts=[question, text], label=0.0))
    rng.shuffle(examples)
    return examples


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-model", default=BASE_MODEL)
    parser.add_argument("--limit-records", type=int)
    parser.add_argument("--negatives-per-question", type=int, default=4)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--epochs", type=int, default=1)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--output", type=Path, default=Path("data/models/financial-reranker")
    )
    parser.add_argument(
        "--report", type=Path, default=Path("reports/generated/reranker_training.json")
    )
    args = parser.parse_args()
    random.seed(args.seed)
    torch.manual_seed(args.seed)
    response = httpx.get(FINQA_TRAIN_URL, timeout=120, follow_redirects=True)
    response.raise_for_status()
    raw = response.content
    records = response.json()
    if args.limit_records:
        records = records[: args.limit_records]
    examples = build_examples(
        records,
        negatives_per_question=args.negatives_per_question,
        seed=args.seed,
    )
    loader = DataLoader(examples, shuffle=True, batch_size=args.batch_size)
    model = CrossEncoder(args.base_model, num_labels=1, max_length=256)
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
    report = {
        "schema_version": 1,
        "status": "development_training_artifact",
        "base_model": args.base_model,
        "source": FINQA_TRAIN_URL,
        "source_revision": FINQA_REVISION,
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "records": len(records),
        "examples": len(examples),
        "positive_examples": sum(example.label == 1.0 for example in examples),
        "negative_examples": sum(example.label == 0.0 for example in examples),
        "negatives_per_question": args.negatives_per_question,
        "epochs": args.epochs,
        "batch_size": args.batch_size,
        "seed": args.seed,
        "device": str(model.model.device),
        "output": args.output.as_posix(),
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
