"""Tests for web_search and fetch_url. Both services are faked, so no key or internet."""
import hashlib
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from fineprint import config
from fineprint.tools import web
from fineprint.tools.web import fetch_url, tier_for, web_search

URL = "https://www.hkma.gov.hk/eng/rates/"


class FakeFirecrawl:
    def __init__(self):
        self.calls, self.hits, self.error = [], [], None
        self.page = self.make_page()

    def make_page(self, markdown="HIBOR was 3.1%", url=URL, status=200, title="Rates"):
        return NS(markdown=markdown, metadata=NS(url=url, status_code=status, title=title))

    def _run(self, answer, *args, **kwargs):
        self.calls.append((args, kwargs))
        if self.error:
            raise self.error
        return answer

    def search(self, *args, **kwargs):
        return self._run(NS(web=self.hits), *args, **kwargs)

    def scrape(self, *args, **kwargs):
        return self._run(self.page, *args, **kwargs)


class FakeTavily(FakeFirecrawl):
    def search(self, *args, **kwargs):
        rows = [{"url": h.url, "title": h.title, "content": h.description} for h in self.hits]
        return self._run({"results": rows}, *args, **kwargs)

    def extract(self, urls, **kwargs):
        rows = [{"url": self.page.metadata.url, "raw_content": self.page.markdown}]
        return self._run({"results": rows if self.page.markdown else [], "failed_results": []}, urls, **kwargs)


@pytest.fixture
def fake(tmp_path, monkeypatch):
    """Firecrawl only: Tavily has no key."""
    client = FakeFirecrawl()
    monkeypatch.setattr(web, "_firecrawl", lambda: client)
    monkeypatch.setattr(config, "FIRECRAWL_API_KEY", "fake-key")
    monkeypatch.setattr(config, "TAVILY_API_KEY", "")
    monkeypatch.setattr(config, "COMPANY_SITES", "")
    monkeypatch.setattr(config, "SNAPSHOT_DIR", tmp_path / "snapshots")
    return client


@pytest.fixture
def both(fake, monkeypatch):
    """Both services have a key."""
    tavily = FakeTavily()
    monkeypatch.setattr(web, "_tavily", lambda: tavily)
    monkeypatch.setattr(config, "TAVILY_API_KEY", "fake-key-2")
    return NS(firecrawl=fake, tavily=tavily)


class PaymentRequiredError(Exception):
    """Same name as Firecrawl's out-of-credits error."""


class ForbiddenError(Exception):
    """Same name as Tavily's out-of-credits error."""


def hit(url, title="T", description="D"):
    return NS(url=url, title=title, description=description)


def snapshots():
    return list(config.SNAPSHOT_DIR.glob("*")) if config.SNAPSHOT_DIR.exists() else []


@pytest.mark.parametrize("url", [
    "file://hkma.gov.hk/etc/passwd",
    "ftp://hkma.gov.hk/x",
    "https://hkma.gov.hk@evil.example/",
    "https://evil.example\\@hkma.gov.hk/",
    "https://[bad/",
    "",
])
def test_tricky_urls_are_refused_without_a_call(fake, url):
    assert tier_for(url) is None
    assert not fetch_url(url).ok and fake.calls == []


def test_fetch_refuses_unlisted_site_without_a_call(fake):
    r = fetch_url("https://example.com/")
    assert not r.ok and "allowlist" in r.error and fake.calls == []


def test_fetch_returns_page_citation_and_snapshot(fake):
    r = fetch_url(URL)
    assert r.ok and r.data.markdown == "HIBOR was 3.1%" and r.data.tier == 1
    (c,) = r.citations
    assert (c.source_id, c.kind, c.tier, c.quote) == (URL, "web", 1, "HIBOR was 3.1%")
    assert c.snapshot_path == r.data.snapshot_path
    saved = Path(c.snapshot_path).read_text(encoding="utf-8")
    assert URL in saved and saved.endswith("HIBOR was 3.1%")
    assert c.retrieved_at.isoformat() in saved
    assert hashlib.sha256(b"HIBOR was 3.1%").hexdigest() in saved


