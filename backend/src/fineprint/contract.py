"""Shared contract for every tool.

All eight tools return a ToolResult. The agent (area 1) only talks to tools
through this shape, so please do not rename fields without telling the team.
Anything a tool reads from a document or a website must come back as a
Citation, because the final memo has to trace every claim to a source.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field

SourceKind = Literal["upload", "web"]
Status = Literal["verified", "single_source", "contradicted", "unverifiable"]
Severity = Literal["high", "medium", "low"]
FindingType = Literal["contradiction", "missing", "red_flag", "question"]

def _now() -> datetime:
    return datetime.now(timezone.utc)


class Citation(BaseModel):
    """Where a fact came from. Short quote, exact locator."""

    source_id: str = Field(description="doc_id for uploads, full URL for web")
    kind: SourceKind
    locator: str = Field(description="'p.12', 'p.12 table 2' or a section name")
    quote: str = Field(max_length=400, description="Exact words the claim rests on")
    tier: int | None = Field(default=None, description="Web only: 1 official, 2 news, 3 databases")
    retrieved_at: datetime = Field(default_factory=_now)
    snapshot_path: str | None = Field(default=None, description="Web only: saved copy of the page")


class ToolResult(BaseModel):
    ok: bool
    data: Any = None
    citations: list[Citation] = Field(default_factory=list)
    error: str | None = None


def success(data: Any, citations: list[Citation] | None = None) -> ToolResult:
    return ToolResult(ok=True, data=data, citations=citations or [])


def failure(error: str) -> ToolResult:
    return ToolResult(ok=False, error=error)


# Data shapes that go inside ToolResult.data -------------------------------


class DocumentInfo(BaseModel):
    doc_id: str
    name: str
    pages: int
    kind: Literal["pdf", "docx", "xlsx", "txt"]


class SearchHit(BaseModel):
    doc_id: str
    page: int
    snippet: str


class Table(BaseModel):
    doc_id: str
    page: int
    table_index: int
    rows: list[list[str]]


class Rule(BaseModel):
    rule_id: str
    title: str
    description: str
    formula: str | None = None
    inputs: list[str] = Field(default_factory=list)
    threshold: str | None = None
    severity: Severity | None = None
    source: str = Field(description="Where the rule comes from, so the memo can cite it")


class WebResult(BaseModel):
    url: str
    title: str
    snippet: str
    tier: int


class WebPage(BaseModel):
    url: str
    title: str
    markdown: str
    tier: int
    snapshot_path: str

class Finding(BaseModel):
    """One result for the memo, slides, UI and scorer."""

    finding_id: str
    type: FindingType
    title: str
    explanation: str
    severity: Severity
    status: Status
    citations: list[Citation]
    documents_searched: list[str] = Field(default_factory=list)
    follow_up: str = Field(description="What the bank should ask the borrower")
    check_id: str | None = Field(default=None, description="'C01' or a rule_id")