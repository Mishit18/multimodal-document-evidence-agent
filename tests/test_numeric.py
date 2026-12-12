from decimal import Decimal

import pytest

from evidencegraph.numeric import (
    display_numerically_equal,
    evaluate_expression,
    evaluate_tatqa_program,
    execute_finqa_program,
    finqa_program_to_expression,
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


def test_finqa_program_compiles_to_restricted_expression() -> None:
    expression = finqa_program_to_expression("divide(60, 243), multiply(#0, const_100)")
    assert expression == "((60 / 243) * 100)"
    assert evaluate_expression(expression) == execute_finqa_program(
        "divide(60, 243), multiply(#0, const_100)"
    )


def test_numeric_comparison_respects_percent_scale() -> None:
    assert numerically_equal(Decimal("20"), "20", scale="percent")
    assert numerically_equal(Decimal("0.2"), "20", scale="percent")
    assert not numerically_equal(Decimal("30"), "20", scale="percent")


def test_display_comparison_accepts_percent_points_or_ratio() -> None:
    assert display_numerically_equal(Decimal("33.333"), "33.3%")
    assert display_numerically_equal(Decimal("0.33333"), "33.3%")
    assert display_numerically_equal(Decimal("21.65"), "22%")
    assert not display_numerically_equal(Decimal("20"), "33.3%")


def test_tatqa_count_derivation_is_restricted() -> None:
    assert evaluate_tatqa_program("first##second##third", "count") == Decimal(3)


def test_program_rejects_unknown_operations() -> None:
    with pytest.raises(ValueError, match="unsupported operation"):
        execute_finqa_program("shell(1, 2)")


def test_finqa_program_supports_fractional_exponents() -> None:
    result = execute_finqa_program(
        "subtract(208.14, 100), divide(#0, 100), divide(const_1, const_5), "
        "exp(#1, #2), subtract(#3, const_1)"
    )
    assert abs(result - Decimal("0.01577")) < Decimal("0.00001")


def test_boolean_results_accept_financial_yes_no_labels() -> None:
    assert numerically_equal(True, "yes")
    assert numerically_equal(False, "no")
    assert display_numerically_equal(True, "YES")
    assert display_numerically_equal(False, "false")
    assert not numerically_equal(True, "no")


def test_finqa_program_supports_deterministic_table_aggregates() -> None:
    rows = ["net change for the year | 3,000 | 3,200 | 3,693"]
    assert execute_finqa_program(
        "table_sum(net change for the year, none)", table_rows=rows
    ) == Decimal("9893")
    assert execute_finqa_program(
        "table_average(net change for the year, none)", table_rows=rows
    ) == Decimal("3297.666666666666666666666667")
    assert execute_finqa_program(
        "table_max(net change for the year, none)", table_rows=rows
    ) == Decimal("3693")
    assert execute_finqa_program(
        "table_min(net change for the year, none)", table_rows=rows
    ) == Decimal("3000")
