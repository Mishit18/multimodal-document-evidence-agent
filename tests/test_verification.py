from datetime import UTC, datetime

from evidencegraph.contracts import Citation, ContentType, Evidence, SourceIdentity
from evidencegraph.verification import detect_xbrl_conflicts, validate_citations


def evidence(identifier: str, content: str, section: str = "Revenue:FY2025") -> Evidence:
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
        section=section,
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
