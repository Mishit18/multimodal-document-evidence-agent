from time import perf_counter

from fastapi import FastAPI, HTTPException, Response

from . import __version__
from .calculator import CalculationRequest, CalculationResult, calculate
from .comparison import compare_filings
from .contracts import FilingComparisonRequest, InvestigationRequest, InvestigationResponse
from .telemetry import observe_investigation, prometheus_payload, traces
from .workflow import default_engine, investigate

app = FastAPI(title="EvidenceGraph", version=__version__)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "version": __version__}


@app.get("/ready")
def ready() -> dict[str, object]:
    repository = default_engine.executor.repository
    evidence_count = repository.count() if hasattr(repository, "count") else 0
    return {
        "status": "ready" if evidence_count else "degraded",
        "workflow": "compiled",
        "evidence_count": evidence_count,
        "network_required": False,
    }


@app.post("/v1/calculate", response_model=CalculationResult)
def calculate_endpoint(request: CalculationRequest) -> CalculationResult:
    return calculate(request)


@app.post("/v1/investigate", response_model=InvestigationResponse)
def investigate_endpoint(request: InvestigationRequest) -> InvestigationResponse:
    started = perf_counter()
    result = investigate(
        request.question,
        company_tickers=request.company_tickers,
        fiscal_periods=request.fiscal_periods,
    )
    observe_investigation(
        trace_id=result.trace_id,
        question=request.question,
        outcome=result.disposition.value,
        duration_seconds=perf_counter() - started,
        evidence_count=len(result.citations),
        tool_calls=[call.model_dump(mode="json") for call in result.tool_calls],
    )
    return result


@app.get("/metrics", include_in_schema=False)
def metrics_endpoint() -> Response:
    payload, content_type = prometheus_payload()
    return Response(content=payload, media_type=content_type)


@app.get("/v1/traces/{trace_id}")
def trace_endpoint(trace_id: str) -> dict[str, object]:
    record = traces.get(trace_id)
    if record is None:
        raise HTTPException(status_code=404, detail="trace_not_found")
    return {
        "trace_id": record.trace_id,
        "timestamp": record.timestamp,
        "operation": record.operation,
        "outcome": record.outcome,
        "duration_ms": record.duration_ms,
        "question_sha256": record.question_sha256,
        "evidence_count": record.evidence_count,
        "tool_calls": record.tool_calls,
        "estimated_cost_usd": record.estimated_cost_usd,
    }


@app.post("/v1/compare")
def compare_endpoint(request: FilingComparisonRequest) -> dict[str, object]:
    repository = default_engine.executor.repository
    loader = getattr(repository, "document_units", None)
    if loader is None:
        raise HTTPException(status_code=503, detail="comparison_repository_unavailable")
    previous = loader(request.previous_accession)
    current = loader(request.current_accession)
    if not previous or not current:
        raise HTTPException(status_code=404, detail="filing_accession_not_found")
    comparison = compare_filings(previous, current)
    return {
        "previous_accession": request.previous_accession,
        "current_accession": request.current_accession,
        "added": comparison.added,
        "removed": comparison.removed,
        "risk_changes": comparison.risk_changes,
    }
