import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

from evidencegraph.contracts import SourceIdentity
from evidencegraph.parsing.sec_html import parse_sec_html


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=Path("data/manifests/sec_filings.json"))
    parser.add_argument(
        "--checksums",
        type=Path,
        default=Path("data/manifests/document_checksums.json"),
    )
    parser.add_argument("--output-root", type=Path, default=Path("data/processed/sec"))
    parser.add_argument("--report", type=Path, default=Path("reports/parsing_summary.json"))
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    checksums = json.loads(args.checksums.read_text(encoding="utf-8"))
    filing_by_accession = {item["accession"]: item for item in manifest["filings"]}
    counts = {"documents": 0, "text": 0, "table": 0, "xbrl": 0, "image": 0}
    args.output_root.mkdir(parents=True, exist_ok=True)
    for item in checksums["files"]:
        if item["accession"] not in filing_by_accession:
            raise ValueError(f"checksum entry is absent from manifest: {item['accession']}")
        source = SourceIdentity(
            document_id=f"{item['ticker']}:{item['accession']}",
            accession=item["accession"],
            source_url=item["source_url"],
            sha256=item["sha256"],
            retrieved_at=datetime.now(UTC),
        )
        parsed = parse_sec_html(Path(item["local_path"]).read_bytes(), source)
        destination = args.output_root / item["ticker"] / f"{item['accession']}.json"
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(parsed.model_dump_json(), encoding="utf-8")
        counts["documents"] += 1
        for unit in parsed.units:
            counts[unit.content_type.value] += 1
    summary = {
        "schema_version": 1,
        "parser": "sec_html@0.1.0",
        "manifest_documents": len(manifest["filings"]),
        "counts": counts,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
