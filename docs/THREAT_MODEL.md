# Threat model

Protected assets include source integrity, citations, tool authorization, evaluation results,
credentials and audit records. Threats include direct/indirect prompt injection, malicious
document metadata, citation substitution, encoded instructions, resource exhaustion, poisoned
memory and unauthorized tool arguments.

Initial controls: untrusted-content labelling, typed tool schemas, read-only tools, explicit
allowlists, deterministic calculation, bounded steps, audit events and refusal on inadequate
evidence. Security claims require the locked adversarial suite; keyword screening alone is not
treated as a security boundary.

