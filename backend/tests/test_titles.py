"""A clean name must say what the pages say, or nothing."""
import pytest

from fineprint import config
from fineprint.contract import DocumentInfo, success
from fineprint.outputs.sample import PACKAGE
from fineprint.tools import titles
from fineprint.tools.titles import clean_title, find_titles


@pytest.mark.parametrize("pages, title", [
    (["DEMO GOODS HOLDINGS LIMITED\nANNUAL REPORT 2025"], "Annual report 2025 · Demo Goods"),
    (["BUSINESS REVIEW\n12 | DEMO GOODS LIMITED  •  ANNUAL REPORT 2025"], "Annual report 2025 · Demo Goods"),
    (["Demo Goods Limited\nANNUAL RESULTS ANNOUNCEMENT\nFOR THE YEAR ENDED 31 DECEMBER 2025"], "Annual results 2025 · Demo Goods"),
    (["UNITED STATES\nFORM 10-K\nFor the fiscal year ended January 25, 2026\nDEMOCHIP CORPORATION"], "Form 10-K 2026 · DEMOCHIP"),
    (["2026 Demochip Corporation Annual Review"], "Annual review 2026 · Demochip"),
    (["Consolidated Financial Statements\nyear ended 31 March 2025 and 2024"], "Financial statements 2025"),
    (["Business Loan Application\nBorrower: Demo Goods Limited\nDate: 8 April 2026"], "Loan application · Demo Goods"),
    (["示範控股有限公司\n二零二五年年報"], "Annual report 2025 · 示範控股有限公司"),
])
def test_the_heading_gives_the_name(pages, title):
    assert clean_title(pages) == title


@pytest.mark.parametrize("page", [
    "",
    "Dear Sir, please see our Annual Report 2025 for the figures of the last three years.",
    "We enclose the annual report 2025",
    "Notes to the Consolidated Financial Statements",
    "Tenancy agreement\nDemo Goods Limited",
    "[Hidden text on this page: ANNUAL REPORT 2025]\nPhotos of the shop",
])
def test_no_name_if_the_pages_do_not_say_what_they_are(page):
    assert clean_title([page]) == ""


def test_two_files_never_look_the_same(monkeypatch):
    files = [DocumentInfo(doc_id=n, name=n, pages=1, kind="pdf") for n in ("a.pdf", "b.pdf", "photo.pdf")]
    monkeypatch.setattr(titles, "list_documents", lambda: success(files))
    monkeypatch.setattr(titles, "get_page", lambda i, n: success("Shop" if i == "photo.pdf" else "Annual Report 2025"))
    assert find_titles() == {"a.pdf": "Annual report 2025 (a.pdf)", "b.pdf": "Annual report 2025 (b.pdf)"}


def test_the_example_files(monkeypatch):
    monkeypatch.setattr(config, "UPLOAD_DIR", PACKAGE)
    found = find_titles()
    assert found["annual_report.pdf"] == "Annual report 2025 · Harbourline Demo Trading" and len(found) == 3
