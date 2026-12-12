import json
from dataclasses import dataclass

import httpx


@dataclass(frozen=True)
class Selection:
    evidence_ids: tuple[str, ...]
    sufficient: bool


class OllamaEvidenceSelector:
    def __init__(
        self,
        model: str = "qwen2.5:7b-instruct-q4_K_M",
        base_url: str = "http://127.0.0.1:11434",
        timeout_seconds: float = 120,
        think: bool | None = None,
    ) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.think = think

    def select(self, question: str, evidence: list[tuple[str, str]]) -> Selection:
        labels = {
            f"EVIDENCE_{chr(ord('A') + index)}": unit_id
            for index, (unit_id, _) in enumerate(evidence)
        }
        content = "\n".join(
            f"[{label}] {text}" for label, (_, text) in zip(labels, evidence, strict=True)
        )
        request = {
            "model": self.model,
            "stream": False,
            "format": "json",
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Select only evidence units that directly supply a value or statement "
                        "needed to answer the financial question. Precision is more important "
                        "than coverage: omit explanatory, adjacent, or merely topical units. "
                        "For calculations include each row supplying an operand; include a "
                        "table header only when needed to interpret those values. Return JSON "
                        "only with "
                        "selected_labels (a list of EVIDENCE_A-style labels) and sufficient "
                        "(boolean)."
                    ),
                },
                {"role": "user", "content": f"Question: {question}\nEvidence:\n{content}"},
            ],
            "options": {"temperature": 0, "num_ctx": 8192},
        }
        if self.think is not None:
            request["think"] = self.think
        response = httpx.post(
            f"{self.base_url}/api/chat",
            json=request,
            timeout=self.timeout_seconds,
        )
        response.raise_for_status()
        payload = json.loads(response.json()["message"]["content"])
        selected = tuple(
            labels[label] for label in payload.get("selected_labels", []) if label in labels
        )
        return Selection(evidence_ids=selected, sufficient=bool(payload.get("sufficient")))
