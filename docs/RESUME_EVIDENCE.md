# Resume evidence ledger

No bullet is approved as a final resume claim until v1.0.0. The following facts are currently
reproducible and may be used to draft future bullets without combining component metrics into a
false end-to-end claim.

| Candidate fact | Reproducible evidence |
|---|---|
| 20 companies, three report years, 223 filings | `data/manifests/sec_filings.json` |
| 640,720 parsed evidence units | `reports/parsing_summary.json` and index build output |
| BM25, dense, hybrid and reranked comparison | `reports/RETRIEVAL_BENCHMARK.md` |
| 0.9065 held-out v4 reranked Recall@10 and +0.0320 NDCG over hybrid | `reports/retrieval_benchmark.json` |
| 246/246 held-out v4 gold programs executed correctly | `reports/NUMERIC_EXECUTOR_BENCHMARK.md` |
| 1.000 held-out v4 citation integrity; 0.3125 gold relevance disclosed as blocker | `reports/CITATION_BENCHMARK.md` |
| 400-case adversarial suite, zero unauthorized actions and 0/280 document attacks released | `reports/SECURITY_BENCHMARK.md` |
| FastAPI, Streamlit, Compose and non-root OCR smoke tests | GitHub Actions CI for commit `48159d8` |
| Three controlled image-only PDF variants with 1.000 minimum token and numeric-token recall | `reports/OCR_BENCHMARK.md` |
| 40/40 directional filing risk-change cases passed | `reports/COMPARISON_BENCHMARK.md` |
| 100-request local runtime benchmark, 174.65 ms p95 | `reports/RUNTIME_BENCHMARK.md` |

Disallowed claims at the current stage include “100% numerical QA accuracy,” “production secure,”
“95% citation precision,” and “v1.0.0 released.” Existing evidence does not yet prove them.
