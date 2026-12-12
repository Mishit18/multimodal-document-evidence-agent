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
| BM25 | 0.3094 | 0.8068 | 0.4746 | 0.5325 | 0.58 ms |
| Dense | **0.5188** | 0.8711 | **0.6571** | **0.6841** | 144.70 ms |
| Hybrid RRF | 0.4219 | 0.8792 | 0.5859 | 0.6365 | 0.04 ms |
| BGE reranked hybrid | 0.4406 | **0.9065** | 0.6135 | 0.6685 | 963.32 ms |

The reranker improves hybrid NDCG@10 by **0.0320** while maintaining Recall@10 above the
locked 0.85 gate. Dense retrieval remains marginally stronger on this component benchmark and
substantially faster than reranking. The production policy must therefore make reranking
conditional on question complexity or quality requirements rather than treating it as free.

## Rejected configurations

`cross-encoder/ms-marco-MiniLM-L-6-v2` and `cross-encoder/ms-marco-MiniLM-L-12-v2` both reduced
NDCG in smoke evaluations over financial table/text evidence. They were rejected before the
locked run. This negative result is retained because general web-passage ranking did not transfer
reliably to the financial evidence task.

The machine-readable per-case result is `reports/retrieval_benchmark.json`. These are held-out v4
results; `docs/EVALUATION_VERSIONING.md` records the lock lineage and canonical checksum.

