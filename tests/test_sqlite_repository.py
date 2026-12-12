import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from evidencegraph.contracts import ContentType, SourceIdentity
from evidencegraph.indexing import build_sqlite_index
from evidencegraph.parsing.models import ParsedDocument, ParsedUnit
from evidencegraph.sqlite_repository import SqliteEvidenceRepository


def write_document(root: Path) -> None:
    source = SourceIdentity(
        document_id="AAPL:0001",
        accession="0001",
        source_url="https://www.sec.gov/filing",
        sha256="c" * 64,
        retrieved_at=datetime.now(UTC),
    )
    document = ParsedDocument(
        source=source,
        title="Sample filing",
        parser_name="fixture",
        parser_version="1",
        units=[
            ParsedUnit(
                unit_id="revenue-unit",
                source=source,
                content_type=ContentType.TEXT,
                content="Cloud revenue increased by twelve percent.",
                section="Revenue",
                element_index=4,
                metadata={"name": "us-gaap:Revenue", "contextref": "FY2025"},
            ),
            ParsedUnit(
                unit_id="risk-unit",
                source=source,
                content_type=ContentType.TEXT,
                content="A supply shortage could disrupt production.",
                section="Risk Factors",
                element_index=5,
            ),
        ],
    )
    root.mkdir(parents=True)
    (root / "filing.json").write_text(document.model_dump_json(), encoding="utf-8")


def write_manifest(path: Path) -> None:
    path.write_text(
        json.dumps(
            {
                "filings": [
                    {
                        "ticker": "AAPL",
                        "accession": "0001",
                        "form": "10-K",
                        "filing_date": "2025-11-01",
                        "report_date": "2025-09-27",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )


def test_index_is_atomic_searchable_and_preserves_provenance(tmp_path: Path) -> None:
    processed = tmp_path / "processed"
    write_document(processed)
    destination = tmp_path / "index" / "evidence.db"
    manifest = tmp_path / "manifest.json"
    write_manifest(manifest)
    counts = build_sqlite_index(processed, destination, manifest)
    repository = SqliteEvidenceRepository(destination)
    results = repository.search("How did cloud revenue change?")
    assert counts == {"documents": 1, "evidence_units": 2}
    assert repository.count() == 2
    assert repository.compatible
    assert results[0].evidence_id == "revenue-unit"
    assert results[0].source.accession == "0001"
    assert results[0].page_or_element == "4"
    assert results[0].metadata["name"] == "us-gaap:Revenue"
    assert not destination.with_suffix(".db.part").exists()
    assert repository.search("cloud revenue", company_tickers=["AAPL"])
    assert repository.search("cloud revenue", company_tickers=["MSFT"]) == []
    assert repository.search("cloud revenue", fiscal_periods=["FY2025"])
    assert repository.search("cloud revenue", fiscal_periods=["2024"]) == []
    document_units = repository.document_units("0001")
    assert [unit.unit_id for unit in document_units] == ["revenue-unit", "risk-unit"]
    assert document_units[0].source.sha256 == "c" * 64


def test_missing_index_abstains_without_creating_a_database(tmp_path: Path) -> None:
    path = tmp_path / "missing.db"
    repository = SqliteEvidenceRepository(path)
    assert repository.count() == 0
    assert repository.search("revenue") == []
    assert not path.exists()


def test_stale_or_corrupt_index_degrades_safely(tmp_path: Path) -> None:
    stale = tmp_path / "stale.db"
    with sqlite3.connect(stale) as connection:
        connection.execute("CREATE TABLE metadata (key TEXT, value TEXT)")
        connection.execute("INSERT INTO metadata VALUES ('schema_version', '1')")
    stale_repository = SqliteEvidenceRepository(stale)
    assert not stale_repository.compatible
    assert stale_repository.count() == 0

    corrupt = tmp_path / "corrupt.db"
    corrupt.write_text("not sqlite", encoding="utf-8")
    corrupt_repository = SqliteEvidenceRepository(corrupt)
    assert not corrupt_repository.compatible
    assert corrupt_repository.search("revenue") == []


def test_query_syntax_is_treated_as_text(tmp_path: Path) -> None:
    processed = tmp_path / "processed"
    write_document(processed)
    destination = tmp_path / "evidence.db"
    build_sqlite_index(processed, destination)
    results = SqliteEvidenceRepository(destination).search('revenue" OR * NOT (')
    assert results[0].evidence_id == "revenue-unit"
