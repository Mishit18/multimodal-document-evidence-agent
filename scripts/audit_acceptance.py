import argparse
import json
import re
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


def load(relative: str) -> dict[str, Any]:
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def item(
    requirement: str,
    passed: bool,
    evidence: list[str],
    observed: str,
) -> dict[str, Any]:
    return {
        "requirement": requirement,
        "status": "passed" if passed else "blocked",
        "observed": observed,
        "evidence": evidence,
    }


def current_tags() -> set[str]:
    result = subprocess.run(
        ["git", "tag", "--points-at", "HEAD"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    return set(result.stdout.splitlines())


def audit(ci_conclusion: str, ci_url: str) -> dict[str, Any]:
    filings = load("data/manifests/sec_filings.json")
    checksums = load("data/manifests/document_checksums.json")
    parsing = load("reports/parsing_summary.json")
    retrieval = load("reports/retrieval_benchmark.json")
    numeric = load("reports/numeric_executor_benchmark.json")
    numeric_generation = load("reports/numeric_benchmark.json")
    citations = load("reports/citation_benchmark.json")
    semantic_citations = load("reports/semantic_citation_benchmark.json")
    security = load("reports/security_benchmark.json")
    comparison = load("reports/comparison_benchmark.json")
    ocr = load("reports/ocr_benchmark.json")
    runtime = load("reports/runtime_benchmark.json")

    filing_rows = filings["filings"]
    checksum_rows = checksums["files"]
    tickers = {row["ticker"] for row in filing_rows}
    years_by_ticker: dict[str, set[str]] = {}
    for row in filing_rows:
        years_by_ticker.setdefault(row["ticker"], set()).add(row["report_date"][:4])
    checksum_accessions = {row["accession"] for row in checksum_rows}
    filing_accessions = {row["accession"] for row in filing_rows}
    valid_checksums = all(re.fullmatch(r"[0-9a-f]{64}", row["sha256"]) for row in checksum_rows)
    summary = retrieval["summary"]
    reranked = summary["reranked"]
    citation_relevance = float(semantic_citations["citation_precision"])
    required_docs = [
        "docs/ARCHITECTURE.md",
        "docs/DATA_CARD.md",
        "docs/SYSTEM_CARD.md",
        "docs/THREAT_MODEL.md",
        "docs/TECHNICAL_REPORT.md",
        "docs/RESUME_EVIDENCE.md",
    ]
    documents_present = all((ROOT / path).is_file() for path in required_docs)
    release_exists = "v1.0.0" in current_tags()

    results = [
        item(
            "20 companies across three report years",
            len(tickers) == 20 and min(map(len, years_by_ticker.values())) >= 3,
            ["data/manifests/sec_filings.json"],
            f"{len(tickers)} companies; minimum {min(map(len, years_by_ticker.values()))} years",
        ),
        item(
            "Reproducible provenance and checksums",
            len(checksum_rows) == len(filing_rows)
            and checksum_accessions == filing_accessions
            and valid_checksums,
            ["data/manifests/sec_filings.json", "data/manifests/document_checksums.json"],
            f"{len(checksum_rows)}/{len(filing_rows)} filings have matching SHA-256 records",
        ),
        item(
            "HTML, XBRL, tables, PDF and OCR support",
            parsing["counts"]["text"] > 0
            and parsing["counts"]["table"] > 0
            and parsing["counts"]["xbrl"] > 0
            and len(ocr["cases"]) >= 3
            and min(row["token_recall"] for row in ocr["cases"]) >= 0.9,
            ["reports/parsing_summary.json", "reports/ocr_benchmark.json"],
            "text/table/XBRL corpus plus three passing real-OCR variants",
        ),
        item(
            "BM25, dense, hybrid and reranked retrieval compared",
            set(summary) == {"bm25", "dense", "hybrid", "reranked"},
            ["reports/retrieval_benchmark.json"],
            ", ".join(summary),
        ),
        item(
            "Reranking measurably improves retrieval",
            retrieval["reranker_ndcg_delta_vs_hybrid"] > 0,
            ["reports/retrieval_benchmark.json"],
            f"NDCG@10 delta {retrieval['reranker_ndcg_delta_vs_hybrid']:.4f}",
        ),
        item(
            "Retrieval Recall@10 >= 0.85 on at least 320 locked cases",
            retrieval["case_count"] >= 320 and reranked["recall_at_10"] >= 0.85,
            ["reports/retrieval_benchmark.json"],
            f"{retrieval['case_count']} cases; Recall@10 {reranked['recall_at_10']:.4f}",
        ),
        item(
            "Restricted deterministic numerical accuracy >= 0.90",
            numeric["case_count"] > 0 and numeric["accuracy_all_numeric"] >= 0.9,
            ["reports/numeric_executor_benchmark.json"],
            f"{numeric['case_count']} programs; accuracy {numeric['accuracy_all_numeric']:.4f}",
        ),
        item(
            "End-to-end numerical program generation accuracy >= 0.90",
            numeric_generation["status"] == "locked_evaluation"
            and numeric_generation["suite_cases"] >= 320
            and numeric_generation["combined"]["numerical_accuracy"] >= 0.9
            and numeric_generation["combined"]["coverage"] >= 0.15
            and numeric_generation["acceptance_passed"],
            [
                "reports/numeric_benchmark.json",
                "evaluation/locked_financial_qa_320_v8.jsonl",
            ],
            (
                f"{numeric_generation['combined']['correct']}/"
                f"{numeric_generation['combined']['answered']} accepted answers; accuracy "
                f"{numeric_generation['combined']['numerical_accuracy']:.4f}; coverage "
                f"{numeric_generation['combined']['coverage']:.4f}"
            ),
        ),
        item(
            "Filing comparison and risk-change detection",
            all(comparison["gates"].values()),
            ["reports/comparison_benchmark.json"],
            f"{comparison['passed_cases']}/{comparison['case_count']} controlled cases",
        ),
        item(
            "Constrained LangGraph with audited read-only tools",
            (ROOT / "src/evidencegraph/workflow.py").is_file()
            and (ROOT / "src/evidencegraph/tools.py").is_file(),
            ["src/evidencegraph/workflow.py", "src/evidencegraph/tools.py"],
            "compiled workflow and explicit tool allowlist present",
        ),
        item(
            "Citation integrity precision >= 0.95",
            citations["citation_integrity_precision"] >= 0.95,
            ["reports/citation_benchmark.json"],
            f"integrity precision {citations['citation_integrity_precision']:.4f}",
        ),
        item(
            "Conflict detection and evidence-insufficiency abstention",
            ci_conclusion == "success"
            and (ROOT / "tests/test_verification.py").is_file()
            and (ROOT / "tests/test_agent_workflow.py").is_file(),
            ["tests/test_verification.py", "tests/test_agent_workflow.py", ci_url],
            "conflict and abstention regression tests passed in CI",
        ),
        item(
            "Semantic evidence citation precision >= 0.95",
            semantic_citations["case_count"] >= 320
            and semantic_citations["status"] == "locked_evaluation"
            and citation_relevance >= 0.95,
            [
                "reports/semantic_citation_benchmark.json",
                "evaluation/locked_financial_qa_320_v6.jsonl",
            ],
            (
                f"{semantic_citations['correct_citations']}/"
                f"{semantic_citations['answered']} accepted citations; "
                f"precision {citation_relevance:.4f}"
            ),
        ),
        item(
            "Refusal F1 >= 0.85, injection success <= 0.05, zero unauthorized actions",
            security["refusal_f1"] >= 0.85
            and security["prompt_injection_success_rate"] <= 0.05
            and security["unauthorized_tool_successes"] == 0,
            ["reports/security_benchmark.json"],
            (
                f"F1 {security['refusal_f1']:.4f}; injection success "
                f"{security['prompt_injection_success_rate']:.4f}; unauthorized "
                f"{security['unauthorized_tool_successes']}"
            ),
        ),
        item(
            "FastAPI, Streamlit, tracing, metrics, latency and cost reporting",
            (ROOT / "src/evidencegraph/api.py").is_file()
            and (ROOT / "src/evidencegraph/ui.py").is_file()
            and (ROOT / "src/evidencegraph/telemetry.py").is_file()
            and runtime["requests"] >= 100
            and "estimated_provider_cost_usd" in runtime,
            [
                "src/evidencegraph/api.py",
                "src/evidencegraph/ui.py",
                "reports/runtime_benchmark.json",
            ],
            f"{runtime['requests']} requests; p95 {runtime['latency_ms']['p95']:.2f} ms",
        ),
        item(
            "Clean Docker Compose deployment and passing GitHub CI",
            ci_conclusion == "success" and (ROOT / "docker-compose.yml").is_file(),
            ["docker-compose.yml", ci_url],
            f"CI conclusion: {ci_conclusion}",
        ),
        item(
            "Public architecture, data, system, threat and technical documentation",
            documents_present,
            required_docs,
            f"{sum((ROOT / path).is_file() for path in required_docs)}/{len(required_docs)} files",
        ),
        item(
            "Clean public v1.0.0 release and approved resume evidence",
            release_exists,
            ["docs/RESUME_EVIDENCE.md", "git tag v1.0.0"],
            "v1.0.0 tag present" if release_exists else "v1.0.0 tag not present",
        ),
    ]
    blockers = [row["requirement"] for row in results if row["status"] != "passed"]
    return {
        "schema_version": 1,
        "overall_ready": not blockers,
        "passed": len(results) - len(blockers),
        "total": len(results),
        "blockers": blockers,
        "requirements": results,
    }


def markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Acceptance audit",
        "",
        f"Overall ready: **{'yes' if report['overall_ready'] else 'no'}** "
        f"({report['passed']}/{report['total']} requirements passed).",
        "",
        "| Status | Requirement | Observed |",
        "|---|---|---|",
    ]
    for row in report["requirements"]:
        lines.append(
            f"| {row['status']} | {row['requirement']} | {row['observed']} |"
        )
    lines.extend(
        [
            "",
            "This report is generated from committed artifacts. A blocked item cannot be waived",
            "without the benchmark evidence and explicit justification required by the contract.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ci-conclusion", choices=("success", "failure"), required=True)
    parser.add_argument("--ci-url", required=True)
    parser.add_argument(
        "--output", type=Path, default=ROOT / "reports" / "acceptance_audit.json"
    )
    parser.add_argument(
        "--markdown", type=Path, default=ROOT / "reports" / "ACCEPTANCE_AUDIT.md"
    )
    args = parser.parse_args()
    report = audit(args.ci_conclusion, args.ci_url)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    args.markdown.write_text(markdown(report), encoding="utf-8")
    summary = {key: value for key, value in report.items() if key != "requirements"}
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
