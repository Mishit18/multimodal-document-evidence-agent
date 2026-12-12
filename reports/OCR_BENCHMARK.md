# OCR benchmark

The locked container benchmark renders a controlled filing excerpt into image-only PDFs, applies
three controlled raster degradations, parses them through the production PyMuPDF/Tesseract
fallback, and compares the extracted tokens with the source text. It runs inside the same non-root
Docker image used by the API.

| Cases | Variants | Extraction path | Minimum token recall | Minimum numeric-token recall | Result |
|---:|---|---|---:|---:|---|
| 3 | clean 144 DPI, JPEG quality 55, 1° rotation | `pymupdf_tesseract` | 1.000 | 1.000 | Pass |

The machine-readable result is [`ocr_benchmark.json`](ocr_benchmark.json). GitHub Actions run
[`48971103982`](https://github.com/Mishit18/multimodal-document-evidence-agent/actions/runs/48971103982)
produced the committed artifact from commit `261c082`.

This is a controlled OCR-path verification, not a claim of broad OCR robustness. Expansion to
blur, low-resolution scans, handwriting and complex tables remains an open research task.
