# EvidenceGraph

EvidenceGraph is an evidence-grounded multimodal financial intelligence agent. It ingests
public SEC filings, retrieves text/table/XBRL evidence, performs deterministic numerical
reasoning, compares reporting periods, rejects unsupported claims, and returns traceable
citations.

## Quick start

```bash
git clone https://github.com/Mishit18/multimodal-document-evidence-agent.git
cd multimodal-document-evidence-agent
docker compose up --build
```

Open the Streamlit operator UI at `http://localhost:8501`, the FastAPI documentation at
`http://localhost:8000/docs`, and metrics at `http://localhost:8000/metrics`. See the
**[five-minute demo](docs/demo.md)** for copy-paste calculation, refusal, citation, and audit-trace
requests. A clean checkout starts in degraded mode until a local evidence index is built; it still
demonstrates the API, deterministic calculator, guarded refusal path, and observability surface.

This repository was released against the locked acceptance contract in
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
[`reports/`](reports/). Semantic evidence selection now passes its fresh v6 lock at 1.000 precision
on 92 accepted answers. Selective end-to-end numerical reasoning passes its fresh v8 lock with
37/38 correct accepted answers (0.9737 accuracy) at 0.1551 numerical coverage. The repository
is released as `v1.0.0`; selective metrics must always be reported with their coverage.

## Local setup

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
$env:SEC_CONTACT_EMAIL="your-contact@example.com"
python -m pytest
uvicorn evidencegraph.api:app --reload
```

Generative numerical planning remains opt-in in the served application. With a local Ollama model,
set `PROGRAM_MODEL` (for example `qwen3:8b`) and optionally `OLLAMA_BASE_URL`. The LangGraph then
routes numerical questions through an evidence-cited planner and the audited restricted
calculator; invalid expressions or unavailable evidence IDs produce abstention.

Precision-first semantic selection is also opt-in. The locked benchmark uses a reproducibly
trained joint FinQA/TAT-QA cross-encoder plus independent dense/BM25 agreement and frozen
confidence thresholds; its model manifest and weight hash are in
`reports/reranker_training_multisource.json`. The served consensus path can be enabled with
`EVIDENCE_SELECTOR_MODEL` and `RERANKER_MODEL`; disagreement produces abstention.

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

Only results written by locked evaluation runs may appear in resume bullets. Approved claims and
their exact evidence are listed in [`docs/RESUME_EVIDENCE.md`](docs/RESUME_EVIDENCE.md).

