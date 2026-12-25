import pytest
from fakes import FakeLLM

from fineprint.agent.loan import LoanPart, LoanRequest, new_payments, read_loan
from fineprint.agent.ratios import Figure, Figures, Part, check_ratios
from fineprint.agent.state import RunState, Source
from fineprint.contract import Citation

ACCOUNTS = """HK$ thousands 2025
Operating profit 7,500
Interest expense (5,600)
Depreciation 4,000
Borrowings due within one year 92,000
Borrowings due after one year 18,000
Total equity 52,686
Largest customer 55,200
Revenue 184,000"""
ASK = "A term loan of HK$30,000 thousand for three years"


def source(doc_id, text):
    return Source(citation=Citation(source_id=doc_id, kind="upload", locator="p.1", quote="x"), text=text)


def request(text=ASK, amount=30000, term=3, unit="years", rate=None):
    def part(value):
        return LoanPart(source=1, quote=text, value=value)

    return LoanRequest(amount=part(amount), term=part(term), term_unit=unit, rate=rate and part(rate))


def read(text=ASK, unit="HK$ thousands", **changes):
    return read_loan(request(text, **changes), [source("loan.pdf", text)], unit)


def test_the_first_year_of_the_loan():
    loan, problem = read()
    assert problem == "" and loan.rate_is_assumed
    assert new_payments(loan) == pytest.approx(10000 + 30000 * 0.05125)


@pytest.mark.parametrize(
    "text, amount, unit, expected",
    [
        ("HK$30 million over 3 years", 30, "HK$ thousands", 30000),
        ("HK$30,000,000 over 3 years", 30000000, "HK$'000", 30000),
        ("HK$30,000 thousand over 3 years", 30000, "HK$ million", 30),
    ],
)
def test_the_loan_is_put_in_the_unit_of_the_accounts(text, amount, unit, expected):
    assert read(text, unit, amount=amount)[0].amount == expected


@pytest.mark.parametrize(
    "text, amount, unit, reason",
    [
        ("US$30 million for three years", 30, "HK$ thousands", "another currency"),
        ("a loan of 30,000 for three years", 30000, "HK$ thousands", "scale"),
        (ASK, 99000, "HK$ thousands", "no loan amount"),  # not the printed number
        (ASK, 30000, "", "do not show their currency"),
    ],
)
def test_an_unclear_loan_is_not_used(text, amount, unit, reason):
    loan, problem = read(text, unit, amount=amount)
    assert loan is None and reason in problem


def test_a_printed_rate_is_used_but_a_margin_is_not():
    fixed = "HK$30 million for 36 months at 7% a year"
    loan, _ = read_loan(request(fixed, 30, 36, "months", 7), [source("loan.pdf", fixed)], "HK$ thousands")
    assert loan.rate == 7 and not loan.rate_is_assumed and loan.months == 36
    margin = "HK$30 million for 36 months at HIBOR + 2%"
    loan, _ = read_loan(request(margin, 30, 36, "months", 2), [source("loan.pdf", margin)], "HK$ thousands")
    assert loan.rate_is_assumed


def test_a_loan_shorter_than_a_year_is_all_due():
    text = "HK$12 million for 6 months"
    loan, _ = read_loan(request(text, 12, 6, "months"), [source("loan.pdf", text)], "HK$ thousands")
    assert new_payments(loan) == pytest.approx(12000 + 12000 * 0.05125 / 2)


def check(loan):
    rows = {
        "ebit": ("Operating profit 7,500", 7500), "interest_expense": ("Interest expense (5,600)", 5600),
        "depreciation_amortisation": ("Depreciation 4,000", 4000),
        "short_term_borrowings": ("Borrowings due within one year 92,000", 92000),
        "total_equity": ("Total equity 52,686", 52686),
        "largest_customer_revenue": ("Largest customer 55,200", 55200), "revenue": ("Revenue 184,000", 184000),
    }
    figures = [Figure(name=n, parts=[Part(source=2, quote=q, value=v)]) for n, (q, v) in rows.items()]
    sources = [source("loan.pdf", ASK), source("report.pdf", ACCOUNTS)]
    reply = Figures(origin="auditor", figures=figures, loan=loan)
    return check_ratios(RunState(request="x", sources=sources), FakeLLM({"accountant": [reply]}))


def test_the_repayment_claim_shows_its_assumptions_and_both_documents():
    claim = next(c for c in check(request())["claims"] if c.rule_id == "dscr_low")
    assert "0.105" in claim.text and "result is 0.67" in claim.text
    assert "5.125% a year (assumed" in claim.text
    assert {e.citation.source_id for e in claim.evidence} == {"loan.pdf", "report.pdf"}
    assert claim.status == "single_source"  # two halves of a sum are not two sources agreeing


def test_the_customer_share_is_worked_out_from_the_amount():
    claims = {c.rule_id: c for c in check(request())["claims"]}
    assert ": 0.3 (flagged when >= 0.10)" in claims["customer_concentration"].text


def test_without_an_application_the_reason_is_given():
    result = check(None)
    assert "no loan amount" in result["not_checked"]["dscr_low"]
