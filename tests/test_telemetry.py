from evidencegraph.telemetry import TraceRecord, TraceStore, question_digest, trace_json


def test_trace_store_is_bounded_and_question_is_hashed() -> None:
    store = TraceStore(capacity=1)
    first = TraceRecord("one", "time", "investigate", "refused", 1.0, "hash", 0, (), 0.0)
    second = TraceRecord("two", "time", "investigate", "answered", 2.0, "hash", 1, (), 0.0)
    store.add(first)
    store.add(second)
    assert store.get("one") is None
    assert store.get("two") == second
    assert question_digest("private question") != "private question"
    assert '"trace_id": "two"' in trace_json(second)
