from datetime import UTC, datetime

import pymupdf
import pytest

from evidencegraph.contracts import SourceIdentity
from evidencegraph.parsing import pdf
from evidencegraph.parsing.pdf import parse_pdf


def source() -> SourceIdentity:
    return SourceIdentity(
        document_id="sample-pdf",
        accession="0001",
        source_url="https://www.sec.gov/sample.pdf",
        sha256="b" * 64,
        retrieved_at=datetime.now(UTC),
    )


def make_text_pdf() -> bytes:
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "Revenue increased to $125 million in 2025.")
    content = document.tobytes()
    document.close()
    return content


def test_native_pdf_text_has_page_provenance() -> None:
    parsed = parse_pdf(make_text_pdf(), source(), ocr_sparse_pages=False)
    assert parsed.parser_name == "pymupdf_tesseract"
    assert parsed.units[0].content == "Revenue increased to $125 million in 2025."
    assert parsed.units[0].metadata == {"page": 1, "extraction_method": "native"}


def test_ocr_fallback_can_be_disabled_deterministically() -> None:
    document = pymupdf.open()
    document.new_page()
    content = document.tobytes()
    document.close()
    parsed = parse_pdf(content, source(), ocr_sparse_pages=False)
    assert parsed.units == []


def test_sparse_page_uses_ocr_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    document = pymupdf.open()
    document.new_page()
    content = document.tobytes()
    document.close()
    monkeypatch.setattr(pdf, "_ocr", lambda page: "Scanned filing revenue was $90 million.")
    parsed = parse_pdf(content, source())
    assert parsed.units[0].content == "Scanned filing revenue was $90 million."
    assert parsed.units[0].metadata["extraction_method"] == "ocr"
