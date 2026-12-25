from fakes import FAKE_TOOLS, FakeLLM

from fineprint.agent import researcher
from fineprint.agent.researcher import (
    Answer,
    FoundClaim,
    FoundQuote,
    NextStep,
    Plan,
    ToolCall,
    already_read,
    research,
    run_tool,
)
from fineprint.agent.state import RunState
from fineprint.contract import Citation, SearchHit, Table, success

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
    return [FoundClaim(check_id="C01", text="Revenue was HK$120m", quotes=list(quotes))]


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


def test_every_page_is_given_once_at_the_start():
    result, llm = run(READ_LOAN, NextStep())
    assert result["documents_read"] == ["loan-application", "annual-report"]
    assert len(result["sources"]) == 2  # asking again did not add a copy
    assert "HK$95 million" in llm.prompts[0][1]
    assert "You already have this page. It is Source 1." in llm.prompts[-1][1]


def test_a_large_package_is_not_loaded_at_once(monkeypatch):
    monkeypatch.setattr(researcher, "MAX_PAGES", 1)
    result, llm = run(READ_REPORT, NextStep())
    assert "HK$95 million" not in llm.prompts[0][1]
    assert result["documents_read"] == ["annual-report"]


def test_an_unknown_check_is_ignored():
    claims = claim_with(BORROWER) + claim_with(BORROWER)
    claims[1].check_id = "made_up"
    result, _ = run(NextStep(claims=claims))
    assert [c.check_id for c in result["claims"]] == ["C01", None]


def test_a_search_hit_can_be_quoted_and_does_not_count_as_the_page():
    quote = 'The "Group" has bank loans'  # JSON would change these marks
    hit = SearchHit(doc_id="annual-report", page=1, snippet=quote)
    citation = Citation(source_id="annual-report", kind="upload", locator="p.1", quote=quote)
    tools = {"search_text": lambda query: success([hit], [citation])}
    sources = []
    run_tool(ToolCall(tool="search_text", arguments={"query": "bank loans"}), tools, sources)
    assert sources[0].text == quote
    page = ToolCall(tool="get_page", arguments={"doc_id": "annual-report", "page": 1})
    assert already_read(page, sources) == ""


def test_a_table_is_one_source_and_shows_its_columns():
    table = Table(
        doc_id="annual-report", page=1, table_index=0, rows=[["", "2025", "2024"], ["Cash", "5", "9"]]
    )
    citations = [
        Citation(source_id="annual-report", kind="upload", locator="p.1 table 1", quote=q)
        for q in ("2025 2024", "Cash 5 9")
    ]
    sources = []
    shown = run_tool(
        ToolCall(tool="get_table"), {"get_table": lambda: success(table, citations)}, sources
    )
    assert [s.text for s in sources] == ["2025 2024\nCash 5 9"]
    assert '["Cash", "5", "9"]' in shown
