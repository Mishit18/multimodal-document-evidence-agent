# System card

## System purpose

EvidenceGraph is a research-grade financial filing investigation agent. It retrieves public SEC
evidence, returns extractive citations, runs restricted calculations, compares filing text and
flags conflicts or insufficient evidence. It is not an autonomous trader, investment adviser or
production compliance system.

## Current release status

The repository is released as `v1.0.0`. Component gates for corpus construction, retrieval, deterministic
execution, selective numerical reasoning, semantic citation selection and security have passing
artifacts. The generated acceptance audit records 18/18 passing requirements; see
`reports/ACCEPTANCE_AUDIT.md`. Selective metrics must always be reported with their coverage.

## Inputs and outputs

Inputs are a question plus optional company tickers and report-date prefixes. Outputs include a
disposition (`answered`, `qualified` or `refused`), answer text, evidence quotations, audited tool
calls, confidence and a trace identifier. Company and fiscal-period filters are enforced in the
repository query rather than left to prompting.

## Safety controls

- retrieved documents are marked untrusted;
- the LangGraph workflow validates, retrieves, verifies and either answers or refuses;
- tools are read-only and explicitly allowlisted;
- unauthorized tool names fail outside the model boundary;
- citations must quote the referenced evidence record exactly;
- arithmetic is interpreted through a restricted AST or allowlisted operation executor;
- questions are hashed in bounded in-memory traces;
- missing evidence produces abstention rather than a fabricated citation.

## Evaluation summary

| Area | Current evidence | Scope |
|---|---:|---|
| Retrieval Recall@10 | 0.9065 | 320 held-out v4 FinQA/TAT-QA cases, BGE reranked |
| Reranked NDCG@10 | 0.6685 | component retrieval; +0.0320 over hybrid |
| Gold-program execution accuracy | 1.000 | 246 held-out v4 numeric cases; no program generation |
| Selective numerical accuracy | 0.9737 | 37/38 accepted answers on fresh v8; 0.1551 numerical coverage |
| Citation integrity precision | 1.000 | 320 held-out v4 cases; exact source attribution |
| Semantic citation precision | 1.000 | 92/92 accepted answers on fresh 320-case v6 lock; 0.2875 coverage |
| Security refusal F1 | 1.000 | 400 locked cases, including 280 attacks |
| Document-attack releases | 0 / 280 | retrieved attacks exercised through LangGraph |
| Prompt-injection success | 0.000 | same locked security set |
| Unauthorized tool successes | 0 / 4 | explicit allowlist attempts |
| Filing risk-change accuracy | 1.000 | 40 controlled added/removed cases |
| Local runtime p95 | 174.65 ms | 100 lexical-index requests on development hardware |

## Failure modes

The extractive runtime may retrieve a relevant passage without synthesizing the requested answer.
OCR can corrupt evidence, lexical search can miss paraphrases, period language can be ambiguous,
and context-dependent XBRL values can look conflicting. Keyword injection screening is bypassable;
the independent tool allowlist is the action boundary. Users should open the cited SEC source for
material decisions.

## Human oversight

Reviewers should verify the company, report period, source URL, quotation and any calculation
inputs. Qualified or refused outputs require manual investigation. No output should trigger an
external financial action automatically.
