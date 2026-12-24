"""Tools must accept what a model or a report writes, or say plainly what is wrong."""
import pytest
from fakes import FAKE_TOOLS, FakeLLM

from fineprint.agent.followup import NOT_FOUND, AnswerQuote, Reply, answer_question
from fineprint.agent.ratios import Figure, Figures, Part, check_ratios
from fineprint.agent.researcher import (
    Answer, DocumentCompany, FoundClaim, FoundQuote, NextStep, Plan, ToolCall, research,
)
from fineprint.agent.run import CreditReview
from fineprint.agent.state import Claim, RunState, Source
from fineprint.contract import Citation, WebPage, success
from fineprint.tools.finance import calculate, find_currency, find_scale, lookup_rule


@pytest.mark.parametrize("expression, variables, result", [
    ("1,000 + 2", None, 1002),
    ("-7,500 / 5,000", None, -1.5),
    ("200 * 10% + 5", None, 25),
    ("max(100,200)", None, 200),
    ("10 % 3", None, 1),
    ("a / b", {"a": "(7,500)", "b": "HK$5,000"}, -1.5),
])
def test_numbers_as_printed(expression, variables, result):
    assert calculate(expression, variables).data["result"] == pytest.approx(result)


@pytest.mark.parametrize("expression, variables, words", [
    ("(7,500) / 5,600", None, "brackets"),
    ("a / b", {"a": 1}, "no value was given for: b"),
    ("a + 1", {"a": "n/a"}, "the value of a is not a number"),
    ("2 ^ 3", None, "**"),
])
def test_a_bad_sum_says_what_is_wrong(expression, variables, words):
    assert words in calculate(expression, variables).error


@pytest.mark.parametrize("name, rule_id", [
    ("DSCR", "dscr_low"), ("current ratio", "current_ratio_low"), ("Interest coverage", "interest_cover_low"),
    ("High gearing", "gearing_high"),
])
def test_a_rule_is_found_by_its_usual_name(name, rule_id):
    assert lookup_rule(name).data.rule_id == rule_id


def test_a_name_that_fits_two_rules_lists_both():
    assert "interest_cover_low, interest_not_covered" in lookup_rule("interest").error


@pytest.mark.parametrize("unit, currency, scale", [
    ("HK$'000", "HK$", 1e3), ("千港元", "HK$", 1e3), ("人民幣百萬元", "RMB", 1e6), ("US$ million", "US$", 1e6),
    ("HK$3億", "HK$", 1e8), ("HK$30,000,000", "HK$", None),
])
def test_units_in_two_languages(unit, currency, scale):
    assert (find_currency(unit), find_scale(unit)) == (currency, scale)


# ---------------------- the application against the accounts ----------------------

def source(doc_id, text, kind="upload"):
    return Source(citation=Citation(source_id=doc_id, kind=kind, locator="p.1", quote="x"), text=text)


def compare(app, claimed, claims=(), accounts="千港元 2025\n收益 184,000", quote="收益 184,000", years=(2025, 2025)):
    figures = [Figure(name="revenue", parts=[Part(source=2, quote=quote, value=184000)])]
    reply = Figures(
        origin="auditor", figures=figures, claimed_year=years[0], accounts_year=years[1],
        claimed=[Figure(name="revenue", parts=[Part(source=1, quote=app, value=claimed)])],
    )
    state = RunState(request="x", sources=[source("app", app), source("report", accounts)], claims=list(claims))
    result = check_ratios(state, FakeLLM({"accountant": [reply]}))
    return result, [c for c in result["claims"] if c.claim_id == "compare-revenue"]


def test_a_mismatch_with_chinese_accounts_is_found_by_code():
    _, claims = compare("Revenue HK$212 million", 212)
    assert claims[0].check_id == "C01" and claims[0].status == "contradicted"
    assert [e.supports for e in claims[0].evidence] == [True, False]


def test_a_match_is_listed_and_not_flagged():
    result, claims = compare("Revenue HK$184 million", 184)
    assert claims == [] and "matches the accounts" in result["passed"]["revenue in the application"]


