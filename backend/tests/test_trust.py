"""The LLM can lower how much we trust a claim. Only code can raise it."""
import pytest

from fineprint.agent.researcher import FoundClaim, FoundQuote, build_claims
from fineprint.agent.state import Claim, Evidence, RunState, Source
from fineprint.agent.writer import Draft, choose_type, write
from fineprint.contract import Citation
from fineprint.tools.finance import load_rules
from fineprint.verify import lower_label, unproven_numbers, who_said_it
from fakes import FakeLLM

REPORT = "Independent Auditor's Report\nTo the shareholders\nOpinion\nIn our opinion the accounts give a true and fair view."


def page(doc, number, text, kind="upload"):
    citation = Citation(source_id=doc, kind=kind, locator=f"p.{number}", quote=text[:300], tier=1)
    return Source(citation=citation, text=text, is_page=True)


SOURCES = [
    page("loan.pdf", 1, "Business Loan Application\nRevenue: 212,000\nThe business is strong."),
    page("report.pdf", 1, "Contents\nIndependent Auditor's Report 45\nAccounts 50"),
    page("report.pdf", 44, "Directors' report\nThe business is strong. Year ended 31 December 2025."),
    page("report.pdf", 45, REPORT),
    page("report.pdf", 50, "Income Statement\nHK$ thousands 2025 2024\nRevenue 212,000 200,000\n14. Borrowings"),
    page("report.pdf", 90, "Five-year financial summary\nRevenue 212,000"),
]


@pytest.mark.parametrize("number, label, who", [
    (0, "auditor", "borrower"),  # the application is never audited
    (0, "other", "other"),
    (1, "auditor", "borrower"),  # a contents page only names the report
    (2, "auditor", "borrower"),  # the directors speak before the auditor
    (3, "borrower", "auditor"),
    (4, "borrower", "auditor"),  # code can also correct it the other way
    (5, "auditor", "borrower"),  # the summary after the accounts is not audited
])
def test_code_decides_who_said_it(number, label, who):
    assert who_said_it(SOURCES[number], label, SOURCES) == who


def test_a_chinese_auditors_report_is_recognised():
    sources = [page("年報.pdf", 3, "獨立核數師報告\n致列位股東\n我們認為，該等綜合財務報表"), page("年報.pdf", 5, "綜合損益表\n收益 184,000")]
    assert who_said_it(sources[1], "other", sources) == "auditor"


def claim(text, *quotes):
    found = [FoundQuote(source=n, quote=q, origin=o, supports=s) for n, q, o, s in quotes]
    (made,) = build_claims([FoundClaim(check_id="C01", text=text, quotes=found)], SOURCES)
    return made


def test_the_application_cannot_prove_itself():
    said = [(1, "Revenue: 212,000", "borrower", True), (1, "The business is strong.", "auditor", True)]
    assert claim("Revenue was 212,000", *said).status == "single_source"
    said[1] = (1, "The business is strong.", "other", True)
    assert claim("Revenue was 212,000", *said).status == "single_source"


PROOF = [(1, "Revenue: 212,000", "borrower", True), (5, "Revenue 212,000 200,000", "borrower", True)]


def test_real_audited_accounts_still_verify_a_claim():
    made = claim("Revenue was HK$212,000 thousand in 2025", *PROOF)
    assert made.status == "verified" and made.unproven == []


def test_an_invented_number_is_named_and_never_verified():
    made = claim("Revenue was HK$999,000 thousand", *PROOF)
    assert made.status == "single_source" and made.unproven == ["999,000"]


@pytest.mark.parametrize("text, unproven", [
    ("Revenue rose from 200,000 to HK$212 million, see note 14 on page 50", []),
    ("Revenue rose by 12,000", ["12,000"]),  # calculated by the LLM
    ("Revenue was 21,200", ["21,200"]),
    ("Revenue rose 6%", ["6"]),
    ("Revenue was 212,000 at 31 December", []),  # another page prints the date
    ("Revenue was 212,000 at 30 June", ["30"]),  # no page does
])
def test_numbers_must_be_printed_on_a_quoted_page(text, unproven):
    evidence = [Evidence(citation=SOURCES[4].citation, origin="auditor", supports=True)]
    assert unproven_numbers(text, evidence, SOURCES) == unproven


@pytest.mark.parametrize("status, verdict, unproven, after", [
    ("verified", "supports", [], "verified"),
    ("verified", None, [], "verified"),
    ("verified", "partly_supports", [], "single_source"),
    ("verified", "conflicts", [], "single_source"),
    ("verified", "does_not_support", [], "unverifiable"),
    ("verified", "supports", ["9"], "single_source"),
    ("single_source", "supports", [], "single_source"),  # praise never raises it
    ("contradicted", "does_not_support", ["9"], "contradicted"),  # a person must see it
])
def test_the_label_only_goes_down(status, verdict, unproven, after):
    made = Claim(claim_id="c1", text="x", status=status, skeptic_verdict=verdict, unproven=unproven)
    assert lower_label(made) == after


def finding(draft):
    made = claim("Revenue is overstated by 12,000", (1, "Revenue: 212,000", "borrower", True), (5, "Revenue 212,000 200,000", "auditor", False))
    llm = FakeLLM({"writer": [draft]})
    made = made.model_copy(update={"human_decision": "confirmed"})
    return write(RunState(request="x", claims=[made]), llm)["findings"][0], llm.prompts[0][1]


def test_an_unproven_number_never_reaches_the_report():
    found, prompt = finding(Draft(type="contradiction", title="Overstated by 12,000", explanation="It is 12,000 too high.", follow_up="Why?"))
    assert "12,000" not in f"{found.title} {found.explanation} {found.follow_up}".replace("212,000", "")
    assert "Do not use these numbers" in prompt
    good, _ = finding(Draft(type="contradiction", title="Revenue differs", explanation="It says 212,000, not 200,000.", follow_up="Why?"))
    assert good.title == "Revenue differs"


@pytest.mark.parametrize("check, drafted, expected", [
    ("C08", "red_flag", "missing"),  # the application says nothing, so no quote can disagree
    ("C08", "contradiction", "missing"),
    ("C08", "question", "question"),  # the Writer is not sure, so a person should ask
    ("C08", "no_issue", "no_issue"),
    ("C01", "contradiction", "question"),  # no source disagrees
])
def test_something_left_out_is_reported_as_missing(check, drafted, expected):
    made = claim("The application leaves this out", PROOF[1]).model_copy(update={"check_id": check})
    draft = Draft(type=drafted, check_id=check, title="t", explanation="e", follow_up="f")
    assert choose_type(made, draft, load_rules()) == expected
