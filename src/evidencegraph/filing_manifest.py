from datetime import date
from typing import Any

from pydantic import BaseModel, Field, HttpUrl


class FilingRecord(BaseModel):
    ticker: str
    company_name: str
    cik: str
    form: str
    filing_date: date
    report_date: date
    accession: str
    primary_document: str
    source_url: HttpUrl


class CorpusManifest(BaseModel):
    schema_version: int = 1
    requested_years: int = Field(ge=1)
    forms: list[str]
    source_submission_sha256: dict[str, str]
    filings: list[FilingRecord]


def combine_submission_blocks(blocks: list[dict[str, list[Any]]]) -> dict[str, list[Any]]:
    if not blocks:
        raise ValueError("at least one submission block is required")
    keys = set(blocks[0])
    if any(set(block) != keys for block in blocks[1:]):
        raise ValueError("submission blocks have inconsistent columns")
    return {key: [item for block in blocks for item in block[key]] for key in blocks[0]}


def select_filings(
    company: dict[str, str],
    recent: dict[str, list[Any]],
    *,
    years: int,
    forms: set[str],
) -> list[FilingRecord]:
    rows = [dict(zip(recent, values, strict=True)) for values in zip(*recent.values(), strict=True)]
    candidates = [
        row
        for row in rows
        if row["form"] in forms and row.get("reportDate") and row.get("primaryDocument")
    ]
    fiscal_years = sorted(
        {date.fromisoformat(row["reportDate"]).year for row in candidates}, reverse=True
    )[:years]
    cik_path = str(int(company["cik"]))
    selected: list[FilingRecord] = []
    for row in candidates:
        report_date = date.fromisoformat(row["reportDate"])
        if report_date.year not in fiscal_years:
            continue
        accession_path = row["accessionNumber"].replace("-", "")
        source_url = (
            f"https://www.sec.gov/Archives/edgar/data/{cik_path}/"
            f"{accession_path}/{row['primaryDocument']}"
        )
        selected.append(
            FilingRecord(
                ticker=company["ticker"],
                company_name=company["name"],
                cik=company["cik"],
                form=row["form"],
                filing_date=date.fromisoformat(row["filingDate"]),
                report_date=report_date,
                accession=row["accessionNumber"],
                primary_document=row["primaryDocument"],
                source_url=source_url,
            )
        )
    return sorted(selected, key=lambda item: (item.report_date, item.form), reverse=True)
