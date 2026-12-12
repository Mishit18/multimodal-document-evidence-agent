from scripts.benchmark_retrieval import aggregate, metrics


def test_benchmark_metrics_and_aggregation() -> None:
    first = {**metrics(["a", "b"], {"a"}), "latency_ms": 2.0}
    second = {**metrics(["b", "a"], {"a"}), "latency_ms": 4.0}
    summary = aggregate([first, second])
    assert summary["precision_at_1"] == 0.5
    assert summary["recall_at_10"] == 1.0
    assert summary["mrr"] == 0.75
    assert summary["latency_ms"] == 3.0
