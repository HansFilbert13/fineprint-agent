"""The main agent knows the work of every other agent, and only says what that work or a page proves."""
import pytest
from fakes import FakeLLM
from test_assistant import DONE, PAGE

from fineprint.agent.assistant import NOT_PROVEN, Choice, assist
from fineprint.agent.notes import review_notes
from fineprint.agent.state import Claim, Evidence, Ratio
from fineprint.contract import Citation, Finding

QUOTE = Citation(source_id="ar.pdf", kind="upload", locator="p.1", quote="Revenue was HK$95 million")
CLAIMS = [
    Claim(claim_id="c1", check_id="C01", text="Revenue was 120, not 95", evidence=[Evidence(citation=QUOTE, origin="auditor", supports=False)],
          status="contradicted", skeptic_verdict="partly_supports", skeptic_note="The year is missing", severity="high", handling="ask"),
    Claim(claim_id="c2", text="Pledged cash is 14,940", status="single_source", severity="medium", handling="unsure", unproven=["14,940"]),
    Claim(claim_id="rule-gearing_high", rule_id="gearing_high", text="High gearing: 0.676", status="single_source", severity="medium", handling="kept"),
]
FINDING = Finding(finding_id="f-c1", type="contradiction", title="Revenue differs", explanation="It is lower.", severity="high",
                  status="contradicted", citations=[QUOTE], follow_up="Why?")


def notes(**changed):
    given = {
        "claims": CLAIMS, "decisions": {"c1": "confirmed", "c2": "rejected"}, "findings": [FINDING],
        "ratios": [Ratio(name="Gearing", value="67.6%", before="64.2%", meaning="Debt.", verdict="Above the limit", based_on="50% or less")],
        "measures": {}, "passed": {"cash_conversion_weak": "Cash is fine"}, "not_checked": {"web sources": "it was off", "c2": "removed"},
        "ignored": {"old.xls": "too old"}, "log": ["Read part 1", "Read part 2", "Challenged claim 1", "Challenged claim 2", "Searched the web for “x”"], "tokens": 1200,
    }
    return review_notes(**given | changed)


def test_the_work_of_every_agent_is_in_the_notes():
    text = "\n".join(note.text for note in notes())
    for part in (
        "The Researcher reads the files", "Revenue was 120", "says the quotes prove only a part: The year is missing", "The reviewer kept it",
        "The reviewer removed it", "do not print: 14,940", "Finding 1 in the report", "Question for the borrower: Why?", "last year 64.2%",
        "50% or less", "The limit comes from:", "Cash is fine", "Web sources: it was off", "old.xls: too old",
        "Read parts (2 times)", "Challenged claims (2 times)", "Searched the web", "1,200", "1 high severity",
    ):
        assert part in text, part


def test_a_question_that_waits_says_so_and_without_a_review_only_the_method_is_known():
    waiting = "\n".join(n.text for n in notes(findings=[], decisions={}))
    assert waiting.count("has not answered yet") == 1
    empty = review_notes([], {}, [], [], {}, {}, {}, {}, [])
    assert [n.title for n in empty] == ["How a review works"]


def answer(*choices, message="Why?"):
    llm = FakeLLM({"assistant": list(choices)})
    return assist(message, llm, DONE, [], [PAGE], notes()), llm


def number(title):
    return next(n for n, note in enumerate(notes(), 1) if note.title == title)


def test_an_answer_can_rest_on_a_note_and_shows_its_quotes():
    said, llm = answer(Choice(kind="facts", text="The Skeptic doubted it.", notes=[number("Finding 1")]))
    assert said.based_on == ["Finding 1"] and said.citations == [QUOTE]
    assert "The year is missing" in llm.prompts[0][1]
    ratio, _ = answer(Choice(kind="facts", text="Gearing is 67.6%, and the limit is 50%.", notes=[number("Gearing")]))
    assert ratio.based_on == ["Gearing"]


@pytest.mark.parametrize("wrong", [
    Choice(kind="facts", text="Gearing is 81%.", notes=[4]), Choice(kind="facts", text="It is fine.", notes=[999]),
])
def test_an_answer_that_no_note_proves_is_not_shown(wrong):
    said, llm = answer(wrong, wrong)
    assert said.text == NOT_PROVEN and not said.based_on and len(llm.prompts) == 2
