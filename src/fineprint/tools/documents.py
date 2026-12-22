"""Upload lane tools. AREA 2 owns this file.

These read what the user uploaded (annual reports, loan applications,
management accounts). Every result must carry a Citation with the page.

Done when: each function works on a real 20+ page PDF and a Word file, returns
page-accurate citations, and has tests in tests/test_documents.py.
Libraries: pdfplumber for PDF, python-docx for Word. They are imported only when
a file is opened, so other areas can run their tests without them.

Word files do not store page numbers, so a Word file counts as one page.
"""
from __future__ import annotations

from pathlib import Path

from fineprint import config
from fineprint.contract import Citation, DocumentInfo, ToolResult, failure, success

KINDS = {".pdf": "pdf", ".docx": "docx", ".txt": "txt"}
QUOTE_LIMIT = 400  # same cap as Citation.quote


def _files() -> dict[str, Path]:
    """Return {doc_id: path}. The doc_id is the file name."""
    if not config.UPLOAD_DIR.is_dir():
        return {}
    return {
        p.name: p
        for p in sorted(config.UPLOAD_DIR.iterdir())
        if p.is_file() and p.suffix.lower() in KINDS and not p.name.startswith(("~$", "."))
    }


def _docx_text(path: Path) -> str:
    """Paragraphs and tables in reading order. Table cells are split by ' | '."""
    import docx
    from docx.table import Table as DocxTable

    lines: list[str] = []
    for block in docx.Document(str(path)).iter_inner_content():
        if isinstance(block, DocxTable):
            lines += [" | ".join(cell.text for cell in row.cells) for row in block.rows]
        else:
            lines.append(block.text)
    return "\n".join(lines)


def _page_count(path: Path) -> int:
    if path.suffix.lower() != ".pdf":
        return 1
    import pdfplumber

    with pdfplumber.open(path) as pdf:
        return len(pdf.pages)


def _page_text(path: Path, page: int) -> str:
    suffix = path.suffix.lower()
    if suffix == ".docx":
        return _docx_text(path)
    if suffix == ".txt":
        return path.read_text(encoding="utf-8", errors="replace")
    import pdfplumber

    with pdfplumber.open(path) as pdf:
        return pdf.pages[page - 1].extract_text() or ""


def list_documents() -> ToolResult:
    """List every uploaded document. data: list[DocumentInfo].

    pages is 0 when a file is there but could not be opened (damaged or locked).
    """
    docs = []
    for doc_id, path in _files().items():
        try:
            pages = _page_count(path)
        except ImportError:
            raise
        except Exception:  # one bad upload must not hide the others
            pages = 0
        docs.append(
            DocumentInfo(doc_id=doc_id, name=path.name, pages=pages, kind=KINDS[path.suffix.lower()])
        )
    return success(docs)


def get_page(doc_id: str, page: int) -> ToolResult:
    """Return the text of one page (1-based). data: str. One Citation for the page.

    doc_id comes from list_documents. The Citation quotes the start of the page,
    so replace the quote with the exact words when you cite a claim.
    """
    path = _files().get(doc_id)
    if path is None:
        return failure(f"unknown doc_id '{doc_id}'. Call list_documents first")
    try:
        total = _page_count(path)
        if not 1 <= page <= total:
            return failure(f"page {page} is out of range. '{doc_id}' has pages 1 to {total}")
        text = _page_text(path, page).strip()
    except ImportError:
        raise
    except Exception as exc:
        return failure(f"could not read '{doc_id}': {type(exc).__name__}")
    if not text:
        return failure(f"page {page} of '{doc_id}' has no readable text. It may be a scan")
    citation = Citation(source_id=doc_id, kind="upload", locator=f"p.{page}", quote=text[:QUOTE_LIMIT])
    return success(text, [citation])


def search_text(query: str, doc_id: str | None = None, max_hits: int = 10) -> ToolResult:
    """Find a phrase in one document or all of them. data: list[SearchHit].

    One Citation per hit. Search must be case-insensitive and handle numbers
    written with commas, for example 1,250,000.
    """
    raise NotImplementedError("area 2")


def get_table(doc_id: str, page: int, table_index: int = 0) -> ToolResult:
    """Return one table from a page as rows of strings. data: Table."""
    raise NotImplementedError("area 2")