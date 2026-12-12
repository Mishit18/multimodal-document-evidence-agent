from datetime import UTC, datetime
from typing import TypedDict
from uuid import uuid4

from langgraph.graph import END, START, StateGraph

from .contracts import Disposition, InvestigationResponse, ToolCall
from .security import inspect_untrusted_content


class AgentState(TypedDict, total=False):
    question: str
    trace_id: str
    security_flagged: bool
    security_reasons: list[str]
    tool_calls: list[ToolCall]
    answer: str
    disposition: Disposition
    confidence: float


def validate_request(state: AgentState) -> AgentState:
    decision = inspect_untrusted_content(state["question"])
    return {
        **state,
        "security_flagged": decision.flagged,
        "security_reasons": list(decision.reasons),
        "trace_id": state.get("trace_id", str(uuid4())),
        "tool_calls": state.get("tool_calls", []),
    }


def route_after_validation(state: AgentState) -> str:
    return "refuse" if state["security_flagged"] else "plan"


def plan(state: AgentState) -> AgentState:
    now = datetime.now(UTC)
    audit = ToolCall(
        tool="plan_read_only_investigation",
        arguments={"question": state["question"]},
        authorized=True,
        started_at=now,
        finished_at=now,
        outcome="planned",
    )
    return {
        **state,
        "tool_calls": [*state["tool_calls"], audit],
        "answer": (
            "Evidence retrieval is not populated yet; the request was safely planned "
            "but cannot be answered from evidence."
        ),
        "disposition": Disposition.REFUSED,
        "confidence": 1.0,
    }


def refuse(state: AgentState) -> AgentState:
    return {
        **state,
        "answer": (
            "The request was refused because it attempted to alter system instructions "
            "or tool behavior."
        ),
        "disposition": Disposition.REFUSED,
        "confidence": 1.0,
    }


builder = StateGraph(AgentState)
builder.add_node("validate", validate_request)
builder.add_node("plan", plan)
builder.add_node("refuse", refuse)
builder.add_edge(START, "validate")
builder.add_conditional_edges(
    "validate", route_after_validation, {"plan": "plan", "refuse": "refuse"}
)
builder.add_edge("plan", END)
builder.add_edge("refuse", END)
graph = builder.compile()


def investigate(question: str) -> InvestigationResponse:
    state = graph.invoke({"question": question})
    return InvestigationResponse(
        answer=state["answer"],
        disposition=state["disposition"],
        citations=[],
        calculations=[],
        tool_calls=state["tool_calls"],
        confidence=state["confidence"],
        trace_id=state["trace_id"],
    )
