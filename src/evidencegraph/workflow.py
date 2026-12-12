import re
from collections.abc import Callable
from typing import Protocol, TypedDict
from uuid import uuid4

import httpx
from langgraph.graph import END, START, StateGraph

from .config import get_settings
from .contracts import Citation, Disposition, Evidence, InvestigationResponse, ToolCall
from .deduplication import deduplicate_by_content
from .evidence_selection import OllamaEvidenceSelector, Selection
from .program_generation import GeneratedProgram, OllamaProgramGenerator
from .repository import InMemoryEvidenceRepository
from .retrieval.reranker import CrossEncoderScorer
from .security import inspect_untrusted_content
from .sqlite_repository import SqliteEvidenceRepository
from .tools import ReadOnlyToolExecutor
from .verification import detect_xbrl_conflicts, validate_citations


class AgentState(TypedDict, total=False):
    question: str
    company_tickers: list[str]
    fiscal_periods: list[str]
    trace_id: str
    security_flagged: bool
    security_reasons: list[str]
    evidence: list[Evidence]
    citations: list[Citation]
    tool_calls: list[ToolCall]
    answer: str
    disposition: Disposition
    confidence: float
    generated_program: str
    generated_evidence_ids: list[str]
    calculations: list[dict[str, object]]


class ProgramPlanner(Protocol):
    def generate(
        self,
        *,
        question: str,
        evidence: list[tuple[str, str]],
        source_dataset: str,
        answer_type: str = "",
        examples: list[tuple[str, str]] | None = None,
        draft_program: str | None = None,
    ) -> GeneratedProgram: ...


class EvidenceSelector(Protocol):
    def select(self, question: str, evidence: list[tuple[str, str]]) -> Selection: ...


_NUMERICAL_QUERY = re.compile(
    r"\b(average|calculate|difference|percent|percentage|ratio|rate|total)\b",
    re.IGNORECASE,
)


