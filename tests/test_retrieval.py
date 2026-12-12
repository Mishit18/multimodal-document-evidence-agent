from datetime import UTC, datetime

from evidencegraph.contracts import ContentType, SourceIdentity
from evidencegraph.parsing.models import ParsedUnit
from evidencegraph.retrieval.bm25 import BM25Index
from evidencegraph.retrieval.metrics import ndcg_at_k, recall_at_k, reciprocal_rank


def units() -> list[ParsedUnit]:
    source = SourceIdentity(
        document_id="doc",
        accession="a",
        source_url="https://www.sec.gov/doc",
        sha256="b" * 64,
        retrieved_at=datetime.now(UTC),
    )
    contents = [
        "Cloud revenue increased to 45.3 billion dollars.",
        "Cybersecurity incidents may interrupt operations.",
        "Inventory declined because supply constraints eased.",
    ]
    return [
        ParsedUnit(
            unit_id=f"u{index}",
            source=source,
            content_type=ContentType.TEXT,
            content=content,
            element_index=index,
        )
        for index, content in enumerate(contents)
    ]


def test_bm25_ranks_relevant_evidence_first() -> None:
    results = BM25Index(units()).search("cloud revenue", limit=3)
    assert results[0].unit.unit_id == "u0"
    assert results[0].rank == 1


def test_retrieval_metrics() -> None:
    ranked = ["u0", "u2", "u1"]
    relevant = {"u0", "u1"}
    assert recall_at_k(ranked, relevant, 2) == 0.5
    assert reciprocal_rank(ranked, relevant) == 1.0
    assert 0 < ndcg_at_k(ranked, relevant, 3) <= 1
