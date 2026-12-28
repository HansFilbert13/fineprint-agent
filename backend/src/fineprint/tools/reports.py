"""Finds a borrower's annual report on the web, for a person to choose. Not a tool of the LLM.

The agent itself may only read sites on the allowlist, see web.py. Here the whole web is
searched, but the results are only shown to the user. Nothing is downloaded until the user
picks a result, so a person decides which site is the borrower's own. HKEX and sites that
many companies share are left out, as everywhere in the web lane.
"""
from __future__ import annotations

import ipaddress
import logging
import re
import socket
from collections import Counter
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from html import unescape
from pathlib import Path
from typing import Literal
from urllib.parse import unquote, urljoin, urlparse

import httpx
from pydantic import BaseModel, Field

from fineprint import config
from fineprint.agent.uploads import STATEMENTS, _name_words
from fineprint.contract import DocumentInfo
from fineprint.tools import web
from fineprint.verify import AUDIT_HEADING, OPINION

MAX_FOUND = 6
MAX_REDIRECTS = 5
CHECK_S = 10  # seconds to see if a link still works
GONE = (404, 410)
PAGE_BYTES = 3 * 1024 * 1024
MAX_LINKED = 3  # reports taken from one page of the company
HAS_FIGURES = 8  # numbers on a page. A page that only names the statements has fewer
HEADERS = {"User-Agent": "FinePrint/0.1"}
BY_HAND = "Open the link, save the PDF and upload it here."
_ANNUAL = re.compile(r"annual.{0,3}report|年報|年报", re.IGNORECASE)
# The title in a US annual report. verify.py does not know it, so a quote from there is not yet labelled as audited.
_US_AUDIT_HEADING = re.compile(r"report\s+of\s+independent\s+registered\s+public\s+accounting\s+firm", re.IGNORECASE)
_MONEY = r"(?:loan|credit|facility|facilities|financing|mortgage|overdraft)"
_ASKS = r"(?:application|request)"
_APPLICATION = re.compile(
    rf"\b{_MONEY}\b.{{0,30}}\b{_ASKS}\b|\b{_ASKS}\b.{{0,30}}\b{_MONEY}\b"
    r"|(?:貸款|贷款|融資|融资|信貸|信贷|授信).{0,6}申[請请]|申[請请].{0,6}(?:貸款|贷款|融資|融资|信貸|信贷|授信)",
    re.IGNORECASE,
)
# What a loan form asks for. One alone can be in any document, two on one page are a form.
_FORM_FIELDS = (
    re.compile(r"\bapplicants?\b|\bname of (?:the )?borrower\b|申請人|申请人", re.IGNORECASE),
    re.compile(rf"\b(?:{_MONEY}|amount)s? (?:requested|required|applied for)\b|\brequested (?:{_MONEY}|amount)\b|(?:貸款|贷款|申請|申请)(?:金額|金额)", re.IGNORECASE),
    re.compile(rf"\bpurpose of (?:the )?{_MONEY}\b|(?:貸款|贷款)用途", re.IGNORECASE),
    re.compile(r"\bdate of application\b|申請日期|申请日期", re.IGNORECASE),
)
FIRST_PAGES = 3  # an application can start with a cover or a letter
TITLE_CHARS = 400  # a title is near the top of its page
_CODE = re.compile(r"^[0-9a-f]{16,}_")  # some site builders put it before the name of a file
_WORD = r"(?:[A-Z][\w&'’-]*\.?|\d+[A-Z]\w*|&|\([A-Z][\w .-]*\))"
_COMPANY = re.compile(
    rf"{_WORD}(?: (?:{_WORD}|of|and)){{0,8}}? (?:Limited|LIMITED|Ltd|LTD|Corporation|CORPORATION|Inc|INC|PLC)\b\.?"
    r"|[\u3400-\u9fff（）()]{2,24}?有限公司"
)
_BEFORE = re.compile(r"^(?:(?:To the \w+ of|(?:Executive |Independent )*Directors?|The|And|As|By|For|From|In|Of|To|With|Between) )+|^.*[與与和及由向在為为是於于的對对]")
_OTHERS = re.compile(
    r"\bbank\b|stock exchange|exchanges and clearing|institute of|\bcpa\b|certified public|銀行|银行|交易所|結算|會計師|会计师",
    re.IGNORECASE,
)  # never the borrower
_YEAR = re.compile(r"(?<!\d)20[1-4]\d(?!\d)")

log = logging.getLogger(__name__)


class FoundReport(BaseModel):
    url: str
    title: str
    site: str
    is_file: bool = Field(description="A PDF that can be added. If not, it is a page the user can open")


Missing = Literal["application", "evidence", "report"]


