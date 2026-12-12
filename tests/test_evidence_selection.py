import json

import httpx
import respx

from evidencegraph.evidence_selection import OllamaEvidenceSelector
from scripts.benchmark_evidence_selector import build_report, write_checkpoint


@respx.mock
def test_selector_maps_opaque_labels_back_to_evidence_ids() -> None:
    route = respx.post("http://127.0.0.1:11434/api/chat").mock(
        return_value=httpx.Response(
            200,
            json={
                "message": {
                    "content": json.dumps({"selected_labels": ["EVIDENCE_B"], "sufficient": True})
                }
            },
        )
    )
    result = OllamaEvidenceSelector().select("question", [("one", "a"), ("two", "b")])
    assert result.evidence_ids == ("two",)
    assert result.sufficient
    assert "think" not in json.loads(route.calls.last.request.content)


@respx.mock
def test_selector_can_disable_reasoning_tokens() -> None:
    route = respx.post("http://127.0.0.1:11434/api/chat").mock(
        return_value=httpx.Response(
            200,
            json={
                "message": {"content": json.dumps({"selected_labels": [], "sufficient": False})}
            },
        )
    )

    OllamaEvidenceSelector(think=False).select("question", [("one", "a")])

    assert json.loads(route.calls.last.request.content)["think"] is False


def test_selector_checkpoint_is_atomic_and_reports_partial_progress(tmp_path) -> None:
    cases = tmp_path / "cases.jsonl"
    cases.write_text("{}\n", encoding="utf-8")
    rows = [
        {
            "case_id": "one",
            "selected": ["e1"],
            "gold": ["e1"],
            "sufficient": True,
            "correct_selected": 1,
            "selected_count": 1,
            "gold_count": 1,
        }
    ]
    report = build_report(
        rows=rows,
        model="model",
        think=None,
        cases_path=cases,
        target_case_count=2,
    )
    output = tmp_path / "checkpoint.json"

    write_checkpoint(output, report)

    saved = json.loads(output.read_text(encoding="utf-8"))
    assert saved["status"] == "partial_checkpoint"
    assert saved["cases"] == 1
    assert saved["candidate_limit"] == 20
    assert saved["single_selection_policy"]["citation_precision"] == 1.0
    assert not output.with_suffix(".json.tmp").exists()
