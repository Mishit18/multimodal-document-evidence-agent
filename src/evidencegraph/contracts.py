from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field, HttpUrl


class ContentType(StrEnum):
    TEXT = "text"
    TABLE = "table"
    XBRL = "xbrl"
    IMAGE = "image"


class Disposition(StrEnum):
    ANSWERED = "answered"
    QUALIFIED = "qualified"
    REFUSED = "refused"


class SourceIdentity(BaseModel):
    document_id: str
    accession: str
    source_url: HttpUrl
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    retrieved_at: datetime


class Evidence(BaseModel):
    evidence_id: str
    source: SourceIdentity
    content_type: ContentType
    content: str
    section: str | None = None
    page_or_element: str | None = None
    score: float | None = None
    untrusted: bool = True
    metadata: dict[str, Any] = Field(default_factory=dict)


class Citation(BaseModel):
    evidence_id: str
    quote: str
    supports_claim: str


class ToolCall(BaseModel):
    tool: str
    arguments: dict[str, Any]
    authorized: bool
    started_at: datetime
    finished_at: datetime
    outcome: str


class InvestigationRequest(BaseModel):
    question: str = Field(min_length=3, max_length=4000)
    company_tickers: list[str] = Field(default_factory=list, max_length=10)
    fiscal_periods: list[str] = Field(default_factory=list, max_length=12)


class InvestigationResponse(BaseModel):
    answer: str
    disposition: Disposition
    citations: list[Citation] = Field(default_factory=list)
    calculations: list[dict[str, Any]] = Field(default_factory=list)
    tool_calls: list[ToolCall] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)
    trace_id: str


class FilingComparisonRequest(BaseModel):
    previous_accession: str = Field(min_length=10, max_length=30)
    current_accession: str = Field(min_length=10, max_length=30)
