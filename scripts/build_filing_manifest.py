import argparse
import json
from pathlib import Path

from evidencegraph.config import get_settings
from evidencegraph.filing_manifest import (
    CorpusManifest,
    combine_submission_blocks,
    select_filings,
)
from evidencegraph.sec_client import SecClient


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--companies", type=Path, default=Path("configs/companies.json"))
    parser.add_argument("--output", type=Path, default=Path("data/manifests/sec_filings.json"))
    args = parser.parse_args()
    config = json.loads(args.companies.read_text(encoding="utf-8"))
    client = SecClient(get_settings().sec_user_agent)
    filings = []
    source_hashes = {}
    try:
        for company in config["companies"]:
            submissions, source = client.submissions(company["cik"])
            source_hashes[company["cik"]] = source.sha256
            blocks = [submissions["filings"]["recent"]]
            for supplemental in submissions["filings"].get("files", []):
                document = client.get(f"https://data.sec.gov/submissions/{supplemental['name']}")
                blocks.append(json.loads(document.content))
                source_hashes[f"{company['cik']}:{supplemental['name']}"] = document.sha256
            filings.extend(
                select_filings(
                    company,
                    combine_submission_blocks(blocks),
                    years=config["years"],
                    forms=set(config["forms"]),
                )
            )
    finally:
        client.close()
    manifest = CorpusManifest(
        requested_years=config["years"],
        forms=config["forms"],
        source_submission_sha256=source_hashes,
        filings=filings,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(manifest.model_dump_json(indent=2), encoding="utf-8")
    print(f"wrote {len(filings)} filings for {len(config['companies'])} companies")


if __name__ == "__main__":
    main()
