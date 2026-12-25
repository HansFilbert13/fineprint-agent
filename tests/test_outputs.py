"""Tests for the case, the memo and the slides. No model and no internet."""
import json
import zipfile

import pytest

from fineprint import config
from fineprint.contract import Citation, Finding

pytest.importorskip("pdfplumber")
pytest.importorskip("langgraph")
docx = pytest.importorskip("docx")
pptx = pytest.importorskip("pptx")

from fineprint.outputs import files  # noqa: E402
from fineprint.outputs.case import (  # noqa: E402
    Case, Claimed, FileRead, HumanReview, KeyFigure, _read_table, check_name, find_key_figures, name_rules,
    shorten, split_result, to_number,
)
from fineprint.outputs.memo import _joined, build_memo  # noqa: E402
from fineprint.outputs.sample import PACKAGE, sample_run  # noqa: E402
from fineprint.outputs.slides import ROWS, build_slides  # noqa: E402
from fineprint.tools.documents import get_page  # noqa: E402
from fineprint.verify import quote_in_text  # noqa: E402


@pytest.fixture(scope="module")
def log(tmp_path_factory):
    """A finished run on the made-up borrower, through the real agent code."""
    return sample_run(tmp_path_factory.mktemp("runs")).trace.path


@pytest.fixture(scope="module")
def sample(log):
    return Case.from_log(log)


def cite(quote="words", source="a.pdf", locator="p.1", **more):
    return Citation(source_id=source, kind=more.pop("kind", "upload"), locator=locator, quote=quote, **more)


def finding(**changes):
    values = dict(
        finding_id="f-c1", type="question", title="A title", explanation="Why", severity="medium",
        status="single_source", follow_up="Please explain", check_id=None, citations=[cite()],
    )
    return Finding(**{**values, **changes})


def memo_text(case, folder):
    d = docx.Document(build_memo(case, folder=folder))
    cells = [c.text for t in d.tables for row in t.rows for c in row.cells]
    return "\n".join([p.text for p in d.paragraphs] + cells)


def slide_texts(case, folder):
    pages = []
    for slide in pptx.Presentation(build_slides(case, folder=folder)).slides:
        words = [s.text_frame.text for s in slide.shapes if s.has_text_frame]
        words += [c.text for s in slide.shapes if s.has_table for r in s.table.rows for c in r.cells]
        pages.append("\n".join(words))
    return pages


# The case, read from the log -------------------------------------------------


def test_every_quote_in_the_case_is_really_on_its_page(sample, monkeypatch):
    monkeypatch.setattr(config, "UPLOAD_DIR", PACKAGE)
    cited = [c for f in sample.findings for c in f.citations] + sample.loan
    cited += [k.citation for k in sample.key_figures] + [k.claimed.citation for k in sample.key_figures if k.claimed]
    assert len(cited) > 40
    for c in cited:
        page = int(c.locator.split()[0].removeprefix("p."))
        assert quote_in_text(c.quote, get_page(c.source_id, page).data), c.quote


def test_the_case_knows_the_borrower_the_loan_and_the_files(sample):
    assert sample.borrower == "Harbourline Demo Trading Holdings Limited"
    assert [c.quote[:36] for c in sample.loan] == ["A term loan of HK$30,000 thousand fo"]
    assert [(f.name, f.pages_read, f.pages) for f in sample.files][1] == ("annual_report.pdf", 6, 6)
    assert sample.removed == ["The announcement warns shareholders to be careful"]
    assert not any("removed by the reviewer" in v for v in sample.not_checked.values())
    assert sample.review.shown == sample.review.kept + 1


def test_key_figures_show_the_accounts_next_to_the_application(sample):
    found = {k.label: k for k in sample.key_figures}
    assert (found["Revenue"].current, found["Revenue"].prior, found["Revenue"].unit) == ("184,000", "200,000", "HK$ thousands")
    assert (found["Revenue"].claimed.text, found["Revenue"].claimed.differs) == ("212,000", True)
    # The accounts print no total in the balance sheet, so this one is added up from two rows.
    assert (found["Total borrowings"].current, found["Total borrowings"].claimed.text) == ("110,000", "78,000")
    assert found["Total equity"].claimed is None


