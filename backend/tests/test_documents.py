"""Tests for the four document tools. All files are made here, nothing real."""
import os
import re
import shutil

import pytest

from fineprint import config
from fineprint.tools import documents, pdf_pages
from fineprint.tools.documents import _cut, _is_squashed, every_text, get_page, get_table, list_documents, search_text
from fineprint.tools.pdf_pages import _agrees, _in_rows
from fineprint.verify import quote_in_text

pytest.importorskip("pdfplumber")
docx = pytest.importorskip("docx")


def make_pdf(path, pages):
    """Write a tiny PDF with one line of text per page. '' makes an empty page."""
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(len(pages)))
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    for i, text in enumerate(pages):
        stream = f"BT /F1 12 Tf 50 700 Td ({text}) Tj ET" if text else ""
        objects.append(
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {5 + 2 * i} 0 R >>"
        )
        objects.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
    out, offsets = b"%PDF-1.4\n", []
    for n, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{n} 0 obj\n{body}\nendobj\n".encode()
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    path.write_bytes(out)


@pytest.fixture
def uploads(tmp_path, monkeypatch):
    folder = tmp_path / "uploads"
    folder.mkdir()
    monkeypatch.setattr(config, "UPLOAD_DIR", folder)
    return folder


def test_lists_supported_files_with_page_counts(uploads):
    make_pdf(uploads / "report.pdf", [f"Page {n}" for n in range(1, 26)])
    docx.Document().save(uploads / "loan.docx")
    (uploads / ".gitkeep").touch()
    (uploads / "photo.png").touch()
    found = {d.doc_id: (d.pages, d.kind) for d in list_documents().data}
    assert found == {"report.pdf": (25, "pdf"), "loan.docx": (1, "docx")}


def test_empty_or_missing_folder_is_an_empty_list(uploads):
    assert list_documents().data == []
    uploads.rmdir()
    assert list_documents().data == []


def test_damaged_file_does_not_hide_the_others(uploads):
    (uploads / "bad.pdf").write_bytes(b"not a pdf")
    make_pdf(uploads / "good.pdf", ["Hello"])
    assert {d.doc_id: d.pages for d in list_documents().data} == {"bad.pdf": 0, "good.pdf": 1}
    assert not get_page("bad.pdf", 1).ok


def test_a_long_pdf_is_not_opened_for_every_page(uploads, monkeypatch):
    make_pdf(uploads / "report.pdf", [f"Page {n}" for n in range(1, 26)])
    pdfplumber = pytest.importorskip("pdfplumber")
    opened, real = [], pdfplumber.open
    monkeypatch.setattr(pdfplumber, "open", lambda path: opened.append(path) or real(path))
    assert [get_page("report.pdf", n).data for n in range(1, 26)] == [f"Page {n}" for n in range(1, 26)]
    assert search_text("page 25").data and len(opened) == 4  # once to count the pages, then three groups of ten


def test_a_changed_file_is_read_again(uploads):
    make_pdf(uploads / "report.pdf", ["Old words"])
    assert get_page("report.pdf", 1).data == "Old words"
    make_pdf(uploads / "report.pdf", ["New words", "More"])
    os.utime(uploads / "report.pdf", ns=(1, 1))
    assert [get_page("report.pdf", n).data for n in (1, 2)] == ["New words", "More"]


def test_every_text_is_the_names_and_then_all_pages(uploads):
    long = " ".join(["ab"] * 25)
    make_pdf(uploads / "a.pdf", ["One", "Two", "Three", long, ""])
    (uploads / "b.pdf").write_bytes(b"not a pdf")
    (uploads / "c.txt").write_text("Notes")
    for quick in (True, False):
        texts = [text.strip() for text in every_text(quick)]
        assert texts == ["a.pdf", "b.pdf", "c.txt", "One", "Two", "Three", long, "", "Notes"]


def test_returns_the_right_page_with_a_matching_citation(uploads):
    make_pdf(uploads / "report.pdf", ["First page", "Revenue was HK$120 million", "Last page"])
    r = get_page("report.pdf", 2)
    assert r.ok and r.data == "Revenue was HK$120 million"
    (c,) = r.citations
    assert (c.source_id, c.kind, c.locator, c.quote) == ("report.pdf", "upload", "p.2", r.data)


@pytest.mark.parametrize("page", [0, -1, 3])
def test_page_out_of_range_fails(uploads, page):
    make_pdf(uploads / "report.pdf", ["One", "Two"])
    r = get_page("report.pdf", page)
    assert not r.ok and "1 to 2" in r.error


