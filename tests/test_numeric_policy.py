from evidencegraph.numeric_policy import (
    FROZEN_ADAPTER_POLICY,
    accept_generated_program,
    generated_program_steps,
)


def valid_row() -> dict[str, object]:
    return {
        "error": None,
        "response_is_program_consistent": True,
        "mean_token_log_probability": -0.0083,
        "program": "divide(60, 243)",
        "generated_tokens": 25,
    }


def test_frozen_adapter_policy_accepts_only_single_step_confident_rows() -> None:
    assert accept_generated_program(valid_row())
    assert FROZEN_ADAPTER_POLICY.confidence_threshold == -0.0083

    for key, value in (
        ("error", "invalid"),
        ("response_is_program_consistent", False),
        ("mean_token_log_probability", -0.0084),
        ("generated_tokens", 26),
        ("program", "subtract(2, 1), divide(#0, 2)"),
    ):
        row = valid_row()
        row[key] = value
        assert not accept_generated_program(row)


def test_program_step_count_handles_supported_dsl() -> None:
    assert generated_program_steps("divide(60, 243)") == 1
    assert generated_program_steps("subtract(2, 1), divide(#0, 2)") == 2
    assert generated_program_steps(None) == 0
