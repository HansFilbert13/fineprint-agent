"""Finds a clean name for a file from what is printed in it. Only for people to read.

The file keeps its own name, because the agent's quotes point to it. A kind of document
only counts if it stands in a heading, so "see our annual report" in a letter does not.
If code is not sure there is no clean name, and the page shows the name of the file.
"""
from __future__ import annotations

import re

from fineprint.tools.documents import get_page, list_documents
from fineprint.tools.reports import _COMPANY, likely_borrower

PAGES = 5  # from the start of a file. Enough for a cover, or for the line above each page

_KINDS = [
    ("Annual results", r"annual results(?: announcement)?|results announcement|全年業績"),
    ("Interim results", r"interim results(?: announcement)?|中期業績"),
    ("Form 10-K", r"form 10-k"),
    ("Form 10-Q", r"form 10-q"),
    ("Form 20-F", r"form 20-f"),
    ("Annual review", r"annual review"),
    ("Interim report", r"interim report|中期報告|中期报告"),
    ("Annual report", r"annual report|年報|年报"),
    ("Loan application", r"loan application|貸款申請|贷款申请"),
    ("Management accounts", r"management accounts"),
    ("Bank statement", r"bank statement"),
    ("Financial statements", r"financial statements"),
    ("Announcement", r"announcement"),
]
_WITH_YEAR = ("Annual", "Interim", "Form", "Financial")
# What a heading may say besides the kind of document.
_FILLER = re.compile(
    r"\b(?:for|the|of|and|to|a|an|year|years|period|months|quarter|ended|ending|fiscal|as|at|extract|audited|unaudited|consolidated"
    r"|january|february|march|april|may|june|july|august|september|october|november|december|page|\d+)\b|[^\w\s]|\b\d+\b",
    re.IGNORECASE,
)
_YEAR = re.compile(r"(?<!\d)20[0-4]\d(?!\d)")
_YEAR_ENDED = re.compile(r"(?:year|period|months|quarter)\s+ended\s+(?:\w+\s+){1,2}?(?:\d{1,2},?\s+)?(20[0-4]\d)", re.IGNORECASE)
_CHINESE_DIGITS = str.maketrans("〇零一二三四五六七八九", "00123456789")
_NOTE = re.compile(r"\[Hidden text[^\]]*\]")  # nobody can see it on the page
_ENDING = re.compile(r"(?:,? (?:Holdings|Company|Co\.?|Limited|Ltd\.?|Corporation|Inc\.?|PLC))+$", re.IGNORECASE)


def _heading(pages: list[str]) -> tuple[str, str] | None:
    """The kind of document in the first heading that names one, and that heading."""
    for page in pages:
        for line in page.splitlines():
            line = " ".join(line.split())
            if len(line) > 150 or re.match(r"notes?\b", line, re.IGNORECASE):
                continue
            for kind, pattern in _KINDS:
                found = re.search(rf"(?<![a-z])(?:{pattern})(?![a-z])", line, re.IGNORECASE)
                if not found or found[0][0].islower():
                    continue
                rest = _FILLER.sub(" ", _COMPANY.sub(" ", line[: found.start()] + " " + line[found.end() :]))
                is_first = found.start() == 0 and line[found.end() :].startswith((":", " –", " -"))
                if is_first or len(rest.split()) <= 1:
                    return kind, line
    return None


def _company(pages: list[str]) -> str:
    name = _ENDING.sub("", likely_borrower(pages)).strip(" ,&")
    if not name.isupper():
        return name
    softer = " ".join(word.capitalize() if re.search("[AEIOUY]", word) else word for word in name.split())
    # CHI HO DEVELOPMENT. A single word, such as NVIDIA, can be written like that everywhere.
    return softer if " " in name or re.search(rf"\b{re.escape(softer)}\b", " ".join(pages)) else name


def clean_title(pages: list[str]) -> str:
    """Such as "Annual report 2025 · Janco". Empty if the pages do not say what they are."""
    pages = [_NOTE.sub(" ", page) for page in pages]
    if (found := _heading(pages)) is None:
        return ""
    kind, line = found
    year = ""
    if kind.startswith(_WITH_YEAR):
        in_line = _YEAR.findall(line.translate(_CHINESE_DIGITS))
        ended = _YEAR_ENDED.search(line) or _YEAR_ENDED.search(" ".join(" ".join(pages).split()))
        year = max(in_line) if in_line else ended[1] if ended else ""
    words = " ".join(part for part in (kind, year) if part)
    company = _company(pages)
    return f"{words} · {company}"[:120] if company else words


def find_titles() -> dict[str, str]:
    """The clean name of each uploaded file that has one: {doc_id: name}. No two are the same."""
    titles = {}
    for document in list_documents().data or []:
        pages = [get_page(document.doc_id, n) for n in range(1, min(document.pages, PAGES) + 1)]
        if title := clean_title([page.data for page in pages if page.ok]):
            titles[document.doc_id] = title
    every = list(titles.values())
    return {i: f"{title} ({i})" if every.count(title) > 1 else title for i, title in titles.items()}
