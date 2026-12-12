from decimal import Decimal

import pytest

from evidencegraph.calculator import CalculationRequest, Operation, calculate


def test_percent_change_is_deterministic() -> None:
    result = calculate(
        CalculationRequest(
            operation=Operation.PERCENT_CHANGE,
            values=[Decimal("45.3"), Decimal("40.3")],
            input_unit="billion",
        )
    )
    assert result.unit == "percent"
    assert result.result.quantize(Decimal("0.01")) == Decimal("12.41")


def test_unit_conversion() -> None:
    result = calculate(
        CalculationRequest(
            operation=Operation.ADD,
            values=[Decimal("2"), Decimal("3")],
            input_unit="million",
            output_unit="billion",
        )
    )
    assert result.result == Decimal("0.005")


def test_divide_by_zero_fails_closed() -> None:
    with pytest.raises(ValueError, match="invalid arithmetic"):
        calculate(CalculationRequest(operation=Operation.DIVIDE, values=[1, 0]))
