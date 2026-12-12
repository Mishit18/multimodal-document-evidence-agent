from collections import defaultdict
from dataclasses import dataclass

from .contracts import Citation, Evidence


def validate_citations(citations: list[Citation], evidence: list[Evidence]) -> bool:
    by_id = {item.evidence_id: item for item in evidence}
    return bool(citations) and all(
        citation.evidence_id in by_id
        and citation.quote.strip() in by_id[citation.evidence_id].content
        and bool(citation.supports_claim.strip())
        for citation in citations
    )


@dataclass(frozen=True)
class Conflict:
    key: str
    evidence_ids: tuple[str, ...]
    values: tuple[str, ...]


def detect_xbrl_conflicts(evidence: list[Evidence]) -> list[Conflict]:
    groups: dict[str, list[Evidence]] = defaultdict(list)
    for item in evidence:
        if item.content_type.value != "xbrl":
            continue
        concept = str(item.metadata.get("name", "")).strip()
        context = str(item.metadata.get("contextref", "")).strip()
        unit = str(item.metadata.get("unitref", "")).strip()
        if concept and context:
            groups[f"{concept}|{context}|{unit}"].append(item)
    conflicts = []
    for key, items in groups.items():
        values = {item.content.strip() for item in items}
        if len(values) > 1:
            conflicts.append(
                Conflict(
                    key=key,
                    evidence_ids=tuple(sorted(item.evidence_id for item in items)),
                    values=tuple(sorted(values)),
                )
            )
    return conflicts
