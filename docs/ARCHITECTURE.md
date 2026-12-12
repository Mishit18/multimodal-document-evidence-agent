# Architecture

```text
SEC EDGAR -> immutable raw store -> HTML/XBRL/PDF/OCR parsers
          -> canonical evidence records -> SQLite FTS5 serving index
          -> BM25/dense/hybrid/reranked evaluation -> constrained agent graph
          -> calculator/conflict/citation verifiers -> answer or refusal
```

## Trust boundaries

Retrieved documents are untrusted data. Parser workers have no agent tools. The agent receives
only typed, read-only tools. Arithmetic uses an allowlisted calculator rather than generated
code. Authorization and output validation remain outside the model.

When `PROGRAM_MODEL` is configured, numerical questions take a constrained branch: retrieve and
screen evidence, request a restricted expression plus evidence IDs, reject IDs outside the
retrieval set, execute through `calculate_expression`, validate exact citations, then answer or
abstain. Without a configured planner, the deployment remains extractive and does not claim
end-to-end numerical QA.

When both semantic-selection models are configured, non-numerical questions follow a
precision-first branch: Qwen must select exactly one sufficient evidence ID and the frozen BGE
cross-encoder must independently rank the same unit first. Any multi-unit selection, insufficiency,
model error or disagreement terminates in abstention before citation construction.

## Deployment profiles

- `development`: local API and deterministic fixtures;
- `full`: versioned evidence index, API, Streamlit and telemetry through Docker Compose;
- `evaluation`: frozen corpus and locked test cases with network access disabled.

