"""Mistakes that a real annual report caused. The figures here are made up."""
import pytest
from fakes import FakeLLM

from fineprint.agent.ratios import Figure, Figures, Part, check_ratios, in_accounts_unit
from fineprint.agent.related import left_out
from fineprint.agent.state import RunState, Source
from fineprint.contract import Citation

ACCOUNTS = """HK$'000 2026 2025
Revenue 200,000 300,000
Loss before taxation (50,000) (10,000)
Finance costs (5,000) (4,000)
Income tax expense (1,000) (500)
Income tax credit 700 500
Loss for the year (51,000) (10,500)
Customer A 80,000 90,000
Customer B 20,000 70,000
Contract assets 1,000 1,000
Total assets 400,000 500,000"""
LOAN = "HK$'000 2026 2025\nLoan to a joint venture (Note b) 60,000 50,000\nLess: allowance (40,000) (10,000)\n20,000 40,000"
GUARANTEE = "The Company has given a guarantee for bank loans of the joint venture of up to HK$90 million."

TAXED = ("Loss before taxation (50,000) (10,000)", -50000)
COSTS = ("Finance costs (5,000) (4,000)", 5000)
CONTRACTS = ("Contract assets 1,000 1,000", 1000)


def page(number, text):
    citation = Citation(source_id="report.pdf", kind="upload", locator=f"p.{number}", quote=text[:50])
    return Source(citation=citation, text=text, is_page=True)


def figure(name, *parts):
    """Each part is (quote, value) or (quote, value, page)."""
    return Figure(name=name, parts=[Part(source=(p[2:] or (1,))[0], quote=p[0], value=p[1]) for p in parts])


REVENUE = figure("revenue", ("Revenue 200,000 300,000", 200000))
INTEREST = figure("interest_expense", COSTS)
ASSETS = figure("total_assets", ("Total assets 400,000 500,000", 400000))


def run(*figures, pages=(ACCOUNTS,), second=()):
    sources = [page(n, text) for n, text in enumerate(pages, start=1)]
    replies = [Figures(origin="auditor", figures=list(f)) for f in (figures, second)]
    llm = FakeLLM({"accountant": replies})
    result = check_ratios(RunState(request="x", sources=sources), llm)
    return result | {"flags": {c.rule_id: c for c in result["claims"]}, "asked": llm.prompts[-1][1]}


@pytest.mark.parametrize("parts", [
    [TAXED, COSTS],
    [TAXED],  # the LLM forgot the interest
    [("Loss for the year (51,000) (10,500)", -51000), ("Income tax expense (1,000) (500)", 1000), COSTS],
])
def test_costs_in_brackets_are_added_back(parts):
    flag = run(REVENUE, INTEREST, figure("ebit", *parts))["flags"]["interest_not_covered"]
    assert "-9.0" in flag.text and "ebit -45,000" in flag.text


def test_operating_profit_is_not_guessed():
    """A tax amount without brackets can be a cost or a credit, and interest can be missing."""
    unclear = figure("ebit", ("Loss for the year (51,000) (10,500)", -51000), ("Income tax credit 700 500", 700), COSTS)
    assert "ebit" in run(REVENUE, INTEREST, unclear)["not_checked"]["interest_not_covered"]
    assert "ebit" in run(REVENUE, figure("ebit", TAXED))["not_checked"]["interest_not_covered"]


def test_a_worked_out_customer_share_uses_the_printed_amount():
    share = figure("largest_customer_percent", ("Customer A 80,000 90,000", 40))
    assert "40" in run(REVENUE, share)["flags"]["customer_concentration"].text


def test_a_wrong_customer_share_is_not_used():
    share = figure("largest_customer_percent", ("Customer A 80,000 90,000", 60))
    assert "customer_concentration" in run(REVENUE, share)["not_checked"]


def test_exposure_that_leaves_out_a_loan_is_never_fine():
    result = run(ASSETS, figure("related_party_exposure", CONTRACTS), pages=(ACCOUNTS, LOAN, GUARANTEE))
    assert "related_party_exposure_high" not in result["passed"]
    reason = result["not_checked"]["related_party_exposure_high"]
    assert "p.2" in reason and "HK$90 million (p.3)" in reason
    assert reason in result["asked"]  # so the LLM can correct it


def test_exposure_counts_the_loan_and_the_guarantee():
    full = figure("related_party_exposure", CONTRACTS, ("20,000 40,000", 20000, 2), ("up to HK$90 million", 90, 3))
    result = run(ASSETS, full, pages=(ACCOUNTS, LOAN, GUARANTEE))
    flag = result["flags"]["related_party_exposure_high"]
    assert "exposure 111,000" in flag.text
    assert flag.status == "single_source"  # each quote is a different part, not a second opinion


@pytest.mark.parametrize("paid", [("Advance to a joint venture (15,000)", 15000, 3), ("Advance to a joint venture (15,000)", -15000, 3)])
@pytest.mark.parametrize("heading", ["Consolidated Cash Flow Statement", "Other information"])
def test_money_paid_in_the_year_is_not_taken_off_the_balance(paid, heading):
    """A real run gave a balance of 16,000 and an advance of (10,000), which made 6,000 and hid the flag."""
    balance = ("Amount due from a joint venture 40,000 25,000", 40000, 2)
    pages = (ACCOUNTS, balance[0], f"{heading}\n{paid[0]}")
    result = run(ASSETS, figure("related_party_exposure", balance, paid), pages=pages)
    assert "exposure 40,000" in result["flags"]["related_party_exposure_high"].text


def test_a_loss_allowance_is_still_taken_off():
    rows = figure("related_party_exposure", ("Loan to a joint venture (Note b) 60,000 50,000", 60000, 2), ("Less: allowance (40,000) (10,000)", -40000, 2))
    assert "exposure 20,000" in run(ASSETS, rows, pages=(ACCOUNTS, LOAN))["passed"]["related_party_exposure_high"]


def test_only_money_paid_is_not_an_exposure():
    paid = figure("related_party_exposure", ("Advance to a joint venture (15,000)", 15000, 2))
    result = run(ASSETS, paid, pages=(ACCOUNTS, "Statement of cash flows\nAdvance to a joint venture (15,000)"))
    assert "related_party_exposure_high" in result["not_checked"]


def test_a_flag_stays_when_a_row_is_still_missing():
    part = figure("related_party_exposure", ("up to HK$90 million", 90, 3))
    result = run(ASSETS, part, pages=(ACCOUNTS, LOAN, GUARANTEE))
    assert "related_party_exposure_high" in result["flags"]
    assert "p.2" in result["not_checked"]["rest of related party exposure"]


@pytest.mark.parametrize("text", [
    "The bank loans are secured by personal guarantees of HK$5 million from the directors.",
    "The Company guaranteed bank loans of its subsidiaries of HK$5 million.",
    "Loans to a joint venture (11,750) (29,260)",  # money paid in the year
    "Allowance recognised on loan to a joint venture 40,292 16,150",
])
def test_other_rows_are_not_exposure(text):
    assert left_out([], [page(1, text)]) == ""


@pytest.mark.parametrize("value, quote, expected", [
    (90, "up to HK$90 million", 90000),
    (25100000, "a loan of HK$25,100,000", 25100),
    (55200, "sales of HK$55,200 thousand", 55200),
    (55200, "Sales 55,200 41,000", 55200),
])
def test_amounts_in_sentences_are_put_in_the_unit_of_the_accounts(value, quote, expected):
    assert in_accounts_unit(value, quote, "HK$'000") == expected
