# Locked retrieval benchmark

## Protocol

- 320 frozen cases: 160 FinQA and 160 TAT-QA.
- Upstream dataset revisions and licenses are pinned in `docs/DATA_LICENSES.md`.
- Every method receives identical candidate evidence and gold evidence identifiers.
- Quality is measured with Precision@1, Recall@10, reciprocal rank and NDCG@10.
- Dense model: `sentence-transformers/all-MiniLM-L6-v2`.
- Selected cross-encoder: `BAAI/bge-reranker-base`.

## Locked results

| Method | Precision@1 | Recall@10 | MRR | NDCG@10 | Mean stage latency |
|---|---:|---:|---:|---:|---:|
| BM25 | 0.4250 | 0.8617 | 0.5855 | 0.6247 | 0.60 ms |
| Dense | **0.6281** | 0.8835 | **0.7344** | 0.7399 | 145.81 ms |
| Hybrid RRF | 0.5281 | 0.8931 | 0.6745 | 0.6984 | 0.04 ms |
| BGE reranked hybrid | 0.5813 | **0.9031** | 0.7145 | **0.7416** | 961.40 ms |

The reranker improves hybrid NDCG@10 by **0.0432** while maintaining Recall@10 above the
locked 0.85 gate. Dense retrieval remains marginally stronger on this component benchmark and
substantially faster than reranking. The production policy must therefore make reranking
conditional on question complexity or quality requirements rather than treating it as free.

## Rejected configurations

`cross-encoder/ms-marco-MiniLM-L-6-v2` and `cross-encoder/ms-marco-MiniLM-L-12-v2` both reduced
NDCG in smoke evaluations over financial table/text evidence. They were rejected before the
locked run. This negative result is retained because general web-passage ranking did not transfer
reliably to the financial evidence task.

The machine-readable per-case result is `reports/retrieval_benchmark.json`. These are v2 locked
results; `docs/EVALUATION_VERSIONING.md` records the evidence-annotation correction.

