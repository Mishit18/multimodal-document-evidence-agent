from .contracts import Evidence
from .parsing.models import ParsedUnit
from .retrieval.bm25 import BM25Index, tokenize

_STOPWORDS = {
    "a",
    "an",
    "and",
    "did",
    "during",
    "for",
    "how",
    "in",
    "is",
    "of",
    "on",
    "the",
    "to",
    "was",
    "what",
    "when",
    "where",
    "which",
    "who",
    "why",
}


class InMemoryEvidenceRepository:
    def __init__(self, units: list[ParsedUnit]) -> None:
        self.units = units
        self.index = BM25Index(units) if units else None

    def search(self, query: str, limit: int = 10) -> list[Evidence]:
        if self.index is None:
            return []
        meaningful_terms = set(tokenize(query)) - _STOPWORDS
        if not meaningful_terms:
            return []
        return [
            Evidence(
                evidence_id=result.unit.unit_id,
                source=result.unit.source,
                content_type=result.unit.content_type,
                content=result.unit.content,
                section=result.unit.section,
                page_or_element=str(result.unit.element_index),
                score=result.score,
                untrusted=True,
            )
            for result in self.index.search(query, limit=limit)
            if meaningful_terms.intersection(tokenize(result.unit.content))
        ]
