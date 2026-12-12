# Citation benchmark

The audit runs the constrained investigation workflow on all 320 held-out v3 financial QA cases and
separates two different properties that must not be conflated.

| Metric | Result |
|---|---:|
| Citation integrity precision | 1.0000 |
| Gold-evidence precision | 0.2969 |
| Answered cases | 320 / 320 |

Citation integrity means every citation resolves to retrieved evidence and its quotation is an
exact substring of that immutable source record. This passes the >=0.95 source-integrity gate.

Gold-evidence precision asks whether the single cited unit matches the dataset's annotated relevant
unit. At 0.2969, the current lexical runtime selector is not adequate for a semantic-relevance
claim. This lower diagnostic is intentionally published: citation traceability is proven, while
end-to-end evidence selection remains an open v1.0.0 blocker. Reproduce with
`python scripts/benchmark_citations.py --cases evaluation/locked_financial_qa_320_v3.jsonl`.
