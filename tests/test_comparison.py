from datetime import UTC, datetime

from evidencegraph.comparison import compare_filings
from evidencegraph.contracts import ContentType, SourceIdentity
from evidencegraph.parsing.models import ParsedUnit


def unit(
    identifier: str, content: str, period: str, content_type: ContentType = ContentType.TEXT
) -> ParsedUnit:
    return ParsedUnit(
        unit_id=identifier,
        source=SourceIdentity(
            document_id=period,
            accession=period,
            source_url=f"https://www.sec.gov/{period}",
            sha256="a" * 64,
            retrieved_at=datetime.now(UTC),
        ),
        content_type=content_type,
        content=content,
        section="Risk Factors",
        element_index=0,
    )


def test_comparison_detects_added_and_removed_sentences() -> None:
    result = compare_filings(
        [unit("old", "Demand may decline. Supply is stable.", "2024")],
        [
            unit(
                "new",
                "Demand may decline. A cybersecurity breach could disrupt operations.",
                "2025",
            )
        ],
    )
    assert [change.sentence for change in result.added] == [
        "A cybersecurity breach could disrupt operations."
    ]
    assert [change.sentence for change in result.removed] == ["Supply is stable."]


def test_risk_changes_are_traceable_to_source_units() -> None:
    result = compare_filings(
        [unit("old-risk", "Regulatory uncertainty may increase.", "2024")],
        [unit("new-risk", "A material weakness could cause reporting failure.", "2025")],
    )
    assert {(change.change, change.evidence_id) for change in result.risk_changes} == {
        ("added", "new-risk"),
        ("removed", "old-risk"),
    }
    assert all(change.matched_terms for change in result.risk_changes)


def test_case_and_whitespace_only_changes_are_ignored() -> None:
    result = compare_filings(
        [unit("old", "Supply chain disruption is possible.", "2024")],
        [unit("new", "  SUPPLY chain   disruption is possible.  ", "2025")],
    )
    assert result.added == ()
    assert result.removed == ()
    assert result.risk_changes == ()


def test_xbrl_context_is_not_treated_as_narrative_risk_text() -> None:
    result = compare_filings(
        [],
        [
            unit(
                "xbrl-context",
                "InvestigationMember 2025-01-01 us-gaap:RiskMember",
                "2025",
                ContentType.XBRL,
            )
        ],
    )
    assert result.added == ()
    assert result.risk_changes == ()


def test_misclassified_inline_xbrl_header_is_ignored() -> None:
    result = compare_filings(
        [],
        [
            unit(
                "hidden-header",
                "false http://fasb.org/us-gaap/2024 us-gaap:RiskMember "
                "us-gaap:InvestigationMember us-gaap:RevenueMember",
                "2025",
            )
        ],
    )
    assert result.added == ()
