from fakes import FakeLLM

from fineprint.agent.skeptic import Review, challenge
from fineprint.agent.state import Claim, Evidence, RunState
from fineprint.contract import Citation


def make_claim(claim_id, text, quote):
    citation = Citation(source_id="loan-application", kind="upload", locator="p.1", quote=quote)
    evidence = Evidence(citation=citation, origin="borrower", supports=True)
    return Claim(claim_id=claim_id, text=text, evidence=[evidence], status="single_source")


STATE = RunState(
    request="Check ABC Ltd",
    plan=["SECRET PLAN"],
    claims=[
        make_claim("c1", "Revenue was HK$120m", "Revenue was HK$120 million"),
        make_claim("c2", "No assets are pledged", "Our assets are of high quality"),
    ],
)
REVIEWS = [
    Review(reason="The quote gives the same number", verdict="supports"),
    Review(reason="The quote says nothing about pledges", verdict="does_not_support"),
]


def run():
    llm = FakeLLM({"skeptic": REVIEWS})
    return challenge(STATE, llm)["claims"], llm


def test_each_claim_gets_its_own_verdict_and_note():
    claims, _ = run()
    assert [c.skeptic_verdict for c in claims] == ["supports", "does_not_support"]
    assert claims[1].skeptic_note == "The quote says nothing about pledges"


def test_skeptic_sees_quotes_but_not_the_plan_or_label():
    _, llm = run()
    prompt = llm.prompts[0][1]
    assert "Revenue was HK$120 million" in prompt
    assert "SECRET PLAN" not in prompt
    assert "single_source" not in prompt


def test_doubt_lowers_the_label_but_keeps_the_evidence():
    claims, _ = run()
    assert [c.status for c in claims] == ["single_source", "unverifiable"]
    assert claims[1].evidence == STATE.claims[1].evidence
