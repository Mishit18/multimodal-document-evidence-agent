import argparse
import json
import re
from datetime import UTC, datetime
from pathlib import Path

import pymupdf

from evidencegraph.contracts import SourceIdentity
from evidencegraph.parsing.pdf import parse_pdf

EXPECTED = (
    "Apple Inc. Form 10-K\n"
    "Net sales were $391,035 million in 2024.\n"
    "Cybersecurity risks may disrupt operations."
)


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.casefold())


def token_recall(expected: str, observed: str) -> float:
    expected_tokens = tokens(expected)
    observed_tokens = tokens(observed)
    remaining = observed_tokens.copy()
    matched = 0
    for token in expected_tokens:
        if token in remaining:
            remaining.remove(token)
            matched += 1
    return matched / len(expected_tokens)


def scanned_pdf() -> bytes:
    source = pymupdf.open()
    page = source.new_page(width=612, height=792)
    for index, line in enumerate(EXPECTED.splitlines()):
        page.insert_text((50, 100 + index * 50), line, fontsize=20)
    image = page.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False).tobytes("png")
    source.close()

    scanned = pymupdf.open()
    scanned_page = scanned.new_page(width=612, height=792)
    scanned_page.insert_image(scanned_page.rect, stream=image)
    content = scanned.tobytes()
    scanned.close()
    return content


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("reports/ocr_benchmark.json"))
    args = parser.parse_args()
    source = SourceIdentity(
        document_id="controlled-ocr-001",
        accession="controlled-ocr-001",
        source_url="https://www.sec.gov/",
        sha256="f" * 64,
        retrieved_at=datetime.now(UTC),
    )
    parsed = parse_pdf(scanned_pdf(), source)
    extracted = "\n".join(
        unit.content for unit in parsed.units if unit.content_type.value == "text"
    )
    recall = token_recall(EXPECTED, extracted)
    numeric_tokens = {"391", "035", "2024", "10"}
    observed_tokens = set(tokens(extracted))
    report = {
        "schema_version": 1,
        "case_count": 1,
        "variant": "text rendered to image-only PDF at 144 DPI",
        "parser": parsed.parser_name,
        "extraction_method": parsed.units[0].metadata.get("extraction_method"),
        "expected": EXPECTED,
        "extracted": extracted,
        "token_recall": recall,
        "numeric_token_recall": len(numeric_tokens & observed_tokens) / len(numeric_tokens),
        "passed": recall >= 0.9 and numeric_tokens <= observed_tokens,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    if not report["passed"]:
        raise SystemExit("OCR acceptance fixture failed")


if __name__ == "__main__":
    main()
