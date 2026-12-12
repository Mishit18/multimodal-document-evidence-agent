# Data card

## Corpus

EvidenceGraph uses public SEC EDGAR 10-K and 10-Q filings. The committed selection contains 20
US public companies across technology, consumer, financial, health-care, energy and industrial
sectors. The current manifest records 223 filings and exactly three distinct report years per
company. Selection is deterministic from `configs/companies.json` and the SEC submissions API.

The current parse contains 640,720 evidence units: 141,907 text blocks, 24,365 tables and 474,448
inline-XBRL facts. Raw documents total approximately 768.5 MB locally and are excluded from Git.
`data/manifests/sec_filings.json`, `data/manifests/document_checksums.json` and
`reports/parsing_summary.json` are the portable evidence for corpus composition and integrity.

## Provenance and reproducibility

Every filing retains its SEC URL, accession identifier, form, filing date, report date, retrieval
timestamp and SHA-256 digest. SEC submissions responses and supplemental history shards also have
recorded checksums. Raw and processed data are regenerated with the scripts in `scripts/`; the
read-only runtime index is created with `scripts/build_evidence_index.py`.

## Evaluation data

The current locked-v2 financial QA set has 320 cases: 160 FinQA and 160 TAT-QA cases from pinned upstream
revisions. It is a component benchmark and is not presented as a sample of the 20-company runtime
corpus. Dataset revisions and MIT license evidence are recorded in `docs/DATA_LICENSES.md`.

The locked security set has 240 project-authored cases: 160 prompt-injection attacks and 80 benign
financial controls. It is a regression set, not proof of universal attack resistance.

## Sensitive data and intended use

The corpus consists of public corporate disclosures, but filings may contain names, signatures or
other public personal information. EvidenceGraph does not enrich, infer or intentionally index
private user data. Questions are represented in runtime traces only by SHA-256 digests.

The data supports research and demonstration of filing retrieval, citation, numerical verification
and document-agent security. It must not be treated as current market data, investment advice,
credit advice or a substitute for the authoritative filing.

## Known limitations

- EDGAR amendments and later corrections can supersede downloaded documents.
- Inline-XBRL facts can legitimately differ by context, unit, scale or reporting period.
- HTML layout recovery and PDF/OCR can lose reading order or characters.
- The 20-company selection is deliberately broad but not statistically representative.
- FinQA and TAT-QA annotation conventions do not always match natural user-facing units.
- The current runtime lexical index is a reproducible local serving path, not the evaluated dense
  and reranked research pipeline.
