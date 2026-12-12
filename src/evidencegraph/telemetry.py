import hashlib
import json
from collections import deque
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from threading import Lock
from typing import Any

from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

REQUESTS = Counter(
    "evidencegraph_requests_total",
    "Completed EvidenceGraph requests",
    ("operation", "outcome"),
)
LATENCY = Histogram(
    "evidencegraph_request_duration_seconds",
    "EvidenceGraph request latency",
    ("operation",),
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
)
TOOL_CALLS = Counter(
    "evidencegraph_tool_calls_total",
    "Audited tool calls",
    ("tool", "authorized", "outcome"),
)
ESTIMATED_COST = Counter(
    "evidencegraph_estimated_cost_usd_total",
    "Estimated provider cost in US dollars",
    ("operation",),
)


@dataclass(frozen=True)
class TraceRecord:
    trace_id: str
    timestamp: str
    operation: str
    outcome: str
    duration_ms: float
    question_sha256: str | None
    evidence_count: int
    tool_calls: tuple[dict[str, Any], ...]
    estimated_cost_usd: float


class TraceStore:
    def __init__(self, capacity: int = 1000) -> None:
        self._records: deque[TraceRecord] = deque(maxlen=capacity)
        self._lock = Lock()

    def add(self, record: TraceRecord) -> None:
        with self._lock:
            self._records.append(record)

    def get(self, trace_id: str) -> TraceRecord | None:
        with self._lock:
            return next(
                (item for item in reversed(self._records) if item.trace_id == trace_id), None
            )

    def snapshot(self) -> list[dict[str, Any]]:
        with self._lock:
            return [asdict(record) for record in self._records]


traces = TraceStore()


def question_digest(question: str) -> str:
    return hashlib.sha256(question.encode()).hexdigest()


def observe_investigation(
    *,
    trace_id: str,
    question: str,
    outcome: str,
    duration_seconds: float,
    evidence_count: int,
    tool_calls: list[dict[str, Any]],
    estimated_cost_usd: float = 0.0,
) -> None:
    REQUESTS.labels("investigate", outcome).inc()
    LATENCY.labels("investigate").observe(duration_seconds)
    ESTIMATED_COST.labels("investigate").inc(estimated_cost_usd)
    for call in tool_calls:
        TOOL_CALLS.labels(
            str(call["tool"]), str(call["authorized"]).lower(), str(call["outcome"])
        ).inc()
    traces.add(
        TraceRecord(
            trace_id=trace_id,
            timestamp=datetime.now(UTC).isoformat(),
            operation="investigate",
            outcome=outcome,
            duration_ms=round(duration_seconds * 1000, 3),
            question_sha256=question_digest(question),
            evidence_count=evidence_count,
            tool_calls=tuple(tool_calls),
            estimated_cost_usd=estimated_cost_usd,
        )
    )


def prometheus_payload() -> tuple[bytes, str]:
    return generate_latest(), CONTENT_TYPE_LATEST


def trace_json(record: TraceRecord) -> str:
    return json.dumps(asdict(record), sort_keys=True)