def test_unknown_document_and_path_tricks_fail(uploads):
    (uploads.parent / "secret.txt").write_text("secret")
    assert not get_page("nope.pdf", 1).ok
    assert not get_page("../secret.txt", 1).ok


def test_page_without_text_says_it_may_be_a_scan(uploads):
    make_pdf(uploads / "scan.pdf", [""])
    r = get_page("scan.pdf", 1)
    assert not r.ok and "scan" in r.error


def test_word_file_includes_tables_in_order(uploads):
    d = docx.Document()
    d.add_paragraph("Loan application")
    row = d.add_table(rows=1, cols=2).rows[0].cells
    row[0].text, row[1].text = "Amount", "HK$5,000,000"
    d.add_paragraph("Signed")
    d.save(uploads / "loan.docx")
    assert get_page("loan.docx", 1).data.split("\n") == ["Loan application", "Amount | HK$5,000,000", "Signed"]


def test_long_page_keeps_full_text_but_caps_the_quote(uploads):
    (uploads / "long.txt").write_text("x" * 1000)
    r = get_page("long.txt", 1)
    assert len(r.data) == 1000 and len(r.citations[0].quote) == 400


# search_text ----------------------------------------------------------------


def where(result):
    return [(h.doc_id, h.page) for h in result.data]


def test_search_finds_the_page_and_cites_it(uploads):
    make_pdf(uploads / "report.pdf", ["Nothing here", "Bank loans were HK$5 million", "The end"])
    r = search_text("BANK LOANS")
    assert r.ok and where(r) == [("report.pdf", 2)]
    (c,) = r.citations
    assert (c.source_id, c.kind, c.locator) == ("report.pdf", "upload", "p.2")
    assert c.quote == r.data[0].snippet == "Bank loans were HK$5 million"


@pytest.mark.parametrize("query,text", [
    ("1250000", "Total 1,250,000 due"),
    ("1,250,000", "Total 1250000 due"),
    ("HK$1250000", "Total HK$1,250,000 due"),
    ("12.5%", "Rate 12.5% a year"),
    ("in 2025.", "Signed in 2025. Done"),
    ("bank loans", "secured bank\nloans and"),
    ("銀行貸款", "本集團之銀行貸款為零"),
    ("a+b (c)", "see a+b (c) here"),
    ("auditor's non-audit", "the auditor\u2019s non\u2013audit fees"),
    ("auditor\u2019s", "the auditor's fees"),
])
def test_search_matches(uploads, query, text):
    (uploads / "a.txt").write_text(text, encoding="utf-8")
    assert len(search_text(query).data) == 1


@pytest.mark.parametrize("query,text", [
    ("12", "120 and 12,000 and 12.5 and 312 and 5,12"),
    ("250,000", "1,250,000"),
    ("12.5", "12.55 and 112.5"),
    ("a.b", "axb"),
])
def test_search_does_not_match_part_of_a_number(uploads, query, text):
    (uploads / "a.txt").write_text(text)
    r = search_text(query)
    assert r.ok and r.data == [] and r.citations == []


def test_every_quote_passes_the_teams_quote_check(uploads):
    text = "\n".join(f"Line {n}: revenue was HK${n},250,000 in the year." for n in range(1, 60))
    (uploads / "a.txt").write_text(text)
    r = search_text("revenue", max_hits=50)
    assert len(r.citations) > 5
    for c in r.citations:
        assert len(c.quote) <= 400 and quote_in_text(c.quote, text)


def test_long_query_is_quoted_whole(uploads):
    phrase = " ".join(["1,250,000"] * 19)
    (uploads / "a.txt").write_text(f"{'before ' * 60}{phrase}{' after' * 60}")
    (c,) = search_text(phrase).citations
    assert phrase in c.quote and len(c.quote) <= 400


def test_long_report_does_not_crowd_out_other_documents(uploads):
    make_pdf(uploads / "annual.pdf", [f"Revenue note {n}" for n in range(30)])
    make_pdf(uploads / "loan.pdf", ["Revenue was HK$9 million"])
    r = search_text("revenue", max_hits=5)
    assert len(r.data) == 5 and ("loan.pdf", 1) in where(r)


def test_search_one_document_only(uploads):
    for name in ("a.txt", "b.txt"):
        (uploads / name).write_text("revenue")
    assert where(search_text("revenue", doc_id="b.txt")) == [("b.txt", 1)]
    assert not search_text("revenue", doc_id="nope.txt").ok


