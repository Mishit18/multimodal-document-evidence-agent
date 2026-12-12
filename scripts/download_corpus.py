import argparse
from pathlib import Path

from evidencegraph.config import get_settings
from evidencegraph.corpus import materialize_corpus
from evidencegraph.sec_client import SecClient


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=Path("data/manifests/sec_filings.json"))
    parser.add_argument("--output-root", type=Path, default=Path("data/raw/sec"))
    parser.add_argument(
        "--report",
        type=Path,
        default=Path("data/manifests/document_checksums.json"),
    )
    args = parser.parse_args()
    client = SecClient(get_settings().sec_user_agent)
    try:
        report = materialize_corpus(args.manifest, args.output_root, client)
    finally:
        client.close()
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(report.model_dump_json(indent=2), encoding="utf-8")
    total_bytes = sum(item.bytes for item in report.files)
    print(f"materialized {len(report.files)} filings ({total_bytes / 1_000_000:.1f} MB)")


if __name__ == "__main__":
    main()
