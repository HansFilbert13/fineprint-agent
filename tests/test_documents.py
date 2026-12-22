"""Tests for list_documents and get_page. All files are made here, nothing real."""
import pytest

from fineprint import config
from fineprint.tools.documents import get_page, list_documents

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