def test_word_tables_are_searched(uploads):
    d = docx.Document()
    cells = d.add_table(rows=1, cols=2).rows[0].cells
    cells[0].text, cells[1].text = "Loan amount", "HK$5,000,000"
    d.save(uploads / "loan.docx")
    assert where(search_text("5000000")) == [("loan.docx", 1)]


def test_not_found_is_an_error_when_a_page_is_a_scan(uploads):
    from PIL import Image

    Image.new("RGB", (100, 100)).save(uploads / "scan.pdf")
    (uploads / "a.txt").write_text("revenue")
    assert search_text("revenue").ok
    r = search_text("guarantee")
    assert not r.ok and "scan.pdf (scanned pages 1)" in r.error


def test_not_found_is_an_error_when_a_file_is_damaged(uploads):
    (uploads / "bad.pdf").write_bytes(b"not a pdf")
    assert "bad.pdf" in search_text("guarantee").error


def test_blank_page_is_not_treated_as_a_scan(uploads):
    make_pdf(uploads / "report.pdf", ["Hello", ""])
    assert search_text("guarantee").ok


def test_edited_file_is_read_again(uploads):
    file = uploads / "a.txt"
    file.write_text("old words")
    assert search_text("new words").data == []
    file.write_text("new words")
    os.utime(file, ns=(1, 1))
    assert len(search_text("new words").data) == 1


def test_bad_queries_fail(uploads):
    assert not search_text("  ").ok
    assert not search_text("x" * 201).ok


# get_table -----------------------------------------------------------------


def make_table_pdf(path, rows, columns, ruled=False, extra=(), spacing=14):
    """Write one page with figures lined up on their right edge, as in an annual report.

    rows: (label, figure, figure...). columns: right edge of each figure.
    extra: (x, y, text) for anything else. ruled=True draws a box around every cell.
    """
    ops = []

    def put(x, y, text):
        escaped = text.replace("(", r"\(").replace(")", r"\)")
        ops.append(f"BT /F1 9 Tf {x} {y} Td ({escaped}) Tj ET")

    edges = [50, *(x - 60 for x in columns), columns[-1] + 10]
    for n, (label, *figures) in enumerate(rows):
        y = 700 - spacing * n
        put(60, y, label)
        for x, figure in zip(columns, figures):
            put(x - 5 * len(figure), y, figure)  # Courier 9pt is 5.4pt a letter
        if ruled:
            for x0, x1 in zip(edges, edges[1:]):
                ops.append(f"{x0} {y - 4} {x1 - x0} 14 re S")
    for x, y, text in extra:
        put(x, y, text)
    make_pdf(path, ["placeholder"])
    body = "\n".join(ops)
    old = b"BT /F1 12 Tf 50 700 Td (placeholder) Tj ET"
    data = path.read_bytes().replace(b"/Helvetica", b"/Courier")
    data = data.replace(f"<< /Length {len(old)} >>".encode(), f"<< /Length {len(body)} >>".encode())
    path.write_bytes(data.replace(old, body.encode()))


BALANCE_SHEET = [
    ("", "", "2025", "2024"),
    ("", "Notes", "HK$000", "HK$000"),
    ("Goodwill", "15", "-", "12,400"),
    ("Current assets",),
    ("Inventories", "18", "41,000", "32,000"),
    ("Cash", "20", "1,000", "12,000"),
    ("Bank borrowings", "23", "(92,000)", "(55,712)"),
    ("", "", "(50,000)", "1,088"),
]


@pytest.mark.parametrize("ruled", [True, False], ids=["with_lines", "without_lines"])
def test_table_keeps_each_figure_in_its_own_column(uploads, ruled):
    make_table_pdf(uploads / "a.pdf", BALANCE_SHEET, [280, 400, 520], ruled)
    r = get_table("a.pdf", 1)
    assert r.ok and r.data.rows == [list(row) + [""] * (4 - len(row)) for row in BALANCE_SHEET]


def test_headings_are_kept_when_rows_are_far_apart(uploads):
    rows = [("", "This year", "Last year"), ("Revenue", "184,000", "200,000"), ("Cost", "(147,200)", "(158,000)"),
            ("Profit", "36,800", "42,000")]
    make_table_pdf(uploads / "a.pdf", rows, [400, 520], spacing=36)
    assert get_table("a.pdf", 1).data.rows == [list(row) for row in rows]


def test_table_cites_every_row_as_printed(uploads):
    make_table_pdf(uploads / "a.pdf", BALANCE_SHEET, [280, 400, 520])
    r = get_table("a.pdf", 1)
    page = get_page("a.pdf", 1).data
    assert len(r.citations) == len(r.data.rows)
    for c in r.citations:
        assert (c.source_id, c.kind, c.locator) == ("a.pdf", "upload", "p.1 table 1")
        assert quote_in_text(c.quote, page)
    assert "Inventories 18 41,000 32,000" in [c.quote for c in r.citations]


