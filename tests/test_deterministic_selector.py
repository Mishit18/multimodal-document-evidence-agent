import json

from scripts.benchmark_deterministic_selector import metrics, write_checkpoint


def test_deterministic_selector_rule_requires_every_condition() -> None:
    rule = {"votes": 3, "margin": 0.2, "overlap": 0.5}
    rows = [
        {
            "case_id": "accepted",
            "correct": True,
            "votes": 3,
            "reranker_margin": 0.3,
            "token_overlap": 0.6,
        },
        {
            "case_id": "rejected",
            "correct": False,
            "votes": 2,
            "reranker_margin": 0.3,
            "token_overlap": 0.6,
        },
    ]

    result = metrics(rows, rule)

    assert result["answered"] == 1
    assert result["citation_precision"] == 1.0


def test_frozen_financial_reranker_policy_is_exact() -> None:
    rule = {"votes": 2, "margin": 0.68, "overlap": 0.62}
    rows = [
        {"votes": 2, "reranker_margin": 0.68, "token_overlap": 0.62, "correct": True},
        {"votes": 1, "reranker_margin": 0.99, "token_overlap": 0.99, "correct": True},
        {"votes": 3, "reranker_margin": 0.679, "token_overlap": 0.99, "correct": True},
        {"votes": 3, "reranker_margin": 0.99, "token_overlap": 0.619, "correct": True},
    ]

    result = metrics(rows, rule)

    assert result["answered"] == 1
    assert result["citation_precision"] == 1.0


def test_deterministic_selector_checkpoint_is_atomic(tmp_path) -> None:
    output = tmp_path / "selector.json"
    rows = [{"case_id": "one"}]

    write_checkpoint(output, rows)

    assert json.loads(output.read_text(encoding="utf-8"))["rows"] == rows
    assert not output.with_suffix(".json.tmp").exists()
