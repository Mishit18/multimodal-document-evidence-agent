from datetime import UTC, datetime
from pathlib import Path

from evidencegraph.contracts import ContentType, SourceIdentity
from evidencegraph.parsing.sec_html import parse_sec_html


def source() -> SourceIdentity:
    return SourceIdentity(
        document_id="sample",
        accession="0001-26-000001",
        source_url="https://www.sec.gov/sample.htm",
        sha256="a" * 64,
        retrieved_at=datetime.now(UTC),
    )


def test_extracts_text_table_and_inline_xbrl() -> None:
    content = Path("tests/fixtures/sample_filing.html").read_bytes()
    parsed = parse_sec_html(content, source())
    types = {unit.content_type for unit in parsed.units}
    assert types == {ContentType.TEXT, ContentType.TABLE, ContentType.XBRL}
    table = next(unit for unit in parsed.units if unit.content_type == ContentType.TABLE)
    assert table.metadata["row_count"] == 3
    assert table.section == "Revenue"
    fact = next(unit for unit in parsed.units if unit.content_type == ContentType.XBRL)
    assert fact.metadata["name"] == "us-gaap:Revenue"
    assert fact.metadata["contextref"] == "FY2025"


def test_parser_is_deterministic() -> None:
    content = Path("tests/fixtures/sample_filing.html").read_bytes()
    first = parse_sec_html(content, source())
    second = parse_sec_html(content, source())
    assert [unit.unit_id for unit in first.units] == [unit.unit_id for unit in second.units]