def test_fetch_asks_for_a_fresh_copy(fake):
    fetch_url(URL)
    assert fake.calls[0][1]["max_age"] == 0


def test_fetching_twice_keeps_both_snapshots(fake):
    fetch_url(URL)
    fetch_url(URL)
    assert len(snapshots()) == 2


@pytest.mark.parametrize("changes,message", [
    ({"url": "https://evil.example/"}, "redirected"),
    ({"status": 404}, "404"),
    ({"markdown": "  "}, "no readable text"),
])
def test_bad_pages_fail_and_leave_no_snapshot(fake, changes, message):
    fake.page = fake.make_page(**changes)
    r = fetch_url(URL)
    assert not r.ok and message in r.error and snapshots() == []


def test_long_page_keeps_full_text_but_caps_the_quote(fake):
    fake.page = fake.make_page(markdown="x" * 1000)
    r = fetch_url(URL)
    assert len(r.data.markdown) == 1000 and len(r.citations[0].quote) == 400


def test_search_drops_unlisted_and_repeated_results(fake):
    fake.hits = [hit("https://example.com/"), hit(URL), hit(URL), hit("https://www.scmp.com/a", None, None)]
    r = web_search("hibor")
    assert [(x.url, x.tier) for x in r.data] == [(URL, 1), ("https://www.scmp.com/a", 2)]
    assert r.citations == []
    assert "hkma.gov.hk" in fake.calls[0][1]["include_domains"]


def test_search_limit_is_kept_in_range(fake):
    web_search("x", max_results=999)
    web_search("x", max_results=0)
    assert [c[1]["limit"] for c in fake.calls] == [10, 1]


def test_no_results_is_an_empty_list(fake):
    fake.hits = None
    assert web_search("x").data == []


def test_empty_query_fails(fake):
    assert not web_search("  ").ok and fake.calls == []


def test_missing_key_fails_clearly(fake, monkeypatch):
    monkeypatch.setattr(config, "FIRECRAWL_API_KEY", "")
    for r in (fetch_url(URL), web_search("x")):
        assert "FIRECRAWL_API_KEY" in r.error and "TAVILY_API_KEY" in r.error


def test_service_errors_fail_without_leaking_details(fake):
    fake.error = RuntimeError("secret fake-key")
    for r in (fetch_url(URL), web_search("x")):
        assert not r.ok and "RuntimeError" in r.error and "fake-key" not in r.error


# The chain -----------------------------------------------------------------


def test_each_job_uses_only_its_first_service(both):
    both.tavily.hits = [hit(URL)]
    assert web_search("hibor").ok and fetch_url(URL).ok
    assert len(both.tavily.calls) == 1 and len(both.firecrawl.calls) == 1


def test_search_moves_to_firecrawl_when_tavily_runs_out(both):
    both.tavily.error = ForbiddenError()
    both.firecrawl.hits = [hit(URL)]
    assert [x.url for x in web_search("hibor").data] == [URL]


def test_fetch_moves_to_tavily_when_firecrawl_runs_out(both):
    both.firecrawl.error = PaymentRequiredError()
    r = fetch_url(URL)
    assert r.ok and r.citations[0].quote == "HIBOR was 3.1%"
    saved = Path(r.data.snapshot_path).read_text(encoding="utf-8")
    assert "read_by: tavily" in saved and "redirects_checked: false" in saved


def test_first_service_is_used_again_after_its_credits_reset(both):
    both.firecrawl.error = PaymentRequiredError()
    fetch_url(URL)
    both.firecrawl.error = None
    fetch_url(URL)
    assert len(both.tavily.calls) == 1


def test_page_without_text_gets_a_second_try(both):
    both.firecrawl.page = both.firecrawl.make_page(markdown="")
    assert fetch_url(URL).ok and len(both.tavily.calls) == 1


@pytest.mark.parametrize("changes", [
    {"url": "https://evil.example/"},
    {"url": "https://evil.example/", "markdown": ""},
    {"status": 404},
    {"status": 403, "markdown": ""},
])
def test_refused_page_is_never_retried_on_the_other_service(both, changes):
    both.firecrawl.page = both.firecrawl.make_page(**changes)
    assert not fetch_url(URL).ok and both.tavily.calls == [] and snapshots() == []


