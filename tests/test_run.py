import json

import pytest
from fakes import FAKE_TOOLS, FakeLLM

from fineprint.agent.ratios import Figures
from fineprint.agent.researcher import FoundClaim, FoundQuote, NextStep, Plan, ToolCall
from fineprint.agent.run import CreditReview, run
from fineprint.agent.skeptic import Review
from fineprint.agent.writer import Draft

READ = NextStep(
    tool_call=ToolCall(tool="get_page", arguments={"doc_id": "loan-application", "page": 1})
)
QUOTE = FoundQuote(
    source=1, quote="Revenue was HK$120 million", origin="borrower", supports=True
)
CLAIM = FoundClaim(text="Revenue was HK$120m", quotes=[QUOTE])


def make_llm():
    return FakeLLM(
        {
            "researcher": [Plan(checks=["Compare revenue"]), READ, NextStep(claims=[CLAIM])],
            "skeptic": [Review(reason="Only the borrower says so", verdict="partly_supports")],
            "accountant": [Figures()],
            "writer": [
                Draft(
                    type="question",
                    check_id="C01",
                    title="Revenue is not confirmed",
                    explanation="Only the borrower gives this figure.",
                    follow_up="Can you send audited accounts?",
                )
            ],
        }
    )


def test_run_returns_the_findings(tmp_path):
    findings = run(
        "Check ABC Ltd",
        lambda claims: {c.claim_id: "confirmed" for c in claims},
        make_llm(),
        FAKE_TOOLS,
        tmp_path,
    )
    assert [f.title for f in findings] == ["Revenue is not confirmed"]


def test_review_waits_until_a_decision_is_made(tmp_path):
    review = CreditReview(make_llm(), FAKE_TOOLS, tmp_path)
    assert [c.claim_id for c in review.start("Check ABC Ltd")] == ["c1"]
    assert [c.claim_id for c in review.decide({})] == ["c1"]
    assert review.decide({"c1": "rejected"}) == []
    assert review.findings == []


def test_every_step_is_in_the_log(tmp_path):
    run(
        "Check ABC Ltd",
        lambda claims: {c.claim_id: "rejected" for c in claims},
        make_llm(),
        FAKE_TOOLS,
        tmp_path,
    )
    log = next(tmp_path.glob("*.jsonl"))
    events = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
    assert [e["event"] for e in events] == [
        "start",
        "llm",  # plan
        "llm",  # read the loan application
        "tool",
        "llm",  # claims
        "llm",  # skeptic
        "llm",  # figures
        "waiting_for_human",
        "decisions",
        "finished",
    ]
    assert events[3]["arguments"] == {"doc_id": "loan-application", "page": 1}
    assert events[8]["decisions"] == {"c1": "rejected"}


def test_errors_are_logged_before_the_run_stops(tmp_path):
    review = CreditReview(FakeLLM({}), FAKE_TOOLS, tmp_path)
    with pytest.raises(AssertionError):
        review.start("Check ABC Ltd")
    assert "llm_error" in review.trace.path.read_text(encoding="utf-8")


def test_researcher_is_given_the_checks_and_real_tool_arguments(tmp_path):
    llm = make_llm()
    CreditReview(llm, FAKE_TOOLS, tmp_path).start("Check ABC Ltd")
    first_prompt = llm.prompts[0][1]
    assert "C05: Pledged assets" in first_prompt
    assert "get_page(doc_id, page)" in first_prompt