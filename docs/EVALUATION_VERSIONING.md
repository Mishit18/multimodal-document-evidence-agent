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
- the historical citation report still uses v2; held-out retrieval and numerical reports use v3.

This is a gold-evidence correction, not a lowered target. The reranked v2 Recall@10 remains above
the locked 0.85 requirement.

## Financial QA acceptance lock v3

The v2 development lock was used for retrieval experiments and the first 20 FinQA cases were used
for local-planner smoke tests. It therefore remains useful development evidence but is no longer a
credible never-tuned-on final acceptance set.

Version 3 deterministically selects 160 FinQA test cases and 160 TAT-QA test-gold cases from the
same pinned upstream revisions. It was generated without opening or manually selecting individual
questions. Training-split examples may be used for demonstrations, but v3 must not be used for
prompt or threshold tuning.

- v3 is `evaluation/locked_financial_qa_320_v3.jsonl`;
- canonical-LF v3 SHA-256 is `17eab53dd8b1bd2f63267526c9a6683034e04609713633e1f9ceceaf8684e4e9`;
- it contains 160 FinQA and 160 TAT-QA cases with 320 unique case identifiers;
- v3 becomes the final acceptance source only after the system configuration is frozen.

The retrieval configuration (`all-MiniLM-L6-v2`, reciprocal-rank fusion and
`BAAI/bge-reranker-base`) and deterministic executor were frozen before their v3 runs. Their
canonical reports now use v3. Natural-language program generation and semantic citation selection
remain development-only and have not consumed v3.

No target changed. This replacement makes the final evaluation stricter by separating development
feedback from held-out acceptance evidence.
