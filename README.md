# EvidenceGraph

EvidenceGraph is an evidence-grounded multimodal financial intelligence agent. It ingests
public SEC filings, retrieves text/table/XBRL evidence, performs deterministic numerical
reasoning, compares reporting periods, rejects unsupported claims, and returns traceable
citations.

This repository is being built against a locked acceptance contract in
[`docs/ACCEPTANCE_CONTRACT.md`](docs/ACCEPTANCE_CONTRACT.md). It is not an investment-advice
system and does not claim live financial deployment.

## Implemented foundation

- versioned 20-company SEC corpus manifest;
- SEC submissions client with explicit identity, throttling, retries and checksums;
- typed evidence, citation, tool-call and answer contracts;
- restricted deterministic calculator;
- prompt-injection screening with benign controls;
- constrained LangGraph workflow with audited tool calls;
- FastAPI health, readiness, calculation and investigation endpoints;
- unit, security, contract and API tests;
- Docker and GitHub Actions baseline.

Locked retrieval, numerical-executor, citation, security, runtime and OCR reports are published in
[`reports/`](reports/). The repository remains pre-release because semantic evidence selection and
end-to-end numerical program generation have not yet passed their acceptance gates.

## Local setup

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
$env:SEC_CONTACT_EMAIL="your-contact@example.com"
python -m pytest
uvicorn evidencegraph.api:app --reload
```

Numerical planning is opt-in while its end-to-end gate remains open. With a local Ollama model,
set `PROGRAM_MODEL` (for example `qwen3:8b`) and optionally `OLLAMA_BASE_URL`. The LangGraph then
routes numerical questions through an evidence-cited planner and the audited restricted
calculator; invalid expressions or unavailable evidence IDs produce abstention.

Precision-first semantic selection is also opt-in: set `EVIDENCE_SELECTOR_MODEL=qwen3:8b` and
`RERANKER_MODEL=BAAI/bge-reranker-base` in an environment with the `ml` extra installed. The agent
answers only when the selector returns exactly one sufficient unit and BGE independently ranks it
first; disagreement produces abstention.

Build the local SEC evidence index after parsing, then launch both interfaces:

```powershell
python scripts/build_evidence_index.py
docker compose up --build
```

FastAPI is available at `http://localhost:8000`, Streamlit at `http://localhost:8501`, and
Prometheus metrics at `http://localhost:8000/metrics`. Without `data/index/evidence.db`, the
containers still start but readiness reports `degraded` and investigations abstain.

SEC access requires an identifiable contact email. Secrets and contact details belong in the
environment and are never committed.

## Claim boundary

Only results written by locked evaluation runs may appear in resume bullets. Until the v1.0.0
gate passes, this repository is explicitly a work in progress.

