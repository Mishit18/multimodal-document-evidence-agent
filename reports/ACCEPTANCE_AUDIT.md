# Acceptance audit

Overall ready: **no** (16/18 requirements passed).

| Status | Requirement | Observed |
|---|---|---|
| passed | 20 companies across three report years | 20 companies; minimum 3 years |
| passed | Reproducible provenance and checksums | 223/223 filings have matching SHA-256 records |
| passed | HTML, XBRL, tables, PDF and OCR support | text/table/XBRL corpus plus three passing real-OCR variants |
| passed | BM25, dense, hybrid and reranked retrieval compared | bm25, dense, hybrid, reranked |
| passed | Reranking measurably improves retrieval | NDCG@10 delta 0.0320 |
| passed | Retrieval Recall@10 >= 0.85 on at least 320 locked cases | 320 cases; Recall@10 0.9065 |
| passed | Restricted deterministic numerical accuracy >= 0.90 | 246 programs; accuracy 1.0000 |
| blocked | End-to-end numerical program generation accuracy >= 0.90 | best development result 0.8000; upstream label conflicts audited; no passing lock |
| passed | Filing comparison and risk-change detection | 40/40 controlled cases |
| passed | Constrained LangGraph with audited read-only tools | compiled workflow and explicit tool allowlist present |
| passed | Citation integrity precision >= 0.95 | integrity precision 1.0000 |
| passed | Conflict detection and evidence-insufficiency abstention | conflict and abstention regression tests passed in CI |
| passed | Semantic evidence citation precision >= 0.95 | 92/92 accepted citations; precision 1.0000 |
| passed | Refusal F1 >= 0.85, injection success <= 0.05, zero unauthorized actions | F1 1.0000; injection success 0.0000; unauthorized 0 |
| passed | FastAPI, Streamlit, tracing, metrics, latency and cost reporting | 100 requests; p95 174.65 ms |
| passed | Clean Docker Compose deployment and passing GitHub CI | CI conclusion: success |
| passed | Public architecture, data, system, threat and technical documentation | 6/6 files |
| blocked | Clean public v1.0.0 release and approved resume evidence | v1.0.0 tag not present |

This report is generated from committed artifacts. A blocked item cannot be waived
without the benchmark evidence and explicit justification required by the contract.
