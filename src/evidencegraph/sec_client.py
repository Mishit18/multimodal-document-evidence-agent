import hashlib
import json
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import httpx


@dataclass(frozen=True)
class DownloadedDocument:
    url: str
    content: bytes
    sha256: str
    retrieved_at: datetime


class SecClient:
    base_url = "https://data.sec.gov"

    def __init__(
        self,
        user_agent: str,
        *,
        min_interval_seconds: float = 0.12,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        if "@" not in user_agent:
            raise ValueError("SEC user agent must contain a contact email")
        self._client = httpx.Client(
            headers={"User-Agent": user_agent, "Accept-Encoding": "gzip, deflate"},
            timeout=30,
            transport=transport,
        )
        self._min_interval = min_interval_seconds
        self._last_request = 0.0

    def _throttle(self) -> None:
        remaining = self._min_interval - (time.monotonic() - self._last_request)
        if remaining > 0:
            time.sleep(remaining)

    def get(self, url: str) -> DownloadedDocument:
        self._throttle()
        response = self._client.get(url)
        self._last_request = time.monotonic()
        response.raise_for_status()
        return DownloadedDocument(
            url=url,
            content=response.content,
            sha256=hashlib.sha256(response.content).hexdigest(),
            retrieved_at=datetime.now(UTC),
        )

    def submissions(self, cik: str) -> tuple[dict[str, Any], DownloadedDocument]:
        document = self.get(f"{self.base_url}/submissions/CIK{int(cik):010d}.json")
        return json.loads(document.content), document

    def close(self) -> None:
        self._client.close()
