from typing import Any

from pydantic import BaseModel, Field

from evidencegraph.contracts import ContentType, SourceIdentity


class ParsedUnit(BaseModel):
    unit_id: str
    source: SourceIdentity
    content_type: ContentType
    content: str
    section: str | None = None
    element_index: int = Field(ge=0)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ParsedDocument(BaseModel):
    source: SourceIdentity
    title: str | None = None
    units: list[ParsedUnit]
    parser_name: str
    parser_version: str