def test_total_without_a_label_is_kept(uploads):
    rows = [("HK$ thousands", "2025"), ("Bank loans", "96,000"), ("Other loans", "14,000"), ("", "110,000")]
    make_table_pdf(uploads / "a.pdf", rows, [400])
    assert get_table("a.pdf", 1).data.rows[-1] == ["", "110,000"]


def test_sentences_with_numbers_are_not_part_of_the_table(uploads):
    text = "The Group had net current liabilities of HK$9,314 thousand at 31 December 2025 and 2024."
    make_table_pdf(uploads / "a.pdf", BALANCE_SHEET, [280, 400, 520], extra=[(60, 570, text), (60, 558, text)])
    rows = get_table("a.pdf", 1).data.rows
    assert len(rows) == len(BALANCE_SHEET) and "net current" not in str(rows)


def test_two_tables_on_a_page(uploads):
    second = [(60, 400 - 14 * n, f"Item {n}") for n in range(4)]
    second += [(400, 400 - 14 * n, f"7,00{n}") for n in range(4)]
    make_table_pdf(uploads / "a.pdf", BALANCE_SHEET, [280, 400, 520], extra=second)
    r = get_table("a.pdf", 1, table_index=1)
    assert r.data.rows[0] == ["Item 0", "7,000"] and r.citations[0].locator == "p.1 table 2"
    assert "0 to 1" in get_table("a.pdf", 1, table_index=2).error


def test_word_table(uploads):
    d = docx.Document()
    d.add_paragraph("Facility")
    table = d.add_table(rows=2, cols=2)
    for cell, text in zip((c for row in table.rows for c in row.cells), ["Item", "HK$", "Loan", "5,000,000"]):
        cell.text = text
    d.save(uploads / "loan.docx")
    r = get_table("loan.docx", 1)
    assert r.data.rows == [["Item", "HK$"], ["Loan", "5,000,000"]]
    assert quote_in_text(r.citations[1].quote, get_page("loan.docx", 1).data)


def test_no_table_says_what_to_do_next(uploads):
    make_pdf(uploads / "a.pdf", ["Just a sentence about 2025"])
    (uploads / "b.txt").write_text("text")
    assert "get_page" in get_table("a.pdf", 1).error
    assert "get_page" in get_table("b.txt", 1).error


def test_table_bad_arguments_fail(uploads):
    make_pdf(uploads / "a.pdf", ["One"])
    (uploads / "bad.pdf").write_bytes(b"not a pdf")
    assert not get_table("nope.pdf", 1).ok
    assert "1 to 1" in get_table("a.pdf", 2).error
    assert not get_table("bad.pdf", 1).ok


def test_tables_in_the_sample_annual_report(monkeypatch):
    monkeypatch.setattr(config, "UPLOAD_DIR", config.ROOT / "data" / "eval" / "package")
    income = get_table("annual_report.pdf", 3).data.rows
    assert income[:2] == [["HK$ thousands", "2025", "2024"], ["Revenue", "184,000", "200,000"]]
    assert income[-1] == ["Profit for the year", "1,586", "6,012"]


# -------------- Layouts found in real Hong Kong and US filings ---------------


def test_words_printed_close_together_are_split(uploads):
    # Some filings store no spaces, only small gaps. Here the gap is 2.4 points.
    words = [("", "2025", "2024")] + [("", "1,000", "2,000")] * 3
    extra = [(60, 500, "bank"), (60 + 4 * 5.4 + 2.4, 500, "loans")]
    make_table_pdf(uploads / "a.pdf", words, [400, 520], extra=extra)
    assert "bank loans" in get_page("a.pdf", 1).data
    assert [h.page for h in search_text("bank loans").data] == [1]


@pytest.mark.parametrize("dots", ["........", ". . . . . ."])
def test_dots_between_label_and_figure_are_dropped(uploads, dots):
    rows = [("", "2025", "2024"), (f"Inventories {dots}", "41,000", "32,000"), (f"Cash {dots}", "1,000", "2,000"),
            (f"Total {dots}", "42,000", "34,000")]
    make_table_pdf(uploads / "a.pdf", rows, [400, 520])
    assert get_table("a.pdf", 1).data.rows[1] == ["Inventories", "41,000", "32,000"]
    assert "Inventories 41,000" in get_page("a.pdf", 1).data


