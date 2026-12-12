from scripts.benchmark_evidence_abstention import choose_threshold, summarize


def test_threshold_is_selected_only_when_precision_target_is_met() -> None:
    rows = [
        {"score": 0.9, "correct": True},
        {"score": 0.8, "correct": True},
        {"score": 0.7, "correct": False},
    ] * 5
    threshold = choose_threshold(rows, target=0.9)
    summary = summarize(rows, threshold)
    assert threshold == 0.8
    assert summary["precision"] == 1.0
    assert summary["coverage"] == 2 / 3
