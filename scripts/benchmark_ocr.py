import argparse
import io
import json
import re
from datetime import UTC, datetime
from pathlib import Path

import pymupdf
from PIL import Image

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


VARIANTS = ("clean_144_dpi", "jpeg_quality_55", "rotated_1_degree")


def scanned_pdf(variant: str) -> bytes:
    source = pymupdf.open()
    page = source.new_page(width=612, height=792)
    for index, line in enumerate(EXPECTED.splitlines()):
        page.insert_text((50, 100 + index * 50), line, fontsize=20)
    raster = page.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False).tobytes("png")
    source.close()

    image = Image.open(io.BytesIO(raster)).convert("RGB")
    output = io.BytesIO()
    if variant == "clean_144_dpi":
        image.save(output, format="PNG")
    elif variant == "jpeg_quality_55":
        image.save(output, format="JPEG", quality=55, optimize=True)
    elif variant == "rotated_1_degree":
        image.rotate(1, resample=Image.Resampling.BICUBIC, expand=True, fillcolor="white").save(
            output, format="PNG"
        )
    else:
        raise ValueError(f"unknown OCR variant: {variant}")

    scanned = pymupdf.open()
    scanned_page = scanned.new_page(width=612, height=792)
    scanned_page.insert_image(scanned_page.rect, stream=output.getvalue())
    content = scanned.tobytes()
    scanned.close()
    return content


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("reports/ocr_benchmark.json"))
    args = parser.parse_args()
    numeric_tokens = {"391", "035", "2024", "10"}
    cases = []
    for index, variant in enumerate(VARIANTS, start=1):
        source = SourceIdentity(
            document_id=f"controlled-ocr-{index:03d}",
            accession=f"controlled-ocr-{index:03d}",
            source_url="https://www.sec.gov/",
            sha256=f"{index:x}" * 64,
            retrieved_at=datetime.now(UTC),
        )
        parsed = parse_pdf(scanned_pdf(variant), source)
        extracted = "\n".join(
            unit.content for unit in parsed.units if unit.content_type.value == "text"
        )
        recall = token_recall(EXPECTED, extracted)
        observed_tokens = set(tokens(extracted))
        numeric_recall = len(numeric_tokens & observed_tokens) / len(numeric_tokens)
        cases.append(
            {
                "variant": variant,
                "parser": parsed.parser_name,
                "extraction_method": parsed.units[0].metadata.get("extraction_method"),
                "extracted": extracted,
                "token_recall": recall,
                "numeric_token_recall": numeric_recall,
                "passed": recall >= 0.9 and numeric_tokens <= observed_tokens,
            }
        )
    report = {
        "schema_version": 2,
        "case_count": len(cases),
        "expected": EXPECTED,
        "minimum_token_recall": min(case["token_recall"] for case in cases),
        "minimum_numeric_token_recall": min(
            case["numeric_token_recall"] for case in cases
        ),
        "passed": all(case["passed"] for case in cases),
        "cases": cases,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    if not report["passed"]:
        raise SystemExit("OCR acceptance fixture failed")


if __name__ == "__main__":
    main()
