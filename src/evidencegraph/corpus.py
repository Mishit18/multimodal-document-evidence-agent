import hashlib
import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from .sec_client import SecClient


class MaterializedFile(BaseModel):
    ticker: str
    accession: str
    source_url: str
    local_path: str
    sha256: str
    bytes: int = Field(ge=1)


class MaterializationReport(BaseModel):
    schema_version: int = 1
    files: list[MaterializedFile]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def local_filing_path(root: Path, filing: dict[str, Any]) -> Path:
    extension = Path(filing["primary_document"]).suffix or ".html"
    safe_accession = filing["accession"].replace("/", "_")
    return root / filing["ticker"] / f"{safe_accession}{extension}"


def materialize_corpus(
    manifest_path: Path,
    output_root: Path,
    client: SecClient,
) -> MaterializationReport:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    files = []
    for filing in manifest["filings"]:
        destination = local_filing_path(output_root, filing)
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists() and destination.stat().st_size:
            digest = sha256_file(destination)
        else:
            document = client.get(filing["source_url"])
            temporary = destination.with_suffix(destination.suffix + ".part")
            temporary.write_bytes(document.content)
            temporary.replace(destination)
            digest = document.sha256
        files.append(
            MaterializedFile(
                ticker=filing["ticker"],
                accession=filing["accession"],
                source_url=filing["source_url"],
                local_path=destination.as_posix(),
                sha256=digest,
                bytes=destination.stat().st_size,
            )
        )
    return MaterializationReport(files=files)
