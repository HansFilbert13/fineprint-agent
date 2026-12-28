"""Finds loans and guarantees for related parties that a figure left out.

The LLM often copies only one row of related party balances. A total that is too small
would pass the rule, so code looks for the other rows and asks about them.
"""
from __future__ import annotations

import re

from fineprint.agent.state import Evidence, Source
from fineprint.verify import TOP_LINES

PARTY = r"(?:joint ventures?|associates?|associated compan\w+|related (?:part|compan)\w+|directors?|(?:ultimate |immediate )?holding compan\w+|fellow subsidiar\w+|shareholders?)"
# A balance row: "Loan to a joint venture (Note b) 66,037 51,492".
LOAN = re.compile(
    rf"^\W*(?:loans?|advances?|amounts?)\s+(?:to|due from|receivable from)\s+(?:an?\s+|the\s+)?{PARTY}\b.*\d"
    r"|^\W*應收(?:關連|關聯|合營|聯營|董事|股東).*\d",
    re.I,
)
PAID = re.compile(r"\(\d[\d,]*\)")  # money paid out in the year, not a balance
ALLOWANCE = re.compile(r"allowance|impairment|provision|expected credit loss|撥備|減值", re.I)  # lowers a balance, so it counts
CASH_FLOWS = re.compile(r"cash flows? statement|statements? of cash flows?|現金流量表|现金流量表", re.I)
GUARANTEE = re.compile(r"\bguarant(?:ees?|ors?)\b|擔保", re.I)
# Guarantees that others gave for the borrower, or that are not for a related party.
OTHER_GUARANTEE = re.compile(r"personal guarantee|suret(?:y|ies)|performance bond|subsidiar|個人擔保|附屬公司", re.I)
AMOUNT = re.compile(r"(?:HK\$|US\$|RMB|HKD|USD)\s*\d[\d,]*(?:\.\d+)?(?:\s*(?:thousand|million|billion))?", re.I)
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _numbers(text: str) -> set[float]:
    return {float(n.replace(",", "")) for n in NUMBER.findall(text)}


def _loans(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if LOAN.search(line) and not PAID.search(line)]


def _guarantees(text: str) -> list[str]:
    """The sentences that name a guarantee and its amount."""
    sentences = re.split(r"(?<=[a-z)])\.\s+|。", " ".join(text.split()))
    return [s for s in sentences if GUARANTEE.search(s) and AMOUNT.search(s) and not OTHER_GUARANTEE.search(s)]


def is_movement(quote: str, value: float, page: str) -> bool:
    """True if a row is money paid or received in the year, not a balance.

    "Advance to a related company (10,000)" would otherwise be taken off the balance it is part of.
    """
    if CASH_FLOWS.search("\n".join(page.strip().splitlines()[:TOP_LINES])):
        return True
    in_brackets = {float(n.strip("()").replace(",", "")) for n in re.findall(r"\(\d[\d,]*(?:\.\d+)?\)", quote)}
    return abs(value) in in_brackets and not ALLOWANCE.search(quote)


def left_out(evidence: list[Evidence], sources: list[Source]) -> str:
    """The loans and guarantees that are printed but not counted. "" if there are none."""
    counted = set().union(*(_numbers(e.citation.quote) for e in evidence)) if evidence else set()
    missing = []
    loans = [(s, row) for s in sources for row in _loans(s.text)]
    # The balance can be printed after a loss allowance, in another row of the same note.
    if loans and not any(counted & _numbers(s.text) for s, _ in loans):
        source, row = loans[0]
        missing.append(f'"{row}" ({source.citation.locator})')
    guarantees = [(s, sentence) for s in sources for sentence in _guarantees(s.text)]
    if guarantees and not any(counted & _numbers(" ".join(AMOUNT.findall(sentence))) for _, sentence in guarantees):
        source, sentence = guarantees[0]
        missing.append(f'a guarantee of {AMOUNT.findall(sentence)[0]} ({source.citation.locator})')
    return " and ".join(missing)
