from evidencegraph.deduplication import deduplicate_by_content, normalized_content


def test_normalized_content_collapses_unicode_case_and_space() -> None:
    assert normalized_content("  NET\u00a0Sales  ") == "net sales"


def test_deduplication_preserves_first_ranked_item() -> None:
    items = [
        {"id": "first", "content": "Net sales were 10."},
        {"id": "duplicate", "content": " net   SALES were 10. "},
        {"id": "different", "content": "Net sales were 11."},
    ]

    result = deduplicate_by_content(items, lambda item: item["content"])

    assert [item["id"] for item in result] == ["first", "different"]
