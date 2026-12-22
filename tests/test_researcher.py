from fakes import FAKE_TOOLS, FakeLLM

from fineprint.agent import researcher
from fineprint.agent.researcher import (
    Answer,
    FoundClaim,
    FoundQuote,
    NextStep,
    Plan,
    ToolCall,
    research,
)
from fineprint.agent.state import RunState

PLAN = Plan(checks=["Compare revenue"])
READ_LOAN = NextStep(
    tool_call=ToolCall(tool="get_page", arguments={"doc_id": "loan-application", "page": 1})
)
READ_REPORT = NextStep(
    tool_call=ToolCall(tool="get_page", arguments={"doc_id": "annual-report", "page": 1})
)
BORROWER = FoundQuote(
    source=1, quote="Revenue was HK$120 million", origin="borrower", supports=True
)
AUDITOR = FoundQuote(
    source=2, quote="Audited revenue was HK$95 million", origin="auditor", supports=False
)


def run(*replies):
    llm = FakeLLM({"researcher": [PLAN, *replies]})
    return research(RunState(request="Check ABC Ltd"), llm, FAKE_TOOLS), llm


def claim_with(*quotes):
    return [FoundClaim(text="Revenue was HK$120m", quotes=list(quotes))]


def test_finds_the_planted_contradiction():
    result, llm = run(READ_LOAN, READ_REPORT, NextStep(claims=claim_with(BORROWER, AUDITOR)))
    claim = result["claims"][0]
    assert claim.status == "contradicted"
    assert [e.citation.source_id for e in claim.evidence] == ["loan-application", "annual-report"]
    assert result["tool_calls"] == 2
    assert "HK$95 million" in llm.prompts[-1][1]  # the LLM was shown the page


def test_invented_quotes_and_sources_are_dropped():
    invented = BORROWER.model_copy(update={"quote": "Revenue was HK$500 million"})
    no_such_source = BORROWER.model_copy(update={"source": 9})
    result, _ = run(READ_LOAN, NextStep(claims=claim_with(invented, no_such_source)))
    assert result["claims"] == []


def test_a_bad_tool_call_does_not_crash_the_run():
    unknown = NextStep(tool_call=ToolCall(tool="hack_bank"))
    bad_arguments = NextStep(tool_call=ToolCall(tool="get_page", arguments={"wrong": 1}))
    result, llm = run(unknown, bad_arguments, NextStep())
    assert result["tool_calls"] == 2
    assert "unknown tool" in llm.prompts[-1][1]


def test_stops_at_the_tool_limit(monkeypatch):
    monkeypatch.setattr(researcher, "MAX_TOOL_CALLS", 2)
    result, _ = run(READ_LOAN, READ_LOAN, Answer(claims=claim_with(BORROWER)))
    assert result["tool_calls"] == 2
    assert result["claims"][0].status == "single_source"

def list_read(sources: list[Source]) -> list[str]:
    """Every document or page that was read, without repeats."""
    return list(dict.fromkeys(s.citation.source_id for s in sources))