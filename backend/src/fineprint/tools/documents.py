"""Upload lane tools. AREA 2 owns this file.

These read what the user uploaded (annual reports, loan applications,
management accounts). Every result must carry a Citation with the page.

Done when: each function works on a real 20+ page PDF and a Word file, returns
page-accurate citations, and has tests in tests/test_documents.py.
Libraries: pdfplumber for PDF, python-docx for Word, openpyxl for Excel. They are
imported only when a file is opened, so other areas can run tests without them.

Word files do not store page numbers, so a Word or text file is a new page every
6,000 characters. In an Excel file each sheet is a page, and a long sheet or a
.csv file is a new page every 200 rows.

A scanned page is read with Tesseract if that program is installed, and its
locator says "(scan)". Reading hard PDF pages (scans, sideways text, hidden text,
columns, words printed close together) is in pdf_pages.py.
"""
from __future__ import annotations

import csv
import hashlib
import io
import re
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache
from itertools import zip_longest
from pathlib import Path
from typing import NamedTuple

from fineprint import config
from fineprint.contract import (
    Citation,
    DocumentInfo,
    SearchHit,
    Table,
    ToolResult,
    failure,
    success,
)
from fineprint.tools.pdf_pages import LITTLE_TEXT, SCAN_NOTE, SPACING, UNREAD_NOTE, can_read_scans, open_page, read_page
from fineprint.tools.wording import other_wordings

KINDS = {
    ".pdf": "pdf", ".docx": "docx", ".txt": "txt", ".csv": "txt", ".xlsx": "xlsx", ".xlsm": "xlsx",
}
OLD_EXCEL = (".xls", ".xlsb")  # we cannot read these, so they are listed with 0 pages
SHEET_ROWS = 200  # rows of a sheet in one page
MAX_SCANS = 40  # scanned pages read in one file by a search, at about 7 seconds each
PART_SIZE = 6000  # characters of a Word or text file in one page
SMALL_FILE = 500  # bytes. Smaller files are not compared, because reading one twice costs nothing
QUOTE_LIMIT = 400  # same cap as Citation.quote
QUERY_LIMIT = 200
MAX_HITS = 50
GROUP = 10  # pages of a PDF read with one opening
CAREFUL_PAGES = 3  # the start of a file says what it is, so a quick look reads it with care
CONTEXT = 120  # characters shown on each side of a match
LOOKALIKES = ("'\u2018\u2019", '"\u201c\u201d', "-\u2010\u2011\u2013\u2014\u2212")  # straight and curly marks


class OldExcelFile(Exception):
    """An .xls or .xlsb file. Open it in Excel and save it as .xlsx."""


def _files() -> dict[str, Path]:
    """Return {doc_id: path}. The doc_id is the file name. Copies are left out."""
    if not config.UPLOAD_DIR.is_dir():
        return {}
    found = {
        p.name: p
        for p in sorted(config.UPLOAD_DIR.iterdir())
        if p.is_file() and p.suffix.lower() in (*KINDS, *OLD_EXCEL) and not p.name.startswith(("~$", "."))
    }
    copies = _copies(found)
    return {name: path for name, path in found.items() if name not in copies}


@lru_cache(maxsize=256)
def _fingerprint(path: Path, modified: int) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _copies(found: dict[str, Path]) -> dict[str, str]:
    """Files with exactly the same content as another: {copy: the one we read}."""
    sizes: dict[int, list[str]] = {}
    for name, path in found.items():
        if (size := path.stat().st_size) >= SMALL_FILE:
            sizes.setdefault(size, []).append(name)
    first: dict[str, str] = {}
    copies = {}
    for names in sizes.values():
        for name in names if len(names) > 1 else []:
            mark = _fingerprint(found[name], found[name].stat().st_mtime_ns)
            if mark in first:
                copies[name] = first[mark]
            else:
                first[mark] = name
    return copies


def ignored_files() -> dict[str, str]:
    """Everything in the upload folder that is not read, and why: {name: reason}."""
    if not config.UPLOAD_DIR.is_dir():
        return {}
    readable = _files()
    every = {p.name: p for p in sorted(config.UPLOAD_DIR.iterdir()) if not p.name.startswith(("~$", "."))}
    copies = _copies({
        n: p for n, p in every.items() if p.is_file() and p.suffix.lower() in (*KINDS, *OLD_EXCEL)
    })
    reasons = {}
    for name, path in every.items():
        if path.is_dir():
            if any(inside.is_file() for inside in path.rglob("*")):
                reasons[name] = "files inside a folder are not read. Move them next to the other files"
        elif name in copies:
            reasons[name] = f"it is an exact copy of {copies[name]}, so it was read once"
        elif name not in readable:
            reasons[name] = "this type cannot be read. Send a PDF, Word (.docx), Excel (.xlsx), .csv or .txt file"
    return reasons


def _find_file(doc_id: str) -> tuple[str, Path] | None:
    """The file for a doc_id. Forgives capitals and a missing .pdf if only one file fits."""
    files = _files()
    if doc_id in files:
        return doc_id, files[doc_id]
    wanted = str(doc_id).strip().casefold()
    for name_of in (lambda p: p.name.casefold(), lambda p: p.stem.casefold()):
        fits = [(name, path) for name, path in files.items() if name_of(path) == wanted]
        if len(fits) == 1:
            return fits[0]
    return None


