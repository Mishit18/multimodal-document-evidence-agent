import json
import statistics
import time
from pathlib import Path

from evidencegraph.workflow import default_engine

ROOT = Path(__file__).resolve().parents[1]
QUESTIONS = (
    "What material risks were disclosed?",
    "What cybersecurity risks were disclosed?",
    "How did revenue change?",
    "What liquidity risks were reported?",
    "What factors could adversely affect operations?",
)


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    return ordered[min(round((len(ordered) - 1) * fraction), len(ordered) - 1)]


def main() -> None:
    companies = json.loads((ROOT / "configs/companies.json").read_text(encoding="utf-8"))
    tickers = [item["ticker"] for item in companies["companies"]]
    latencies = []
    dispositions: dict[str, int] = {}
    tool_calls = 0
    for ticker in tickers:
        for question in QUESTIONS:
            started = time.perf_counter()
            response = default_engine.investigate(question, company_tickers=[ticker])
            latencies.append((time.perf_counter() - started) * 1000)
            dispositions[response.disposition.value] = (
                dispositions.get(response.disposition.value, 0) + 1
            )
            tool_calls += len(response.tool_calls)
    report = {
        "schema_version": 1,
        "requests": len(latencies),
        "companies": len(tickers),
        "questions_per_company": len(QUESTIONS),
        "latency_ms": {
            "mean": statistics.fmean(latencies),
            "p50": percentile(latencies, 0.50),
            "p95": percentile(latencies, 0.95),
            "max": max(latencies),
        },
        "dispositions": dispositions,
        "mean_tool_calls": tool_calls / len(latencies),
        "estimated_provider_cost_usd": 0.0,
        "notes": [
            "Runs against the local 640,720-unit SQLite FTS index.",
            "Cost is zero because this runtime path uses deterministic retrieval and verification.",
            "This benchmark measures runtime behavior, not answer quality.",
        ],
    }
    destination = ROOT / "reports/runtime_benchmark.json"
    destination.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
