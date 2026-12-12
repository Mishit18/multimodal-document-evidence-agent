from scripts.benchmark_ocr import token_recall


def test_token_recall_accounts_for_duplicate_tokens() -> None:
    assert token_recall("risk risk revenue", "risk revenue") == 2 / 3
