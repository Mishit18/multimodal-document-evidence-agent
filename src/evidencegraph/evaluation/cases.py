from typing import Any

from pydantic import BaseModel, Field


class CandidateUnit(BaseModel):
    unit_id: str
    content_type: str
    content: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class EvaluationCase(BaseModel):
    case_id: str
    source_dataset: str
    source_revision: str
    task_type: str
    question: str
    candidate_units: list[CandidateUnit]
    relevant_unit_ids: list[str]
    expected_answer: str
    expected_program: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    def validate_gold(self) -> None:
        candidate_ids = {unit.unit_id for unit in self.candidate_units}
        missing = set(self.relevant_unit_ids) - candidate_ids
        if missing:
            raise ValueError(f"gold evidence is absent from candidates: {sorted(missing)}")
        if not self.relevant_unit_ids:
            raise ValueError("case has no gold evidence")
