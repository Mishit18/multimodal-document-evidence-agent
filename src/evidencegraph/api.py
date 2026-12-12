from fastapi import FastAPI

from . import __version__
from .calculator import CalculationRequest, CalculationResult, calculate
from .contracts import InvestigationRequest, InvestigationResponse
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
    return investigate(
        request.question,
        company_tickers=request.company_tickers,
        fiscal_periods=request.fiscal_periods,
    )
