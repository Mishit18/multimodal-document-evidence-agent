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
- v2 reports are retained only in git history; canonical reports now use v4.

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
were first evaluated on v3. Those results are retained in git history; v4 supersedes them after the
upstream-label correction. Natural-language program generation remains development-only.

## Financial QA acceptance lock v4

Post-run audit found that FinQA's `ann_text_rows` can be incomplete even when the same record's
authoritative `gold_inds` contains additional directly supporting evidence. For example, the
Solexa price-per-share case labels a goodwill passage in `ann_text_rows`, while `gold_inds` also
identifies the transaction passage containing both required operands.

Version 4 preserves every v3 case ID, question, candidate unit, answer, program and metadata. It
unions valid `gold_inds` identifiers with annotation-row identifiers, changing only the relevant
evidence list in 17 of 320 cases.

- v4 is `evaluation/locked_financial_qa_320_v4.jsonl`;
- canonical-LF v4 SHA-256 is `f2924f6bebd0a459cd98a1fdb6d76684bc23dad104fbd39f3799febbe32b57af`;
- an automated regression test proves that only `relevant_unit_ids` changed from v3;
- v4 supersedes v3 for canonical retrieval, numerical and citation reports.

This is an upstream-label completeness correction, not target tuning: no system output was added
to the gold labels, and all additions come from the pinned source record's own `gold_inds` keys.

The same union rule is applied to the separate development set at
`evaluation/development_financial_qa_320_corrected.jsonl` (canonical-LF SHA-256
`39031c51779809c46a5783b333cf6e10073c291a29be142680e3a3a134fe1e57`). Development experiments
must use that file; final acceptance runs must use v4.

No target changed. This replacement makes the final evaluation stricter by separating development
feedback from held-out acceptance evidence.

## Financial QA acceptance lock v6

The first domain-trained citation policy was evaluated once on v5 and rejected at 0.9355
precision. V5 remains immutable and cannot be used for threshold or model tuning. A replacement
multisource reranker was trained only from the pinned upstream training splits and promoted only
after its frozen confidence policy reached at least 0.95 precision in each of four folds of the
separate development suite.

Version 6 was generated deterministically from the pinned test/test-gold sources, excluding every
case ID in both v4 and v5. It was frozen before any system evaluation.

- v6 is `evaluation/locked_financial_qa_320_v6.jsonl`;
- canonical-LF v6 SHA-256 is
  `2b1da3ba8d9dc682b5ea89a1e5991e9ad33c735ef646d47d9857638bf554a2b8`;
- it contains 160 FinQA and 160 TAT-QA cases with 320 unique case identifiers;
- it has zero case-ID overlap with v4 and v5;
- the frozen policy is recorded in `reports/multisource_reranker_development.json`.

V6 may be evaluated once with that exact policy. A failure rejects the policy; it does not permit
threshold adjustment on v6.

## Financial QA numerical acceptance lock v7

The selective numerical ensemble and its minimum coverage were frozen in commit `88b7c2b` using
only the separate development suite. Version 7 was then generated deterministically from the
pinned FinQA test and TAT-QA test-gold sources, excluding every case ID in v4, v5 and v6. It was
frozen before either numerical component was evaluated.

- v7 is `evaluation/locked_financial_qa_320_v7.jsonl`;
- canonical-LF v7 SHA-256 is
  `d020b32443c37a868b3dc6fddde127a1edb4be18a3547d9117878acadb6d5771`;
- it contains 160 FinQA and 160 TAT-QA cases with 320 unique case identifiers;
- it has zero case-ID overlap with the development suite or v4, v5 and v6;
- the frozen policy and full development evidence are recorded in
  `reports/numeric_policy_development.json`.

V7 may be evaluated once with that exact policy. A failure rejects the policy; it does not permit
threshold, prompt or rule adjustment on v7.

## Financial QA numerical acceptance lock v8

The hardened deterministic table policy was developed without using v7 labels and frozen in
commit `daa7dec`. Version 8 was then generated deterministically from the remaining pinned FinQA
test and TAT-QA test-gold records, excluding every case ID in v4 through v7.

- v8 is `evaluation/locked_financial_qa_320_v8.jsonl`;
- canonical-LF v8 SHA-256 is
  `d20469eba6b8a8765bc6dbc14102584c91400e1103971a655aa2589556d11c87`;
- it contains 160 FinQA and 160 TAT-QA cases with 320 unique case identifiers;
- it has zero case-ID overlap with the development suite or v4 through v7;
- the exact pre-lock development evidence is `reports/numeric_policy_v8_development.json`.

V8 may be evaluated once with the exact frozen policy. Failure rejects the policy and cannot be
used to tune or reinterpret v8.