def _page_number(page) -> int | None:
    """LLMs also write a page as "4", 4.0 or "p.4"."""
    match = re.fullmatch(r"(?:p\.?|page)?\s*(-?\d+)(?:\.0)?", str(page).strip().lower())
    return int(match.group(1)) if match else None


# ------------------------------ Word and text files ------------------------------

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_FALLBACK = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"  # a second copy of a text box


def _word_text(element) -> str:
    """All words in one part of a Word file, with tracked changes and text boxes.

    python-docx leaves out words that were added with tracked changes. Deleted
    words are shown too, and marked, because a lender may want to know.
    """
    pieces: list[str] = []
    deleted: list[str] = []

    def walk(node) -> None:
        if node.tag == _FALLBACK:
            return
        if node.tag == f"{_W}t":
            pieces.append(node.text or "")
        elif node.tag == f"{_W}delText":
            deleted.append(node.text or "")
        elif node.tag == f"{_W}tab":
            pieces.append("\t")
        elif node.tag in (f"{_W}br", f"{_W}cr"):
            pieces.append("\n")
        for child in node:
            walk(child)
            if child.tag == f"{_W}p" and node.tag != f"{_W}body":
                pieces.append("\n")  # paragraphs inside a cell, box or footnote

    walk(element)
    text = "".join(pieces).rstrip("\n")
    if "".join(deleted).strip():
        text += f" [deleted with tracked changes: {''.join(deleted).strip()}]"
    return text


class _Block(NamedTuple):
    text: str
    rows: list[list[str]] | None  # set if this is a table


def _word_blocks(path: Path) -> list[_Block]:
    """Paragraphs and tables in reading order, then headers, footnotes and comments."""
    import docx
    from docx.table import Table as DocxTable

    document = docx.Document(str(path))
    blocks: list[_Block] = []
    for block in document.iter_inner_content():
        if not isinstance(block, DocxTable):
            blocks.append(_Block(_word_text(block._p), None))
            continue
        rows, size = [], 0
        for row in block.rows:
            cells = [_word_text(cell._tc) for cell in row.cells]
            line = " | ".join(cells)
            if rows and size + len(line) > PART_SIZE:  # a very long table
                blocks.append(_Block("\n".join(" | ".join(r) for r in rows), rows))
                rows, size = [], 0
            rows.append(cells)
            size += len(line)
        blocks.append(_Block("\n".join(" | ".join(r) for r in rows), rows))

    extra: list[str] = []
    for section in document.sections:
        for name, part in (("Header", section.header), ("Footer", section.footer)):
            if not part.is_linked_to_previous:
                extra.append(f"{name}: {' '.join(_word_text(part._element).split())}")
    for relation in document.part.rels.values():
        for kind, tag, name in (("/footnotes", "footnote", "Footnote"), ("/comments", "comment", "Comment")):
            if relation.reltype.endswith(kind) and not relation.is_external:
                from lxml import etree

                for note in etree.fromstring(relation.target_part.blob).iter(f"{_W}{tag}"):
                    extra.append(f"{name}: {' '.join(_word_text(note).split())}")
    blocks += [_Block(line, None) for line in dict.fromkeys(extra) if not line.endswith(": ")]
    return blocks


