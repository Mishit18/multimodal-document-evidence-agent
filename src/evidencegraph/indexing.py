import json
import sqlite3
from collections.abc import Iterable
from pathlib import Path

from .parsing.models import ParsedDocument

SCHEMA_VERSION = 2


def parsed_documents(paths: Iterable[Path]) -> Iterable[ParsedDocument]:
    for path in paths:
        yield ParsedDocument.model_validate_json(path.read_text(encoding="utf-8"))


def build_sqlite_index(
    processed_root: Path, destination: Path, manifest_path: Path | None = None
) -> dict[str, int]:
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".part")
    temporary.unlink(missing_ok=True)
    counts = {"documents": 0, "evidence_units": 0}
    filing_metadata = {}
    if manifest_path is not None:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        filing_metadata = {item["accession"]: item for item in manifest["filings"]}
    with sqlite3.connect(temporary) as connection:
        connection.executescript(
            """
            PRAGMA journal_mode = WAL;
            PRAGMA synchronous = NORMAL;
            CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE evidence (
                unit_id TEXT PRIMARY KEY,
                document_id TEXT NOT NULL,
                accession TEXT NOT NULL,
                source_url TEXT NOT NULL,
                sha256 TEXT NOT NULL,
                retrieved_at TEXT NOT NULL,
                ticker TEXT NOT NULL,
                form TEXT,
                filing_date TEXT,
                report_date TEXT,
                content_type TEXT NOT NULL,
                content TEXT NOT NULL,
                section TEXT,
                page_or_element TEXT,
                metadata_json TEXT NOT NULL
            );
            CREATE VIRTUAL TABLE evidence_fts USING fts5(
                content,
                section,
                content='evidence',
                content_rowid='rowid',
                tokenize='porter unicode61'
            );
            """
        )
        connection.execute(
            "INSERT INTO metadata(key, value) VALUES ('schema_version', ?)",
            (str(SCHEMA_VERSION),),
        )
        for document in parsed_documents(sorted(processed_root.rglob("*.json"))):
            filing = filing_metadata.get(document.source.accession, {})
            ticker = filing.get("ticker", document.source.document_id.split(":", 1)[0])
            rows = [
                (
                    unit.unit_id,
                    unit.source.document_id,
                    unit.source.accession,
                    str(unit.source.source_url),
                    unit.source.sha256,
                    unit.source.retrieved_at.isoformat(),
                    ticker,
                    filing.get("form"),
                    filing.get("filing_date"),
                    filing.get("report_date"),
                    unit.content_type.value,
                    unit.content,
                    unit.section,
                    str(unit.element_index),
                    json.dumps(unit.metadata, sort_keys=True),
                )
                for unit in document.units
            ]
            connection.executemany(
                """
                INSERT INTO evidence(
                    unit_id, document_id, accession, source_url, sha256, retrieved_at,
                    ticker, form, filing_date, report_date, content_type, content, section,
                    page_or_element, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
            counts["documents"] += 1
            counts["evidence_units"] += len(rows)
        connection.execute("INSERT INTO evidence_fts(evidence_fts) VALUES ('rebuild')")
        connection.execute(
            "INSERT INTO metadata(key, value) VALUES ('counts', ?)",
            (json.dumps(counts, sort_keys=True),),
        )
        connection.execute("PRAGMA optimize")
    connection.close()
    temporary.replace(destination)
    return counts
