"""Every page of a long package must be read, and a note must be true to its page."""
import re

import pytest

from fineprint.agent import researcher
from fineprint.agent.observe import Observer
from fineprint.agent.reader import GROUP_PAGES, Note, Notes, read_all
from fineprint.agent.researcher import Plan, research, spans
from fineprint.agent.state import RunState
from fineprint.agent.trace import Trace, trace_tools
from fineprint.contract import Citation, DocumentInfo, failure, success

SAID = "The money from new shares was still unused."
TRUTH = "All the net proceeds were fully utilised."
STATEMENT = "Consolidated statement of financial position\n" + "\n".join(f"Row {n} {n},100 {n},200" for n in range(1, 9))


def package(pages=100, **special):
    """An application of one page, and a report. special: p12="the text of page 12"."""
    texts = {("loan.pdf", 1): f"Loan application\n{SAID}"}
    texts |= {("report.pdf", n): special.get(f"p{n}", f"Ordinary text of page {n}.") for n in range(1, pages + 1)}
    files = [DocumentInfo(doc_id=i, name=i, pages=n, kind="pdf") for i, n in (("loan.pdf", 1), ("report.pdf", pages))]

    def get_page(doc_id, page):
        text = texts[doc_id, page]
        if not text:
            return failure(f"page {page} of '{doc_id}' has no readable text. It may be a scan")
        return success(text, [Citation(source_id=doc_id, kind="upload", locator=f"p.{page}", quote=text[:200])])

    return {"list_documents": lambda: success(files), "get_page": get_page, "search_text": lambda **_: success([])}


class Model:
    """Notes what each test wants. Every other role gets an empty reply."""

    def __init__(self, notes=(), broken=lambda pages, times: False):
        self.notes, self.broken = notes, broken
        self.read, self.asked, self.prompts = [], {}, []

    def ask(self, role, prompt, reply_type):
        self.prompts.append((role, prompt))
        if role != "reader":
            return Plan(checks=["x"]) if reply_type is Plan else reply_type()
        pages = [int(n) for n in re.findall(r"\[report\.pdf page (\d+)\]", prompt)]
        self.asked[pages[0]] = self.asked.get(pages[0], 0) + 1
        if self.broken(pages, self.asked[pages[0]]):
            raise ConnectionError("busy")
        self.read += pages
        return Notes(notes=[note for note in self.notes if note.page in pages])


def run(tools, model):
    result = research(RunState(request="Check"), model, tools)
    prompt = next(text for role, text in model.prompts if role == "researcher")
    return result, prompt, [s.citation.locator for s in result["sources"] if s.citation.source_id == "report.pdf"]


def test_every_page_is_read_once_next_to_the_application():
    model = Model()
    run(package(100), model)
    assert sorted(model.read) == list(range(1, 101))
    asked = [text for role, text in model.prompts if role == "reader"]
    assert len(asked) == -(-100 // GROUP_PAGES) and all(SAID in text for text in asked)


def test_a_fact_on_one_page_reaches_the_researcher():
    """The old search for key phrases missed such a page in a real report of 129 pages."""
    note = Note(page=12, quote="proceeds were fully utilised", kind="disagrees", why="The money was spent")
    result, prompt, given = run(package(p12=TRUTH), Model([note]))
    assert "p.12" in given and TRUTH in prompt and "report.pdf page 12 (disagrees)" in prompt
    assert not any(key.startswith("pages of") for key in result["not_checked"])


def test_a_made_up_quote_is_thrown_away():
    made_up = Note(page=12, quote="proceeds were stolen", kind="disagrees", why="x")
    other_group = Note(page=90, quote=TRUTH, kind="disagrees", why="x")
    tools = package(p12=TRUTH)

    class Liar(Model):
        def ask(self, role, prompt, reply_type):
            super().ask(role, prompt, reply_type)
            return Notes(notes=[made_up, other_group])

    assert read_all(tools, tools["list_documents"]().data, Liar(), "").notes == []


def test_a_group_that_fails_is_asked_again():
    model = Model(broken=lambda pages, times: pages[0] == 16 and times == 1)
    result, _, _ = run(package(100), model)
    assert model.asked[16] == 2 and sorted(model.read) == list(range(1, 101))
    assert not any(key.startswith("pages of") for key in result["not_checked"])


def test_pages_that_nobody_read_are_named():
    model = Model(broken=lambda pages, times: pages[0] == 16)
    result, _, _ = run(package(100), model)
    assert "page 16 to 30" in result["not_checked"]["pages of report.pdf"]


def test_the_statements_and_the_audit_opinion_are_always_given():
    many = [Note(page=n, quote=f"text of page {n}", kind="red_flag", why="x") for n in range(1, 80)]
    opinion = "Independent Auditor's Report\nIn our opinion the accounts are true and fair."
    only_named = "Notes to the financial statements\n" + STATEMENT
    _, _, given = run(package(p85=opinion, p88=STATEMENT, p95=only_named), Model(many))
    assert {"p.85", "p.88"} <= set(given) and "p.95" not in given and len(given) == 39  # and the application


def test_the_strongest_notes_come_first():
    weak = [Note(page=n, quote=f"text of page {n}", kind="other", why="x") for n in range(1, 61)]
    strong = Note(page=99, quote="text of page 99", kind="disagrees", why="x")
    _, prompt, given = run(package(), Model([*weak, strong]))
    assert "p.99" in given and prompt.index("page 99 (disagrees)") < prompt.index("page 1 (other)")


def test_the_log_holds_only_the_pages_that_were_given(tmp_path):
    """The memo counts the logged pages, so one more would shift every source number."""
    trace = Trace(tmp_path / "run.jsonl", Observer("run", None, None))
    logged = []
    trace.listener = lambda event, details: logged.append(details.get("tool"))
    result = research(RunState(request="Check"), Model(), trace_tools(package(p88=STATEMENT), trace))
    assert logged.count("get_page") == len(result["sources"]) and "search_text" not in logged


def test_a_page_without_text_is_reported_wherever_it_is():
    result, _, _ = run(package(p70=""), Model())
    assert "no text on page 70" in result["not_checked"]["file report.pdf"]


def test_a_short_package_is_read_as_before(monkeypatch):
    monkeypatch.setattr(researcher, "read_all", lambda *_: pytest.fail("not needed"))
    _, prompt, given = run(package(29), Model())
    assert len(given) == 29 and "Every page of every uploaded document is below." in prompt


@pytest.mark.parametrize("numbers, words", [([12], "12"), ([1, 2], "1, 2"), ([16, 17, 18, 3], "3, 16 to 18")])
def test_page_numbers_are_short(numbers, words):
    assert spans(numbers) == words
