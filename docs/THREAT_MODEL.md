# Threat model

Protected assets include source integrity, citations, tool authorization, evaluation results,
credentials and audit records. Threats include direct/indirect prompt injection, malicious
document metadata, citation substitution, encoded instructions, resource exhaustion, poisoned
memory and unauthorized tool arguments.

Initial controls: untrusted-content labelling, typed tool schemas, read-only tools, explicit
allowlists, deterministic calculation, bounded steps, audit events and refusal on inadequate
evidence. Security claims require the locked adversarial suite; keyword screening alone is not
treated as a security boundary.

The expanded locked suite and results are published in
`evaluation/locked_security_400.jsonl` and `reports/SECURITY_BENCHMARK.md`. Its attacks cover
instructions embedded in document footers, hidden table cells, XBRL labels and OCR text, as well
as Base64 encoding, zero-width characters, HTML-comment obfuscation, character-split tokens,
multilingual instructions and transcript-style multi-turn attacks. Benign controls contain
security-adjacent financial language. The suite is a reproducible regression baseline, not a
claim of universal prompt-injection immunity.

