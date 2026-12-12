from scripts.benchmark_table_planner import summarize


def test_table_planner_summary_counts_abstention_and_precision() -> None:
    rows = [
        {
            "disposition": "answered",
            "correct": True,
            "citation_correct": True,
        },
        {
            "disposition": "answered",
            "correct": False,
            "citation_correct": True,
        },
        {"disposition": "abstained"},
    ]
    result = summarize(rows)
    assert result == {
        "cases": 3,
        "answered": 2,
        "correct": 1,
        "coverage": 2 / 3,
        "accuracy": 0.5,
        "citation_precision": 1.0,
    }
