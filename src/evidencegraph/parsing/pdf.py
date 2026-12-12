import io
import re
from hashlib import sha256

import pymupdf
import pytesseract
from PIL import Image

from evidencegraph.contracts import ContentType, SourceIdentity

from .models import ParsedDocument, ParsedUnit

_SPACE = re.compile(r"\s+")


def _clean(text: str) -> str:
    return _SPACE.sub(" ", text).strip()


def _unit_id(source: SourceIdentity, kind: str, page: int, content: str) -> str:
    digest = sha256(f"{source.sha256}:{kind}:{page}:{content}".encode()).hexdigest()[:20]
    return f"{source.document_id}:{kind}:{digest}"


def _ocr(page: pymupdf.Page) -> str:
    pixmap = page.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
    image = Image.open(io.BytesIO(pixmap.tobytes("png")))
    return _clean(pytesseract.image_to_string(image))


def parse_pdf(
    content: bytes,
    source: SourceIdentity,
    *,
    ocr_sparse_pages: bool = True,
    sparse_character_threshold: int = 40,
) -> ParsedDocument:
    document = pymupdf.open(stream=content, filetype="pdf")
    units: list[ParsedUnit] = []
    index = 0
    try:
        title = document.metadata.get("title") or None
        for page_number, page in enumerate(document):
            text = _clean(page.get_text("text"))
            extraction_method = "native"
            if ocr_sparse_pages and len(text) < sparse_character_threshold:
                ocr_text = _ocr(page)
                if len(ocr_text) > len(text):
                    text = ocr_text
                    extraction_method = "ocr"
            if text:
                units.append(
                    ParsedUnit(
                        unit_id=_unit_id(source, "pdf-text", page_number, text),
                        source=source,
                        content_type=ContentType.TEXT,
                        content=text,
                        section=f"PDF page {page_number + 1}",
                        element_index=index,
                        metadata={"page": page_number + 1, "extraction_method": extraction_method},
                    )
                )
                index += 1
            finder = getattr(page, "find_tables", None)
            if finder is None:
                continue
            for table_number, table in enumerate(finder().tables):
                rows = [[_clean(cell or "") for cell in row] for row in table.extract()]
                table_text = "\n".join(" | ".join(row) for row in rows if any(row))
                if not table_text:
                    continue
                units.append(
                    ParsedUnit(
                        unit_id=_unit_id(source, "pdf-table", page_number, table_text),
                        source=source,
                        content_type=ContentType.TABLE,
                        content=table_text,
                        section=f"PDF page {page_number + 1}",
                        element_index=index,
                        metadata={"page": page_number + 1, "table": table_number, "rows": rows},
                    )
                )
                index += 1
    finally:
        document.close()
    return ParsedDocument(
        source=source,
        title=title,
        units=units,
        parser_name="pymupdf_tesseract",
        parser_version="0.1.0",
    )