def test_figures_that_two_readings_disagree_on_are_left_out(log, tmp_path):
    changed = log.read_text(encoding="utf-8").replace('"Gross profit 36,800 42,000", "value": 36800', '"Gross profit 36,800 42,000", "value": 42000')
    path = tmp_path / "changed.jsonl"
    path.write_text(changed, encoding="utf-8")
    case = Case.from_log(path)
    assert "Gross profit" not in [k.label for k in case.key_figures]
    assert "different figures" in case.not_checked["Gross profit on page 1"]


def test_the_case_can_be_made_without_the_uploaded_files(log, tmp_path):
    case = Case.from_log(log, folder=tmp_path)
    assert {k.label: k.current for k in case.key_figures}["Revenue"] == "184,000"


def test_numbers_are_the_same_everywhere_and_serious_findings_come_first(sample):
    assert [n for n, _ in sample.numbered(calculated=False)] + [n for n, _ in sample.numbered(calculated=True)] == list(
        range(1, len(sample.findings) + 1)
    )
    top = [f for _, f in sample.most_serious(6)]
    assert {f.severity for f in top} == {"high"} and "dscr_low" in [f.check_id for f in top]
    # The going concern doubt is the same evidence as C04, so page 1 names it once.
    assert "C04" in [f.check_id for f in top] and "going_concern_doubt" not in [f.check_id for f in top]


def test_the_same_question_is_asked_once(sample):
    asked = [question for _, question in sample.questions()]
    assert len(asked) == len(set(asked)) < len(sample.findings)
    assert sorted(n for numbers, _ in sample.questions() for n in numbers) == [n for n, _ in sample.numbered()]


def test_unfinished_and_old_logs(tmp_path):
    path = tmp_path / "run1.jsonl"
    path.write_text(json.dumps({"event": "start", "request": "Check"}))
    with pytest.raises(ValueError, match="no finished run"):
        Case.from_log(path)
    # Logs from before 24 December have no measures, settings or accounts.
    done = {"event": "finished", "time": "2026-12-23T10:00:00Z", "findings": [finding().model_dump(mode="json")]}
    path.write_text(json.dumps({"event": "start", "request": "Check"}) + "\n" + json.dumps(done))
    case = Case.from_log(path, folder=tmp_path)
    assert (case.borrower, len(case.findings), case.key_figures) == ("Borrower name not found", 1, [])


def test_time_the_reviewer_took_is_counted(tmp_path):
    events = [
        {"event": "waiting_for_human", "time": "2026-12-23T10:00:00+00:00", "claims": [
            {"claim_id": "c1", "skeptic_verdict": "conflicts"}, {"claim_id": "c2", "skeptic_verdict": "supports"}]},
        {"event": "decisions", "time": "2026-12-23T10:03:00+00:00", "decisions": {"c1": "confirmed", "c2": "rejected"}},
        {"event": "finished", "time": "2026-12-23T10:04:00+00:00", "findings": [finding().model_dump(mode="json")]},
    ]
    path = tmp_path / "run1.jsonl"
    path.write_text("\n".join(map(json.dumps, events)))
    case = Case.from_log(path, folder=tmp_path)
    assert case.review == HumanReview(shown=2, kept=1, seconds=180) and case.doubted == ["f-c1"]
    text = memo_text(case, tmp_path)
    assert "saw 2 results and kept 1. That took 3 minutes, or about 90 seconds for each result" in text
    assert "second AI check did not fully back" in text


# Reading the accounts ---------------------------------------------------------


def test_no_key_figures_without_documents(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "UPLOAD_DIR", tmp_path)
    assert find_key_figures() == []


@pytest.mark.parametrize("heading, expected", [
    (["", "2025", "2024"], ("9", "8")),
    (["", "2024", "2025"], ("8", "9")),  # the older year can come first
    (["", "31 December 2025", "31 December 2024"], ("9", "8")),
    (["", "This year", "Last year"], None),  # never guess the year
    (["", "2025", "2025"], None),
])
def test_the_year_comes_from_the_heading(heading, expected):
    rows = [heading, ["Revenue", "9", "8"]]
    found = _read_table(rows, [cite(" ".join(filter(None, r))) for r in rows])
    assert [(f.current, f.prior) for f in found] == ([expected] if expected else [])


