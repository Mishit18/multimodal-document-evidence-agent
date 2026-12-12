from scripts.train_financial_reranker import build_examples, build_tatqa_examples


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


def test_tatqa_training_examples_include_paragraph_and_table_evidence() -> None:
    record = {
        "paragraphs": [
            {"uid": "p1", "order": 1, "text": "Revenue increased."},
            {"uid": "p2", "order": 2, "text": "Unrelated disclosure."},
        ],
        "table": {"table": [["metric", "2024", "2023"], ["revenue", "120", "100"]]},
        "questions": [
            {
                "uid": "q1",
                "question": "What was the change in revenue?",
                "answer": "20",
                "derivation": "120-100",
                "answer_from": "table-text",
                "rel_paragraphs": ["p1"],
            }
        ],
    }

    examples = build_tatqa_examples([record], negatives_per_question=1, seed=42)

    assert sum(example.label == 1.0 for example in examples) == 2
    assert sum(example.label == 0.0 for example in examples) == 1
    assert all(example.texts[0] == "What was the change in revenue?" for example in examples)
