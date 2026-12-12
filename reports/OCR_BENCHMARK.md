# OCR benchmark

The locked container benchmark renders a controlled filing excerpt into an image-only PDF at
144 DPI, parses it through the production PyMuPDF/Tesseract fallback, and compares the extracted
tokens with the source text. It runs inside the same non-root Docker image used by the API.

| Cases | Extraction path | Token recall | Numeric-token recall | Result |
|---:|---|---:|---:|---|
| 1 | `pymupdf_tesseract` | 1.000 | 1.000 | Pass |

The machine-readable result is [`ocr_benchmark.json`](ocr_benchmark.json). GitHub Actions run
[`48970426089`](https://github.com/Mishit18/multimodal-document-evidence-agent/actions/runs/48970426089)
produced the committed artifact from commit `48159d8`.

This is a controlled OCR-path verification, not a claim of broad OCR robustness. Expansion to a
larger degradation set (rotation, blur, compression and complex tables) remains an open release
task.
