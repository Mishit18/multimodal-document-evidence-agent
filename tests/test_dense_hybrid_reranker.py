from datetime import UTC, datetime

import pytest

from evidencegraph.contracts import ContentType, SourceIdentity
from evidencegraph.parsing.models import ParsedUnit
from evidencegraph.retrieval.bm25 import BM25Index
from evidencegraph.retrieval.dense import DenseIndex, cosine_similarity
from evidencegraph.retrieval.hybrid import reciprocal_rank_fusion
from evidencegraph.retrieval.reranker import rerank


def fixture_units() -> list[ParsedUnit]:
    source = SourceIdentity(
        document_id="doc",
        accession="a",
        source_url="https://www.sec.gov/doc",
        sha256="c" * 64,
        retrieved_at=datetime.now(UTC),
    )
    return [
        ParsedUnit(
            unit_id=unit_id,
            source=source,
            content_type=ContentType.TEXT,
            content=content,
            element_index=index,
        )
        for index, (unit_id, content) in enumerate(
            [
                ("revenue", "Cloud sales increased strongly."),
                ("risk", "Cyber incidents could disrupt operations."),
                ("inventory", "Inventory balances declined."),
            ]
        )
    ]


def keyword_embedder(texts: list[str]) -> list[list[float]]:
    vocabulary = ("cloud", "cyber", "inventory")
    return [[float(term in text.lower()) for term in vocabulary] for text in texts]


def test_dense_retrieval_and_cosine_validation() -> None:
    results = DenseIndex(fixture_units(), keyword_embedder).search("cloud performance")
    assert results[0].unit.unit_id == "revenue"
    with pytest.raises(ValueError, match="equal dimensions"):
        cosine_similarity([1], [1, 2])


def test_hybrid_fusion_rewards_cross_retriever_agreement() -> None:
    units = fixture_units()
    lexical = BM25Index(units).search("cloud sales", limit=3)
    dense = DenseIndex(units, keyword_embedder).search("cloud sales", limit=3)
    fused = reciprocal_rank_fusion([lexical, dense])
    assert fused[0].unit.unit_id == "revenue"


def test_reranker_can_correct_candidate_order() -> None:
    candidates = BM25Index(fixture_units()).search("operations", limit=3)

    def scorer(pairs: list[tuple[str, str]]) -> list[float]:
        return [1.0 if "Cyber" in document else 0.0 for _, document in pairs]

    results = rerank("operational cyber risk", candidates, scorer)
    assert results[0].unit.unit_id == "risk"
    assert results[0].original_rank >= 1