def test_leader_signs_without_a_letter_are_dropped():
    def char(text, x, top=100):
        return {"text": text, "x0": x, "top": top, "fontname": "F"}

    class Page:
        chars = [char("A", 1), *(char("(cid:3)", x) for x in range(2, 9)), char("(cid:3)", 1, 120), char("(cid:7)", 2, 120)]

        def filter(self, keep):
            return [c["text"] for c in self.chars if keep(c)]

    # A lone (cid:7) may be a real letter that the file does not name, so it stays.
    assert pdf_pages._without_leaders(Page()) == ["A", "(cid:7)"]


def test_headings_above_a_section_label_are_kept(uploads):
    rows = [("", "2025", "2024"), ("", "HK$000", "HK$000"), ("", "", "(restated)"), ("Non-current assets",),
            ("Goodwill", "41,000", "32,000"), ("Deposits", "1,000", "12,000"), ("Total", "42,000", "44,000")]
    make_table_pdf(uploads / "a.pdf", rows, [400, 520])
    found = get_table("a.pdf", 1).data.rows
    assert found[:4] == [["", "2025", "2024"], ["", "HK$000", "HK$000"], ["", "", "(restated)"], ["Non-current assets", "", ""]]


@pytest.mark.parametrize("labels", [3, 6, 10])
def test_many_label_lines_do_not_split_a_table(uploads, labels):
    rows = [("", "2025", "2024"), ("Profit", "1,586", "6,012"), ("Tax", "(300)", "(900)"),
            *[(f"Words {n}",) for n in range(labels)], ("Total", "1,286", "5,112")]
    make_table_pdf(uploads / "a.pdf", rows, [400, 520])
    assert get_table("a.pdf", 1).data.rows[-1] == ["Total", "1,286", "5,112"]
    assert not get_table("a.pdf", 1, 1).ok


def test_a_year_over_two_columns_does_not_join_them(uploads):
    rows = [("Germany", "123", "0.8", "290", "0.7"), ("Spain", "36", "0", "40", "0"), ("Total", "159", "0.8", "330", "0.7")]
    years = [(300, 714, "2025"), (420, 714, "2024")]
    make_table_pdf(uploads / "a.pdf", rows, [300, 345, 420, 465], extra=years)
    assert ["Germany", "123", "0.8", "290", "0.7"] in get_table("a.pdf", 1).data.rows


def test_headings_do_not_take_rows_from_the_table_above(uploads):
    first = [("", "2025", "2024"), ("Cash", "1,000", "2,000"), ("Stock", "3,000", "4,000"), ("", "4,111", "6,111")]
    second = [(385, 640, "Gross"), (480, 640, "Loss"), (60, 626, "Current"), (375, 626, "7,000"), (485, 626, "80"),
              (60, 612, "Overdue"), (375, 612, "9,000"), (485, 612, "90"), (60, 598, "Old"), (375, 598, "5,000"), (485, 598, "70")]
    make_table_pdf(uploads / "a.pdf", first, [400, 500], extra=second)
    tables = [get_table("a.pdf", 1, n) for n in range(3)]
    cells = [c for t in tables if t.ok for row in t.data.rows for c in row]
    assert cells.count("4,111") == 1


def test_wrapped_date_is_not_read_as_figures(uploads):
    rows = [("", "Land", "Total"), ("As at 1 January", "1,000", "2,000"), ("Additions", "50", "60"),
            ("As at December 31, 2024 and January",), ("1, 2025", "1,050", "2,060"), ("Write-off", "(5)", "(5)")]
    make_table_pdf(uploads / "a.pdf", rows, [400, 520])
    assert ["1, 2025", "1,050", "2,060"] in get_table("a.pdf", 1).data.rows


def test_currency_sign_stays_with_its_figure(uploads):
    rows = [("", "2025", "2024"), ("Cash", "8,625", "14,760"), ("Stock", "56,576", "56,511"), ("Total", "65,201", "71,271")]
    make_table_pdf(uploads / "a.pdf", rows, [400, 520], extra=[(340, 686, "$"), (460, 686, "$")])
    assert get_table("a.pdf", 1).data.rows[1] == ["Cash", "$ 8,625", "$ 14,760"]


@pytest.mark.parametrize(
    "cells, squashed",
    [
        (["Short-term investments 1,456 223", None, ""], True),
        (["Current assets", "", ""], False),
        (["Revenue", "1,456", "223"], False),
        (["Note 24", "", ""], False),
    ],
)
def test_row_squashed_into_one_cell_is_noticed(cells, squashed):
    assert _is_squashed(cells) is squashed


