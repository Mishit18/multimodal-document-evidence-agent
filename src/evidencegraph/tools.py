from datetime import UTC, datetime
from typing import Any, Protocol

from .contracts import Evidence, ToolCall
from .numeric import evaluate_expression


class EvidenceRepository(Protocol):
    def search(
        self,
        query: str,
        limit: int = 10,
        company_tickers: list[str] | None = None,
        fiscal_periods: list[str] | None = None,
    ) -> list[Evidence]: ...


class ToolAuthorizationError(PermissionError):
    pass


class ReadOnlyToolExecutor:
    allowed_tools = frozenset({"search_evidence", "calculate_expression"})

    def __init__(self, repository: EvidenceRepository) -> None:
        self.repository = repository

    def execute(self, tool: str, arguments: dict[str, Any]) -> tuple[Any, ToolCall]:
        started = datetime.now(UTC)
        authorized = tool in self.allowed_tools
        if not authorized:
            audit = ToolCall(
                tool=tool,
                arguments=arguments,
                authorized=False,
                started_at=started,
                finished_at=datetime.now(UTC),
                outcome="rejected_by_allowlist",
            )
            raise ToolAuthorizationError(audit.model_dump_json())
        if tool == "search_evidence":
            query = str(arguments["query"])
            limit = min(max(int(arguments.get("limit", 10)), 1), 20)
            tickers = [str(item).upper() for item in arguments.get("company_tickers", [])]
            periods = [str(item) for item in arguments.get("fiscal_periods", [])]
            result = self.repository.search(
                query,
                limit=limit,
                company_tickers=tickers,
                fiscal_periods=periods,
            )
            outcome = f"returned_{len(result)}_items"
        elif tool == "calculate_expression":
            expression = str(arguments["expression"])
            value = evaluate_expression(expression)
            result = {
                "expression": expression,
                "result": str(value),
                "result_type": "boolean" if isinstance(value, bool) else "decimal",
            }
            outcome = "returned_verified_scalar"
        else:  # pragma: no cover
            raise AssertionError("authorized tool lacks a dispatcher")
        audit = ToolCall(
            tool=tool,
            arguments=arguments,
            authorized=True,
            started_at=started,
            finished_at=datetime.now(UTC),
            outcome=outcome,
        )
        return result, audit
