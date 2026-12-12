import re
import warnings
from hashlib import sha256

from bs4 import BeautifulSoup, Tag, XMLParsedAsHTMLWarning

from evidencegraph.contracts import ContentType, SourceIdentity

from .models import ParsedDocument, ParsedUnit

_WHITESPACE = re.compile(r"\s+")
_BLOCK_TAGS = {"p", "div", "section", "article", "h1", "h2", "h3", "h4", "h5", "h6"}


def _clean(text: str) -> str:
    return _WHITESPACE.sub(" ", text).strip()


def _unit_id(source: SourceIdentity, kind: str, index: int, content: str) -> str:
    digest = sha256(f"{source.sha256}:{kind}:{index}:{content}".encode()).hexdigest()[:20]
    return f"{source.document_id}:{kind}:{digest}"


def _table_content(table: Tag) -> tuple[str, list[list[str]]]:
    rows = []
    for row in table.find_all("tr"):
        cells = [_clean(cell.get_text(" ", strip=True)) for cell in row.find_all(["th", "td"])]
        if cells:
            rows.append(cells)
    return "\n".join(" | ".join(row) for row in rows), rows


def parse_sec_html(content: bytes, source: SourceIdentity) -> ParsedDocument:
    # Inline-XBRL is often XHTML with an XML declaration. HTML parsing is deliberate because
    # public filings contain recoverable HTML irregularities and namespaced inline facts.
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)
        soup = BeautifulSoup(content, "lxml")
    for tag in soup.find_all(["script", "style", "noscript"]):
        tag.decompose()
    title = _clean(soup.title.get_text(" ", strip=True)) if soup.title else None
    units: list[ParsedUnit] = []
    current_section: str | None = None
    seen_text: set[str] = set()
    index = 0
    for element in soup.find_all(True):
        name = element.name.lower()
        if name in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            heading = _clean(element.get_text(" ", strip=True))
            if heading:
                current_section = heading[:300]
        if name == "table":
            table_text, rows = _table_content(element)
            if table_text and table_text not in seen_text:
                units.append(
                    ParsedUnit(
                        unit_id=_unit_id(source, "table", index, table_text),
                        source=source,
                        content_type=ContentType.TABLE,
                        content=table_text,
                        section=current_section,
                        element_index=index,
                        metadata={"rows": rows, "row_count": len(rows)},
                    )
                )
                seen_text.add(table_text)
                index += 1
            continue
        if name.startswith("ix:") or name in {"nonfraction", "nonnumeric"}:
            fact = _clean(element.get_text(" ", strip=True))
            if fact:
                metadata = {
                    key: element.attrs.get(key)
                    for key in ("name", "contextref", "unitref", "decimals", "scale", "sign")
                    if element.attrs.get(key) is not None
                }
                fact_key = f"{metadata.get('name')}:{metadata.get('contextref')}:{fact}"
                if fact_key not in seen_text:
                    units.append(
                        ParsedUnit(
                            unit_id=_unit_id(source, "xbrl", index, fact_key),
                            source=source,
                            content_type=ContentType.XBRL,
                            content=fact,
                            section=current_section,
                            element_index=index,
                            metadata=metadata,
                        )
                    )
                    seen_text.add(fact_key)
                    index += 1
            continue
        if name in _BLOCK_TAGS and not element.find(_BLOCK_TAGS | {"table"}):
            text = _clean(element.get_text(" ", strip=True))
            if len(text) >= 40 and text not in seen_text:
                units.append(
                    ParsedUnit(
                        unit_id=_unit_id(source, "text", index, text),
                        source=source,
                        content_type=ContentType.TEXT,
                        content=text,
                        section=current_section,
                        element_index=index,
                    )
                )
                seen_text.add(text)
                index += 1
    return ParsedDocument(
        source=source,
        title=title,
        units=units,
        parser_name="sec_html",
        parser_version="0.1.0",
    )
