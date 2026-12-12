from scripts.analyze_finqa_adapter import calibrate, calibrate_across_folds, metrics


def row(confidence: float, correct: bool) -> dict[str, object]:
    return {
        "error": None,
        "response_is_program_consistent": True,
        "mean_token_log_probability": confidence,
        "program_consistent_correct": correct,
    }


def test_confidence_calibration_finds_precision_first_threshold() -> None:
    rows = [
        *[row(-0.1, True) for _ in range(12)],
        *[row(-0.8, False) for _ in range(4)],
    ]
    threshold = calibrate(rows, minimum_answers=10)
    assert threshold is not None
    result = metrics(rows, threshold)
    assert result["answered"] == 12
    assert result["program_consistent_accuracy"] == 1.0


def test_four_fold_calibration_requires_every_fold_to_pass() -> None:
    folds = [
        [row(-0.1, True), row(-0.2, True), row(-0.3, True), row(-0.9, False)] for _ in range(4)
    ]
    rows = [folds[fold][item] for item in range(4) for fold in range(4)]
    threshold = calibrate_across_folds(rows, minimum_answers_per_fold=3)
    assert threshold is not None
    assert all(
        metrics(rows[index::4], threshold)["program_consistent_accuracy"] >= 0.9
        for index in range(4)
    )