class CannotAdd(Exception):
    """The message is for the user, and says what to do next."""


def has_audited_report(pages: list[str]) -> bool:
    """True if the files hold an auditor's opinion and a statement with figures."""
    opinion = any(
        (AUDIT_HEADING.search(text) or _US_AUDIT_HEADING.search(text)) and OPINION.search(text) for text in pages
    )
    return opinion and any(
        any(name in " ".join(text.lower().split()) for name in STATEMENTS) and len(re.findall(r"\d[\d,]{2,}", text)) >= HAS_FIGURES
        for text in pages
    )


def _is_application(pages: list[str]) -> bool:
    """Judged by the text inside. A file name can be wrong, so it does not count."""
    return any(
        _APPLICATION.search(" ".join(text.split())[:TITLE_CHARS]) or sum(bool(f.search(text)) for f in _FORM_FIELDS) >= 2
        for text in pages[:FIRST_PAGES]
    )


def missing_files(documents: list[DocumentInfo], texts: list[str]) -> list[Missing]:
    """What the user still has to add. texts is what read_everything gives: the file names, then every page in order."""
    pages = texts[len(documents) :]  # without the names
    applications = start = 0
    for document in documents:
        applications += _is_application(pages[start : start + document.pages])
        start += document.pages
    missing: list[Missing] = [] if applications else ["application"]
    if not has_audited_report(pages):
        # With only an application there is nothing at all to check it against.
        missing.append("evidence" if applications == len(documents) else "report")
    return missing


def likely_borrower(pages: list[str]) -> str:
    """The company that the files name most often. The user can correct it before the search."""
    names = [_BEFORE.sub("", " ".join(name.split())) for text in pages for name in _COMPANY.findall(text)]
    names = [name for name in names if not _OTHERS.search(name)]
    count = Counter(name.lower() for name in names)
    return max(names, key=lambda name: count[name.lower()], default="")


# Search ---------------------------------------------------------------------------


def _tavily(query: str) -> list[tuple[str, str, str]]:
    found = web._tavily().search(
        query, search_depth="basic", max_results=web.MAX_RESULTS, exclude_domains=["hkexnews.hk", "hkex.com.hk"],
        timeout=web.TIMEOUT_S,
    )
    return [(h.get("url") or "", h.get("title") or "", h.get("content") or "") for h in found["results"]]


def _firecrawl(query: str) -> list[tuple[str, str, str]]:
    found = web._firecrawl().search(query, limit=web.MAX_RESULTS, timeout=web.TIMEOUT_S * 1000)
    return [(getattr(h, "url", None) or "", h.title or "", h.description or "") for h in found.web or []]


def find_reports(company: str) -> list[FoundReport]:
    """Pages that seem to be this company's annual report, files first and then the newest."""
    query = f"{company} annual report audited financial statements PDF"
    problems = []
    for key, search in ((config.TAVILY_API_KEY, _tavily), (config.FIRECRAWL_API_KEY, _firecrawl)):
        if not key:
            continue
        try:
            hits = search(query)
            break
        except ImportError:
            raise  # a missing library is a setup mistake, so show it
        except Exception as error:
            kind = type(error).__name__
            problems.append(web._REASONS.get(kind, kind))
            log.warning("report search: %s", problems[-1])
    else:
        raise CannotAdd(f"The web search did not work ({'; '.join(problems) or 'no search key is set'}).")

    found: dict[str, FoundReport] = {}
    for url, title, snippet in hits:
        if url not in found and _allowed(url) and _names(company, url, f"{title} {snippet}"):
            path = urlparse(url).path.lower()
            found[url] = FoundReport(
                url=url, title=title or url, site=_host(url).removeprefix("www."), is_file=path.endswith(".pdf")
            )
    # A search service also gives links that are gone, so look before the user does.
    with ThreadPoolExecutor(web.MAX_RESULTS) as pool:
        looked = list(pool.map(lambda report: _look(company, report), found.values()))
    left = {report.url: report for reports in looked for report in reports}
    return sorted(left.values(), key=lambda r: (not r.is_file, -_newest_year(r)))[:MAX_FOUND]


def _look(company: str, report: FoundReport) -> list[FoundReport]:
    """The result, and the annual reports that it links to if it is a page of the company itself.

    Empty if it is gone, or if a link to a PDF gives something else. A site that refuses us
    or is slow may still open in the user's browser, so that result stays.
    """
    try:
        with httpx.Client(timeout=CHECK_S, headers=HEADERS) as client, _open(client, report.url) as (url, answer):
            if answer.status_code in GONE:
                return []
            if answer.status_code >= 400:
                return [report]
            if report.is_file:
                return [report] if _is_pdf(next(answer.iter_bytes(), b"")) else []
            content = b""
            for part in answer.iter_bytes():
                content += part
                if len(content) > PAGE_BYTES:
                    break
            if not any(word in _host(url) for word in _name_words(company) if len(word) > 2):
                return [report]  # a page of somebody else can link to reports of many companies
            return [*_linked_reports(company, url, content.decode(answer.encoding or "utf-8", "replace")), report]
    except CannotAdd:
        return []
    except httpx.HTTPError:
        return [report]


