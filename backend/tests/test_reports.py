"""Finding and downloading an annual report. The web is faked."""
import httpx
import pytest

from fineprint import config
from fineprint.contract import DocumentInfo
from fineprint.tools import reports, web
from fineprint.tools.reports import CannotAdd, download_report, find_reports, has_audited_report, likely_borrower, missing_files

OPINION = "INDEPENDENT AUDITOR'S REPORT\nIn our opinion, the statements give a true and fair view."
BALANCE = "Consolidated statement of financial position\n" + "\n".join(f"Item {n} 1{n},500 2{n},300" for n in range(6))


@pytest.mark.parametrize("pages, found", [
    ([OPINION, BALANCE], True),
    ([OPINION.replace(" AUD", "\nAUD"), BALANCE.replace("statement of ", "statement of\n")], True),  # titles over two lines
    ([BALANCE], False),  # management accounts
    ([OPINION], False),
    (["Contents: Independent auditor's report 12, Statement of financial position 15", BALANCE], False),
    (["獨立核數師報告 我們認為", "綜合財務狀況表 " + "1,234 5,678 " * 5], True),
    ([OPINION.replace("INDEPENDENT AUDITOR'S REPORT", "Report of Independent Registered Public Accounting Firm"), BALANCE], True),  # US
    ([], False),
])
def test_what_counts_as_an_audited_report(pages, found):
    assert has_audited_report(pages) is found


APPLICATION = "Business Loan Application\nApplicant\nDemo Trading Limited"
NEWS = "Announcement: the largest customer has left"


@pytest.mark.parametrize("files, missing", [
    ({"a.pdf": [APPLICATION], "b.pdf": ["Annual report", OPINION, BALANCE]}, []),
    ({"b.pdf": ["Annual report", OPINION, BALANCE], "a.pdf": [APPLICATION]}, []),  # the order does not matter
    ({"b.pdf": ["Annual report", OPINION, BALANCE]}, ["application"]),
    ({"b.pdf": ["Annual report", OPINION, BALANCE, "We review each loan application."]}, ["application"]),  # only a mention
    ({"a.pdf": [APPLICATION]}, ["evidence"]),
    ({"a.pdf": [APPLICATION], "n.pdf": [NEWS]}, ["report"]),
    ({"n.pdf": [NEWS]}, ["application", "report"]),
    ({"loan_application.pdf": [NEWS], "annual_report.pdf": [NEWS]}, ["application", "report"]),  # only the names are right
    ({"loan_application.pdf": ["Annual report", OPINION, BALANCE]}, ["application"]),
    ({"annual_report.pdf": [APPLICATION]}, ["evidence"]),
    ({"loan_application.pdf": [""]}, ["application", "report"]),  # a scan that could not be read
    ({"a.pdf": ["Dear Sir", APPLICATION], "n.pdf": [NEWS]}, ["report"]),  # after a letter
    ({"a.pdf": ["Form 7\nApplicant: Demo\nAmount requested: HK$5,000"], "n.pdf": [NEWS]}, ["report"]),  # no title
    ({"a.pdf": ["貸款申請表"], "n.pdf": [NEWS]}, ["report"]),
    ({"a.pdf": [APPLICATION, OPINION, BALANCE]}, []),  # everything in one file
])
def test_what_is_missing(files, missing):
    documents = [DocumentInfo(doc_id=name, name=name, pages=len(pages), kind="pdf") for name, pages in files.items()]
    assert missing_files(documents, [*files, *(page for pages in files.values() for page in pages)]) == missing


def search_gives(monkeypatch, *hits):
    monkeypatch.setattr(reports, "_look", lambda company, report: [report])
    monkeypatch.setattr(config, "TAVILY_API_KEY", "key")
    monkeypatch.setattr(reports, "_tavily", lambda query: list(hits))


def test_files_of_this_company_come_first_and_the_newest_on_top(monkeypatch):
    search_gives(
        monkeypatch,
        ("https://www.demo.com/investors", "Demo Trading investors", ""),
        ("https://demo.com/ar-2024.pdf", "Demo Trading annual report 2024", ""),
        ("https://demo.com/ar-2025.pdf", "Demo Trading annual report 2025", ""),
        ("https://other.com/ar-2026.pdf", "Other Trading annual report", ""),
        ("https://www1.hkexnews.hk/a.pdf", "Demo Trading annual report 2026", ""),
        ("http://demo.com/plain.pdf", "Demo Trading", ""),
        ("https://user@demo.com/x.pdf", "Demo Trading", ""),
    )
    found = find_reports("Demo Trading Limited")
    assert [(r.url[-11:], r.is_file) for r in found] == [("ar-2025.pdf", True), ("ar-2024.pdf", True), (".com/investors"[-11:], False)]


def test_the_second_service_stands_in_and_no_key_is_explained(monkeypatch):
    monkeypatch.setattr(config, "TAVILY_API_KEY", "")
    monkeypatch.setattr(config, "FIRECRAWL_API_KEY", "")
    with pytest.raises(CannotAdd, match="no search key"):
        find_reports("Demo")

    class RateLimitError(Exception):
        pass

    def busy(query):
        raise RateLimitError

    search_gives(monkeypatch)
    monkeypatch.setattr(reports, "_tavily", busy)
    monkeypatch.setattr(config, "FIRECRAWL_API_KEY", "key")
    monkeypatch.setattr(reports, "_firecrawl", lambda query: [("https://demo.com/a.pdf", "Demo", "")])
    assert find_reports("Demo")[0].site == "demo.com"


