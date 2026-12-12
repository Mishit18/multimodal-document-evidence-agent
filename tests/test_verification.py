from datetime import UTC, datetime

from evidencegraph.contracts import Citation, ContentType, Evidence, SourceIdentity
from evidencegraph.verification import detect_xbrl_conflicts, validate_citations


def evidence(
    identifier: str,
    content: str,
    *,
    concept: str = "us-gaap:Revenue",
    context: str = "FY2025",
    unit: str = "USD",
) -> Evidence:
    source = SourceIdentity(
        document_id="doc",
        accession="a",
        source_url="https://www.sec.gov/doc",
        sha256="e" * 64,
        retrieved_at=datetime.now(UTC),
    )
    return Evidence(
        evidence_id=identifier,
        source=source,
        content_type=ContentType.XBRL,
        content=content,
        metadata={"name": concept, "contextref": context, "unitref": unit},
    )


def test_citation_must_quote_selected_evidence() -> None:
    item = evidence("e1", "Revenue was 45.3 billion")
    valid = Citation(evidence_id="e1", quote="45.3 billion", supports_claim="Revenue")
    invalid = Citation(evidence_id="e1", quote="99 billion", supports_claim="Revenue")
    assert validate_citations([valid], [item])
    assert not validate_citations([invalid], [item])


def test_conflicting_facts_are_detected() -> None:
    conflicts = detect_xbrl_conflicts([evidence("e1", "45.3"), evidence("e2", "46.0")])
    assert len(conflicts) == 1
    assert conflicts[0].values == ("45.3", "46.0")


def test_different_xbrl_contexts_are_not_conflicts() -> None:
    conflicts = detect_xbrl_conflicts(
        [
            evidence("e1", "45.3", context="FY2024"),
            evidence("e2", "46.0", context="FY2025"),
        ]
    )
    assert conflicts == []
