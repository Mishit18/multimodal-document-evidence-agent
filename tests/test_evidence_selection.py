import json

import httpx
import respx

from evidencegraph.evidence_selection import OllamaEvidenceSelector


@respx.mock
def test_selector_maps_opaque_labels_back_to_evidence_ids() -> None:
    respx.post("http://127.0.0.1:11434/api/chat").mock(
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
