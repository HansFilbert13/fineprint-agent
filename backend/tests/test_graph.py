from fakes import FAKE_TOOLS, FakeLLM
from langgraph.types import Command

from fineprint.agent.graph import build_graph
from fineprint.agent.ratios import Figures
from fineprint.agent.researcher import FoundClaim, FoundQuote, NextStep, Plan, ToolCall
from fineprint.agent.skeptic import Review
from fineprint.agent.state import Claim, RunState
from fineprint.agent.writer import Draft

CONFIG = {"configurable": {"thread_id": "test-run"}}


def read(doc_id):
    return NextStep(tool_call=ToolCall(tool="get_page", arguments={"doc_id": doc_id, "page": 1}))


def quote(source, text, origin, supports=True):
    return FoundQuote(source=source, quote=text, origin=origin, supports=supports)


def start():
    """Run the graph with fake replies until it pauses."""
    loan = quote(1, "Revenue was HK$120 million", "borrower")
    report = quote(2, "Audited revenue was HK$95 million", "auditor")
    against = quote(2, "Audited revenue was HK$95 million", "auditor", supports=False)
    claims = [
        FoundClaim(check_id="C01", text="Audited revenue was HK$95m", quotes=[report]),
        FoundClaim(check_id="C01", text="Revenue was HK$120m", quotes=[loan, against]),
    ]
    llm = FakeLLM(
        {
            "researcher": [
                Plan(checks=["Compare revenue"]),
                read("loan-application"),
                read("annual-report"),
                NextStep(claims=claims),
            ],
            "skeptic": [
                Review(reason="Same number", verdict="supports"),
                Review(reason="The auditor says 95", verdict="conflicts"),
            ],
            "accountant": [Figures()],
            "writer": [
                Draft(
                    type="contradiction",
                    check_id="C01",
                    title="Revenue does not match",
                    explanation="The borrower says 120 but the auditor says 95.",
                    follow_up="Why is the revenue different?",
                )
            ],
        }
    )
    app = build_graph(llm, FAKE_TOOLS)
    return app, app.invoke(RunState(request="Check ABC Ltd"), CONFIG)


def shown(result):
    """The claim ids the analyst is being asked about."""
    return [c["claim_id"] for c in result["__interrupt__"][0].value]


def test_pauses_with_the_contradiction_first():
    _, result = start()
    assert shown(result) == ["c2", "c1"]


def test_continues_after_the_analyst_decides():
    app, _ = start()
    result = app.invoke(Command(resume={"c1": "rejected", "c2": "confirmed"}), CONFIG)
    assert "__interrupt__" not in result
    assert {c.claim_id: c.human_decision for c in result["claims"]} == {
        "c1": "rejected",
        "c2": "confirmed",
    }
    assert [f.title for f in result["findings"]] == ["Revenue does not match"]
    assert result["findings"][0].documents_searched == ["loan-application", "annual-report"]


def test_asks_again_until_every_claim_has_a_valid_decision():
    app, _ = start()
    result = app.invoke(Command(resume={"c1": "confirmed", "c2": "maybe"}), CONFIG)
    assert shown(result) == ["c2"]
    result = app.invoke(Command(resume={"c2": "rejected"}), CONFIG)
    assert "__interrupt__" not in result


def test_a_claim_without_a_question_is_kept_unless_it_is_removed():
    def finish(answer):
        app, result = start()
        kept = [c for c in result["__interrupt__"][0].value if c["handling"] != "ask"]
        return [c["claim_id"] for c in kept], app.invoke(Command(resume=answer), CONFIG)

    kept, result = finish({"c2": "confirmed", "c1": "confirmed"})
    assert "__interrupt__" not in result
    for claim in kept:
        _, result = finish({"c2": "confirmed", "c1": "confirmed", claim: "rejected"})
        assert next(c for c in result["claims"] if c.claim_id == claim).human_decision == "rejected"
