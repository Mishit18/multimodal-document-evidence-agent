import pytest

from evidencegraph.filing_manifest import combine_submission_blocks, select_filings


def test_selects_requested_fiscal_years_and_builds_archive_urls() -> None:
    company = {"ticker": "TEST", "name": "Test Company", "cik": "0000000123"}
    recent = {
        "accessionNumber": [
            "0001-26-000001",
            "0001-25-000001",
            "0001-24-000001",
            "0001-23-000001",
        ],
        "filingDate": ["2026-02-01", "2025-02-01", "2024-02-01", "2023-02-01"],
        "reportDate": ["2025-12-31", "2024-12-31", "2023-12-31", "2022-12-31"],
        "form": ["10-K", "10-K", "10-K", "10-K"],
        "primaryDocument": ["a.htm", "b.htm", "c.htm", "d.htm"],
    }
    filings = select_filings(company, recent, years=3, forms={"10-K", "10-Q"})
    assert [item.report_date.year for item in filings] == [2025, 2024, 2023]
    assert str(filings[0].source_url).endswith("/123/000126000001/a.htm")


def test_combines_supplemental_submission_blocks() -> None:
    first = {"form": ["10-Q"], "reportDate": ["2026-09-30"]}
    second = {"form": ["10-K"], "reportDate": ["2025-12-31"]}
    combined = combine_submission_blocks([first, second])
    assert combined == {
        "form": ["10-Q", "10-K"],
        "reportDate": ["2026-09-30", "2025-12-31"],
    }


def test_rejects_inconsistent_supplemental_schema() -> None:
    with pytest.raises(ValueError, match="inconsistent columns"):
        combine_submission_blocks([{"form": []}, {"reportDate": []}])
