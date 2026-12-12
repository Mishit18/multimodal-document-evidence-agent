from scripts.train_financial_reranker import build_examples


def test_training_examples_use_gold_ids_and_hard_negatives() -> None:
    record = {
        "pre_text": ["Revenue was 10.", "Unrelated sentence."],
        "post_text": [],
        "table": [["metric", "value"], ["revenue", "10"]],
        "qa": {
            "question": "What was revenue?",
            "gold_inds": {"text_0": "Revenue was 10."},
        },
    }

    examples = build_examples([record], negatives_per_question=1, seed=42)

    assert sum(example.label == 1.0 for example in examples) == 1
    assert sum(example.label == 0.0 for example in examples) == 1
    assert all(example.texts[0] == "What was revenue?" for example in examples)
