from dataclasses import dataclass
from typing import Protocol

from evidencegraph.parsing.models import ParsedUnit


class RankedResult(Protocol):
    unit: ParsedUnit
    score: float
    rank: int


@dataclass(frozen=True)
class HybridResult:
    unit: ParsedUnit
    score: float
    rank: int


def reciprocal_rank_fusion(
    rankings: list[list[RankedResult]], *, limit: int = 10, rank_constant: int = 60
) -> list[HybridResult]:
    if not rankings:
        return []
    units: dict[str, ParsedUnit] = {}
    scores: dict[str, float] = {}
    for ranking in rankings:
        for result in ranking:
            unit_id = result.unit.unit_id
            units[unit_id] = result.unit
            scores[unit_id] = scores.get(unit_id, 0.0) + 1 / (rank_constant + result.rank)
    ordered = sorted(scores, key=lambda unit_id: (-scores[unit_id], unit_id))[:limit]
    return [
        HybridResult(unit=units[unit_id], score=scores[unit_id], rank=rank)
        for rank, unit_id in enumerate(ordered, start=1)
    ]