def _decode(raw: bytes) -> str:
    """Text files do not say how they are written. Try UTF-8, then Chinese, then Windows."""
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", errors="replace")
    for encoding in ("utf-8-sig", "big5hkscs", "gb18030"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("cp1252", errors="replace")


def _text_blocks(path: Path) -> list[_Block]:
    return [_Block(line, None) for line in _decode(path.read_bytes()).splitlines()]


@lru_cache(maxsize=16)
def _parts(path: Path, modified: int) -> tuple[tuple[_Block, ...], ...]:
    """The pages of a Word, text or .csv file. There is always at least one."""
    if path.suffix.lower() == ".csv":
        rows = [[c.strip() for c in row] for row in csv.reader(io.StringIO(_decode(path.read_bytes())))]
        rows = [row for row in rows if any(row)]
        groups = [rows[n : n + SHEET_ROWS] for n in range(0, len(rows), SHEET_ROWS)] or [[]]
        return tuple((_Block("\n".join(" | ".join(r) for r in group), group),) for group in groups)

    blocks = _word_blocks(path) if path.suffix.lower() == ".docx" else _text_blocks(path)
    parts: list[list[_Block]] = [[]]
    size = 0
    for block in blocks:
        pieces = [block]
        if block.rows is None and len(block.text) > PART_SIZE:  # one endless paragraph
            pieces = [_Block(piece, None) for piece in re.findall(r"(?s).{1,%d}(?:\s|$)|\S{%d,}" % (PART_SIZE, PART_SIZE), block.text)]
        for piece in pieces:
            if size and size + len(piece.text) > PART_SIZE:
                parts.append([])
                size = 0
            parts[-1].append(piece)
            size += len(piece.text) + 1
    return tuple(map(tuple, parts))


# One piece of an Excel number format: a currency, "text" in quotes, a character
# after a backslash, a colour or spacing (not shown), digits, or anything else.
_FORMAT = re.compile(r'\[\$([^\]-]*)[^\]]*\]|"([^"]*)"|\\(.)|(\[[^\]]*\]|_.|\*.)|([#0?.,%]+)|(.)')


def _shown(cell) -> str:
    """A cell the way the sheet shows it. Dates are written as 2025-12-31.

    The format can change the scale: with "#,##0," the sheet shows 184,000,000
    as 184,000. A format we do not know gives the plain value, never a blank.
    """
    value = cell.value
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.isoformat(" ").removesuffix(" 00:00:00")
    if isinstance(value, bool):
        return str(value).upper()
    if not isinstance(value, (int, float)):
        return " ".join(str(value).split())
    exact = Decimal(format(value, ".15g"))  # Excel also keeps 15 digits
    return _format_number(exact, cell.number_format or "") or format(value, ".15g")


def _format_number(value: Decimal, style: str) -> str | None:
    """Apply an Excel number format. Returns None if we cannot do it safely."""
    if re.search(r"\[[<>=]", style):
        return None  # the format changes with the size of the number
    sections = style.split(";")
    own_negative = value < 0 and len(sections) > 1
    before, digits, after = "", "", ""
    for currency, quoted, escaped, _, number, other in _FORMAT.findall(sections[own_negative]):
        if other and other not in "$£€¥()+-: ":
            return None  # dates, fractions, 1.0E+06 and words such as General
        if number:
            if digits and number != "%":
                return None
            digits += number
        elif digits:
            after += currency or quoted or escaped or other
        else:
            before += currency or quoted or escaped or other
    if not re.search("[#0?]", digits):
        return None

    value = value.scaleb(2 * digits.count("%"))
    digits = digits.replace("%", "")
    whole, _, decimals = digits.partition(".")
    scale = len(whole) - len(whole.rstrip(",")) + decimals.count(",")
    decimals = decimals.replace(",", "")
    value = value.scaleb(-3 * scale)
    # Excel rounds 2.5 up to 3. Python would round it to 2.
    value = value.quantize(Decimal(1).scaleb(-len(decimals)), ROUND_HALF_UP)
    comma = "," if "," in whole.rstrip(",") else ""
    text = f"{abs(value):{comma}f}"
    for optional in reversed(decimals):  # 1.50 is shown as 1.5 with the format 0.##
        if optional == "0" or not text.endswith("0"):
            break
        text = text[:-1]
    text = text.rstrip(".") if decimals else text
    text = text.zfill(whole.count("0")) if not comma else text
    percent = "%" if "%" in sections[own_negative] else ""
    shown = f"{before}{text}{percent}{after}".strip()
    # Some formats only turn a negative number red, so make sure it has a sign.
    is_marked = own_negative and ("-" in before or "(" in before)
    return shown if value >= 0 or is_marked else f"-{shown}"


class _Sheet(NamedTuple):
    title: str
    rows: tuple[tuple[str, ...], ...]
    notes: tuple[str, ...]  # comments people wrote on cells


@lru_cache(maxsize=8)
def _sheets(path: Path, modified: int) -> tuple[_Sheet, ...]:
    """Every page of a workbook. What Excel hides is read too, and marked as hidden.

    Kept in memory for the same reason as _all_pages.
    """
    import openpyxl

    values = openpyxl.load_workbook(path, data_only=True)
    formulas = openpyxl.load_workbook(path)
    pages = []
    for sheet in values.worksheets:
        # _cells holds only the cells that exist. iter_rows would also visit every
        # empty one, up to 17 billion if the last cell of the sheet has a format.
        is_formula = {place for place, cell in formulas[sheet.title]._cells.items() if cell.data_type == "f"}
        grid: dict[int, dict[int, str]] = {}
        notes: dict[int, list[str]] = {}
        for (row, column), cell in sorted(sheet._cells.items()):
            text = _shown(cell)
            # Excel saves the result next to a formula. Other programs may not.
            if cell.value is None and (row, column) in is_formula and cell.data_type != "str":
                text = "[formula without a result]"
            if text:
                grid.setdefault(row, {})[column] = text
            if cell.comment:
                grid.setdefault(row, {})
                note = " ".join(cell.comment.text.split())
                notes.setdefault(row, []).append(f"Note on cell {cell.coordinate}: {note}")

        columns = sorted({column for cells in grid.values() for column in cells})
        hidden_rows = {n for n, row in sheet.row_dimensions.items() if row.hidden}
        title = f"Sheet: {sheet.title}" + ("" if sheet.sheet_state == "visible" else " (hidden sheet)")
        for hidden in (c for c in sheet.column_dimensions.values() if c.hidden):
            for n in (n for n in columns if hidden.min <= n <= hidden.max):
                heading = next(cells[n] for cells in grid.values() if n in cells)
                title += f", hidden column: {heading}"
        numbers = sorted(grid)
        for start in range(0, max(1, len(numbers)), SHEET_ROWS):
            part = numbers[start : start + SHEET_ROWS]
            rows = [
                tuple(grid[n].get(c, "") for c in columns) + (("[hidden row]",) if n in hidden_rows else ())
                for n in part
                if grid[n]
            ]
            where = f", from row {part[0]}" if start else "" if part else " (no text or figures)"
            pages.append(_Sheet(title + where, tuple(rows), tuple(x for n in part for x in notes.get(n, []))))
    return tuple(pages)


def _row_text(cells: tuple[str, ...]) -> str:
    return " | ".join(cells).rstrip(" |")


def _page_count(path: Path) -> int:
    if path.suffix.lower() in OLD_EXCEL:
        raise OldExcelFile
    if KINDS[path.suffix.lower()] == "xlsx":
        return len(_sheets(path, path.stat().st_mtime_ns))
    if path.suffix.lower() != ".pdf":
        return len(_parts(path, path.stat().st_mtime_ns))
    return _pdf_page_count(path, path.stat().st_mtime_ns)


@lru_cache(maxsize=256)
def _pdf_page_count(path: Path, modified: int) -> int:
    """Kept, because get_page asks for every page and counting a long PDF takes half a second."""
    import pdfplumber

    with pdfplumber.open(path) as pdf:
        return len(pdf.pages)


def _page_text(path: Path, page: int) -> str:
    suffix = path.suffix.lower()
    modified = path.stat().st_mtime_ns
    if KINDS[suffix] == "xlsx":
        sheet = _sheets(path, modified)[page - 1]
        return "\n".join([sheet.title, *map(_row_text, sheet.rows), *sheet.notes])
    if suffix != ".pdf":
        return "\n".join(block.text for block in _parts(path, modified)[page - 1])
    text = _printed(path, modified, page).text
    if text.strip() and UNREAD_NOTE not in text:
        return text
    import pdfplumber

    with pdfplumber.open(path) as pdf:  # maybe a scan, which takes long to read, so only this page
        return read_page(path, modified, pdf.pages[page - 1])


class _Printed(NamedTuple):
    text: str  # as read_page gives it without reading scans
    has_images: bool


def _printed(path: Path, modified: int, page: int) -> _Printed:
    return _printed_group(path, modified, (page - 1) // GROUP)[(page - 1) % GROUP]


@lru_cache(maxsize=512)
def _printed_group(path: Path, modified: int, group: int) -> list[_Printed]:
    """A few pages at once. Opening a long PDF takes longer than reading a page, and most callers want them all."""
    import pdfplumber

    found = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages[group * GROUP : (group + 1) * GROUP]:
            found.append(_Printed(read_page(path, modified, page, read_scans=False), bool(page.images)))
            page.close()
    return found


def _locator(page: int, is_scan: bool) -> str:
    """Says "(scan)", so a person knows which figures a program read from a picture."""
    return f"p.{page} (scan)" if is_scan else f"p.{page}"


def list_documents() -> ToolResult:
    """List every uploaded document. data: list[DocumentInfo].

    pages is 0 when a file is there but could not be opened: it is damaged, locked
    or an old Excel file (.xls, .xlsb) that must be saved as .xlsx first.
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
            DocumentInfo(
                doc_id=doc_id, name=path.name, pages=pages, kind=KINDS.get(path.suffix.lower(), "xlsx")
            )
        )
    return success(docs)


def get_page(doc_id: str, page: int) -> ToolResult:
    """Return the text of one page (1-based). data: str. One Citation for the page.

    doc_id comes from list_documents. A text in square brackets, such as
    [Hidden text on this page: ...], is a note about the page. [unclear] is a figure
    on a scan that we could not read safely: say it is unclear, never guess it.
    The Citation quotes the start of the page, so replace the quote with the exact
    words when you cite a claim.
    """
    found = _find_file(doc_id)
    if found is None:
        return failure(f"unknown doc_id '{doc_id}'. The files are: {', '.join(_files()) or 'none'}")
    doc_id, path = found
    number = _page_number(page)
    if number is None:
        return failure(f"page must be a number, not '{page}'")
    page = number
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
        why = "" if can_read_scans() else ". Install Tesseract to read scans"
        return failure(f"page {page} of '{doc_id}' has no readable text. It may be a scan{why}")
    citation = Citation(
        source_id=doc_id,
        kind="upload",
        locator=_locator(page, text.startswith(SCAN_NOTE)),
        quote=text.removeprefix(SCAN_NOTE).strip()[:QUOTE_LIMIT],
    )
    return success(text, [citation])


class _Pages(NamedTuple):
    texts: list[str]
    scans: set[int]  # pages read from a picture
    unread: list[int]  # pages with words we could not read


@lru_cache(maxsize=32)
def _all_pages(path: Path, modified: int) -> _Pages:
    """Every page of a file.

    Kept in memory, because reading a long PDF takes seconds and the agent
    searches many times. modified is there so an edited file is read again.
    """
    if KINDS.get(path.suffix.lower()) != "pdf":
        return _Pages([_page_text(path, n) for n in range(1, _page_count(path) + 1)], set(), [])
    pages = _Pages([], set(), [])
    for number in range(1, _page_count(path) + 1):
        text, has_images = _printed(path, modified, number)
        if (UNREAD_NOTE in text or not text.strip()) and len(pages.scans) < MAX_SCANS:
            text = _page_text(path, number)
        if text.startswith(SCAN_NOTE):
            pages.scans.add(number)
        elif UNREAD_NOTE in text or (not text.strip() and has_images):
            pages.unread.append(number)
        # Our own notes must not be found by a search.
        pages.texts.append(text.removeprefix(SCAN_NOTE).replace(UNREAD_NOTE, "").strip())
    return pages


def every_text(quick: bool = False) -> list[str]:
    """The names of the files, then the text of every page in order. Not a tool of the LLM.

    quick reads a 175-page PDF in seconds instead of minutes, but it does not know columns
    or hidden text. So use it only to look for words, and never to quote a page.
    """
    documents = list_documents().data
    files = _files()
    texts = [document.name for document in documents]
    for document in documents:
        if document.pages:
            texts += _file_texts(document, files[document.doc_id], quick)
    return texts


def _file_texts(document: DocumentInfo, path: Path, quick: bool) -> list[str]:
    texts = [""] * document.pages
    with_care = list(range(1, document.pages + 1))
    if quick and document.kind == "pdf":
        try:
            texts = _quick_texts(path)
            with_care = [n for n in with_care if n <= CAREFUL_PAGES or len(texts[n - 1].split()) < LITTLE_TEXT]
        except ImportError:
            raise
        except Exception:  # the quick program cannot open it, so use the other one
            texts = [""] * document.pages
    for number in with_care:
        page = get_page(document.doc_id, number)
        texts[number - 1] = page.data if page.ok else ""
    return texts


def _quick_texts(path: Path) -> list[str]:
    import pymupdf

    with pymupdf.open(path) as pdf:
        return [page.get_text() for page in pdf]


def _query_pattern(query: str) -> re.Pattern[str]:
    """Match any case, line breaks, curly marks, and numbers with or without commas.

    A number only matches a whole number: 12 is not found inside 120 or 12,000.
    """
    query = query.strip()
    pattern = ""
    for piece in re.split(r"(\s+|\d(?:,?\d)*)", query):
        if piece[:1].isspace():
            pattern += r"\s+"
        elif piece[:1].isdecimal():
            pattern += ",?".join(piece.replace(",", ""))
        else:
            for n, letter in enumerate(piece):
                same = next((marks for marks in LOOKALIKES if letter in marks), letter)
                if n and letter.isalpha() and piece[n - 1].isalpha():
                    pattern += r"(?:-\s+)?"  # a word split over two lines: borrow- ings
                pattern += "[" + re.escape(same) + "]" if len(same) > 1 else re.escape(letter)
    before = r"(?<!\d)(?<!\d[.,])" if query[0].isdecimal() else ""
    after = r"(?!\d|[.,]\d)" if query[-1].isdecimal() else ""
    return re.compile(before + pattern + after, re.IGNORECASE)


_DIGITS = "0123456789,."


def _cut(text: str) -> str:
    """Shorten to the quote limit without cutting a word or a figure in half."""
    if len(text) <= QUOTE_LIMIT:
        return text
    space = text.rfind(" ", QUOTE_LIMIT - 40, QUOTE_LIMIT + 1)
    if space > 0:
        return text[:space]
    cut = text[:QUOTE_LIMIT]
    return cut.rstrip(_DIGITS) if text[QUOTE_LIMIT] in _DIGITS else cut


def _snippets(pattern: re.Pattern[str], text: str) -> list[str]:
    """Return the words around each match. Matches already shown are skipped."""
    text = " ".join(text.split())
    found, shown_to = [], 0
    for match in pattern.finditer(text):
        if match.end() <= shown_to:
            continue
        # Widen to the nearest space, so no word or number is cut in half. Very
        # long words and Chinese text have no space nearby, so stop after 30.
        side = min(CONTEXT, max(0, (QUOTE_LIMIT - len(match[0])) // 2 - 30))
        start, end = max(0, match.start() - side), min(len(text), match.end() + side)
        start = max(text.rfind(" ", 0, start + 1) + 1, start - 30)
        space = text.find(" ", end)
        end = min(space if space >= 0 else len(text), end + 30)
        # Chinese text can stop inside a figure, so take in the rest of it.
        while start > 0 and text[start] in _DIGITS and text[start - 1] in _DIGITS:
            start -= 1
        while end < len(text) and text[end - 1] in _DIGITS and text[end] in _DIGITS:
            end += 1
        found.append(_cut(text[start:end]))
        shown_to = end
    return found


def search_text(query: str, doc_id: str | None = None, max_hits: int = 10) -> ToolResult:
    """Find a phrase in one document or all of them. data: list[SearchHit].

    Finds the exact phrase, so search for short wording such as "bank loans".
    Any case works, and so do numbers with or without commas. If the phrase is
    nowhere, other words for the same thing are tried, such as "borrowings" for
    "loans" and 184,000 for "184 million". Check that a hit means what you need. Hits are shared
    out between documents. If you get max_hits results there may be more, so
    use a longer phrase or one doc_id. An empty list means the phrase is not in
    any text we could read. If some pages are scans or damaged, you get an
    error instead, because the phrase could still be there.
    """
    if not query.strip():
        return failure("query is empty")
    if len(query) > QUERY_LIMIT:
        return failure(f"query is too long. Use at most {QUERY_LIMIT} characters")
    files = _files()
    if doc_id is not None:
        found = _find_file(doc_id)
        if found is None:
            return failure(f"unknown doc_id '{doc_id}'. The files are: {', '.join(files) or 'none'}")
        files = dict([found])
    try:
        max_hits = int(max_hits)
    except (TypeError, ValueError):
        max_hits = 10

    result = _search(query, files, max_hits)
    if not result.data:
        for other in other_wordings(query):
            again = _search(other, files, max_hits)
            if again.data:
                return again  # the hits show the words that are really there
    return result


def _search(query: str, files: dict[str, Path], max_hits: int) -> ToolResult:
    """Search for one wording."""
    pattern = _query_pattern(query)
    per_document: list[list[SearchHit]] = []
    unread: list[str] = []
    scanned: set[tuple[str, int]] = set()
    for name, path in files.items():
        try:
            pages = _all_pages(path, path.stat().st_mtime_ns)
        except ImportError:
            raise
        except Exception as exc:  # one bad upload must not stop the search
            unread.append(f"{name} ({type(exc).__name__})")
            continue
        if pages.unread:
            unread.append(f"{name} (scanned pages {', '.join(map(str, pages.unread))})")
        scanned |= {(name, number) for number in pages.scans}
        per_document.append(
            [
                SearchHit(doc_id=name, page=number, snippet=snippet)
                for number, text in enumerate(pages.texts, 1)
                for snippet in _snippets(pattern, text)
            ]
        )

    # Take one hit from each document in turn, so a long report cannot crowd out
    # the others. Finding the same thing in two documents is the point.
    in_turn = [hit for row in zip_longest(*per_document) for hit in row if hit is not None]
    hits = in_turn[: max(1, min(max_hits, MAX_HITS))]
    if not hits and unread:
        return failure(f"'{query}' was not found, but some text could not be read: {'; '.join(unread)}")
    hits.sort(key=lambda hit: (hit.doc_id, hit.page))
    citations = [
        Citation(
            source_id=hit.doc_id,
            kind="upload",
            locator=_locator(hit.page, (hit.doc_id, hit.page) in scanned),
            quote=hit.snippet,
        )
        for hit in hits
    ]
    return success(hits, citations)


class _Row(NamedTuple):
    cells: list[str]
    text: str  # the row as get_page shows it, so it can be quoted


# A printed figure: 1,234 (56.7) -8% HK$12 or a dash for nil
_FIGURE = re.compile(
    r"(?:[A-Z]{0,3}[$£€¥]\s?)?(?:[(\-–—−]*\s?[A-Z]{0,3}[$£€¥]?\d(?:[\d,.]*\d)?%?\)?|[-–—−])|\[unclear\]"
)
_YEAR = re.compile(r"(19|20)\d\d")
_CURRENCY = re.compile(r"[A-Z]{0,3}[$£€¥]|HKD|RMB|USD")


def _tidy(rows: list[_Row]) -> list[_Row]:
    """Drop empty rows and columns. Returns [] if no real table is left."""
    rows = [row for row in rows if any(row.cells)]
    used = [i for i, column in enumerate(zip(*(row.cells for row in rows))) if any(column)]
    if len(rows) < 2 or len(used) < 2:
        return []
    return [_Row([row.cells[i] for i in used], row.text) for row in rows]


def _ruled_tables(page, words: list[dict]) -> list[tuple[tuple, list[_Row]]]:
    """Tables drawn with lines. Returns (box, rows) for each."""
    found = page.find_tables()
    tables = []
    for table in found:
        x0, top, x1, bottom = table.bbox
        if any(
            t is not table
            and x0 <= t.bbox[0] and top <= t.bbox[1] and t.bbox[2] <= x1 and t.bbox[3] <= bottom
            for t in found
        ):
            continue  # a page frame around another table
        cells_by_row = table.extract(**SPACING)
        rows = []
        for row, cells in zip(table.rows, cells_by_row):
            inside = " ".join(w["text"] for w in words if _is_inside(w, row.bbox))
            rows.append(_Row([" ".join((cell or "").split()) for cell in cells], inside))
        # Some tables have lines or shading that do not mark every column. Then
        # figures pile up in one cell, and _aligned_tables does a better job.
        piled = sum(
            any(_is_piled(cell or "") for cell in cells) or _is_squashed(cells) for cells in cells_by_row
        )
        rows = _tidy(rows)
        if rows and piled <= len(cells_by_row) // 10 and not _is_fragment(table, rows, found, words):
            tables.append((table.bbox, rows))
    return tables


def _is_fragment(table, rows: list[_Row], found: list, words: list[dict]) -> bool:
    """True if the lines box in only part of a table, which would split rows from their labels."""
    x0, top, _, bottom = table.bbox
    outside = [
        w for w in words
        if top <= (w["top"] + w["bottom"]) / 2 <= bottom and not any(_is_inside(w, t.bbox) for t in found)
    ]
    no_labels = all(_FIGURE.fullmatch(row.cells[0]) for row in rows[1:] if row.cells[0])
    beside = [w for w in outside if _FIGURE.fullmatch(w["text"]) or (no_labels and w["x1"] <= x0 + 1)]
    split = sum(
        any(row.bbox[1] <= (w["top"] + w["bottom"]) / 2 <= row.bbox[3] for w in beside) for row in table.rows
    )
    return split * 2 > len(table.rows)


def _is_piled(cell: str) -> bool:
    """True if one cell holds figures that belong in several cells."""
    parts = cell.split()
    figures = sum(bool(_FIGURE.fullmatch(p)) and len(p) > 1 for p in parts)
    ends = sum(bool(_FIGURE.fullmatch(line.split()[-1])) for line in cell.split("\n") if line.strip())
    return (figures > 1 and figures == len(parts)) or (figures > 2 and figures * 2 >= len(parts)) or ends > 2


def _is_squashed(cells: list[str | None]) -> bool:
    """True if a label and its figures share one cell and the rest of the row is empty."""
    filled = [cell for cell in cells if (cell or "").strip()]
    if len(filled) != 1 or len(cells) < 2:
        return False
    parts = filled[0].split()
    return len(parts) > 2 and all(_FIGURE.fullmatch(p) for p in parts[-2:])


def _is_inside(word: dict, box: tuple) -> bool:
    x, y = (word["x0"] + word["x1"]) / 2, (word["top"] + word["bottom"]) / 2
    return box[0] <= x <= box[2] and box[1] <= y <= box[3]


class _Cell(NamedTuple):
    x0: float
    x1: float
    text: str

    @property
    def is_figure(self) -> bool:
        return bool(_FIGURE.fullmatch(self.text))


def _printed_lines(words: list[dict]) -> list[tuple[float, float, list[_Cell]]]:
    """Group words into lines, and each line into cells. Returns (top, bottom, cells)."""
    lines: list[list[dict]] = []
    for word in words:
        if lines and abs(word["top"] - lines[-1][-1]["top"]) <= 3 and word["x0"] >= lines[-1][-1]["x1"] - 1:
            lines[-1].append(word)
        else:
            lines.append([word])
    result = []
    for line in lines:
        cells: list[_Cell] = []
        currency: dict | None = None
        for n, word in enumerate(line):
            # "$" is often printed far to the left of its figure. Join the two.
            if _CURRENCY.fullmatch(word["text"]) and n + 1 < len(line) and _FIGURE.fullmatch(line[n + 1]["text"]):
                currency = word
                continue
            new = _Cell(word["x0"], word["x1"], word["text"])
            if currency:
                new, currency = _Cell(currency["x0"], new.x1, f"{currency['text']} {new.text}"), None
            last = cells[-1] if cells else None
            far = last is None or new.x0 - last.x1 > 0.9 * (word["bottom"] - word["top"])
            if far or (new.is_figure and last.is_figure):
                cells.append(new)
            else:
                cells[-1] = _Cell(last.x0, new.x1, f"{last.text} {new.text}")
        result.append((min(w["top"] for w in line), max(w["bottom"] for w in line), cells))
    return result


def _figure_blocks(lines: list[tuple[float, float, list[_Cell]]]) -> list[list[int]]:
    """Find runs of lines that look like a table. Returns line numbers for each run."""
    blocks: list[list[int]] = [[]]
    last = 0  # the last line with figures in the current run
    for n, (top, _, cells) in enumerate(lines):
        block = blocks[-1]
        has_figures = any(c.is_figure for c in cells[1:])
        if block:
            last_top, last_bottom, _ = lines[last]
            gap, height = top - lines[n - 1][1], last_bottom - last_top
            # A total is often a figure on its own line, with no label.
            has_figures = has_figures or (len(cells) == 1 and cells[0].is_figure and top - last_bottom < 2 * height)
            left = min(c.x0 for m in block for c in lines[m][2][1:] if c.is_figure)
            is_prose = not has_figures and any(c.x0 < left - 20 and c.x1 > left + 20 for c in cells)
            if is_prose or n - last > 7 or gap > 6 * height or top < last_top:
                blocks.append(block := [])
        if any(c.is_figure for c in cells[1:]) or (block and has_figures):
            block.extend(range(last + 1 if block else n, n + 1))
            last = n
    joined: list[list[int]] = []
    for block in blocks:
        if joined and _is_continued(lines, joined[-1], block):
            joined[-1] = list(range(joined[-1][0], block[-1] + 1))
        elif block:
            joined.append(block)
    return joined


def _is_continued(lines: list[tuple[float, float, list[_Cell]]], block: list[int], after: list[int]) -> bool:
    """True if only labels stand between two runs and their figures are in the same columns.

    Statements of comprehensive income can have ten label lines in a row.
    """
    if not after or after[0] - block[-1] > 15:
        return False
    above, below = ([c for c in lines[m][2][1:] if c.is_figure] for m in (block[-1], after[0]))
    if len(above) < 2 or len(above) != len(below):
        return False
    same = all(a.x0 < b.x1 and b.x0 < a.x1 for a, b in zip(above, below))
    return same and all(
        c.x1 < above[0].x0 for m in range(block[-1] + 1, after[0]) for c in lines[m][2]
    )


def _aligned_tables(words: list[dict]) -> list[tuple[tuple, list[_Row]]]:
    """Tables without lines, as in most annual reports: a label, then figures in columns."""
    lines = _printed_lines(words)
    tables = []
    end = -1  # the last line of the table before
    for block in _figure_blocks(lines):
        figures = [[c for c in lines[m][2][1:] if c.is_figure] for m in block]
        if sum(map(bool, figures)) < 3:
            continue
        # Figures above each other share a column. A year can be the heading of
        # several columns, so rows of years do not count.
        body = [row for row in figures if not all(_YEAR.fullmatch(c.text) for c in row)]
        columns: list[tuple[float, float]] = []
        for x0, x1, _ in sorted(c for row in body or figures for c in row):
            if columns and x0 < columns[-1][1]:
                columns[-1] = (columns[-1][0], max(columns[-1][1], x1))
            else:
                columns.append((x0, x1))
        label_edge = columns[0][0] - 60  # a cell that starts left of this is a label

        # Headings such as "Notes" or "HK$'000" sit above the first figures, sometimes
        # with a line or two like "Current assets" in between.
        first = block[0]
        gaps = sorted(lines[b][0] - lines[a][1] for a, b in zip(block, block[1:]))
        for m in range(block[0] - 1, max(end, block[0] - 7), -1):
            top, bottom, cells = lines[m]
            limit = max(3 * (bottom - top), 1.5 * gaps[len(gaps) // 2])  # allow for widely spaced rows
            if lines[m + 1][0] - bottom > limit or top > lines[m + 1][0]:
                break
            above = [c for c in cells if any(c.x0 < x1 and c.x1 > x0 for x0, x1 in columns)]
            if above and not any(c.x0 < label_edge for c in above):
                first = m
            elif above or len(cells) > 1 or block[0] - m > 5:
                break  # a sentence, not a heading or a short label

        rows = []
        for m in range(first, block[-1] + 1):
            filled = [""] * (len(columns) + 1)  # 0 is the label
            for cell in lines[m][2]:
                shared = [min(cell.x1, x1) - max(cell.x0, x0) for x0, x1 in columns]
                if cell.x0 < label_edge:
                    at = 0
                elif max(shared) > 0:
                    at = 1 + shared.index(max(shared))
                else:
                    at = sum(x1 <= cell.x0 for _, x1 in columns)
                filled[at] = f"{filled[at]} {cell.text}".strip()
            rows.append(_Row(filled, " ".join(c.text for c in lines[m][2])))
        if rows := _tidy(rows):
            cells = [c for m in block for c in lines[m][2]]
            box = (min(c.x0 for c in cells), lines[first][0], max(c.x1 for c in cells), lines[block[-1]][1])
            tables.append((box, rows))
            end = block[-1]
    return tables


def _pdf_tables(path: Path, page: int) -> list[list[_Row]]:
    import pdfplumber

    modified = path.stat().st_mtime_ns
    with pdfplumber.open(path) as pdf, open_page(path, modified, pdf.pages[page - 1]) as (this_page, words):
        ruled = _ruled_tables(this_page, words) if this_page else []  # None is a scan
        free = [w for w in words if not any(_is_inside(w, box) for box, _ in ruled)]
        found = ruled + _aligned_tables(free)
    return [rows for _, rows in sorted(found, key=lambda t: (t[0][1], t[0][0]))]


def _part_tables(path: Path, page: int) -> list[list[_Row]]:
    """Tables of a Word or .csv file on this page."""
    tables = []
    for block in _parts(path, path.stat().st_mtime_ns)[page - 1]:
        if block.rows:
            width = max(map(len, block.rows))
            tables.append(_tidy([
                _Row([" ".join(c.split()) for c in row] + [""] * (width - len(row)), " | ".join(row))
                for row in block.rows
            ]))
    return [rows for rows in tables if rows]


def _sheet_tables(path: Path, page: int) -> list[list[_Row]]:
    rows = _sheets(path, path.stat().st_mtime_ns)[page - 1].rows
    width = max(map(len, rows), default=0)
    table = _tidy([_Row([*row, *[""] * (width - len(row))], _row_text(row)) for row in rows])
    return [table] if table else []


def get_table(doc_id: str, page: int, table_index: int = 0) -> ToolResult:
    """Return one table from a page as rows of strings. data: Table. A Citation for each row.

    Use it to see which column a figure is in, for example this year or last
    year. table_index starts at 0, from the top of the page. Figures are copied
    as printed, so read the headings for the scale (HK$'000 or millions). An
    empty string is an empty cell. If the headings look incomplete, or the tool
    finds no table, read the page with get_page.
    """
    found = _find_file(doc_id)
    if found is None:
        return failure(f"unknown doc_id '{doc_id}'. The files are: {', '.join(_files()) or 'none'}")
    doc_id, path = found
    number = _page_number(page)
    if number is None:
        return failure(f"page must be a number, not '{page}'")
    page = number
    try:
        total = _page_count(path)
        if not 1 <= page <= total:
            return failure(f"page {page} is out of range. '{doc_id}' has pages 1 to {total}")
        kind = KINDS[path.suffix.lower()]
        tables = {"pdf": _pdf_tables, "xlsx": _sheet_tables}.get(kind, _part_tables)(path, page)
        text = _page_text(path, page)
        page_text = " ".join(text.split())
    except ImportError:
        raise
    except Exception as exc:
        return failure(f"could not read '{doc_id}': {type(exc).__name__}")
    if not tables:
        return failure(f"no table found on page {page} of '{doc_id}'. Read it with get_page")
    if not 0 <= table_index < len(tables):
        return failure(f"page {page} has {len(tables)} table(s). table_index goes from 0 to {len(tables) - 1}")

    rows = tables[table_index]
    locator = f"{_locator(page, text.startswith(SCAN_NOTE))} table {table_index + 1}"
    citations = [
        Citation(source_id=doc_id, kind="upload", locator=locator, quote=_cut(quote))
        for row in rows
        for quote in _quotes(row, page_text)
    ]
    data = Table(doc_id=doc_id, page=page, table_index=table_index, rows=[row.cells for row in rows])
    return success(data, citations)


def _quotes(row: _Row, page_text: str) -> list[str]:
    """The words to cite for a row. They must be on the page exactly as written.

    When cells run over several lines, the row is not printed as one piece, so
    each cell is quoted by itself.
    """
    text = " ".join(row.text.split())
    if text in page_text:
        return [text]
    return [cell for cell in row.cells if cell and cell in page_text]
