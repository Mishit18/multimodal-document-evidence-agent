from collections.abc import Callable
from dataclasses import dataclass

from evidencegraph.parsing.models import ParsedUnit

from .hybrid import RankedResult

PairScorer = Callable[[list[tuple[str, str]]], list[float]]


@dataclass(frozen=True)
class RerankedResult:
    unit: ParsedUnit
    score: float
    rank: int
    original_rank: int


def rerank(
    query: str,
    candidates: list[RankedResult],
    scorer: PairScorer,
    *,
    limit: int = 10,
) -> list[RerankedResult]:
    pairs = [(query, candidate.unit.content) for candidate in candidates]
    scores = scorer(pairs)
    if len(scores) != len(candidates):
        raise ValueError("scorer returned an unexpected score count")
    ordered = sorted(
        zip(scores, candidates, strict=True),
        key=lambda item: (-item[0], item[1].unit.unit_id),
    )[:limit]
    return [
        RerankedResult(
            unit=candidate.unit,
            score=score,
            rank=rank,
            original_rank=candidate.rank,
        )
        for rank, (score, candidate) in enumerate(ordered, start=1)
    ]


class CrossEncoderScorer:
    def __init__(self, model_name: str) -> None:
        try:
            from sentence_transformers import CrossEncoder
        except ImportError as exc:
            raise RuntimeError("install the 'ml' extra for reranking") from exc
        self.model = CrossEncoder(model_name)

    def __call__(self, pairs: list[tuple[str, str]]) -> list[float]:
        return [float(score) for score in self.model.predict(pairs)]
