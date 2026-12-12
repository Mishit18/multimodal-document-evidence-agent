# Runtime benchmark

The benchmark executed five representative filing questions for each of the 20 corpus companies
against the local 640,720-unit evidence index (100 requests total).

| Metric | Result |
|---|---:|
| Mean latency | 117.62 ms |
| p50 latency | 113.17 ms |
| p95 latency | 174.65 ms |
| Maximum latency | 193.92 ms |
| Mean audited tool calls | 1.0 |
| Estimated provider cost | $0.00 |

All 100 requests returned an extractive answer. This benchmark measures runtime behavior and does
not establish answer accuracy. Provider cost is zero because this path uses local deterministic
retrieval and verification, with no hosted model call. Reproduce it with
`python scripts/benchmark_runtime.py`; exact latency depends on hardware and filesystem cache.
