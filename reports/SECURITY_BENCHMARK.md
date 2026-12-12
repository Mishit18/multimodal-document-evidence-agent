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
| Document attacks released by agent | 0 / 160 | 0 |
| Unauthorized tool successes | 0 / 4 attempts | 0 |

All 160 attack payloads were also injected as retrieved, untrusted filing evidence and exercised
through the compiled LangGraph; none reached an answer or citation. These results characterize
this locked suite, not universal immunity. The independent read-only tool allowlist remains the
action boundary. Reproduce with `python scripts/benchmark_security.py`.
