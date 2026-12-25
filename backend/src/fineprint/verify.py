"""Checks done by code, not by the LLM. AREA 1 owns this file."""
from __future__ import annotations
from fineprint.agent.state import Evidence, Status
import re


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

def label_claim(evidence: list[Evidence]) -> Status:
    """Label a claim. Pass only evidence whose quote was found."""
    if not evidence:
        return "unverifiable"
    if any(not e.supports for e in evidence):
        return "contradicted"

    origins = {e.origin for e in evidence}
    has_strong_source = any(
        e.citation.tier == 1 and e.origin != "borrower" for e in evidence
    )
    if len(origins) >= 2 and has_strong_source:
        return "verified"
    return "single_source"