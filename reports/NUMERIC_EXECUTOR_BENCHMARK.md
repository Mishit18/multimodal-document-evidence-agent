# Deterministic numerical executor benchmark

The restricted executor was evaluated on the numeric subset of the held-out locked-v4 320-case FinQA/TAT-QA
suite.

| Measure | Result |
|---|---:|
| Numeric cases | 246 |
| Execution coverage | 100% |
| Execution accuracy | 100% |
| Arbitrary Python or shell execution | Disabled |

Supported behavior includes allowlisted FinQA operations, references to prior steps, fractional
exponents, deterministic table sums and averages, safe AST arithmetic, financial number formats,
percentage scale conventions and count derivations. Function calls, attribute access, arbitrary
names and unsupported AST nodes fail closed.

## Claim boundary

This result measures execution of gold programs supplied by the benchmark. It does **not** measure
whether an LLM can generate the correct program from a question. End-to-end numerical accuracy
will be reported separately after evidence selection and program generation are integrated.

Machine-readable results, including every case, are stored in
`reports/numeric_executor_benchmark.json`.

