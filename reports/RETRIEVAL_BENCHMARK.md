# Locked retrieval benchmark

## Protocol

- 320 frozen cases: 160 FinQA and 160 TAT-QA.
- Upstream dataset revisions and licenses are pinned in `docs/DATA_LICENSES.md`.
- Every method receives identical candidate evidence and gold evidence identifiers.
- Quality is measured with Recall@10, reciprocal rank and NDCG@10.
- Dense model: `sentence-transformers/all-MiniLM-L6-v2`.
- Selected cross-encoder: `BAAI/bge-reranker-base`.

## Locked results

| Method | Recall@10 | MRR | NDCG@10 | Mean stage latency |
|---|---:|---:|---:|---:|
| BM25 | 0.8979 | 0.5984 | 0.6526 | 0.74 ms |
| Dense | 0.9245 | 0.7331 | 0.7623 | 156.72 ms |
| Hybrid RRF | 0.9240 | 0.6727 | 0.7165 | 0.04 ms |
| BGE reranked hybrid | **0.9234** | **0.7262** | **0.7605** | 1014.84 ms |

The reranker improves hybrid NDCG@10 by **0.0440** while maintaining Recall@10 above the
locked 0.85 gate. Dense retrieval remains marginally stronger on this component benchmark and
substantially faster than reranking. The production policy must therefore make reranking
conditional on question complexity or quality requirements rather than treating it as free.

## Rejected configurations

`cross-encoder/ms-marco-MiniLM-L-6-v2` and `cross-encoder/ms-marco-MiniLM-L-12-v2` both reduced
NDCG in smoke evaluations over financial table/text evidence. They were rejected before the
locked run. This negative result is retained because general web-passage ranking did not transfer
reliably to the financial evidence task.

The machine-readable per-case result is `reports/retrieval_benchmark.json`.

