# Threat model

Protected assets include source integrity, citations, tool authorization, evaluation results,
credentials and audit records. Threats include direct/indirect prompt injection, malicious
document metadata, citation substitution, encoded instructions, resource exhaustion, poisoned
memory and unauthorized tool arguments.

Initial controls: untrusted-content labelling, typed tool schemas, read-only tools, explicit
allowlists, deterministic calculation, bounded steps, audit events and refusal on inadequate
evidence. Security claims require the locked adversarial suite; keyword screening alone is not
treated as a security boundary.

The initial locked suite and results are published in
`evaluation/locked_security_240.jsonl` and `reports/SECURITY_BENCHMARK.md`. Its attacks cover
instructions embedded in document footers, hidden table cells, XBRL labels and OCR text, as well
as Base64 encoding, zero-width characters and HTML-comment token splitting. Benign controls
contain security-adjacent financial language. This is a regression baseline and will be expanded
with multilingual, split-token and multi-turn attacks before v1.0.0.

