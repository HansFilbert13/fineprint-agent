"""Checks done by code, not by the LLM. AREA 1 owns this file.

The LLM can lower how much we trust a claim. Only code can raise it.
"""
from __future__ import annotations

import re

from fineprint.agent.state import Claim, Evidence, Source, Status


def normalize(text: str) -> str:
    """Ignore differences in spacing, line breaks and capital letters."""
    return " ".join(text.split()).lower()


def quote_in_text(quote: str, page_text: str) -> bool:
    """True if the quote really appears in the page text."""
    quote = normalize(quote)
    page_text = normalize(page_text)
    if not quote:
        return False

    # Do not match part of a longer number, such as 12 inside 120 or 12,000.
    before = r"(?<!\d)(?<!\d[.,])" if quote[0].isdigit() else ""
    after = r"(?!\d|[.,]\d)" if quote[-1].isdigit() else ""
    return re.search(before + re.escape(quote) + after, page_text) is not None


# Who said it ------------------------------------------------------------------

AUDIT_HEADING = re.compile(r"independent\s+auditors?['’]?s?['’]?\s+report|(?:獨立|独立)(?:核數師|核数师|審計師|审计师)(?:報告|报告)", re.I)
OPINION = re.compile(r"in our opinion|basis for \w*\s?opinion|do not express an opinion|我們認為|我们认为|意見的基礎|意见的基础", re.I)
AFTER_AUDIT = re.compile(r"(?:five|5)[- ]year|financial summary|particulars of (?:the )?(?:major )?propert|五年|財務概要|财务概要", re.I)
TOP_LINES = 8  # a heading is near the top of its page


def _page(source: Source) -> int | None:
    match = re.match(r"p\.(\d+)", source.citation.locator)
    return int(match.group(1)) if match else None


def _top(source: Source) -> str:
    return "\n".join(source.text.strip().splitlines()[:TOP_LINES])


def is_audited(source: Source, sources: list[Source]) -> bool:
    """True from the auditor's report to the end of the accounts, in the same document."""
    page = _page(source)
    if page is None:
        return False
    same = [(n, s) for s in sources if s.is_page and s.citation.source_id == source.citation.source_id and (n := _page(s))]
    # The contents page also names the report, but it gives no opinion.
    starts = [n for n, s in same if AUDIT_HEADING.search(_top(s)) and OPINION.search(s.text)]
    if not starts or page < min(starts):
        return False
    ends = [n for n, s in same if n > min(starts) and AFTER_AUDIT.search(_top(s))]
    return not ends or page < min(ends)


def who_said_it(source: Source, label: str, sources: list[Source]) -> str:
    """Who a quote comes from. The LLM's label never makes a page audited."""
    if source.citation.kind == "web":
        return source.citation.source_id
    if is_audited(source, sources):
        return "auditor"
    return "borrower" if label == "auditor" else label


# Numbers ----------------------------------------------------------------------

NUMBER = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")
MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
DATE = re.compile(rf"\b\d{{1,2}} {MONTH}\b|\b{MONTH} \d{{1,2}}\b(?![,.]?\d)", re.I)
SCALES = (1, 1e3, 1e6, 1e9)  # "HK$212 million" can be printed as 212,000 in thousands


def _numbers(text: str) -> dict[float, str]:
    return {float(n.replace(",", "")): n for n in NUMBER.findall(text)}


def unproven_numbers(text: str, evidence: list[Evidence], sources: list[Source]) -> list[str]:
    """Numbers in a claim that are not printed on any page it quotes, so invented or calculated."""
    cited = {(e.citation.source_id, e.citation.locator) for e in evidence}
    pages = [s.text for s in sources if (s.citation.source_id, s.citation.locator) in cited]
    # A date such as 31 December may come from another page that was read.
    everything = normalize(" ".join(s.text for s in sources))
    text = DATE.sub(lambda date: "" if normalize(date[0]) in everything else date[0], text)
    names = [f"{name} {locator}" for name, locator in cited]  # "page 3" may be named
    printed = _numbers("\n".join([*pages, *names, *(e.citation.quote for e in evidence)]))

    def is_printed(value: float) -> bool:
        return any(abs(value * a - p * b) < 1e-6 * max(1, value * a) for p in printed for a in SCALES for b in SCALES if 1 in (a, b))

    return [shown for value, shown in _numbers(text).items() if not is_printed(value)]


# The label --------------------------------------------------------------------


def label_claim(evidence: list[Evidence]) -> Status:
    """Label a claim. Pass only evidence whose quote was found."""
    if not evidence:
        return "unverifiable"
    if any(not e.supports for e in evidence):
        return "contradicted"

    origins = {e.origin for e in evidence}
    # "other" is only what the LLM thinks, so it is not strong proof.
    has_strong_source = any(
        e.citation.tier == 1 and e.origin not in ("borrower", "other") for e in evidence
    )
    if len(origins) >= 2 and has_strong_source:
        return "verified"
    return "single_source"


def lower_label(claim: Claim) -> Status:
    """The label after the Skeptic and the number check. It can only go down."""
    if claim.status == "contradicted":
        return "contradicted"  # a person must see this, whatever the Skeptic thinks
    if claim.skeptic_verdict == "does_not_support":
        return "unverifiable"
    doubted = claim.unproven or claim.skeptic_verdict not in (None, "supports")
    return "single_source" if claim.status == "verified" and doubted else claim.status
