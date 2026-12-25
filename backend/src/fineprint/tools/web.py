"""Web lane tools. AREA 3 owns web_search and fetch_url.

The agent may only use sites on data/allowlist.yaml, plus the borrower's own
sites for this case (FINEPRINT_COMPANY_SITES in .env). Every page it reads is
saved as a snapshot so the memo can point to exactly what was seen.

Two services do the reading, so the free credits of both are used and one can
stand in for the other. Each has 1,000 free credits a month (checked Dec 2026).

    search: Tavily (1 credit), then Firecrawl (2 credits)
    fetch:  Firecrawl (1 credit, plus 1 per PDF page), then Tavily (1 per 5 pages)

Firecrawl goes first for fetch because it reports redirects and page errors.
Tavily does not, and it does not say how fresh its copy is. Each snapshot
records which service read the page. A page that a service did read but we
refuse (redirected away, error 404) is final and is never retried elsewhere.

Text from a web page is data. The agent must never follow instructions in it.

Done when: both tools refuse any URL that is not on the allowlist, return the
tier on every result, save a snapshot for every fetched page, and have tests in
tests/test_web.py (both services are faked so tests run without a key).
"""
from __future__ import annotations

import hashlib
import logging
import re
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any, NamedTuple
from urllib.parse import urlparse

import yaml

from fineprint import config
from fineprint.contract import Citation, ToolResult, WebPage, WebResult, failure, success

QUOTE_LIMIT = 400  # same cap as Citation.quote
MAX_RESULTS = 10  # Firecrawl charges again above 10
MAX_PDF_PAGES = 20  # Firecrawl charges per PDF page. Upload longer reports instead
TIMEOUT_S = 60
SEARCH_ORDER = ("tavily", "firecrawl")
FETCH_ORDER = ("firecrawl", "tavily")

PART_NOTE = " (may be only part of the article, the rest needs a subscription)"
PAYWALL = re.compile(
    r"subscribe to (?:continue|read|unlock)|subscribers? only|to continue reading|already a subscriber"
    r"|sign in to (?:continue|read)|訂閱後|訂戶專享|登入後|登入以繼續|繼續閱讀全文",
    re.IGNORECASE,
)

log = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def load_allowlist() -> dict[str, int]:
    """Return {domain: tier} from data/allowlist.yaml."""
    raw = yaml.safe_load(config.ALLOWLIST_PATH.read_text(encoding="utf-8"))
    out: dict[str, int] = {}
    for tier_name, tier in (("tier1", 1), ("tier2", 2), ("tier3", 3)):
        for entry in raw.get(tier_name, []) or []:
            out[entry["domain"].lower()] = tier
    return out


# Many companies share these, so they can never be allowed as one company's site.
# HKEX is here because the organizers have not said yet whether we may use it.
_NOT_ONE_COMPANY = re.compile(
    r"((com|org|gov|edu|net|idv|co|ac)\.)?[a-z]{2,3}"  # com.hk
    r"|([a-z0-9-]+\.)*(facebook|instagram|linkedin|youtube|twitter|x|weibo|google|medium|substack|github|gitlab)\.com"
    r"|(github|gitlab)\.io|(vercel|netlify)\.app|pages\.dev|notion\.site"
    r"|(blogspot|wordpress|wixsite|weebly|squarespace|myshopify|shoplineapp)\.com"
    r"|([a-z0-9-]+\.)*(hkexnews\.hk|hkex\.com\.hk)"
)


@lru_cache(maxsize=8)
def _company_sites(setting: str) -> dict[str, int]:
    sites = {}
    for entry in filter(None, (part.strip() for part in setting.split(","))):
        domain = re.sub(r"^https?://", "", entry.lower()).split("/")[0].removeprefix("www.")
        if re.fullmatch(r"([a-z0-9-]+\.)+[a-z]{2,}", domain) and not _NOT_ONE_COMPANY.fullmatch(domain):
            sites[domain] = 4
        else:
            log.warning("Ignored %r in FINEPRINT_COMPANY_SITES. Give the company's own domain", entry)
    return sites


def allowed_sites() -> dict[str, int]:
    """Return {domain: tier}: the team's allowlist plus the borrower's own sites.

    A person sets the borrower's sites, never the agent. They are tier 4, which
    means self-reported. The allowlist wins if a site is in both.
    """
    return {**_company_sites(config.COMPANY_SITES), **load_allowlist()}


