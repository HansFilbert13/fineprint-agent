from fakes import FakeLLM

from fineprint.agent.state import Claim, Evidence, RunState
from fineprint.agent.writer import Draft, write
from fineprint.contract import Citation


def make_claim(claim_id="c1", status="single_source", decision="confirmed"):
    citation = Citation(
        source_id="annual-report", kind="upload", locator="p.6", quote="Property of 55,000 is charged"
    )
    return Claim(
        claim_id=claim_id,
        text="Property is pledged to a bank",
        evidence=[Evidence(citation=citation, origin="auditor", supports=True)],
        status=status,
        human_decision=decision,
    )


def draft(**changes):
    values = {
        "type": "red_flag",
        "check_id": "assets_pledged",
        "title": "Property is pledged",
        "explanation": "Property of 55000 is charged to a bank.",
        "follow_up": "Which bank holds the charge?",
    }
    return Draft(**(values | changes))


def run(claims, *drafts):
    state = RunState(request="Check ABC Ltd", claims=claims, documents_read=["annual-report"])
    return write(state, FakeLLM({"writer": drafts}))["findings"]


def test_code_fills_in_status_severity_and_citations():
    claim = make_claim()
    finding = run([claim], draft())[0]
    assert finding.type == "red_flag"
    assert finding.severity == "medium"  # from red_flags.yaml
    assert finding.status == "single_source"
    assert finding.citations == [claim.evidence[0].citation]
    assert finding.documents_searched == ["annual-report"]


def test_rejected_and_undecided_claims_are_left_out():
    # No drafts are prepared, so asking the LLM here would fail the test.
    assert run([make_claim(decision="rejected"), make_claim(decision=None)]) == []


def test_no_issue_makes_no_finding():
    assert run([make_claim()], draft(type="no_issue")) == []


def test_llm_cannot_hide_a_contradiction():
    finding = run([make_claim(status="contradicted")], draft(type="no_issue"))[0]
    assert finding.type == "contradiction"


def test_llm_cannot_invent_a_contradiction_or_a_rule():
    claims = [make_claim("c1"), make_claim("c2")]
    findings = run(claims, draft(type="contradiction"), draft(check_id="made_up_rule"))
    assert [f.type for f in findings] == ["question", "question"]
    assert findings[1].check_id is None


def test_text_with_an_invented_number_is_replaced():
    finding = run([make_claim()], draft(title="Property of 99,000", explanation="Property of 99,000 is charged."))[0]
    assert "99,000" not in finding.title + finding.explanation
    assert finding.title == "Property is pledged to a bank"


def test_only_the_sentence_with_an_invented_number_is_dropped():
    """A real run lost a good title and explanation because of one difference that the model had worked out."""
    finding = run([make_claim()], draft(explanation="Property of 55,000 is charged. That is 25,000 more than stated."))[0]
    assert (finding.title, finding.explanation) == ("Property is pledged", "Property of 55,000 is charged.")
    assert finding.follow_up == "Which bank holds the charge?"


def test_a_question_may_ask_about_the_coming_year():
    claim = make_claim().model_copy(update={"text": "Property is pledged in 2025"})
    assert "2026" in run([claim], draft(follow_up="What will change in 2026?"))[0].follow_up
    assert "2029" not in run([claim], draft(follow_up="What will change in 2029?"))[0].follow_up
    assert "2026" not in run([claim], draft(explanation="It is charged in 2026."))[0].explanation


def test_a_finding_never_says_that_there_is_no_issue():
    claim = make_claim().model_copy(update={"check_id": "assets_pledged"})
    words = {"title": "Consistent with the note", "explanation": "There is no disagreement to flag."}
    finding = run([claim], draft(type="no_issue", **words))[0]
    assert (finding.title, finding.explanation) == ("Assets pledged as security", "Property is pledged to a bank")


def test_a_doubted_claim_does_not_pass():
    claim = make_claim().model_copy(update={"skeptic_verdict": "partly_supports"})
    result = write(RunState(request="Check ABC Ltd", claims=[claim]), FakeLLM({"writer": [draft(type="no_issue")]}))
    assert result["passed"] == {} and claim.text in result["not_checked"]["doubted statement 1"]


def test_high_severity_comes_first():
    claims = [make_claim("c1"), make_claim("c2")]
    findings = run(claims, draft(), draft(check_id="going_concern_doubt"))
    assert [f.severity for f in findings] == ["high", "medium"]


def test_check_severity_is_used():
    claim = make_claim(status="contradicted")
    finding = run([claim], draft(type="contradiction", check_id="C05"))[0]
    assert finding.severity == "high"  # from CHECK_SEVERITY


def test_a_confirmed_red_flag_cannot_be_dropped():
    claim = make_claim()
    claim.check_id = "assets_pledged"
    finding = run([claim], draft(type="no_issue", check_id=None))[0]
    assert finding.type == "red_flag" and finding.check_id == "assets_pledged"


def test_a_claim_without_an_issue_is_still_listed():
    state = RunState(request="Check ABC Ltd", claims=[make_claim()])
    result = write(state, FakeLLM({"writer": [draft(type="no_issue")]}))
    assert result["passed"] == {"c1": "Property is pledged to a bank"}


def test_a_contradicted_red_flag_stays_a_red_flag():
    claim = make_claim(status="contradicted").model_copy(update={"check_id": "assets_pledged"})
    finding = run([claim], draft(type="contradiction"))[0]
    assert finding.type == "red_flag"


def test_red_flag_the_writer_calls_no_issue_becomes_a_question():
    claim = make_claim(status="contradicted").model_copy(update={"check_id": "audit_opinion_modified"})
    finding = run([claim], draft(type="no_issue"))[0]
    assert finding.type == "question"


def test_removed_claims_are_listed():
    state = RunState(request="Check ABC Ltd", claims=[make_claim(decision="rejected")])
    result = write(state, FakeLLM({}))
    assert result["not_checked"]["c1"].startswith("removed by the reviewer")
