from scripts.combine_numeric_evaluation import minimum_answered, summarize


def test_numeric_summary_uses_accuracy_at_selective_coverage() -> None:
    rows = [
        {"disposition": "answered", "correct": True},
        {"disposition": "answered", "correct": False},
        {"disposition": "abstained", "correct": None},
        {"disposition": "abstained", "correct": None},
    ]
    result = summarize(rows)
    assert result == {
        "cases": 4,
        "answered": 2,
        "correct": 1,
        "coverage": 0.5,
        "numerical_accuracy": 0.5,
    }


def test_minimum_answer_count_scales_with_numeric_suite_size() -> None:
    assert minimum_answered(245) == 37
    assert minimum_answered(248) == 38
