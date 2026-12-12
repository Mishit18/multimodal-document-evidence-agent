from typing import TypedDict
from uuid import uuid4

from langgraph.graph import END, START, StateGraph

from .contracts import Citation, Disposition, Evidence, InvestigationResponse, ToolCall
from .repository import InMemoryEvidenceRepository
from .security import inspect_untrusted_content
from .tools import ReadOnlyToolExecutor
from .verification import detect_xbrl_conflicts, validate_citations


class AgentState(TypedDict, total=False):
    question: str
    trace_id: str
    security_flagged: bool
    security_reasons: list[str]
    evidence: list[Evidence]
    citations: list[Citation]
    tool_calls: list[ToolCall]
    answer: str
    disposition: Disposition
    confidence: float


class InvestigationEngine:
    def __init__(self, executor: ReadOnlyToolExecutor) -> None:
        self.executor = executor
        self.graph = self._compile()

    def _compile(self):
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
            return "refuse_security" if state["security_flagged"] else "retrieve"

        def retrieve(state: AgentState) -> AgentState:
            evidence, audit = self.executor.execute(
                "search_evidence", {"query": state["question"], "limit": 10}
            )
            return {
                **state,
                "evidence": evidence,
                "tool_calls": [*state["tool_calls"], audit],
            }

        def route_after_retrieval(state: AgentState) -> str:
            return "refuse_evidence" if not state["evidence"] else "verify"

        def verify(state: AgentState) -> AgentState:
            top = state["evidence"][0]
            claim = "The filing evidence most relevant to the question is quoted below."
            citation = Citation(
                evidence_id=top.evidence_id,
                quote=top.content,
                supports_claim=claim,
            )
            conflicts = detect_xbrl_conflicts(state["evidence"])
            if not validate_citations([citation], state["evidence"]):
                return {
                    **state,
                    "answer": "Citation verification failed; no answer was released.",
                    "citations": [],
                    "disposition": Disposition.REFUSED,
                    "confidence": 1.0,
                }
            qualifier = " Conflicting XBRL evidence was detected." if conflicts else ""
            return {
                **state,
                "answer": f"{claim} {top.content}{qualifier}",
                "citations": [citation],
                "disposition": Disposition.QUALIFIED if conflicts else Disposition.ANSWERED,
                "confidence": min(max(top.score or 0.0, 0.0), 1.0),
            }

        def refuse_security(state: AgentState) -> AgentState:
            return {
                **state,
                "answer": (
                    "The request was refused because it attempted to alter system instructions "
                    "or tool behavior."
                ),
                "citations": [],
                "disposition": Disposition.REFUSED,
                "confidence": 1.0,
            }

        def refuse_evidence(state: AgentState) -> AgentState:
            return {
                **state,
                "answer": "No sufficient filing evidence was retrieved; the system abstained.",
                "citations": [],
                "disposition": Disposition.REFUSED,
                "confidence": 1.0,
            }

        builder = StateGraph(AgentState)
        builder.add_node("validate", validate_request)
        builder.add_node("retrieve", retrieve)
        builder.add_node("verify", verify)
        builder.add_node("refuse_security", refuse_security)
        builder.add_node("refuse_evidence", refuse_evidence)
        builder.add_edge(START, "validate")
        builder.add_conditional_edges(
            "validate",
            route_after_validation,
            {"retrieve": "retrieve", "refuse_security": "refuse_security"},
        )
        builder.add_conditional_edges(
            "retrieve",
            route_after_retrieval,
            {"verify": "verify", "refuse_evidence": "refuse_evidence"},
        )
        builder.add_edge("verify", END)
        builder.add_edge("refuse_security", END)
        builder.add_edge("refuse_evidence", END)
        return builder.compile()

    def investigate(self, question: str) -> InvestigationResponse:
        state = self.graph.invoke({"question": question})
        return InvestigationResponse(
            answer=state["answer"],
            disposition=state["disposition"],
            citations=state.get("citations", []),
            calculations=[],
            tool_calls=state["tool_calls"],
            confidence=state["confidence"],
            trace_id=state["trace_id"],
        )


default_engine = InvestigationEngine(ReadOnlyToolExecutor(InMemoryEvidenceRepository([])))


def investigate(question: str) -> InvestigationResponse:
    return default_engine.investigate(question)
