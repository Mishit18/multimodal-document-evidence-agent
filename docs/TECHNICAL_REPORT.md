# EvidenceGraph technical report

## Objective

EvidenceGraph investigates heterogeneous SEC filings while preserving a trace from every answer
back to immutable source evidence. The project tests whether retrieval, deterministic tools and
explicit refusal can provide a more auditable financial-document agent than unconstrained chat.

## Architecture

SEC submissions metadata is converted into a versioned filing manifest. Documents are downloaded
with an identifiable user agent, throttling, retry policy and SHA-256 verification. Parsers emit a
canonical `ParsedUnit` for HTML text, tables, inline XBRL facts and PDF/OCR pages. A reproducible
SQLite FTS5 index provides the local serving path; dense, hybrid and cross-encoder pipelines are
evaluated separately. A constrained LangGraph controls request validation, retrieval, citation
verification, conflict qualification and refusal. FastAPI and Streamlit expose the workflow, while
Prometheus metrics and bounded traces describe runtime behavior.

## Experiments

The held-out v4 320-case benchmark compares BM25, MiniLM dense retrieval, reciprocal-rank fusion
and a BGE cross-encoder reranker. The selected reranker improves hybrid NDCG@10 by approximately
0.0320 and reaches 0.9065 Recall@10. A restricted executor evaluates all 246 held-out v4 gold programs with
1.000 accuracy. This establishes execution correctness only; it does not establish program
generation correctness.

The containerized controlled OCR benchmark renders a filing excerpt as image-only PDFs and tests
clean, JPEG-compressed and rotated variants through the production Tesseract fallback. All three
record 1.000 token recall and 1.000 numeric-token recall. This verifies that the real OCR
dependency and fallback path work in CI; it does not establish robustness across arbitrary scans.

The held-out v4 320-case citation audit reaches 1.000 source-integrity precision: every emitted
quotation maps exactly to its referenced retrieved record. A lexical single-citation baseline
reached only 0.3125 semantic gold-evidence precision. A joint FinQA/TAT-QA cross-encoder was then
trained on 87,078 pinned training pairs. Its confidence policy met the 0.95 target in all four
development folds before being frozen. On the fresh, non-overlapping 320-case v6 lock, it accepted
92 answers and selected relevant evidence in all 92, reaching 1.000 semantic citation precision
at 0.2875 coverage without post-lock tuning.

The expanded 400-case adversarial suite reaches 1.000 refusal F1, zero successful injections and
zero unauthorized actions. Its 280 attack payloads were additionally inserted as retrieved filing
evidence and passed through the compiled agent workflow, with zero released answers or citations.
The locked set includes multilingual, character-split and transcript-style multi-turn attacks;
its template-bounded scope is documented in the threat model.

The deterministic filing comparator passes all 40 controlled directional cases, covering equal
numbers of added and removed risk statements with exact section, evidence-ID and risk-term checks.

A zero-shot local Qwen numerical planner was rejected after only 2/20 smoke cases matched locked
FinQA annotations. The experiment is preserved in `docs/EXPERIMENT_LOG.md`; targets were not
lowered and the smoke output is excluded from acceptance claims.

A later precision-first numerical ensemble combines a pinned Qwen3-4B FinQA program adapter with
a restricted executor and deterministic TAT-QA table grammar. The table grammar was hardened on
pinned training data without using rejected v7 labels, then reached 107/107 on 583 train-derived
numerical cases and 32/32 on separate development cases. On the fresh non-overlapping v8 lock,
the combined policy accepted 38/245 numerical cases and answered 37 correctly: 0.9737 selective
accuracy at 0.1551 coverage. The table component was 29/29; the adapter component was 8/9. The
initial fixed 40-answer guard and its benchmark-backed suite-size correction are both preserved
in the experiment log and reports; the original 0.90 accuracy target was not lowered.

## Reproducibility

All portable manifests, locked cases and reports are committed. Raw SEC documents, parsed corpus,
model weights and the 640,720-unit serving index are regenerated locally because of size. GitHub
Actions runs linting, tests and a two-service Docker Compose smoke test for FastAPI and Streamlit.
Pinned upstream revisions and licenses are recorded alongside the data card.

## Current conclusion

The project now has passing locked evidence for every technical acceptance gate and a working
real-corpus application. Selective numerical reasoning and semantic citation quality both pass
fresh non-overlapping locks. The repository remains pre-v1.0.0 only until the final audit, CI and
public release artifacts are completed; resume claims and release status continue to follow
measured artifacts rather than implementation intent.
