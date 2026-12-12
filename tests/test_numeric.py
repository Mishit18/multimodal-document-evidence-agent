from decimal import Decimal

import pytest

from evidencegraph.numeric import (
    evaluate_expression,
    evaluate_tatqa_program,
    execute_finqa_program,
    numerically_equal,
    parse_number,
)


def test_number_parsing_handles_financial_formats() -> None:
    assert parse_number("$1,250.5") == Decimal("1250.5")
    assert parse_number("(42)") == Decimal("-42")
    assert parse_number("12.5%") == Decimal("0.125")
    assert parse_number("const_m1") == Decimal("-1")


def test_safe_expression_supports_arithmetic_not_calls() -> None:
    assert evaluate_expression("(120-100)/100") == Decimal("0.2")
    assert evaluate_expression("[(166+178)/2] - [(57+44)/2]") == Decimal("121.5")
    with pytest.raises(ValueError, match="unsupported expression"):
        evaluate_expression("open('secret')")


def test_finqa_program_references_previous_steps() -> None:
    result = execute_finqa_program("subtract(120, 100), divide(#0, 100)")
    assert result == Decimal("0.2")


def test_numeric_comparison_respects_percent_scale() -> None:
    assert numerically_equal(Decimal("20"), "20", scale="percent")
    assert numerically_equal(Decimal("0.2"), "20", scale="percent")
    assert not numerically_equal(Decimal("30"), "20", scale="percent")


def test_tatqa_count_derivation_is_restricted() -> None:
    assert evaluate_tatqa_program("first##second##third", "count") == Decimal(3)


def test_program_rejects_unknown_operations() -> None:
    with pytest.raises(ValueError, match="unsupported operation"):
        execute_finqa_program("shell(1, 2)")
