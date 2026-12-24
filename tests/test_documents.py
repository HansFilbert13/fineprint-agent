"""Tests for the four document tools. All files are made here, nothing real."""
import os

import pytest

from fineprint import config
from fineprint.tools.documents import get_page, get_table, list_documents, search_text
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
