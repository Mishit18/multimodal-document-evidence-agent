# Numerical label audit

This audit executes each FinQA gold program and compares its result separately with the
normalized benchmark answer and the human-facing display answer.

| Dataset | Cases | Program/normalized agreement | Program/display agreement | Conflicts |
|---|---:|---:|---:|---:|
| `evaluation/development_financial_qa_320_corrected.jsonl` | 159 | 1.0000 | 0.8846 | 18 |
| `evaluation/locked_financial_qa_320_v4.jsonl` | 155 | 1.0000 | 0.9276 | 11 |

The deterministic executor gate uses the normalized answer that is consistent with
the executable gold program. Display-answer agreement is reported separately. These
conflicts mean FinQA display labels cannot be treated as an unqualified end-to-end
program-generation oracle without explicit adjudication.