def test_tavily_page_from_an_unlisted_site_is_refused(both):
    both.firecrawl.error = PaymentRequiredError()
    both.tavily.page = both.tavily.make_page(url="https://evil.example/")
    assert not fetch_url(URL).ok and snapshots() == []


def test_both_out_of_credits_says_so_and_hides_keys(both):
    both.firecrawl.error = PaymentRequiredError("fake-key")
    both.tavily.error = ForbiddenError("fake-key-2")
    for r in (fetch_url(URL), web_search("x")):
        assert not r.ok and "firecrawl: out of credits" in r.error and "tavily: out of credits" in r.error
        assert "fake-key" not in r.error


def test_works_with_only_a_tavily_key(both, monkeypatch):
    monkeypatch.setattr(config, "FIRECRAWL_API_KEY", "")
    assert fetch_url(URL).ok and both.firecrawl.calls == []


def test_long_pdf_is_capped_and_says_so(fake):
    fake.page.metadata.total_pages = 180
    r = fetch_url(URL)
    assert fake.calls[0][1]["parsers"] == [{"type": "pdf", "max_pages": 20}]
    assert r.citations[0].locator == "Rates (first 20 of 180 pages)"


@pytest.mark.parametrize("url, tier2", [("https://www.scmp.com/a", True), (URL, False)])
def test_a_paywalled_article_says_it_may_be_a_part(fake, url, tier2):
    fake.page = fake.make_page(markdown="Profit fell. Subscribe to continue reading.", url=url)
    assert ("only part of the article" in fetch_url(url).data.title) == tier2


# The borrower's own sites ----------------------------------------------------


def test_company_site_is_allowed_as_self_reported(fake, monkeypatch):
    assert tier_for("https://ir.demo-trading.com.hk/about") is None
    monkeypatch.setattr(config, "COMPANY_SITES", " https://www.Demo-Trading.com.hk/home , demo.wixsite.com")
    assert tier_for("https://ir.demo-trading.com.hk/about") == 4
    assert tier_for("https://demo.wixsite.com/") == 4
    assert tier_for("https://other.wixsite.com/") is None
    assert tier_for("https://notdemo-trading.com.hk/") is None
    assert tier_for("https://demo-trading.com.hk.evil.com/") is None
    web_search("x")
    assert "demo-trading.com.hk" in fake.calls[0][1]["include_domains"]


@pytest.mark.parametrize(
    "entry",
    ["com.hk", "hk", "com", "org.hk", "github.io", "wordpress.com", "facebook.com/demo", "hk.linkedin.com",
     "sites.google.com/view/demo", "www1.hkexnews.hk", "*", "*.hk", "localhost", "127.0.0.1", "a b.com"],
)
def test_entry_that_would_open_many_sites_is_ignored_with_a_warning(monkeypatch, caplog, entry):
    web._company_sites.cache_clear()
    monkeypatch.setattr(config, "COMPANY_SITES", entry)
    assert web.allowed_sites() == web.load_allowlist()
    assert "Ignored" in caplog.text


def test_company_setting_cannot_change_the_tier_of_an_official_site(monkeypatch):
    monkeypatch.setattr(config, "COMPANY_SITES", "hkma.gov.hk")
    assert tier_for(URL) == 1


def test_fetched_company_page_is_marked_tier_4(fake, monkeypatch):
    page = "https://www.demo-trading.com.hk/about"
    monkeypatch.setattr(config, "COMPANY_SITES", "demo-trading.com.hk")
    fake.page.metadata.url = fake.page.metadata.source_url = page
    r = fetch_url(page)
    assert r.ok and r.data.tier == 4 and r.citations[0].tier == 4


def test_company_site_never_confirms_what_the_borrower_says():
    from fineprint.agent.state import Evidence
    from fineprint.contract import Citation
    from fineprint.verify import label_claim

    def says(origin, tier):
        citation = Citation(source_id="x", kind="web", locator="p.1", quote="q", tier=tier)
        return Evidence(citation=citation, origin=origin, supports=True)

    assert label_claim([says("borrower", 1), says("https://demo-trading.com.hk/about", 4)]) == "single_source"
