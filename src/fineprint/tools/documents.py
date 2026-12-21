"""Upload lane tools. AREA 2 owns this file.

These read what the user uploaded (annual reports, loan applications,
management accounts). Every result must carry a Citation with the page.

Done when: each function works on a real 20+ page PDF and a Word file, returns
page-accurate citations, and has tests in tests/test_documents.py.
Suggested libraries: pymupdf or pdfplumber for PDF, python-docx for Word.
"""
from __future__ import annotations

from fineprint.contract import ToolResult


def list_documents() -> ToolResult:
    """List every uploaded document. data: list[DocumentInfo]."""
    raise NotImplementedError("area 2")


def get_page(doc_id: str, page: int) -> ToolResult:
    """Return the text of one page (1-based). data: str. One Citation for the page."""
    raise NotImplementedError("area 2")


def search_text(query: str, doc_id: str | None = None, max_hits: int = 10) -> ToolResult:
    """Find a phrase in one document or all of them. data: list[SearchHit].

    One Citation per hit. Search must be case-insensitive and handle numbers
    written with commas, for example 1,250,000.
    """
    raise NotImplementedError("area 2")


def get_table(doc_id: str, page: int, table_index: int = 0) -> ToolResult:
    """Return one table from a page as rows of strings. data: Table."""
    raise NotImplementedError("area 2")