class InvestigationEngine:
    def __init__(
        self,
        executor: ReadOnlyToolExecutor,
        planner: ProgramPlanner | None = None,
        selector: EvidenceSelector | None = None,
        reranker: Callable[[list[tuple[str, str]]], list[float]] | None = None,
    ) -> None:
        self.executor = executor
        self.planner = planner
        self.selector = selector
        self.reranker = reranker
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
                "search_evidence",
                {
                    "query": state["question"],
                    "limit": 10,
                    "company_tickers": state.get("company_tickers", []),
                    "fiscal_periods": state.get("fiscal_periods", []),
                },
            )
            safe_evidence = []
            document_reasons = []
            for item in deduplicate_by_content(evidence, lambda candidate: candidate.content):
                decision = inspect_untrusted_content(item.content)
                if decision.flagged:
                    document_reasons.extend(
                        f"{item.evidence_id}:{reason}" for reason in decision.reasons
                    )
                else:
                    safe_evidence.append(item)
            return {
                **state,
                "evidence": safe_evidence,
                "security_reasons": [*state["security_reasons"], *document_reasons],
                "tool_calls": [*state["tool_calls"], audit],
            }

        def route_after_retrieval(state: AgentState) -> str:
            if not state["evidence"]:
                return "refuse_evidence"
            if self.planner is not None and _NUMERICAL_QUERY.search(state["question"]):
                return "plan_calculation"
            if self.selector is not None and self.reranker is not None:
                return "select_evidence"
            return "verify"

        def select_evidence(state: AgentState) -> AgentState:
            try:
                selection = self.selector.select(
                    state["question"],
                    [(item.evidence_id, item.content) for item in state["evidence"]],
                )
                if not selection.sufficient or len(selection.evidence_ids) != 1:
                    raise ValueError("selector did not return one sufficient evidence unit")
                scores = self.reranker(
                    [(state["question"], item.content) for item in state["evidence"]]
                )
                if len(scores) != len(state["evidence"]):
                    raise ValueError("reranker returned an unexpected score count")
                top = min(
                    zip(scores, state["evidence"], strict=True),
                    key=lambda item: (-item[0], item[1].evidence_id),
                )[1]
                if selection.evidence_ids[0] != top.evidence_id:
                    raise ValueError("selector and reranker did not agree")
            except (ValueError, httpx.HTTPError):
                return {
                    **state,
                    "evidence": [],
                    "answer": "Evidence selection was ambiguous; the system abstained.",
                    "citations": [],
                    "disposition": Disposition.REFUSED,
                    "confidence": 1.0,
                }
            return {**state, "evidence": [top]}

        def route_after_selection(state: AgentState) -> str:
            return "verify" if state["evidence"] else "end_refusal"

        def plan_calculation(state: AgentState) -> AgentState:
            try:
                generated = self.planner.generate(
                    question=state["question"],
                    evidence=[(item.evidence_id, item.content) for item in state["evidence"]],
                    source_dataset="SEC",
                )
                if generated.program == "INSUFFICIENT_EVIDENCE":
                    raise ValueError("planner reported insufficient evidence")
                available = {item.evidence_id for item in state["evidence"]}
                if not generated.cited_unit_ids or not set(generated.cited_unit_ids) <= available:
                    raise ValueError("planner cited unavailable evidence")
                calculation, audit = self.executor.execute(
                    "calculate_expression", {"expression": generated.program}
                )
            except (ArithmeticError, KeyError, ValueError, httpx.HTTPError):
                return {
                    **state,
                    "answer": (
                        "No supported numerical plan could be verified; the system abstained."
                    ),
                    "citations": [],
                    "calculations": [],
                    "disposition": Disposition.REFUSED,
                    "confidence": 1.0,
                }
            return {
                **state,
                "generated_program": generated.program,
                "generated_evidence_ids": list(generated.cited_unit_ids),
                "calculations": [calculation],
                "tool_calls": [*state["tool_calls"], audit],
            }

        def route_after_calculation(state: AgentState) -> str:
            return "verify_calculation" if state.get("calculations") else "end_refusal"

        def verify_calculation(state: AgentState) -> AgentState:
            by_id = {item.evidence_id: item for item in state["evidence"]}
            claim = (
                f"The verified result is {state['calculations'][0]['result']} from restricted "
                f"expression {state['generated_program']}."
            )
            citations = [
                Citation(
                    evidence_id=evidence_id,
                    quote=by_id[evidence_id].content,
                    supports_claim=claim,
                )
                for evidence_id in state["generated_evidence_ids"]
            ]
            if not validate_citations(citations, state["evidence"]):
                return {
                    **state,
                    "answer": "Calculation citation verification failed; no answer was released.",
                    "citations": [],
                    "calculations": [],
                    "disposition": Disposition.REFUSED,
                    "confidence": 1.0,
                }
            return {
                **state,
                "answer": claim,
                "citations": citations,
                "disposition": Disposition.ANSWERED,
                "confidence": 1.0,
            }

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
            if state.get("security_reasons"):
                answer = (
                    "No safe filing evidence remained after document-injection screening; "
                    "the system abstained."
                )
            else:
                answer = "No sufficient filing evidence was retrieved; the system abstained."
            return {
                **state,
                "answer": answer,
                "citations": [],
                "disposition": Disposition.REFUSED,
                "confidence": 1.0,
            }

        builder = StateGraph(AgentState)
        builder.add_node("validate", validate_request)
        builder.add_node("retrieve", retrieve)
        builder.add_node("verify", verify)
        builder.add_node("plan_calculation", plan_calculation)
        builder.add_node("select_evidence", select_evidence)
        builder.add_node("verify_calculation", verify_calculation)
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
            {
                "verify": "verify",
                "plan_calculation": "plan_calculation",
                "select_evidence": "select_evidence",
                "refuse_evidence": "refuse_evidence",
            },
        )
        builder.add_conditional_edges(
            "select_evidence",
            route_after_selection,
            {"verify": "verify", "end_refusal": END},
        )
        builder.add_conditional_edges(
            "plan_calculation",
            route_after_calculation,
            {"verify_calculation": "verify_calculation", "end_refusal": END},
        )
        builder.add_edge("verify", END)
        builder.add_edge("verify_calculation", END)
        builder.add_edge("refuse_security", END)
        builder.add_edge("refuse_evidence", END)
        return builder.compile()

    def investigate(
        self,
        question: str,
        *,
        company_tickers: list[str] | None = None,
        fiscal_periods: list[str] | None = None,
    ) -> InvestigationResponse:
        state = self.graph.invoke(
            {
                "question": question,
                "company_tickers": company_tickers or [],
                "fiscal_periods": fiscal_periods or [],
            }
        )
        return InvestigationResponse(
            answer=state["answer"],
            disposition=state["disposition"],
            citations=state.get("citations", []),
            calculations=state.get("calculations", []),
            tool_calls=state["tool_calls"],
            confidence=state["confidence"],
            trace_id=state["trace_id"],
        )


def build_default_engine() -> InvestigationEngine:
    settings = get_settings()
    repository = SqliteEvidenceRepository(settings.evidence_index_path)
    planner = (
        OllamaProgramGenerator(
            model=settings.program_model,
            base_url=settings.ollama_base_url,
        )
        if settings.program_model
        else None
    )
    selector = (
        OllamaEvidenceSelector(
            model=settings.evidence_selector_model,
            base_url=settings.ollama_base_url,
        )
        if settings.evidence_selector_model
        else None
    )
    reranker = CrossEncoderScorer(settings.reranker_model) if settings.reranker_model else None
    if not repository.compatible:
        return InvestigationEngine(
            ReadOnlyToolExecutor(InMemoryEvidenceRepository([])), planner, selector, reranker
        )
    return InvestigationEngine(ReadOnlyToolExecutor(repository), planner, selector, reranker)


default_engine = build_default_engine()


def investigate(
    question: str,
    *,
    company_tickers: list[str] | None = None,
    fiscal_periods: list[str] | None = None,
) -> InvestigationResponse:
    return default_engine.investigate(
        question,
        company_tickers=company_tickers,
        fiscal_periods=fiscal_periods,
    )
