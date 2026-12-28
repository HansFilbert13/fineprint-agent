import pytest
from fakes import FAKE_TOOLS, FakeLLM

from fineprint import config
from fineprint.agent import researcher
from fineprint.agent.ratios import Figure, Figures, Part, check_ratios
from fineprint.agent.researcher import (
    NO_CLAIMS,
    Answer,
    DocumentCompany,
    FoundClaim,
    FoundQuote,
    NextStep,
    Plan,
    research,
)
from fineprint.agent.state import Claim, Evidence, RunState
from fineprint.agent.uploads import KEY_PAGES_NOTE, pick_pages
from fineprint.agent.writer import Draft, write
from fineprint.contract import Citation, DocumentInfo, SearchHit, failure, success

REVENUE = "Revenue was HK$120 million in 2025."
CLAIM = FoundClaim(
    check_id="C01", text="Revenue was HK$120m",
    quotes=[FoundQuote(source=1, quote="Revenue was HK$120 million", origin="borrower", supports=True)],
)


def run(plan, *replies, tools=FAKE_TOOLS):
    llm = FakeLLM({"researcher": [plan, *replies]})
    return research(RunState(request="Check"), llm, tools), llm


def documents(*infos):
    docs = [DocumentInfo(doc_id=i, name=i, pages=n, kind="pdf") for i, n in infos]
    return lambda: success(docs)


def page(doc_id, page):
    text = f"{doc_id} page {page}"
    return success(text, [Citation(source_id=doc_id, kind="upload", locator=f"p.{page}", quote=text)])


OTHER = FoundClaim(check_id=None, text="It was audited", quotes=[FoundQuote(source=2, quote="Audited", origin="auditor", supports=True)])


def test_an_empty_answer_is_not_accepted_at_once():
    result, llm = run(Plan(checks=["x"]), NextStep(), Answer(claims=[CLAIM, OTHER]))
    assert "You gave no claims. Give all of them now." in llm.prompts[-1][1]
    assert len(result["claims"]) == 2 and result["not_checked"] == {}


def test_if_it_stays_empty_nothing_is_called_fine():
    """One real run did this. Going concern was then listed as looked for and not found."""
    result, llm = run(Plan(checks=["x"]), NextStep(), Answer())
    assert NO_CLAIMS in result["not_checked"]
    figure = Figure(name="revenue", parts=[Part(source=2, quote="Audited revenue was HK$95 million in 2025.", value=95)])
    state = RunState(request="Check", sources=result["sources"], not_checked=result["not_checked"])
    ratios = check_ratios(state, FakeLLM({"accountant": [Figures(figures=[figure])]}))
    assert "read for, none reported" not in ratios["passed"]
    assert "going concern" in ratios["not_checked"]["warning signs in the text"]


def test_a_skipped_statement_is_asked_for_once():
    plan = Plan(checks=["x"], statements=[REVENUE])
    result, llm = run(plan, NextStep(claims=[OTHER]), Answer(claims=[CLAIM]))
    assert "You left out these statements" in llm.prompts[-1][1]
    assert len(result["claims"]) == 2 and result["not_checked"] == {}


def test_a_statement_nobody_checks_is_reported():
    result, _ = run(Plan(checks=["x"], statements=[REVENUE, "Not in any document"]), NextStep(claims=[OTHER]), Answer())
    assert result["not_checked"] == {"statement 1": f'nobody checked this: "{REVENUE}"'}


def company_tools(first, second):
    texts = {"a.pdf": first, "b.pdf": second}
    return {
        "list_documents": documents(("a.pdf", 1), ("b.pdf", 1)),
        "get_page": lambda doc_id, page: success(
            texts[doc_id], [Citation(source_id=doc_id, kind="upload", locator="p.1", quote=texts[doc_id])]
        ),
    }


@pytest.mark.parametrize(
    "second, different",
    [("Sunrise Foods Limited", True), ("ABC Trading Holdings Ltd", False), ("ABC Trading (Hong Kong) Limited", False)],
)
def test_two_borrowers_in_one_folder_are_noticed(second, different):
    first = "ABC Trading Limited"
    named = [DocumentCompany(doc_id="a.pdf", company=first), DocumentCompany(doc_id="b.pdf", company=second)]
    result, _ = run(Plan(checks=["x"], companies=named), NextStep(), tools=company_tools(first, second))
    assert [c.rule_id for c in result["claims"]] == (["different_companies"] if different else [])


def test_unreadable_files_are_reported(tmp_path, monkeypatch):
    (tmp_path / "photo.jpg").write_text("x")
    (tmp_path / ".hidden").write_text("x")
    monkeypatch.setattr(config, "UPLOAD_DIR", tmp_path)
    tools = {
        "list_documents": documents(("locked.pdf", 0), ("scan.pdf", 1)),
        "get_page": lambda doc_id, page: failure(f"page 1 of '{doc_id}' has no readable text. It may be a scan"),
    }
    result, _ = run(Plan(checks=["x"]), NextStep(), tools=tools)
    assert set(result["not_checked"]) == {"file photo.jpg", "file locked.pdf", "file scan.pdf", NO_CLAIMS}


def test_nothing_uploaded_stops_before_the_model():
    llm = FakeLLM({})
    with pytest.raises(ValueError, match="no documents"):
        research(RunState(request="Check"), llm, {"list_documents": documents(), "get_page": page})
    assert llm.prompts == []


def test_a_long_report_is_cut_to_its_key_pages(monkeypatch):
    monkeypatch.setattr(researcher, "MAX_PAGES", 6)
    where = {"statement of financial position": 88, "going concern": 80, "pledged": 140}

    def search_text(query, doc_id=None, max_hits=10):
        return success([SearchHit(doc_id=doc_id, page=where[query], snippet="x")] if query in where else [])

    tools = {
        "list_documents": documents(("loan.pdf", 1), ("report.pdf", 200)), "get_page": page, "search_text": search_text,
    }
    assert pick_pages(tools, tools["list_documents"]().data, 6) == {"loan.pdf": [1], "report.pdf": [80, 88, 89, 140]}
    result, llm = run(Plan(checks=["x"]), NextStep(), tools=tools)
    # Here the model does not answer the first reading, so the key phrases are all there is. More in test_reader.py.
    prompt = next(text for role, text in llm.prompts if role == "researcher")
    assert KEY_PAGES_NOTE in prompt and "report.pdf page 88" in prompt
    assert "did not answer for page 1 to 79, 81 to 87" in result["not_checked"]["pages of report.pdf"]


def evidence(kind, tier, origin, supports):
    citation = Citation(source_id="s", kind=kind, locator="p.1", quote="Revenue fell", tier=tier)
    return Evidence(citation=citation, origin=origin, supports=supports)


def written(*items):
    claim = Claim(claim_id="c1", text="Revenue fell", evidence=list(items), status="contradicted", human_decision="confirmed")
    draft = Draft(type="contradiction", title="t", explanation="e", follow_up="f")
    return write(RunState(request="x", claims=[claim]), FakeLLM({"writer": [draft]}))["findings"][0].type


def test_news_does_not_overrule_audited_accounts():
    audited = evidence("upload", 1, "auditor", True)
    assert written(audited, evidence("web", 2, "news", False)) == "question"
    assert written(audited, evidence("web", 1, "hkma.gov.hk", False)) == "contradiction"


def test_removing_every_result_is_not_a_clean_borrower():
    claim = Claim(claim_id="c1", text="x", human_decision="rejected")
    result = write(RunState(request="x", claims=[claim]), FakeLLM({}))
    assert "does not mean the borrower is fine" in result["not_checked"]["result"]