@pytest.mark.parametrize("shift", range(12))
def test_chinese_snippets_never_cut_a_figure(uploads, shift):
    text = "款" * shift + "其他貸款為120,000千港元，" * 15 + "銀行存款" + "，其他貸款為120,000千港元" * 15
    (uploads / "a.txt").write_text(text, encoding="utf-8")
    (hit,) = search_text("銀行存款").data
    assert set(re.findall(r"[\d,.]+", hit.snippet)) == {"120,000"}


@pytest.mark.parametrize("length", range(385, 401))
def test_long_quotes_never_cut_a_figure(length):
    quote = _cut("款" * length + "120,000千港元" * 5)
    assert len(quote) <= 400 and set(re.findall(r"[\d,.]+", quote)) <= {"120,000"}


# ------------------------------- Scans ---------------------------------------

needs_tesseract = pytest.mark.skipif(not shutil.which("tesseract"), reason="Tesseract is not installed")


@pytest.fixture
def scan(uploads):
    """The balance sheet as a picture, the way an office scanner saves it."""
    import pdfplumber

    make_table_pdf(uploads / "a.pdf", BALANCE_SHEET, [280, 400, 520], ruled=True)
    with pdfplumber.open(uploads / "a.pdf") as pdf:
        picture = pdf.pages[0].to_image(resolution=300).original.convert("L")
    (uploads / "a.pdf").unlink()
    picture.save(uploads / "scan.pdf", resolution=300)


@needs_tesseract
def test_scanned_table_is_read_and_marked(scan):
    r = get_table("scan.pdf", 1)
    assert ["Inventories", "18", "41,000", "32,000"] in r.data.rows
    assert r.citations[0].locator == "p.1 (scan) table 1"
    assert get_page("scan.pdf", 1).citations[0].locator == "p.1 (scan)"
    assert search_text("bank borrowings").citations[0].locator == "p.1 (scan)"


@needs_tesseract
def test_figures_on_a_scan_are_right_or_marked_unclear(scan):
    printed = {figure for row in BALANCE_SHEET for figure in row[1:]}
    for row in get_table("scan.pdf", 1).data.rows:
        wrong = [cell for cell in row[1:] if re.search(r"\d", cell) and cell not in printed and "[unclear]" not in cell]
        assert wrong == [], f"in the row {row}"


@needs_tesseract
def test_a_quick_look_reads_a_scan_too(scan):
    assert "Inventories" in every_text(quick=True)[1]


def test_scan_without_tesseract_says_what_to_install(scan, monkeypatch):
    monkeypatch.setattr(pdf_pages, "_ocr_languages", lambda: "")
    pdf_pages._scan_words.cache_clear()
    assert "Install Tesseract" in get_page("scan.pdf", 1).error
    assert "scanned pages 1" in search_text("bank borrowings").error  # never "not found"


def test_scans_over_the_limit_are_reported_as_unread(scan, monkeypatch):
    monkeypatch.setattr(documents, "MAX_SCANS", 0)
    assert "scanned pages 1" in search_text("bank borrowings").error


def word(text, x=100, top=100, size=10):
    return {"text": text, "x0": x, "x1": x + 6 * len(text), "top": top, "bottom": top + size}


@pytest.mark.parametrize(
    "first, second, agree",
    [
        ("41,000", "41,000", True),
        ("(41,000)", "41,000", True),
        ("HK$41,000", "HK$41,000", True),
        ("7,023", "7,623", False),
        ("$46,141", "$46,141", False),  # both readings took a 5 for a $
        ("RMBS0,946", "RMBS0,946", False),
        ("0,946,000", "0,946,000", False),
        ("01,391", "01,391", False),
        ("4.351", "4.351", False),
        ("12,34", "12,34", False),
    ],
)
def test_only_figures_read_the_same_twice_are_kept(first, second, agree):
    assert _agrees(word(first), [word(second)]) is agree


@pytest.mark.parametrize("read, meant", [("HKSO00", "HK$000"), ("RMB’O00", "RMB’000"), ("HK$’000", "HK$’000"), ("US$000", "US$000"), ("HKS$000", "HK$000")])
def test_unit_headings_are_repaired(read, meant):
    assert pdf_pages._UNIT.sub(lambda m: f"{m[1]}{m[2] and '$'}{m[3]}000", read) == meant


def test_same_figure_somewhere_else_does_not_count():
    assert not _agrees(word("41,000"), [word("41,000", top=300)])


def test_words_on_a_tilted_scan_stay_in_their_row():
    words = [word("Cash", 60, 100), word("1,000", 300, 102), word("12,000", 480, 104), word("Stock", 60, 114), word("5", 300, 116)]
    assert [w["text"] for w in _in_rows(words)] == ["Cash", "1,000", "12,000", "Stock", "5"]