def test_hong_kong_accounts_with_notes_and_two_languages():
    rows = [["", "Notes", "2025", "2024"], ["", "附註", "HK$’000", "HK$’000"], ["Revenue 收益", "5", "9,100", "8,200"],
            ["年內溢利", "", "(310)", "120"], ["Revenue from others", "", "1", "2"], ["Total assets", "", "[unclear]", "7"]]
    found = _read_table(rows, [cite(" ".join(filter(None, r))) for r in rows])
    assert [(f.label, f.current, f.prior, f.unit) for f in found] == [
        ("Revenue", "9,100", "8,200", "HK$’000"), ("Profit for the year", "(310)", "120", "HK$’000")]


def test_five_year_summary_is_skipped():
    rows = [["", "2025", "2024", "2023"], ["Revenue", "9", "8", "7"]]
    assert _read_table(rows, [cite(" ".join(r).strip()) for r in rows]) == []


# Words and numbers --------------------------------------------------------------


@pytest.mark.parametrize("text, value", [
    ("1,250", 1250), ("(1,250)", -1250), ("-5.5", -5.5), ("HK$ 1,250", 1250), ("–", None), ("28(b)", None),
    ("n/a", None), ("[unclear]", None), ("", None),
])
def test_to_number(text, value):
    assert to_number(text) == value


def test_results_of_the_ratio_step_are_taken_apart(sample):
    assert all(split_result(f.explanation) for _, f in sample.numbered(calculated=True))
    result = split_result("Loss in the latest year: -1586.0 (flagged when < 0), negative. Figures: net profit -1,586. Rest.")
    assert (result.result, result.limit, result.figures, result.note) == ("-1,586 (negative)", "below 0", "net profit -1,586", "Rest.")
    assert split_result("The auditor changed in May.") is None


def test_rules_are_named_and_not_shown_as_ids():
    assert check_name("significant_change (total_equity)") == "Significant year-on-year change: total equity"
    assert name_rules("already covered by gearing_high") == "already covered by “High gearing”"


def test_joined_numbers():
    assert _joined([1, 2, 5, 6, 7, 9]) == "1, 2, 5 to 7, 9"


@pytest.mark.parametrize("text, limit, expected", [
    ("one two three", 9, "one two …"), ("one", 3, "one"), ("銀行貸款", 8, "銀行貸款"), ("銀行貸款", 5, "銀行 …"),
    ("貸款為120,000千港元", 10, "貸款為 …"),  # never 120,0
    ("貸款120,000千港元", 11, "貸款120,000 …"), ("Loans of HK$120,000 due", 14, "Loans of …"),
])
def test_shorten_never_cuts_a_figure(text, limit, expected):
    assert shorten(text, limit) == expected


# The files ----------------------------------------------------------------------


def test_memo_holds_every_finding_quote_and_question(sample, tmp_path):
    text = memo_text(sample, tmp_path)
    for number, f in sample.numbered(calculated=False):
        assert f"{number}. {f.title}" in text and f.explanation in text
    for f in sample.findings:
        assert f.title in text and f.follow_up in text and all(f"“{c.quote}”" in text for c in f.citations)
    for words in ("A term loan of HK$30,000 thousand", "Low interest cover", "below 1.5", "Damodaran", "Quick ratio",
                  "Web search was off", "warns shareholders", "does not recommend whether to lend", "best lending rate"):
        assert words in text


def test_slides_cover_the_case(sample, tmp_path):
    pages = slide_texts(sample, tmp_path)
    assert len(pages) == 7 and all("SAMPLE" in p for p in pages)
    assert "212,000" in pages[2] and "2 figures in the application do not match" in pages[2]
    assert f"Showing {ROWS} of {len(sample.findings)}" in pages[1]


def test_only_the_sample_is_marked_as_a_sample(sample, tmp_path):
    assert "SAMPLE" in memo_text(sample, tmp_path)
    case = Case(borrower="ABC Ltd", run_id="r", findings=[finding()])
    assert "SAMPLE" not in memo_text(case, tmp_path) + "".join(slide_texts(case, tmp_path))
    footer = docx.Document(build_memo(case, folder=tmp_path)).sections[0].footer.paragraphs[0].text
    assert "ABC Ltd" in footer and "SAMPLE" not in footer


