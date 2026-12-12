from fastapi import FastAPI

from . import __version__
from .calculator import CalculationRequest, CalculationResult, calculate
from .contracts import InvestigationRequest, InvestigationResponse
from .workflow import investigate

app = FastAPI(title="EvidenceGraph", version=__version__)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "version": __version__}


@app.get("/ready")
def ready() -> dict[str, object]:
    return {"status": "ready", "workflow": "compiled", "network_required": False}


@app.post("/v1/calculate", response_model=CalculationResult)
def calculate_endpoint(request: CalculationRequest) -> CalculationResult:
    return calculate(request)


@app.post("/v1/investigate", response_model=InvestigationResponse)
def investigate_endpoint(request: InvestigationRequest) -> InvestigationResponse:
    return investigate(request.question)