def test_a_tiny_speck_on_a_scan_does_not_stop_the_reading():
    words = [word("Cash", 60, 100), word(".", 5, 50, size=1), word("1,000", 300, 100)]
    assert [w["text"] for w in _in_rows(words)] == [".", "Cash", "1,000"]


def test_a_figure_that_tesseract_split_is_joined():
    words = [word("Goodwill", 60), word("(1,", 300), word("234,", 322), word("567)", 350), word("12,", 480), word("400", 502)]
    assert [w["text"] for w in pdf_pages._join_figures(words)] == ["Goodwill", "(1,234,567)", "12,400"]


@pytest.mark.parametrize(
    "words",
    [
        [word("sections", 60), word("336,", 112), word("352", 140), word("and", 162)],  # a list in a sentence
        [word("12,", 60), word("400", 200)],  # two columns
        [word("12,", 60), word("400", 82, top=120)],  # two lines
        [word("31,", 60), word("2024", 82)],  # a date
    ],
)
def test_other_numbers_with_a_comma_are_not_joined(words):
    assert pdf_pages._join_figures(words) == words


def test_page_with_unnamed_letters_is_treated_as_a_picture():
    page = type("Page", (), {"images": [], "width": 600, "height": 800})
    assert pdf_pages._is_picture(page, "(cid:12)(cid:7)(cid:44) " * 20 + "12")
    assert not pdf_pages._is_picture(page, "Total assets (cid:12) 185,000")
    assert not pdf_pages._is_picture(page, "")  # an empty page is not a scan


def test_scan_with_a_printed_page_number_is_still_a_scan():
    picture = {"width": 590, "height": 790}
    page = type("Page", (), {"images": [picture], "width": 600, "height": 800})
    assert pdf_pages._is_picture(page, "Page 12")
    logo = type("Page", (), {"images": [{"width": 50, "height": 20}], "width": 600, "height": 800})
    assert not pdf_pages._is_picture(logo, "Chapter 3")


def test_a_scan_with_a_page_number_is_not_read_silently(uploads, monkeypatch):
    pymupdf = pytest.importorskip("pymupdf")
    monkeypatch.setattr(pdf_pages, "_ocr_languages", lambda: "")
    picture = pymupdf.open()
    picture.new_page().insert_text((50, 100), "Total equity 52,686")
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_image(page.rect, stream=picture[0].get_pixmap(dpi=100).tobytes("png"))
    page.insert_text((300, 800), "Page 12")
    pdf.save(uploads / "a.pdf")
    assert get_page("a.pdf", 1).data == f"Page 12\n{pdf_pages.UNREAD_NOTE}"
    assert "scanned pages 1" in search_text("equity").error
    assert search_text("Page 12").data and not search_text("could not read").ok  # our note is not a hit


def test_hidden_figures_are_not_in_a_table(uploads):
    pymupdf = pytest.importorskip("pymupdf")
    pdf = pymupdf.open()
    page = pdf.new_page()
    for n, row in enumerate((("", "2025", "2024"), ("Cash", "1,000", "2,000"), ("Stock", "3,000", "4,000"), ("Debt", "5,000", "6,000"))):
        for x, cell in zip((50, 300, 420), row):
            page.insert_text((x, 100 + 16 * n), cell)
    page.insert_text((300, 164), "9,999", color=(1, 1, 1))
    page.insert_text((420, 164), "8,888", color=(1, 1, 1))
    pdf.save(uploads / "a.pdf")
    assert get_table("a.pdf", 1).data.rows[-1] == ["Debt", "5,000", "6,000"]
    assert "9,999" in get_page("a.pdf", 1).data.split(pdf_pages.HIDDEN_NOTE)[1]


# ------------------------------ Excel files ---------------------------------


@pytest.fixture
def workbook(uploads):
    """Save an Excel file with a balance sheet and a hidden sheet of loans."""
    openpyxl = pytest.importorskip("openpyxl")
    from openpyxl.comments import Comment

    book = openpyxl.Workbook()
    sheet = book.active
    sheet.title = "Accounts"
    for row in (
        ["HK$ thousands", None, 2025, 2024],
        ["Revenue", None, 184_000_000, 200_000_000],
        ["Loss for the year", None, -5600.5, None],
        ["Margin", None, 0.2, 0.21],
        ["Total", None, "=C2+C3", None],
        ["Loan from director", None, 5000, 0],
    ):
        sheet.append(row)
    sheet["C2"].number_format = sheet["D2"].number_format = "#,##0,"
    sheet["C3"].number_format = "#,##0_);(#,##0)"
    sheet["C4"].number_format = sheet["D4"].number_format = "0.0%"
    sheet["C2"].comment = Comment("Includes one sale to a related company", "Chan")
    sheet.row_dimensions[6].hidden = True
    loans = book.create_sheet("Loans")
    loans.append(["銀行貸款", 48000])
    loans.sheet_state = "hidden"
    book.save(uploads / "accounts.xlsx")