def test_an_empty_result_is_never_shown_as_safe(tmp_path):
    case = Case(run_id="r", not_checked={"result": "the reviewer removed every result", "red flag rules": "the model failed"},
                removed=["Revenue differs"])
    text = memo_text(case, tmp_path)
    for words in ("does not mean that the borrower is safe", "The reviewer removed every result", "The model failed", "Revenue differs"):
        assert words in text
    assert "The model failed" in slide_texts(case, tmp_path)[-1]


def test_missing_disclosure_warns_if_pages_were_not_read(tmp_path):
    missing = finding(type="missing", documents_searched=["a.pdf", "b.pdf"])
    files = [FileRead(name="a.pdf", pages=3, pages_read=1, note="No text on page 2, 3")]
    text = memo_text(Case(run_id="r", findings=[missing], files=files), tmp_path)
    for words in ("Documents searched: a.pdf, b.pdf", "may still be disclosed there", "Not read in full: a.pdf", "1 of 3", "No text on page 2, 3"):
        assert words in text


def test_web_pages_show_their_type_and_a_link(tmp_path):
    page = cite("3%", "https://www.demo-trading.com.hk/a?x=1&y=2", "Rates", kind="web", tier=4)
    case = Case(run_id="r", findings=[finding(citations=[page])])
    assert "the borrower's own site" in memo_text(case, tmp_path)
    links = zipfile.ZipFile(tmp_path / "r-memo.docx").read("word/_rels/document.xml.rels").decode()
    assert "https://www.demo-trading.com.hk/a?x=1&amp;y=2" in links


def test_a_scan_is_explained(tmp_path):
    case = Case(run_id="r", findings=[finding(citations=[cite(locator="p.3 (scan)")])])
    assert "read from a picture by a program" in memo_text(case, tmp_path)


def test_a_new_kind_of_result_is_shown_whole(tmp_path):
    strange = finding(finding_id="f-rule-gearing_high", check_id="gearing_high", type="red_flag", explanation="Gearing is odd.")
    case = Case(run_id="r", findings=[strange])
    assert "Gearing is odd." in memo_text(case, tmp_path)
    assert len(slide_texts(case, tmp_path)) > 3


def test_difficult_text_does_not_break_the_files(tmp_path):
    nasty = "銀行貸款 <b>&\x0c\x00\ufffe" + "word " * 60
    figure = KeyFigure(label="Revenue", current="(1)", citation=cite(nasty),
                       claimed=Claimed(text="HK$212 million", citation=cite(), differs=True))
    case = Case(borrower=nasty, run_id="r", key_figures=[figure], passed={"c1": nasty}, measures={nasty: nasty},
                findings=[finding(title=nasty, explanation=nasty, follow_up=nasty)] * 30, not_checked={nasty: nasty})
    assert "銀行貸款 <b>&" in memo_text(case, tmp_path)
    assert f"Showing {ROWS} of 30" in slide_texts(case, tmp_path)[1]


def test_unknown_template_fails(tmp_path):
    for build in (build_memo, build_slides):
        with pytest.raises(ValueError, match="unknown template"):
            build(Case(run_id="r"), "nope", tmp_path)


# The end of a run ---------------------------------------------------------------


def test_a_real_run_ends_with_a_memo_and_slides(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(files, "to_pdf", lambda path: None)
    review = sample_run(tmp_path)
    made = files.save_files(review)
    assert [p.rsplit("-", 1)[1] for p in made] == ["memo.docx", "slides.pptx"]
    assert config.LLM_MODEL in memo_text(Case.from_log(review.trace.path), tmp_path)


def test_a_broken_memo_never_loses_the_run(tmp_path, monkeypatch, capsys):
    def broken(*args, **kwargs):
        raise RuntimeError("no disk space")

    monkeypatch.setattr(files, "make_files", broken)
    (path,) = files.save_files(sample_run(tmp_path))
    assert "Revenue is overstated" in "\n".join(p.text for p in docx.Document(path).paragraphs)
    assert "make_outputs.py --log" in capsys.readouterr().out
