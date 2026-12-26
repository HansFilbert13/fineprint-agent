"""Reads the rows of a balance sheet in code, for when the LLM leaves some out.

Many accounts print total assets but not current assets, so the rows must be sorted
first. The answer proves itself: it is used only if every row is known and the rows
add up to the printed total. In any other case the LLM is asked again.
"""
from __future__ import annotations

import re

NON_CURRENT = re.compile(
    r"non-?\s?current|after (?:more than )?one year|(?:more than|over) one year|long-?\s?term|property|\bplant\b|equipment"
    r"|right-of-use|goodwill|intangible|associates?\b|joint venture|deferred tax"
    r"|非流動|物業|廠房|設備|使用權|商譽|無形資產|聯營|合營|遞延稅",
    re.I,
)
CURRENT = re.compile(
    r"inventor|trade (?:and other |and bills )?(?:receivable|payable)|\bcash\b|bank balances|prepayment"
    r"|contract (?:asset|liabilit)|amounts? due (?:from|to)|\btax (?:payable|recoverable)|accrue|accrual"
    r"|within (?:the next )?(?:one year|12 months)|current portion|short-?\s?term|overdraft|current tax"
    r"|存貨|應收|應付|現金|銀行結餘|預付|合約資產|合約負債|應繳稅|一年內|(?<!非)流動",
    re.I,
)
# A property developer sells these, so the usual words would sort them wrongly.
UNCLEAR = re.compile(r"held for (?:sale|trading)|under development|待售|持作出售|發展中", re.I)
NUMBER = re.compile(r"(?<![\w.,])\(?\d[\d,]*(?:\.\d+)?\)?(?![\w.,])|(?<!\S)[-–—](?!\S)")
ROUNDING = 2  # printed rows are rounded, so allow a tiny difference


def _value(text: str) -> float:
    if text in "-–—":
        return 0.0
    number = float(text.strip("()").replace(",", ""))
    return -number if text.startswith("(") else number


def _is_current(name: str) -> bool | None:
    """None if the name does not say it clearly."""
    if UNCLEAR.search(name):
        return None
    current, later = bool(CURRENT.search(name)), bool(NON_CURRENT.search(name))
    return None if current == later else current


def sort_rows(page: str, total_row: str, total: float) -> tuple[list[tuple[str, float]], list[tuple[str, float]]] | None:
    """(current rows, non-current rows) above a printed total, or None if it is not certain."""
    lines = [" ".join(line.split()) for line in page.splitlines()]
    total_row = " ".join(total_row.split())
    if lines.count(total_row) != 1:
        return None
    printed = [_value(n) for n in NUMBER.findall(total_row)]
    if printed.count(total) != 1:
        return None  # both years are equal, so we cannot tell the columns apart
    column, columns = printed.index(total), len(printed)

    current, later, added = [], [], 0.0
    for line in reversed(lines[: lines.index(total_row)]):
        found = list(NUMBER.finditer(line))
        if not found:
            continue  # a heading
        if len(found) < columns:
            return None
        # A row can start with the number of a note. The amounts are the last columns.
        amounts = found[-columns:]
        value, kind = _value(amounts[column][0]), _is_current(line[: amounts[0].start()])
        if kind is None:
            return None
        (current if kind else later).append((line, value))
        added += value
        if abs(added - total) <= ROUNDING:
            return current[::-1], later[::-1]
    return None