def _linked_reports(company: str, page: str, html: str) -> list[FoundReport]:
    found = {}
    for link in re.findall(r"""href\s*=\s*["']([^"']+)["']""", html, re.IGNORECASE):
        url = urljoin(page, unescape(link)).split("#")[0]
        path = unquote(urlparse(url).path)
        if path.lower().endswith(".pdf") and _ANNUAL.search(path) and _allowed(url):
            name = _CODE.sub("", Path(path).stem)
            title = f"{company}: {re.sub(r'[_-]+', ' ', name)}"
            found[url] = FoundReport(url=url, title=title, site=_host(page).removeprefix("www."), is_file=True)
    return sorted(found.values(), key=_newest_year, reverse=True)[:MAX_LINKED]


def _host(url: str) -> str:
    try:
        return (urlparse(url).hostname or "").lower()
    except ValueError:
        return ""


def _allowed(url: str) -> bool:
    host = _host(url)
    if re.search(r"[\\\s\x00-\x1f]", url) or not host or "@" in urlparse(url).netloc:
        return False
    return urlparse(url).scheme == "https" and not web._NOT_ONE_COMPANY.fullmatch(host)


def _names(company: str, url: str, text: str) -> bool:
    """Every word of the name is there, so another company's report is left out."""
    text, url = text.lower(), url.lower()
    return all(
        re.search(rf"\b{re.escape(word)}\b", text) or (len(word) > 3 and word in url) or (not word.isascii() and word in text)
        for word in _name_words(company)
    )


def _newest_year(report: FoundReport) -> int:
    return max(map(int, _YEAR.findall(f"{report.title} {report.url}")), default=0)


# Download -------------------------------------------------------------------------


@contextmanager
def _open(client: httpx.Client, url: str) -> Iterator[tuple[str, httpx.Response]]:
    """The answer after the redirects, and its address. Each address is checked before it is opened."""
    for _ in range(MAX_REDIRECTS + 1):
        if not _allowed(url) or not _is_public(_host(url)):
            raise CannotAdd("This link leads to a site that we may not read.")
        with client.stream("GET", url) as answer:
            if not answer.is_redirect:
                yield url, answer
                return
            url = urljoin(url, answer.headers.get("location", ""))
    raise CannotAdd(f"The link redirects too many times. {BY_HAND}")


def download_report(url: str, limit: int) -> tuple[str, bytes]:
    """The name and the content of a PDF that the user chose. CannotAdd if it is not possible."""
    try:
        with httpx.Client(timeout=web.TIMEOUT_S, headers=HEADERS) as client, _open(client, url) as (url, answer):
            if answer.status_code in GONE:
                raise CannotAdd("This file is not on the website any more. Choose another result, or upload the report.")
            if answer.status_code == 429:
                raise CannotAdd(f"The website is refusing automatic downloads right now (error 429). {BY_HAND}")
            if answer.status_code >= 400:
                raise CannotAdd(f"The website did not give us the file (error {answer.status_code}). {BY_HAND}")
            content = b""
            for part in answer.iter_bytes():
                content += part
                if len(content) > limit:
                    raise CannotAdd(f"The file is larger than {limit // 1024 // 1024} MB.")
    except httpx.HTTPError as error:
        raise CannotAdd(f"The website could not be reached ({type(error).__name__}). {BY_HAND}") from error
    if not _is_pdf(content):
        raise CannotAdd(f"The link does not lead to a PDF. {BY_HAND}")
    return _file_name(url), content


def _is_pdf(content: bytes) -> bool:
    return content.lstrip()[:5] == b"%PDF-"


def _is_public(host: str) -> bool:
    """False for this computer and the local network, so a link can never reach them."""
    try:
        found = {info[4][0] for info in socket.getaddrinfo(host, 443)}
    except OSError as error:
        raise httpx.ConnectError(f"no address for {host}") from error
    return bool(found) and all(ipaddress.ip_address(address).is_global for address in found)


def _file_name(url: str) -> str:
    name = re.sub(r"[^\w .()-]", "_", _CODE.sub("", Path(unquote(urlparse(url).path)).name))[-120:].lstrip(".")
    return name if name.lower().endswith(".pdf") else f"{name or 'annual_report'}.pdf"