def site_answers(monkeypatch, answer, address="93.184.216.34"):
    client = httpx.Client
    monkeypatch.setattr(reports.httpx, "Client", lambda **given: client(**given, transport=httpx.MockTransport(answer)))
    monkeypatch.setattr(reports.socket, "getaddrinfo", lambda host, port: [(0, 0, 0, "", (address, port))])


def test_a_file_is_downloaded_also_after_a_redirect(monkeypatch):
    def answer(request):
        if request.url.path == "/old":
            return httpx.Response(302, headers={"location": "/files/Annual%20Report%202025.pdf"})
        return httpx.Response(200, content=b"%PDF-1.7 text")

    site_answers(monkeypatch, answer)
    assert download_report("https://demo.com/old", 100) == ("Annual Report 2025.pdf", b"%PDF-1.7 text")
    with pytest.raises(CannotAdd, match="larger"):
        download_report("https://demo.com/old", 5)


def test_a_link_that_is_gone_is_not_shown(monkeypatch):
    answers = {
        "/ok.pdf": httpx.Response(200, content=b"%PDF-1.7 text"),
        "/gone.pdf": httpx.Response(404),
        "/soft.pdf": httpx.Response(200, content=b"<html>Page Not Found"),
        "/refused.pdf": httpx.Response(403),  # it may open in a browser
        "/investors": httpx.Response(200, content=b"<html>"),
        "/old-investors": httpx.Response(404),
    }
    look = reports._look
    search_gives(monkeypatch, *((f"https://demo.com{path}", "Demo", "") for path in answers))
    monkeypatch.setattr(reports, "_look", look)
    site_answers(monkeypatch, lambda request: answers[request.url.path])
    assert [r.url.removeprefix("https://demo.com") for r in find_reports("Demo")] == ["/ok.pdf", "/refused.pdf", "/investors"]


def test_reports_are_taken_from_the_page_of_the_company_only(monkeypatch):
    page = """<a href="https://cdn.builder.com/6acd97bd22bee312067ace44_2025_annual_report.pdf">Download</a>
        <a href='/files/2024-Annual-Report.pdf'>2024</a> <a href="/files/menu.pdf">Menu</a>
        <a href="https://www1.hkexnews.hk/2026-annual-report.pdf">HKEX</a>"""
    look = reports._look
    search_gives(monkeypatch, ("https://www.demofreight.com/investors", "Demo", ""), ("https://lists.com/demo", "Demo", ""))
    monkeypatch.setattr(reports, "_look", look)
    site_answers(monkeypatch, lambda request: httpx.Response(200, text=page))
    found = find_reports("Demo Holdings Limited")
    assert [(r.title, r.site, r.is_file) for r in found] == [
        ("Demo Holdings Limited: 2025 annual report", "demofreight.com", True),
        ("Demo Holdings Limited: 2024 Annual Report", "demofreight.com", True),
        ("Demo", "demofreight.com", False),
        ("Demo", "lists.com", False),
    ]


@pytest.mark.parametrize("pages, name", [
    (["notes.pdf", "Loan application\nBorrower: Demo Trading Co. Limited"], "Demo Trading Co. Limited"),
    (["Other Longer Name Holdings Limited", "DEMO HOLDINGS LIMITED\nANNUAL REPORT", "Demo Holdings Limited"], "DEMO HOLDINGS LIMITED"),
    (["The Stock Exchange of Hong Kong Limited and Demo Bank Limited", "To the members of Demo Limited"], "Demo Limited"),
    (["Auditor: Woods (Hong Kong) CPA Limited"], ""),
    (["示範控股有限公司 年報"], "示範控股有限公司"),
    ([], ""),
])
def test_the_company_named_most_is_suggested_for_the_search(pages, name):
    assert likely_borrower(pages) == name


@pytest.mark.parametrize("answer, words", [
    (httpx.Response(404), "not on the website any more"),
    (httpx.Response(429), "error 429.*Open the link"),
    (httpx.Response(403), "error 403"),
    (httpx.Response(200, content=b"<html>log in"), "not lead to a PDF"),
    (httpx.Response(302, headers={"location": "https://www1.hkexnews.hk/a.pdf"}), "may not read"),
    (httpx.Response(302, headers={"location": "http://demo.com/a.pdf"}), "may not read"),
    (httpx.Response(302, headers={"location": "/a.pdf"}), "too many times"),
])
def test_a_download_that_fails_says_why(monkeypatch, answer, words):
    site_answers(monkeypatch, lambda request: answer)
    with pytest.raises(CannotAdd, match=words):
        download_report("https://demo.com/a.pdf", 100)


@pytest.mark.parametrize("address", ["127.0.0.1", "192.168.1.1", "169.254.169.254", "::1"])
def test_a_link_never_reaches_this_computer_or_network(monkeypatch, address):
    site_answers(monkeypatch, lambda request: pytest.fail("it was opened"), address)
    with pytest.raises(CannotAdd, match="may not read"):
        download_report("https://demo.com/a.pdf", 100)
