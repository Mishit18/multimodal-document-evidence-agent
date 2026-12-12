import json

import httpx

from evidencegraph.sec_client import SecClient


def test_submissions_has_checksum_and_normalized_cik() -> None:
    payload = {"cik": "320193", "name": "Apple Inc."}
    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, content=json.dumps(payload).encode(), request=request)
    )
    client = SecClient(
        "EvidenceGraph test@example.com", min_interval_seconds=0, transport=transport
    )
    parsed, document = client.submissions("320193")
    client.close()
    assert parsed == payload
    assert len(document.sha256) == 64
    assert document.url.endswith("CIK0000320193.json")