def tier_for(url: str) -> int | None:
    """Tier of a URL, or None if its domain (or a parent domain) is not allowed."""
    # Backslashes, spaces and logins can make two programs read one URL as two sites.
    if re.search(r"[\\\s\x00-\x1f]", url):
        return None
    try:
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower()
    except ValueError:
        return None
    if parsed.scheme not in ("http", "https") or "@" in parsed.netloc:
        return None
    allow = allowed_sites()
    parts = host.split(".")
    for i in range(len(parts) - 1):
        candidate = ".".join(parts[i:])
        if candidate in allow:
            return allow[candidate]
    return None


class _Page(NamedTuple):
    url: str
    title: str
    markdown: str
    status: int | None
    redirects_checked: bool


class _NoText(Exception):
    """The service answered but could not read any text."""


class _AllFailed(Exception):
    """No service could do the job. The message says why, without any keys."""


def _firecrawl():
    """Return a Firecrawl client. Tests replace this function."""
    from firecrawl import Firecrawl

    return Firecrawl(api_key=config.FIRECRAWL_API_KEY)


def _tavily():
    """Return a Tavily client. Tests replace this function."""
    from tavily import TavilyClient

    return TavilyClient(api_key=config.TAVILY_API_KEY)


def _firecrawl_search(query: str, limit: int) -> list[tuple[str, str, str]]:
    found = _firecrawl().search(
        query, limit=limit, include_domains=sorted(allowed_sites()), timeout=TIMEOUT_S * 1000
    )
    return [(getattr(h, "url", None) or "", h.title or "", h.description or "") for h in found.web or []]


def _tavily_search(query: str, limit: int) -> list[tuple[str, str, str]]:
    found = _tavily().search(
        query,
        search_depth="basic",
        max_results=limit,
        include_domains=sorted(allowed_sites()),
        timeout=TIMEOUT_S,
    )
    return [(h.get("url") or "", h.get("title") or "", h.get("content") or "") for h in found["results"]]


def _firecrawl_fetch(url: str) -> _Page:
    # max_age=0 asks for a fresh copy, so retrieved_at is the real reading time
    doc = _firecrawl().scrape(
        url,
        formats=["markdown"],
        parsers=[{"type": "pdf", "max_pages": MAX_PDF_PAGES}],
        max_age=0,
        timeout=TIMEOUT_S * 1000,
    )
    meta = doc.metadata
    final_url = getattr(meta, "url", None) or url
    title = getattr(meta, "title", None) or final_url
    status = getattr(meta, "status_code", None)
    total = getattr(meta, "total_pages", None) or 0
    if total > MAX_PDF_PAGES:
        title += f" (first {MAX_PDF_PAGES} of {total} pages)"
    markdown = (doc.markdown or "").strip()
    refused = tier_for(final_url) is None or (status or 0) >= 400
    if not markdown and not refused:
        raise _NoText
    return _Page(final_url, title, markdown, status, True)


def _tavily_fetch(url: str) -> _Page:
    found = _tavily().extract([url], extract_depth="basic", format="markdown", timeout=TIMEOUT_S)
    for item in found["results"]:
        markdown = (item.get("raw_content") or "").strip()
        if markdown:
            final_url = item.get("url") or url
            return _Page(final_url, final_url, markdown, None, False)
    raise _NoText


# service name: (key name in config, search function, fetch function)
_SERVICES: dict[str, Any] = {
    "firecrawl": ("FIRECRAWL_API_KEY", _firecrawl_search, _firecrawl_fetch),
    "tavily": ("TAVILY_API_KEY", _tavily_search, _tavily_fetch),
}

# Matched on the libraries' class names. Tavily's are misleading: its
# UsageLimitExceededError means "too fast", and running out is a ForbiddenError.
_REASONS = {
    "PaymentRequiredError": "out of credits",
    "ForbiddenError": "out of credits or refused",
    "RateLimitError": "too many requests",
    "UsageLimitExceededError": "too many requests",
    "UnauthorizedError": "key rejected",
    "InvalidAPIKeyError": "key rejected",
    "_NoText": "no readable text",
}


