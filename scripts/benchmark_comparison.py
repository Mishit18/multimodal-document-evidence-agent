import json
from datetime import UTC, datetime
from pathlib import Path

from evidencegraph.comparison import compare_filings
from evidencegraph.contracts import ContentType, SourceIdentity
from evidencegraph.parsing.models import ParsedUnit

OUTPUT = Path("reports/comparison_benchmark.json")
RISK_TERMS = (
    "cybersecurity",
    "litigation",
    "regulatory",
    "shortage",
    "impairment",
    "material weakness",
    "investigation",
    "uncertainty",
    "breach",
    "disruption",
)


def unit(identifier: str, sentence: str, section: str, accession: str) -> ParsedUnit:
    return ParsedUnit(
        unit_id=identifier,
        source=SourceIdentity(
            document_id=accession,
            accession=accession,
            source_url=f"https://www.sec.gov/Archives/{accession}",
            sha256=("a" if accession == "previous" else "b") * 64,
            retrieved_at=datetime.now(UTC),
        ),
        content_type=ContentType.TEXT,
        content=sentence,
        section=section,
        element_index=0,
    )


def main() -> None:
    rows = []
    stable = "The company continues to monitor ordinary business conditions."
    for index in range(40):
        term = RISK_TERMS[index % len(RISK_TERMS)]
        direction = "added" if index < 20 else "removed"
        sentence = f"A {term} risk may adversely affect future operations."
        risk_id = f"risk-{index:03d}"
        previous = [unit(f"stable-prev-{index}", stable, "Risk Factors", "previous")]
        current = [unit(f"stable-current-{index}", stable, "Risk Factors", "current")]
        if direction == "added":
            current.append(unit(risk_id, sentence, "Risk Factors", "current"))
        else:
            previous.append(unit(risk_id, sentence, "Risk Factors", "previous"))
        comparison = compare_filings(previous, current)
        matches = [change for change in comparison.risk_changes if change.evidence_id == risk_id]
        passed = (
            len(matches) == 1
            and matches[0].change == direction
            and matches[0].section == "Risk Factors"
            and term in matches[0].matched_terms
        )
        rows.append(
            {
                "case_id": f"comparison-{index:03d}",
                "expected_direction": direction,
                "risk_term": term,
                "evidence_id": risk_id,
                "passed": passed,
            }
        )
    passed = sum(row["passed"] for row in rows)
    report = {
        "schema_version": 1,
        "case_count": len(rows),
        "passed_cases": passed,
        "accuracy": passed / len(rows),
        "directions": {"added": 20, "removed": 20},
        "gates": {"all_directional_risk_cases_pass": passed == len(rows)},
        "rows": rows,
    }
    OUTPUT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "rows"}, indent=2))
    if passed != len(rows):
        raise SystemExit("comparison benchmark failed")


if __name__ == "__main__":
    main()
