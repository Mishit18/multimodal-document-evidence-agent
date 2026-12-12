from evidencegraph.ui import build_payload


def test_ui_payload_normalizes_scope() -> None:
    assert build_payload("  Compare revenue. ", ["aapl", " MSFT "], "FY2025, 2026") == {
        "question": "Compare revenue.",
        "company_tickers": ["AAPL", "MSFT"],
        "fiscal_periods": ["FY2025", "2026"],
    }