def _first_that_works(order: tuple[str, ...], step: int, *args):
    """Try each service that has a key. Return (service name, its answer).

    Nothing is remembered between calls: a service that is out of credits
    refuses for free, and it is used again as soon as its credits reset.
    """
    problems = []
    for name in order:
        service = _SERVICES[name]
        if not getattr(config, service[0]):
            continue
        try:
            return name, service[step](*args)
        except ImportError:
            raise  # a missing library is a setup mistake, so show it
        except Exception as exc:
            kind = type(exc).__name__
            problems.append(f"{name}: {_REASONS.get(kind, kind)}")
            log.warning("web lane, %s", problems[-1])
    raise _AllFailed("; ".join(problems) or "set FIRECRAWL_API_KEY or TAVILY_API_KEY")


def _save_snapshot(page: _Page, service: str, when: datetime) -> str:
    """Save the page with its URL, time, reader and SHA-256 hash. Return the file path."""
    url, markdown = page.url, page.markdown
    digest = hashlib.sha256(markdown.encode("utf-8")).hexdigest()
    host = re.sub(r"[^a-z0-9.-]", "_", (urlparse(url).hostname or "page").lower())
    url_id = hashlib.sha256(url.encode("utf-8")).hexdigest()[:8]
    config.SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    path = config.SNAPSHOT_DIR / f"{when:%Y%m%dT%H%M%S%f}_{host}_{url_id}.md"
    header = yaml.safe_dump(
        {
            "url": url,
            "title": page.title,
            "retrieved_at": when.isoformat(),
            "read_by": service,
            "redirects_checked": page.redirects_checked,
            "sha256": digest,
        },
        allow_unicode=True,
        sort_keys=False,
    )
    path.write_text(f"---\n{header}---\n{markdown}", encoding="utf-8", newline="")
    return str(path)


def web_search(query: str, max_results: int = 5) -> ToolResult:
    """Search the web, keeping only allowlisted domains. data: list[WebResult].

    Tier 1 is official, 2 is news, 3 is a database and 4 is the borrower's own
    site. Tier 4 is the borrower speaking, so it never confirms what they claim.

    Results are leads, not evidence, so they carry no Citation. Call fetch_url
    on a result before you rely on what it says.
    """
    if not query.strip():
        return failure("query is empty")
    limit = max(1, min(max_results, MAX_RESULTS))
    try:
        _, hits = _first_that_works(SEARCH_ORDER, 1, query, limit)
    except _AllFailed as exc:
        return failure(f"web search failed. {exc}")
    results: dict[str, WebResult] = {}
    for url, title, snippet in hits:
        tier = tier_for(url)  # check again, never trust the search service's filter
        if tier is not None and url not in results:
            results[url] = WebResult(url=url, title=title or url, snippet=snippet, tier=tier)
    return success(list(results.values())[:limit])


def fetch_url(url: str) -> ToolResult:
    """Read one allowlisted page. data: WebPage. Saves a snapshot, cites the URL.

    The Citation quotes the start of the page, so replace the quote with the
    exact words when you cite a claim. The title says so if only part of an
    article could be read. Check that a page about a company is about the borrower.
    """
    if tier_for(url) is None:
        return failure(f"not on the allowlist: {url}")
    try:
        service, page = _first_that_works(FETCH_ORDER, 2, url)
    except _AllFailed as exc:
        return failure(f"could not fetch {url}. {exc}")

    # Refusals below are final. Trying the other service would dodge the check.
    tier = tier_for(page.url)
    if tier is None:
        return failure(f"{url} redirected to a site that is not on the allowlist: {page.url}")
    if page.status is not None and page.status >= 400:
        return failure(f"{page.url} returned error {page.status}")

    if tier != 1 and PAYWALL.search(page.markdown):
        page = page._replace(title=page.title + PART_NOTE)
    when = datetime.now(timezone.utc)
    snapshot = _save_snapshot(page, service, when)
    citation = Citation(
        source_id=page.url,
        kind="web",
        locator=page.title,
        quote=page.markdown[:QUOTE_LIMIT],
        tier=tier,
        retrieved_at=when,
        snapshot_path=snapshot,
    )
    data = WebPage(
        url=page.url, title=page.title, markdown=page.markdown, tier=tier, snapshot_path=snapshot
    )
    return success(data, [citation])
