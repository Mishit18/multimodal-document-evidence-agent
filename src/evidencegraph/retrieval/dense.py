import math
from collections.abc import Callable
from dataclasses import dataclass

from evidencegraph.parsing.models import ParsedUnit

Embedder = Callable[[list[str]], list[list[float]]]


def cosine_similarity(left: list[float], right: list[float]) -> float:
    if len(left) != len(right) or not left:
        raise ValueError("vectors must be non-empty and have equal dimensions")
    numerator = sum(a * b for a, b in zip(left, right, strict=True))
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if not left_norm or not right_norm:
        return 0.0
    return numerator / (left_norm * right_norm)


@dataclass(frozen=True)
class DenseResult:
    unit: ParsedUnit
    score: float
    rank: int


class DenseIndex:
    def __init__(self, units: list[ParsedUnit], embedder: Embedder) -> None:
        if not units:
            raise ValueError("at least one unit is required")
        self.units = units
        self.embedder = embedder
        self.vectors = embedder([unit.content for unit in units])
        if len(self.vectors) != len(units):
            raise ValueError("embedder returned an unexpected vector count")

    def search(self, query: str, *, limit: int = 10) -> list[DenseResult]:
        query_vectors = self.embedder([query])
        if len(query_vectors) != 1:
            raise ValueError("embedder must return exactly one query vector")
        scored = [
            (cosine_similarity(query_vectors[0], vector), index)
            for index, vector in enumerate(self.vectors)
        ]
        scored.sort(key=lambda item: (-item[0], self.units[item[1]].unit_id))
        return [
            DenseResult(unit=self.units[index], score=score, rank=rank)
            for rank, (score, index) in enumerate(scored[:limit], start=1)
        ]


class SentenceTransformerEmbedder:
    def __init__(self, model_name: str) -> None:
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise RuntimeError("install the 'ml' extra for dense retrieval") from exc
        self.model = SentenceTransformer(model_name)

    def __call__(self, texts: list[str]) -> list[list[float]]:
        vectors = self.model.encode(texts, normalize_embeddings=True)
        return vectors.tolist()
