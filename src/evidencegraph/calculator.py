from decimal import Decimal, DivisionByZero, InvalidOperation
from enum import StrEnum

from pydantic import BaseModel, Field, model_validator


class Operation(StrEnum):
    ADD = "add"
    SUBTRACT = "subtract"
    MULTIPLY = "multiply"
    DIVIDE = "divide"
    PERCENT_CHANGE = "percent_change"
    RATIO = "ratio"


class CalculationRequest(BaseModel):
    operation: Operation
    values: list[Decimal] = Field(min_length=2, max_length=100)
    input_unit: str = "absolute"
    output_unit: str = "absolute"

    @model_validator(mode="after")
    def validate_arity(self) -> "CalculationRequest":
        if (
            self.operation
            in {Operation.SUBTRACT, Operation.DIVIDE, Operation.PERCENT_CHANGE, Operation.RATIO}
            and len(self.values) != 2
        ):
            raise ValueError(f"{self.operation} requires exactly two values")
        return self


class CalculationResult(BaseModel):
    operation: Operation
    inputs: list[Decimal]
    result: Decimal
    unit: str
    expression: str


_SCALE = {
    "absolute": Decimal(1),
    "thousand": Decimal(1_000),
    "million": Decimal(1_000_000),
    "billion": Decimal(1_000_000_000),
    "percent": Decimal("0.01"),
}


def calculate(request: CalculationRequest) -> CalculationResult:
    if request.input_unit not in _SCALE or request.output_unit not in _SCALE:
        raise ValueError("unsupported unit")
    values = [value * _SCALE[request.input_unit] for value in request.values]
    try:
        if request.operation == Operation.ADD:
            raw = sum(values, Decimal(0))
            expression = " + ".join(map(str, values))
        elif request.operation == Operation.SUBTRACT:
            raw = values[0] - values[1]
            expression = f"{values[0]} - {values[1]}"
        elif request.operation == Operation.MULTIPLY:
            raw = Decimal(1)
            for value in values:
                raw *= value
            expression = " * ".join(map(str, values))
        elif request.operation in {Operation.DIVIDE, Operation.RATIO}:
            raw = values[0] / values[1]
            expression = f"{values[0]} / {values[1]}"
        else:
            raw = ((values[0] - values[1]) / values[1]) * Decimal(100)
            expression = f"(({values[0]} - {values[1]}) / {values[1]}) * 100"
            return CalculationResult(
                operation=request.operation,
                inputs=request.values,
                result=raw,
                unit="percent",
                expression=expression,
            )
    except (DivisionByZero, InvalidOperation) as exc:
        raise ValueError("invalid arithmetic operation") from exc
    return CalculationResult(
        operation=request.operation,
        inputs=request.values,
        result=raw / _SCALE[request.output_unit],
        unit=request.output_unit,
        expression=expression,
    )
