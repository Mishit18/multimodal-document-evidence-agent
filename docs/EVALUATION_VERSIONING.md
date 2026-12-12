# Evaluation versioning

## Financial QA lock v2

The original lock attempted to identify FinQA table evidence by comparing FinQA's synthesized
`gold_inds` prose with raw table-row strings. This omitted authoritative calculation rows—for
example, the Canada and total rows containing 60 and 243—from case `finqa-dev-0002`, even though
FinQA provides `ann_table_rows` directly.

Version 2 preserves all 320 case identifiers, questions, candidate units, answers and programs. It
changes evidence identifiers for 81 FinQA cases by using `ann_table_rows` and `ann_text_rows`, with
the v1 matching logic retained only for seven legacy cases lacking direct annotations. TAT-QA cases
are unchanged.

- v1 is retained at `evaluation/locked_financial_qa_320.jsonl` for audit history;
- v2 is `evaluation/locked_financial_qa_320_v2.jsonl`;
- canonical-LF v2 SHA-256 is `f7a0566630e436f3a7ac2ee3bd462c5bdb58cd36e24995fdb153904379b83bad`;
- current retrieval, citation and numerical reports use v2.

This is a gold-evidence correction, not a lowered target. The reranked v2 Recall@10 remains above
the locked 0.85 requirement.