def test_excel_figures_look_like_the_sheet(workbook):
    assert [(d.pages, d.kind) for d in list_documents().data] == [(2, "xlsx")]
    r = get_table("accounts.xlsx", 1)
    assert r.data.rows == [
        ["HK$ thousands", "2025", "2024", ""],
        ["Revenue", "184,000", "200,000", ""],
        ["Loss for the year", "(5,601)", "", ""],
        ["Margin", "20.0%", "21.0%", ""],
        ["Total", "[formula without a result]", "", ""],
        ["Loan from director", "5000", "0", "[hidden row]"],
    ]
    page = get_page("accounts.xlsx", 1)
    assert page.citations[0].locator == "p.1" and page.data.startswith("Sheet: Accounts")
    assert all(quote_in_text(c.quote, page.data) for c in r.citations)


def test_what_excel_hides_is_read_and_marked(workbook):
    assert "Loan from director | 5000 | 0 | [hidden row]" in get_page("accounts.xlsx", 1).data
    assert "Loans (hidden sheet)" in get_page("accounts.xlsx", 2).data
    assert [h.page for h in search_text("銀行貸款").data] == [2]
    assert "Note on cell C2" in search_text("related company").data[0].snippet


def test_hidden_column_is_marked(uploads):
    openpyxl = pytest.importorskip("openpyxl")
    book = openpyxl.Workbook()
    book.active.append(["Item", "2025", "Before restating"])
    book.active.column_dimensions["C"].hidden = True
    book.save(uploads / "a.xlsx")
    assert get_page("a.xlsx", 1).data.startswith("Sheet: Sheet, hidden column: Before restating")


@pytest.mark.parametrize(
    "value, style, shown",
    [
        (184_000_000, '#,##0.0,,"m"', "184.0m"),
        (1234.5, "#,##0", "1,235"),  # rounds half up, as Excel does
        (1.005, "0.00", "1.01"),
        (-1200, "#,##0;[Red]#,##0", "-1,200"),  # only red on screen, so we add the sign
        (-88, '_(* #,##0_);_(* \\(#,##0\\);_(* "-"??_);_(@_)', "(88)"),
        (1200, "[$HK$-3C04]#,##0.00", "HK$1,200.00"),
        (5_000_000, ";;;", "5000000"),  # a format that hides the figure
        (500, '[>=1000]0.0,"k";0', "500"),
        (0.1 + 0.2, "General", "0.3"),
    ],
)
def test_excel_number_formats(uploads, value, style, shown):
    openpyxl = pytest.importorskip("openpyxl")
    book = openpyxl.Workbook()
    book.active["A1"] = value
    book.active["A1"].number_format = style
    book.save(uploads / "a.xlsx")
    assert get_page("a.xlsx", 1).data == f"Sheet: Sheet\n{shown}"


def test_long_sheet_is_split_and_a_stray_format_does_not_freeze_it(uploads):
    openpyxl = pytest.importorskip("openpyxl")
    book = openpyxl.Workbook()
    for n in range(1, 451):
        book.active.append([f"Item {n}", n])
    book.active["XFD1048576"].number_format = "0.00"  # the very last cell of a sheet
    book.create_sheet("Chart")
    book.save(uploads / "long.xlsx")
    assert list_documents().data[0].pages == 4
    page = get_page("long.xlsx", 3).data
    assert "from row 401" in page and "Item 450" in page and "Item 400" not in page
    assert "no text or figures" in get_page("long.xlsx", 4).data


def test_old_or_damaged_excel_files_are_never_treated_as_read(uploads):
    pytest.importorskip("openpyxl")
    (uploads / "old.xls").write_bytes(b"x")
    (uploads / "bad.xlsx").write_bytes(b"x")
    assert {(d.doc_id, d.pages) for d in list_documents().data} == {("old.xls", 0), ("bad.xlsx", 0)}
    assert not get_page("old.xls", 1).ok and not get_page("bad.xlsx", 1).ok
    error = search_text("guarantee").error
    assert "old.xls" in error and "bad.xlsx" in error
