"""The new loan: reads what was asked for, and works out what must be paid in a year.

The LLM only copies the amount, term and rate. Code checks them and does the maths.
"""
from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel

from fineprint.agent.state import Evidence, Source
from fineprint.tools.finance import ASSUMED_RATE, ASSUMED_RATE_SOURCE
from fineprint.verify import quote_in_text

NUMBER_WORDS = ("one two three four five six seven eight nine ten eleven twelve").split()
SCALES = ((r"billion|\bbn\b", 1e9), (r"million|\bmn?\b", 1e6), (r"thousand|[’']000|\bk\b", 1e3))
CURRENCIES = ((r"HK\$|HKD", "HK$"), (r"US\$|USD", "US$"), (r"RMB|CNY|¥", "RMB"))
FLOATING = r"HIBOR|SOFR|LIBOR|prime|best lending|\+|\bover\b|\babove\b|\bplus\b"


class LoanPart(BaseModel):
    """One printed number about the loan and the words it is in."""

    source: int
    quote: str
    value: float


class LoanRequest(BaseModel):
    """The loan in the application. Leave out what is not written there."""

    amount: LoanPart | None = None
    term: LoanPart | None = None
    term_unit: Literal["years", "months"] = "years"
    rate: LoanPart | None = None


class Loan(BaseModel):
    """A checked loan, in the unit of the accounts."""

    amount: float
    months: float
    rate: float  # percent a year
    rate_is_assumed: bool
    evidence: list[Evidence]


def _find(patterns, text: str):
    return next((found for pattern, found in patterns if re.search(pattern, text, re.IGNORECASE)), None)


def _is_printed(value: float, quote: str) -> bool:
    numbers = [float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", quote)]
    words = {n: word for n, word in enumerate(NUMBER_WORDS, start=1)}
    return value in numbers or (value in words and words[value] in re.findall(r"[a-z]+", quote.lower()))


def _checked(part: LoanPart | None, sources: list[Source]) -> bool:
    """True if the number is in the quote, and the quote is in the document."""
    return bool(
        part
        and part.value > 0
        and 1 <= part.source <= len(sources)
        and len(part.quote) <= 400
        and quote_in_text(part.quote, sources[part.source - 1].text)
        and _is_printed(part.value, part.quote)
    )


def read_loan(
    request: LoanRequest | None, sources: list[Source], accounts_unit: str
) -> tuple[Loan | None, str]:
    """Check the loan request. Returns (loan, "") or (None, why it cannot be used)."""
    if request is None or not (_checked(request.amount, sources) and _checked(request.term, sources)):
        return None, "no loan amount and term could be read from an application"
    amount, term = request.amount, request.term
    if not re.search(request.term_unit.rstrip("s"), term.quote, re.IGNORECASE):
        return None, "the loan term is not clear"
    if not accounts_unit:
        return None, "the accounts do not show their currency and scale, so the loan cannot be compared"
    loan_currency = _find(CURRENCIES, amount.quote)
    if loan_currency and loan_currency != _find(CURRENCIES, accounts_unit):
        return None, f"the loan is in {loan_currency} but the accounts are in another currency"
    scale = _find(SCALES, amount.quote)
    if scale is None and amount.value < 1_000_000:
        return None, "the scale of the loan amount is not clear (dollars, thousands or millions)"

    evidence = []
    for part in dict.fromkeys((p.source, p.quote) for p in (amount, term)):
        citation = sources[part[0] - 1].citation.model_copy(update={"quote": part[1], "tier": 1})
        evidence.append(Evidence(citation=citation, origin="borrower", supports=True))
    # "HIBOR + 2%" is not a rate we can use, because the 2% is only the margin.
    rate_given = _checked(request.rate, sources) and "%" in request.rate.quote and not re.search(
        FLOATING, request.rate.quote, re.IGNORECASE
    )
    return Loan(
        amount=amount.value * (scale or 1) / (_find(SCALES, accounts_unit) or 1),
        months=term.value * (12 if request.term_unit == "years" else 1),
        rate=request.rate.value if rate_given else ASSUMED_RATE,
        rate_is_assumed=not rate_given,
        evidence=evidence,
    ), ""


def new_payments(loan: Loan) -> float:
    """Principal and interest on the new loan in its first year, with equal repayments."""
    months = min(12, loan.months)
    return loan.amount * months / loan.months + loan.amount * loan.rate / 100 * months / 12


def explain(loan: Loan, renewed: float | None) -> str:
    """Say what was assumed, because the result depends on it."""
    rate = f"{loan.rate:g}% a year"
    if loan.rate_is_assumed:
        rate += f" (assumed: the {ASSUMED_RATE_SOURCE}, because no fixed rate is given)"
    text = (
        " Debt service is borrowings due within a year, last year's interest, and the first year of the"
        f" new loan repaid in equal parts over {loan.months:g} months at {rate}."
    )
    if renewed is not None:
        text += f" If every borrowing due within a year is renewed, the result is {renewed:.2f}."
    return text
