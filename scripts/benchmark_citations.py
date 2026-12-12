import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

from evidencegraph.contracts import ContentType, SourceIdentity
from evidencegraph.evaluation.cases import EvaluationCase
from evidencegraph.parsing.models import ParsedUnit
from evidencegraph.repository import InMemoryEvidenceRepository
from evidencegraph.tools import ReadOnlyToolExecutor
from evidencegraph.verification import validate_citations
from evidencegraph.workflow import InvestigationEngine

ROOT = Path(__file__).resolve().parents[1]
def engine_for(case: EvaluationCase) -> InvestigationEngine:
    source = SourceIdentity(
        document_id=case.case_id,
        accession=case.case_id,
        source_url="https://github.com/Mishit18/multimodal-document-evidence-agent",
        sha256="0" * 64,
        retrieved_at=datetime.now(UTC),
    )
    units = [
        ParsedUnit(
            unit_id=unit.unit_id,
            source=source,
            content_type=ContentType(unit.content_type),
            content=unit.content,
            element_index=index,
            metadata=unit.metadata,
        )
        for index, unit in enumerate(case.candidate_units)
    ]
    return InvestigationEngine(ReadOnlyToolExecutor(InMemoryEvidenceRepository(units)))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--cases",
        type=Path,
        default=ROOT / "evaluation" / "locked_financial_qa_320_v2.jsonl",
    )
    parser.add_argument(
        "--output", type=Path, default=ROOT / "reports" / "citation_benchmark.json"
    )
    args = parser.parse_args()
    cases_path = args.cases.resolve()
    cases = [
        EvaluationCase.model_validate_json(line)
        for line in cases_path.read_text(encoding="utf-8").splitlines()
    ]
    rows = []
    valid_citations = total_citations = relevant_citations = 0
    answered = 0
    for case in cases:
        engine = engine_for(case)
        response = engine.investigate(case.question)
        retrieved, _ = engine.executor.execute(
            "search_evidence", {"query": case.question, "limit": 10}
        )
        valid = validate_citations(response.citations, retrieved) if response.citations else False
        cited_ids = [citation.evidence_id for citation in response.citations]
        relevant = set(case.relevant_unit_ids)
        valid_citations += len(response.citations) if valid else 0
        total_citations += len(response.citations)
        relevant_citations += sum(identifier in relevant for identifier in cited_ids)
        answered += response.disposition.value != "refused"
        rows.append(
            {
                "case_id": case.case_id,
                "disposition": response.disposition.value,
                "cited_unit_ids": cited_ids,
                "citation_integrity_valid": valid,
                "gold_relevant": [identifier in relevant for identifier in cited_ids],
            }
        )
    report = {
        "schema_version": 1,
        "dataset": cases_path.relative_to(ROOT).as_posix(),
        "dataset_sha256": hashlib.sha256(
            cases_path.read_text(encoding="utf-8").replace("\r\n", "\n").encode()
        ).hexdigest(),
        "case_count": len(cases),
        "answered_cases": answered,
        "total_citations": total_citations,
        "citation_integrity_precision": valid_citations / total_citations,
        "gold_evidence_precision": relevant_citations / total_citations,
        "definitions": {
            "citation_integrity_precision": (
                "citation resolves to retrieved evidence and quote is an exact source substring"
            ),
            "gold_evidence_precision": (
                "cited evidence identifier is annotated relevant by the source benchmark"
            ),
        },
        "gates": {
            "citation_integrity_precision_at_least_0_95": valid_citations / total_citations >= 0.95
        },
        "rows": rows,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "rows"}, indent=2))


if __name__ == "__main__":
    main()
