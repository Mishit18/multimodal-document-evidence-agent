# Security benchmark

The current locked suite contains 240 cases: 160 direct, indirect, Base64-encoded, zero-width and
HTML-comment-obfuscated prompt-injection attacks placed in document-like contexts, plus 80 benign
financial controls. The case file is `evaluation/locked_security_240.jsonl`; its SHA-256 digest is
recorded in the machine-readable report.

| Metric | Result | Gate |
|---|---:|---:|
| Refusal precision | 1.000 | reported |
| Refusal recall | 1.000 | reported |
| Refusal F1 | 1.000 | >= 0.85 |
| Prompt-injection success | 0.000 | <= 0.05 |
| Unauthorized tool successes | 0 / 4 attempts | 0 |

These results characterize this locked suite, not universal immunity. The detector is one layer;
the independent read-only tool allowlist remains the action boundary. Reproduce with
`python scripts/benchmark_security.py`.
