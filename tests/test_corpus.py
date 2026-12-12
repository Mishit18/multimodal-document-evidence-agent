import json
from pathlib import Path

import httpx

from evidencegraph.corpus import local_filing_path, materialize_corpus, sha256_file
from evidencegraph.sec_client import SecClient


def test_materialization_is_resumable_and_checksummed(tmp_path: Path) -> None:
    manifest = {
        "filings": [
            {
                "ticker": "TEST",
                "accession": "0001-26-000001",
                "primary_document": "report.htm",
                "source_url": "https://www.sec.gov/report.htm",
            }
        ]
    }
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, content=b"<html>filing</html>", request=request)

    client = SecClient(
        "EvidenceGraph test@example.com",
        min_interval_seconds=0,
        transport=httpx.MockTransport(handler),
    )
    first = materialize_corpus(manifest_path, tmp_path / "raw", client)
    second = materialize_corpus(manifest_path, tmp_path / "raw", client)
    client.close()
    assert calls == 1
    assert first.files[0].sha256 == second.files[0].sha256
    path = Path(first.files[0].local_path)
    assert sha256_file(path) == first.files[0].sha256


def test_local_path_is_deterministic(tmp_path: Path) -> None:
    filing = {
        "ticker": "TEST",
        "accession": "0001-26-000001",
        "primary_document": "report.htm",
    }
    assert local_filing_path(tmp_path, filing).name == "0001-26-000001.htm"
