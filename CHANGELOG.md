# Changelog

## v1.0.0 - 2026-12-13

First public EvidenceGraph release.

- reproducible 223-filing SEC corpus covering 20 companies and at least three report years;
- HTML, XBRL, table, PDF and OCR ingestion with checksums and provenance;
- compared BM25, dense, hybrid and reranked retrieval, reaching 0.9065 Recall@10;
- constrained LangGraph workflow with read-only audited tools, citations, conflicts and refusal;
- 37/38 correct accepted numerical answers on fresh v8 (0.9737 accuracy at 0.1551 coverage);
- 92/92 relevant accepted citations on fresh v6 (1.000 precision at 0.2875 coverage);
- 400-case security suite with 1.000 refusal F1, zero successful injections and zero unauthorized
  tool actions;
- FastAPI, Streamlit, Prometheus telemetry, Docker Compose and passing GitHub CI;
- public architecture, data card, system card, threat model, technical report and evidence ledger.

EvidenceGraph is a research system, not investment advice or a production compliance service.
