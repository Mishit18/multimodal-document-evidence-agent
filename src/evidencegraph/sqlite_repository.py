import json
import re
import sqlite3
from pathlib import Path

from .contracts import ContentType, Evidence, SourceIdentity
from .indexing import SCHEMA_VERSION
from .parsing.models import ParsedUnit
from .retrieval.bm25 import tokenize

_STOPWORDS = {
    "a",
    "an",
    "and",
    "did",
    "for",
    "how",
    "in",
    "is",
    "of",
    "on",
    "the",
    "to",
    "was",
    "what",
    "when",
    "where",
    "which",
    "who",
    "why",
}
_SAFE_TOKEN = re.compile(r"^[a-z0-9]+$")


class SqliteEvidenceRepository:
    """Read-only FTS5 evidence repository backed by a reproducible local index."""

    def __init__(self, path: Path) -> None:
        self.path = path.resolve()

    @property
    def available(self) -> bool:
        return self.path.is_file()

    @property
    def compatible(self) -> bool:
        if not self.available:
            return False
        try:
            with self._connect() as connection:
                row = connection.execute(
                    "SELECT value FROM metadata WHERE key = 'schema_version'"
                ).fetchone()
        except sqlite3.DatabaseError:
            return False
        return row is not None and int(row[0]) == SCHEMA_VERSION

    def count(self) -> int:
        if not self.compatible:
            return 0
        with self._connect() as connection:
            row = connection.execute("SELECT COUNT(*) FROM evidence").fetchone()
        return int(row[0])

    def search(
        self,
        query: str,
        limit: int = 10,
        company_tickers: list[str] | None = None,
        fiscal_periods: list[str] | None = None,
    ) -> list[Evidence]:
        if not self.compatible:
            return []
        terms = [
            term
            for term in tokenize(query)
            if term not in _STOPWORDS and _SAFE_TOKEN.fullmatch(term)
        ]
        if not terms:
            return []
        match_query = " OR ".join(f'"{term}"' for term in dict.fromkeys(terms))
        tickers = [ticker.upper() for ticker in (company_tickers or [])]
        ticker_clause = ""
        parameters: list[object] = [match_query]
        if tickers:
            ticker_clause = " AND (" + " OR ".join("e.document_id LIKE ?" for _ in tickers) + ")"
            parameters.extend(f"{ticker}:%" for ticker in tickers)
        normalized_periods = [
            period.upper().removeprefix("FY") for period in (fiscal_periods or [])
        ]
        period_clause = ""
        if normalized_periods:
            period_clause = (
                " AND (" + " OR ".join("e.report_date LIKE ?" for _ in normalized_periods) + ")"
            )
            parameters.extend(f"{period}%" for period in normalized_periods)
        parameters.append(min(max(limit, 1), 20))
        with self._connect() as connection:
            rows = connection.execute(
                f"""
                SELECT e.unit_id, e.document_id, e.accession, e.source_url, e.sha256,
                       e.retrieved_at, e.content_type, e.content, e.section,
                       e.page_or_element, e.metadata_json, bm25(evidence_fts) AS rank_score
                FROM evidence_fts
                JOIN evidence AS e ON e.rowid = evidence_fts.rowid
                WHERE evidence_fts MATCH ? {ticker_clause} {period_clause}
                ORDER BY rank_score, e.unit_id
                LIMIT ?
                """,
                parameters,
            ).fetchall()
        return [
            Evidence(
                evidence_id=row["unit_id"],
                source=SourceIdentity(
                    document_id=row["document_id"],
                    accession=row["accession"],
                    source_url=row["source_url"],
                    sha256=row["sha256"],
                    retrieved_at=row["retrieved_at"],
                ),
                content_type=ContentType(row["content_type"]),
                content=row["content"],
                section=row["section"],
                page_or_element=row["page_or_element"],
                score=1.0 / (1.0 + abs(float(row["rank_score"]))),
                untrusted=True,
                metadata=json.loads(row["metadata_json"]),
            )
            for row in rows
        ]

    def document_units(self, accession: str) -> list[ParsedUnit]:
        if not self.compatible:
            return []
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT unit_id, document_id, accession, source_url, sha256, retrieved_at,
                       content_type, content, section, page_or_element, metadata_json
                FROM evidence
                WHERE accession = ?
                ORDER BY CAST(page_or_element AS INTEGER), unit_id
                """,
                (accession,),
            ).fetchall()
        return [
            ParsedUnit(
                unit_id=row["unit_id"],
                source=SourceIdentity(
                    document_id=row["document_id"],
                    accession=row["accession"],
                    source_url=row["source_url"],
                    sha256=row["sha256"],
                    retrieved_at=row["retrieved_at"],
                ),
                content_type=ContentType(row["content_type"]),
                content=row["content"],
                section=row["section"],
                element_index=int(row["page_or_element"]),
                metadata=json.loads(row["metadata_json"]),
            )
            for row in rows
        ]

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(f"file:{self.path.as_posix()}?mode=ro", uri=True)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA query_only = ON")
        return connection