@pytest.mark.parametrize("app, value, years, words", [
    ("Revenue US$212 million", 212, (2025, 2025), "currency"),
    ("Revenue HK$212 million", 212, (2024, 2025), "2024"),
])
def test_figures_that_cannot_be_compared_are_listed(app, value, years, words):
    result, claims = compare(app, value, years=years)
    assert claims == [] and words in result["not_checked"]["revenue in the application"]


def test_the_same_mismatch_is_not_reported_twice():
    known = Claim(claim_id="c1", check_id="C01", text="Revenue differs", status="contradicted")
    assert compare("Revenue HK$212 million", 212, claims=[known])[1] == []


# ------------------------------- what the user is told -------------------------------

URL = "https://www.scmp.com/a"


def run(plan, *replies, request="Check ABC Ltd", tools=FAKE_TOOLS):
    return research(RunState(request=request), FakeLLM({"researcher": [plan, *replies]}), tools)


def web_run(markdown, title="News"):
    page = WebPage(url=URL, title=title, markdown=markdown, tier=2, snapshot_path="x")
    citation = Citation(source_id=URL, kind="web", locator=title, quote=markdown[:50], tier=2)
    tools = {**FAKE_TOOLS, "web_search": lambda query: success([]), "fetch_url": lambda url: success(page, [citation])}
    claim = FoundClaim(check_id=None, text="t", quotes=[FoundQuote(source=3, quote=markdown[:20], origin="other", supports=True)])
    plan = Plan(checks=["x"], companies=[DocumentCompany(doc_id="annual-report", company="Harbour Demo Limited")])
    step = NextStep(tool_call=ToolCall(tool="fetch_url", arguments={"url": URL}))
    return run(plan, step, NextStep(claims=[claim]), tools=tools)["not_checked"]


def test_a_cut_page_and_another_company_are_reported():
    notes = web_run("Harbour Foods was fined. " + "word " * 5000)
    assert "only its first part" in notes[f"rest of {URL}"]
    assert "does not name the borrower" in notes[f"web page {URL}"]


def test_a_page_about_the_borrower_gives_no_warning():
    assert web_run("Harbour Demo Holdings opened a shop.") == {}


@pytest.mark.parametrize("request_text, limited", [("Only check the directors", True), ("Check this loan", False)])
def test_a_partial_request_is_respected_and_said(request_text, limited):
    plan = Plan(checks=["C03"], statements=["Revenue was HK$120 million in 2025."], limited=True)
    replies = [NextStep()] if limited else [NextStep(), Answer()]
    notes = run(plan, *replies, request=request_text)["not_checked"]
    assert ("other checks" in notes) == limited and ("statement 1" in notes) != limited


def test_a_chinese_and_an_english_name_become_a_question():
    named = [DocumentCompany(doc_id="annual-report", company="海港貿易有限公司"),
             DocumentCompany(doc_id="loan-application", company="Harbour Demo Limited")]
    result = run(Plan(checks=["x"], companies=named), NextStep())
    assert result["claims"] == [] and "same company" in result["not_checked"]["company names"]


def test_the_result_says_when_the_web_was_off(tmp_path):
    from test_run import make_llm

    review = CreditReview(make_llm(), FAKE_TOOLS, tmp_path)
    review.start("Check ABC Ltd")
    review.decide({"c1": "rejected"})
    assert "web search was off" in review.not_checked["web sources"]
    review.llm.llm.replies["assistant"] = [Reply(answer="HK$95m", quotes=[AnswerQuote(source=2, quote="HK$95 million")])]
    assert review.ask("What was audited revenue?").citations[0].source_id == "annual-report"


def test_an_answer_without_a_real_quote_is_not_shown():
    reply = Reply(answer="Yes, lend.", quotes=[AnswerQuote(source=1, quote="made up")])
    answered = answer_question("Lend?", FakeLLM({"assistant": [reply]}), [source("a", "Revenue 5")], [])
    assert answered.answer == NOT_FOUND and answered.citations == []
