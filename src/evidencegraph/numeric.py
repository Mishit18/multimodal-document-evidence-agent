import ast
import operator
import re
from decimal import Decimal, InvalidOperation

_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
}
_FINQA_STEP = re.compile(r"([a-z_]+)\(([^,]+),\s*([^\)]+)\)")
_TRUE_TEXT = {"1", "true", "yes"}
_FALSE_TEXT = {"0", "false", "no"}


def _boolean_equal(predicted: bool, expected: object) -> bool:
    normalized = str(expected).strip().casefold()
    return normalized in (_TRUE_TEXT if predicted else _FALSE_TEXT)


def parse_number(value: str | int | float | Decimal) -> Decimal:
    if isinstance(value, Decimal):
        return value
    text = str(value).strip().replace(",", "").replace("$", "")
    negative = text.startswith("(") and text.endswith(")")
    text = text.strip("()")
    percent = text.endswith("%")
    text = text.removesuffix("%").strip()
    if text.startswith("const_m"):
        text = "-" + text.removeprefix("const_m")
    elif text.startswith("const_"):
        text = text.removeprefix("const_")
    try:
        result = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(f"not a numeric value: {value}") from exc
    if negative:
        result = -result
    if percent:
        result /= Decimal(100)
    return result


def _evaluate_node(node: ast.AST) -> Decimal | bool:
    if isinstance(node, ast.Expression):
        return _evaluate_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return Decimal(str(node.value))
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        value = _evaluate_node(node.operand)
        if isinstance(value, bool):
            raise ValueError("boolean unary operands are not supported")
        return -value if isinstance(node.op, ast.USub) else value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPERATORS:
        left = _evaluate_node(node.left)
        right = _evaluate_node(node.right)
        if isinstance(left, bool) or isinstance(right, bool):
            raise ValueError("boolean arithmetic is not supported")
        return _OPERATORS[type(node.op)](left, right)
    if isinstance(node, ast.Compare) and len(node.ops) == 1 and len(node.comparators) == 1:
        left = _evaluate_node(node.left)
        right = _evaluate_node(node.comparators[0])
        if isinstance(node.ops[0], ast.Gt):
            return left > right
        if isinstance(node.ops[0], ast.Lt):
            return left < right
    raise ValueError(f"unsupported expression node: {type(node).__name__}")


def evaluate_expression(expression: str) -> Decimal | bool:
    cleaned = (
        expression.replace(",", "")
        .replace("$", "")
        .replace("%", "/100")
        .replace("−", "-")
        .replace("[", "(")
        .replace("]", ")")
        .strip()
    )
    try:
        tree = ast.parse(cleaned, mode="eval")
    except SyntaxError as exc:
        raise ValueError("invalid arithmetic expression") from exc
    return _evaluate_node(tree)


def evaluate_tatqa_program(program: str, answer_type: str) -> Decimal | bool:
    if answer_type == "count":
        items = [item.strip() for item in program.split("##") if item.strip()]
        if not items:
            raise ValueError("count derivation contains no items")
        return Decimal(len(items))
    return evaluate_expression(program)


def _table_values(label: str, table_rows: list[str]) -> list[Decimal]:
    normalized_label = re.sub(r"\s+", " ", label).strip().casefold()
    for row in table_rows:
        cells = [cell.strip() for cell in row.split("|")]
        row_label = re.sub(r"\s+", " ", cells[0]).strip().casefold() if cells else ""
        if row_label != normalized_label:
            continue
        values = []
        for cell in cells[1:]:
            try:
                values.append(parse_number(cell))
            except ValueError:
                continue
        if values:
            return values
    raise ValueError(f"table row not found or non-numeric: {label}")


