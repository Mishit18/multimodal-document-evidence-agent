import math
import re
from collections import Counter
from dataclasses import dataclass

from evidencegraph.parsing.models import ParsedUnit

_TOKEN = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


@dataclass(frozen=True)
class SearchResult:
    unit: ParsedUnit
    score: float
    rank: int


class BM25Index:
    def __init__(self, units: list[ParsedUnit], *, k1: float = 1.5, b: float = 0.75) -> None:
        if not units:
            raise ValueError("at least one unit is required")
        self.units = units
        self.k1 = k1
        self.b = b
        self.tokens = [tokenize(unit.content) for unit in units]
        self.term_frequencies = [Counter(tokens) for tokens in self.tokens]
        self.average_length = sum(map(len, self.tokens)) / len(self.tokens)
        document_frequency = Counter(term for document in self.tokens for term in set(document))
        count = len(units)
        self.idf = {
            term: math.log(1 + (count - frequency + 0.5) / (frequency + 0.5))
            for term, frequency in document_frequency.items()
        }

    def search(self, query: str, *, limit: int = 10) -> list[SearchResult]:
        query_terms = tokenize(query)
        scored = []
        for index, frequencies in enumerate(self.term_frequencies):
            length = len(self.tokens[index])
            score = 0.0
            for term in query_terms:
                frequency = frequencies[term]
                if not frequency:
                    continue
                denominator = frequency + self.k1 * (
                    1 - self.b + self.b * length / max(self.average_length, 1)
                )
                score += self.idf.get(term, 0.0) * frequency * (self.k1 + 1) / denominator
            if score > 0:
                scored.append((score, index))
        scored.sort(key=lambda item: (-item[0], self.units[item[1]].unit_id))
        return [
            SearchResult(unit=self.units[index], score=score, rank=rank)
            for rank, (score, index) in enumerate(scored[:limit], start=1)
        ]