def execute_finqa_program(
    program: str, *, table_rows: list[str] | None = None
) -> Decimal | bool:
    results: list[Decimal | bool] = []

    def operand(value: str) -> Decimal:
        value = value.strip()
        if value.startswith("#"):
            result = results[int(value[1:])]
            if isinstance(result, bool):
                return Decimal(int(result))
            return result
        return parse_number(value)

    matches = list(_FINQA_STEP.finditer(program))
    unmatched = _FINQA_STEP.sub("", program).replace(",", "").strip()
    if unmatched or not matches:
        raise ValueError(f"unsupported program syntax: {program}")
    for match in matches:
        operation, left_text, right_text = match.groups()
        if operation in {"table_average", "table_max", "table_min", "table_sum"}:
            values = _table_values(left_text, table_rows or [])
            if operation == "table_max":
                result = max(values)
            elif operation == "table_min":
                result = min(values)
            else:
                result = sum(values, Decimal(0))
                if operation == "table_average":
                    result /= Decimal(len(values))
            results.append(result)
            continue
        left, right = operand(left_text), operand(right_text)
        if operation == "add":
            result: Decimal | bool = left + right
        elif operation == "subtract":
            result = left - right
        elif operation == "multiply":
            result = left * right
        elif operation == "divide":
            result = left / right
        elif operation == "exp":
            result = left**right
        elif operation == "greater":
            result = left > right
        else:
            raise ValueError(f"unsupported operation: {operation}")
        results.append(result)
    if not results:
        raise ValueError("program contains no operations")
    return results[-1]


def finqa_program_to_expression(program: str) -> str:
    expressions: list[str] = []

    def operand(value: str) -> str:
        value = value.strip()
        if value.startswith("#"):
            try:
                return expressions[int(value[1:])]
            except (IndexError, ValueError) as exc:
                raise ValueError(f"invalid prior-result reference: {value}") from exc
        return str(parse_number(value))

    matches = list(_FINQA_STEP.finditer(program))
    unmatched = _FINQA_STEP.sub("", program).replace(",", "").strip()
    if unmatched or not matches:
        raise ValueError(f"unsupported program syntax: {program}")
    symbols = {
        "add": "+",
        "subtract": "-",
        "multiply": "*",
        "divide": "/",
        "exp": "**",
        "greater": ">",
    }
    for match in matches:
        operation, left_text, right_text = match.groups()
        if operation not in symbols:
            raise ValueError(f"unsupported operation: {operation}")
        left, right = operand(left_text), operand(right_text)
        expressions.append(f"({left} {symbols[operation]} {right})")
    return expressions[-1]


def numerically_equal(
    predicted: Decimal | bool,
    expected: str,
    *,
    scale: str = "",
    relative_tolerance: Decimal = Decimal("0.00001"),
) -> bool:
    if isinstance(predicted, bool):
        return _boolean_equal(predicted, expected)
    expected_value = parse_number(expected)
    displayed_precision = max(Decimal("0.0001"), Decimal(10) ** expected_value.as_tuple().exponent)
    allowed = max(
        displayed_precision / 2,
        abs(expected_value) * relative_tolerance,
    )
    candidates = [predicted]
    if scale == "percent" and not str(expected).strip().endswith("%"):
        candidates.append(predicted * Decimal(100))
    return any(abs(candidate - expected_value) <= allowed for candidate in candidates)


def display_numerically_equal(
    predicted: Decimal | bool,
    displayed_answer: str,
    *,
    relative_tolerance: Decimal = Decimal("0.005"),
) -> bool:
    if isinstance(predicted, bool):
        return _boolean_equal(predicted, displayed_answer)
    text = displayed_answer.strip()
    is_percent = text.endswith("%")
    numeric_text = text.removesuffix("%").replace(",", "").replace("$", "").strip()
    expected = parse_number(numeric_text)
    candidates = [predicted]
    if is_percent:
        candidates.append(predicted * Decimal(100))
    decimals = len(numeric_text.partition(".")[2]) if "." in numeric_text else 0
    display_rounding = Decimal(10) ** -decimals / 2
    allowed = max(display_rounding, abs(expected) * relative_tolerance)
    return any(abs(candidate - expected) <= allowed for candidate in candidates)
