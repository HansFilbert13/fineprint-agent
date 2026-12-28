"""Tests for the case, the memo and the slides. No model and no internet."""
import json
import re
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
from fineprint.outputs import photos  # noqa: E402
from fineprint.outputs.designs import DEFAULT_DESIGN, DESIGNS  # noqa: E402
from fineprint.outputs.designs.common import gap_title, in_money, loan_line, together, unit_size  # noqa: E402
from fineprint.outputs.memo import build_memo  # noqa: E402
from fineprint.outputs.memo_kit import joined  # noqa: E402
from fineprint.outputs.sample import PACKAGE, sample_run  # noqa: E402
from fineprint.outputs.slides import build_slides  # noqa: E402
from fineprint.outputs.story import Story, last_sentence, place, signed, split_marked  # noqa: E402
from fineprint.outputs.widths import count_lines, fit_size, text_width  # noqa: E402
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


def words_in(element):
    """The text of every paragraph, also in tables inside tables."""
    lines = []
    for paragraph in element.iter():
        if paragraph.tag.endswith("}p"):
            lines.append("".join(t.text or "" for t in paragraph.iter() if t.tag.endswith("}t")))
    return "\n".join(lines)


def memo_text(case, folder, design=DEFAULT_DESIGN):
    d = docx.Document(build_memo(case, design, folder))
    section = d.sections[0]
    parts = [d.element.body, section.header._element, section.footer._element]
    if section.different_first_page_header_footer:
        parts += [section.first_page_header._element, section.first_page_footer._element]
    return "\n".join(map(words_in, parts))


def slide_texts(case, folder, design=DEFAULT_DESIGN):
    return [words_in(slide._element) for slide in pptx.Presentation(build_slides(case, design, folder)).slides]


every_design = pytest.mark.parametrize("design", DESIGNS)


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


def test_the_files_say_who_looked_at_a_finding(sample, tmp_path):
    """The memo and the slides must never say that a person checked what was kept without asking."""
    said = {f.finding_id: sample.checked(f) for f in sample.findings}
    assert said["f-rule-dscr_low"] == "Kept automatically"
    assert sorted(set(said.values())) == ["Checked by the reviewer", "Kept automatically", "Not fully confirmed"]
    review = sample.review
    assert review.automatic + review.unsure + review.kept == sum(1 for _ in sample.findings) + 1  # one had no issue
    text = memo_text(sample, tmp_path)
    assert "Not fully confirmed" in text and "It was kept without asking the reviewer" in text
    assert f"{review.automatic + review.unsure} were kept without asking" in text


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
    assert joined([1, 2, 5, 6, 7, 9]) == "1, 2, 5 to 7, 9"


@pytest.mark.parametrize("text, limit, expected", [
    ("one two three", 9, "one two …"), ("one", 3, "one"), ("銀行貸款", 8, "銀行貸款"), ("銀行貸款", 5, "銀行 …"),
    ("貸款為120,000千港元", 10, "貸款為 …"),  # never 120,0
    ("貸款120,000千港元", 11, "貸款120,000 …"), ("Loans of HK$120,000 due", 14, "Loans of …"),
])
def test_shorten_never_cuts_a_figure(text, limit, expected):
    assert shorten(text, limit) == expected


# The files ----------------------------------------------------------------------


@every_design
def test_memo_holds_every_finding_quote_and_question(sample, tmp_path, design):
    text = memo_text(sample, tmp_path, design)
    before = text.split("How each finding was checked")[0]
    for number, f in sample.numbered(calculated=False):
        # The number is before the title, or in a badge next to it. The table of checks at the end has both, so it does not count.
        assert re.search(rf"^{number}\b\.?\s*{re.escape(f.title)}", before, re.M) or design == "front-page"
        assert f.title in text and f.explanation in text
    for f in sample.findings:
        assert f.title in text and f.follow_up in text and all(f"“{c.quote}”" in text for c in f.citations)
    for figure in sample.key_figures:
        assert figure.label in text and figure.current in text and figure.prior in text
    for words in ("erm loan of HK$30,000 thousand", "Low interest cover", "below 1.5", "Damodaran", "Quick ratio",
                  "eb search was off", "warns shareholders", "does not recommend whether to lend", "best lending rate",
                  "Sources disagree", "second AI check did not fully back", "Signature", "1 of 1"):
        assert words in text


@every_design
def test_slides_cover_the_case(sample, tmp_path, design):
    pages = slide_texts(sample, tmp_path, design)
    assert len(pages) == 8 and all("SAMPLE" in p for p in pages)
    assert "ot recommend whether to lend" in pages[0]
    assert "212,000" in pages[1] and "184,000" in pages[1]
    assert "“Total borrowings 110,000”" in pages[2].replace("“Total borrowings \n", "")
    assert "Weak debt service cover" in pages[3] and "0.105" in pages[3] + pages[4]
    assert f"Showing 6 of {len(sample.findings)}" in pages[4]
    assert all(f.label in pages[5] and f.current in pages[5] for f in sample.key_figures)
    assert sample.findings[0].follow_up in pages[6]
    assert "Web search was off" in pages[7]


@every_design
def test_every_slide_has_a_real_title_and_nothing_is_off_the_slide(sample, tmp_path, design):
    deck = pptx.Presentation(build_slides(sample, design, tmp_path))
    for slide in deck.slides:
        assert slide.shapes.title.text_frame.text.strip()
        for shape in slide.shapes:
            for paragraph in shape.text_frame.paragraphs if shape.has_text_frame else ():
                if paragraph.runs:  # a box may be wider than the slide, the words in it may not
                    font = paragraph.runs[0].font
                    wide = min(shape.width / 914400, text_width(paragraph.text, font.size.pt, font.name, bool(font.bold)))
                    assert shape.left >= 0 and shape.left / 914400 + wide < 13.34, paragraph.text


@every_design
def test_only_the_sample_is_marked_as_a_sample(sample, tmp_path, design):
    assert "SAMPLE" in memo_text(sample, tmp_path, design)
    case = Case(borrower="ABC Ltd", run_id="r", findings=[finding()])
    assert "SAMPLE" not in memo_text(case, tmp_path, design) + "".join(slide_texts(case, tmp_path, design))
    footer = docx.Document(build_memo(case, design, tmp_path)).sections[0].footer.paragraphs[0].text
    assert "ABC Ltd" in footer and "Confidential. AI-assisted, with human review" in footer


@every_design
def test_an_empty_result_is_never_shown_as_safe(tmp_path, design):
    case = Case(run_id="r", not_checked={"result": "the reviewer removed every result", "red flag rules": "the model failed"},
                removed=["Revenue differs"])
    text = memo_text(case, tmp_path, design)
    for words in ("does not mean that the borrower is safe", "The reviewer removed every result", "The model failed", "Revenue differs"):
        assert words in text
    pages = slide_texts(case, tmp_path, design)
    assert "The model failed" in pages[-1] and "No issue was confirmed" in "".join(pages)


@every_design
def test_missing_disclosure_warns_if_pages_were_not_read(tmp_path, design):
    missing = finding(type="missing", documents_searched=["a.pdf", "b.pdf"])
    files = [FileRead(name="a.pdf", pages=3, pages_read=1, note="No text on page 2, 3")]
    text = memo_text(Case(run_id="r", findings=[missing], files=files), tmp_path, design)
    for words in ("Documents searched: a.pdf, b.pdf", "may still be disclosed there", "Not read in full: a.pdf", "1 of 3", "No text on page 2, 3"):
        assert words in text


@every_design
@pytest.mark.parametrize("findings", [[], [finding(citations=[])], [finding()]])
def test_word_can_open_the_memo(tmp_path, design, findings):
    """LibreOffice forgives a table without rows or a cell that ends with a table. Word does not."""
    case = Case(run_id="r", findings=findings, key_figures=[KeyFigure(label="Cash", current="1", citation=cite())])
    d = docx.Document(build_memo(case, design, tmp_path))
    section = d.sections[0]
    for part in (d.element.body, section.header._element, section.first_page_header._element):
        assert all(t.findall("{*}tr") for t in part.iter("{*}tbl"))
        assert all(c[-1].tag.endswith("}p") for c in part.iter("{*}tc"))


def test_web_pages_show_their_type_and_a_link(tmp_path):
    page = cite("3%", "https://www.demo-trading.com.hk/a?x=1&y=2", "Rates", kind="web", tier=4)
    case = Case(run_id="r", findings=[finding(citations=[page])])
    assert "the borrower's own site" in memo_text(case, tmp_path)
    links = zipfile.ZipFile(tmp_path / f"r-{DEFAULT_DESIGN}-memo.docx").read("word/_rels/document.xml.rels").decode()
    assert "https://www.demo-trading.com.hk/a?x=1&amp;y=2" in links


def test_a_scan_is_explained(tmp_path):
    case = Case(run_id="r", findings=[finding(citations=[cite(locator="p.3 (scan)")])])
    assert "read from a picture by a program" in memo_text(case, tmp_path)


@every_design
def test_a_new_kind_of_result_is_shown_whole(tmp_path, design):
    strange = finding(finding_id="f-rule-gearing_high", check_id="gearing_high", type="red_flag", explanation="Gearing is odd.")
    case = Case(run_id="r", findings=[strange])
    assert "Gearing is odd." in memo_text(case, tmp_path, design)
    assert len(slide_texts(case, tmp_path, design)) > 3


NASTY = "銀行貸款 <b>&\x0c\x00\ufffe" + "word " * 60


@every_design
def test_difficult_text_does_not_break_the_files(tmp_path, design):
    figures = [
        KeyFigure(label="Revenue", current="(1)", citation=cite(NASTY), claimed=Claimed(text="HK$212 million", citation=cite(), differs=True)),
        KeyFigure(label="Cash", current="1,234,567,890", prior="–", citation=cite(), claimed=Claimed(text="0", citation=cite(), differs=True)),
        KeyFigure(label="Total assets", current="0", prior="(5)", citation=cite(), claimed=Claimed(text="(9)", citation=cite(), differs=True)),
    ]
    contradiction = finding(title=NASTY, explanation=NASTY, follow_up=NASTY, type="contradiction", severity="high",
                            citations=[cite("銀行貸款 " * 60, "很長的文件名稱" * 12 + ".pdf"), cite("b"), cite("c", "c.pdf"), cite("d", "d.pdf")])
    case = Case(borrower=NASTY, run_id="r", key_figures=figures, passed={"c1": NASTY}, measures={NASTY: NASTY}, loan=[cite("貸款三千萬港元")],
                findings=[contradiction] * 45, not_checked={NASTY: NASTY} | {f"check {n}": NASTY for n in range(20)})
    text = memo_text(case, tmp_path, design)
    assert "銀行貸款 <b>&" in text and all(f"“{q}”" in text for q in "bcd")
    pages = slide_texts(case, tmp_path, design)
    assert any("Showing 6 of 45" in p for p in pages)
    shown = int(pages[-1].split("Showing ")[1].split(" of 21")[0])  # what did not fit is counted, never dropped in silence
    assert 0 < shown < 21


@pytest.mark.parametrize("build", [build_memo, build_slides])
def test_unknown_design_fails(tmp_path, build):
    with pytest.raises(ValueError, match="unknown design"):
        build(Case(run_id="r"), "nope", tmp_path)


def test_the_website_offers_the_same_designs():
    folder = config.ROOT.parent / "frontend"
    listed = (folder / "src" / "lib" / "designs.ts").read_text(encoding="utf-8")
    assert re.findall(r"id: '([\w-]+)', name: '([^']+)'", listed) == list(DESIGNS.items())
    assert f"DEFAULT_DESIGN = '{DEFAULT_DESIGN}'" in listed
    for design in DESIGNS:
        assert (folder / "public" / "designs" / f"{design}.png").is_file()
        for file in (f"{design}-memo.docx", f"{design}-slides.pptx"):  # for the saved example
            assert (folder / "public" / "sample" / file).is_file()
    groups = re.split(r"title: '", listed)[1:]
    assert [len(re.findall(r"id: '", group)) for group in groups] == [6, 6, 6]


# What the designs show ----------------------------------------------------------


def test_the_headline_is_worked_out_from_the_figures(sample):
    story = Story(sample)
    assert story.headline() == "Revenue is 15% higher in the application than in the accounts, and borrowings are 29% lower"
    assert story.trend_title() == "Profit fell 74% while borrowings rose 20%"
    assert story.warnings_title() == "16 warning signs in the accounts, 1 of them high severity"
    assert story.figure_places() == "annual_report.pdf, p.3 and p.4"


def figure(label, current, prior="", claimed=None):
    said = Claimed(text=claimed, citation=cite(), differs=True) if claimed else None
    return KeyFigure(label=label, current=current, prior=prior, citation=cite(), claimed=said)


@pytest.mark.parametrize("figures, expected", [
    ([figure("Cash", "100", claimed="150")], "Cash is 50% higher in the application than in the accounts"),
    ([figure("Cash", "100", claimed="HK$2 million")], "Cash in the application does not match the accounts"),
    ([figure("Profit for the year", "(100)", claimed="150")], "Profit for the year in the application does not match the accounts"),
    ([figure(n, "100", claimed="150") for n in ("Revenue", "Cash", "Total assets")], "3 figures in the application do not match the accounts"),
    ([], "1 finding, none of high severity"),
])
def test_a_percentage_is_only_given_if_it_means_something(figures, expected):
    assert Story(Case(run_id="r", key_figures=figures, findings=[finding()])).headline() == expected


def test_a_change_after_a_loss_has_no_percentage():
    story = Story(Case(run_id="r", key_figures=[figure("Profit for the year", "50", "(20)"), figure("Total borrowings", "9", "8")]))
    assert story.trend_title() == "Key figures from the accounts"
    story = Story(Case(run_id="r", key_figures=[figure("Profit for the year", "(50)", "20"), figure("Total borrowings", "9", "8")]))
    assert story.trend_title() == "The latest year shows a loss, and borrowings rose 13%"
    assert (signed(0.075), signed(-0.074), signed(None)) == ("+8%", "−7%", "")


def test_only_ratios_that_fit_on_one_scale_are_drawn(sample):
    drawn = Story(sample).shown_gauges()
    assert [(g.title, signed(g.past)) for g in drawn][:1] == [("Weak debt service cover", "−91%")] and len(drawn) == 7
    assert "Weak cash conversion" not in [g.title for g in drawn]  # -10.9 against 1.0


@pytest.fixture(scope="module")
def reviewed(tmp_path_factory):
    """The same run, but the reviewer removed some of the claims."""
    from fineprint.agent.run import CreditReview

    def run(*removed):
        decide = CreditReview.decide
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(CreditReview, "decide", lambda self, answers: decide(
                self, {c: "rejected" if c in removed else a for c, a in answers.items()}))
            return Case.from_log(sample_run(tmp_path_factory.mktemp("reviewed")).trace.path)
    return run


def test_no_headline_brings_back_what_the_reviewer_removed(reviewed, tmp_path):
    case = reviewed("c1", "c2")
    story = Story(case)
    assert not story.mismatches and "15%" not in story.headline()
    assert "removed the finding about revenue and total borrowings" in story.red_note
    for design in DESIGNS:
        texts = slide_texts(case, tmp_path, design)
        assert not any("figures do not match" in t.lower() or "15% higher" in t for t in texts)
        text = memo_text(case, tmp_path, design)
        assert "15% higher" not in text and "212,000" in text  # still in the table of figures


def test_a_difference_that_was_kept_stays_in_the_headline(reviewed):
    assert [m.label for m in Story(reviewed("c1")).mismatches] == ["Total borrowings"]
    assert len(Story(reviewed("c3", "c6")).mismatches) == 2  # other claims say nothing about these figures


def test_redline_says_how_many_findings_did_not_fit_on_page_1(sample, tmp_path):
    more = "more to read first on the next pages"
    assert more not in memo_text(sample, tmp_path, "redline")
    long = finding(citations=[cite("Some words that go on for quite a while. " * 9)])
    text = memo_text(Case(run_id="r", findings=[long] * 6), tmp_path, "redline")
    assert re.search(rf"[1-5] findings? {more}", text)


def test_a_short_table_of_checks_stays_on_one_page(sample, tmp_path):
    d = docx.Document(build_memo(sample, "swiss-grid", tmp_path))
    checks = next(t for t in d.tables if [c.text for c in t.rows[0].cells][-2:] == ["Evidence", "Check"])
    assert all(p.paragraph_format.keep_with_next for row in checks.rows[:-1] for c in row.cells for p in c.paragraphs)
    text = memo_text(sample, tmp_path, "swiss-grid")
    assert all(f.title.split(":")[0] in text for f in sample.findings)


@pytest.mark.parametrize("quote, explanation, marked", [
    ("Our auditors issued a clean audit report on the FY2025 financial statements", "", "clean audit report"),
    ("Revenue 184,000 200,000", "The application gives 212,000. The audited accounts show 184,000.", "184,000"),
    ("None of the Group's assets are pledged or charged to any lender.", "", "None of the Group's assets are pledged"),
    ("Property of HK$55,000 thousand is charged to a bank as security", "HK$55,000 thousand is charged.", "charged to a bank"),
    ("Mr Demo Lee, Executive Director", "The application lists Mr Demo Lee.", "Mr Demo Lee"),
    ("In 2025 nothing happened", "In 2025 there was a loss.", ""),  # a year alone says nothing
])
def test_the_words_to_mark_are_chosen_by_a_rule(quote, explanation, marked):
    before, middle, after = split_marked(quote, finding(title="", explanation=explanation))
    assert middle == marked and before + middle + after == quote


@every_design
def test_ordinary_figures_stay_on_page_1(sample, tmp_path, design):
    assert "On the next page" not in memo_text(sample, tmp_path, design)


def test_figures_that_are_too_long_for_page_1_get_their_own_table(tmp_path):
    long = Case(run_id="r", key_figures=[figure("Revenue", "1,234,567,890", "998,000,100", "2,100,000,000")])
    text = memo_text(long, tmp_path)
    assert "On the next page" in text and "998,000,100" in text


def test_a_long_file_name_keeps_its_ending_and_page():
    long = cite(source="annual_report_2025_final_signed_version.pdf", locator="p.112 table 1")
    assert place(long, 30).startswith("annual_report_") and place(long, 30).endswith("n.pdf, p.112") and len(place(long, 30)) == 30
    assert place(cite()) == "a.pdf, p.1"


def test_the_last_sentence_is_the_comment():
    assert last_sentence("It says 212,000. The accounts show 184,000.") == "The accounts show 184,000."
    assert last_sentence("Mr. Lee left") == "Mr. Lee left"


def test_text_is_made_smaller_until_it_fits():
    assert count_lines("one two three", 10, 12) == 1 < count_lines("one two three", 0.3, 12)
    assert count_lines("銀行貸款" * 20, 1, 12) > 10
    assert fit_size("short", 5, 1, 30) == 30 > fit_size("a much longer line of words " * 4, 5, 1, 30)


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


# Shared by the designs from Split Brief to Glass House --------------------------


@pytest.mark.parametrize("value, unit, expected", [
    (28_000, "HK$ thousands", "HK$28 million"), (28_500, "HK$'000", "HK$28.5 million"), (1_200, "HK$ million", "HK$1.2 billion"),
    (900, "HK$'000", "HK$900,000"), (5_000, "RMB'000", "RMB 5 million"), (28_000, "", "28,000"), (28_000, "千港元", "28,000"),
])
def test_money_is_written_in_words_only_if_the_unit_is_known(value, unit, expected):
    assert in_money(value, unit) == expected


def test_large_titles_only_say_what_the_case_holds(sample):
    story = Story(sample)
    assert loan_line(story) == ("The borrower asks for HK$30 million.", "Its papers do not agree.")
    assert gap_title(story) == "HK$28 million of claimed revenue is not in the accounts"
    empty = Story(Case(run_id="r"))
    assert loan_line(empty) == ("", "No issue was confirmed.")
    two = Story(Case(run_id="r", loan=[cite("A loan of HK$5,000,000 or HK$6,000,000")], findings=[finding()]))
    assert loan_line(two)[0] == "The borrower asks for a loan."  # which of the two is not known


def test_squares_stand_for_a_round_amount():
    assert [unit_size(top, 110) for top in (212_000, 90, 0)] == [2000, 1, 0]
    assert all(top / unit_size(top, 22) <= 22 for top in (1, 23, 999, 212_000, 7_654_321))


def test_one_word_is_not_left_alone_on_the_second_line():
    name = "Harbourline Demo Trading Holdings Limited"
    wide = text_width(name.rpartition(" ")[0], 30, "Arial") + 0.05
    assert together(name, wide, 30, "Arial") == "Harbourline Demo Trading Holdings\u00a0Limited"
    assert together(name, 20, 30, "Arial") == name


def test_a_photo_is_cut_to_size_and_shaded():
    from io import BytesIO

    from PIL import Image

    plain = Image.open(BytesIO(photos.photo("harbour-dusk-1", 16, 9)))
    dark = Image.open(BytesIO(photos.photo("harbour-dusk-1", 16, 9, shades=(("down", "000000", ((0, 1), (1, 1))),))))
    assert abs(plain.width / plain.height - 16 / 9) < 0.01 and plain.width <= photos.WIDEST
    assert max(high for _, high in dark.getextrema()) < 8 < max(high for _, high in plain.getextrema())


def test_a_pair_shows_the_total_and_not_a_part_of_it():
    quotes = ["Total borrowings: 78", "Due within one year 92 55", "Total borrowings 110"]
    citations = [cite(quotes[0], "form.pdf"), *(cite(q, "accounts.pdf") for q in quotes[1:])]
    known = KeyFigure(
        label="Total borrowings", current="110", citation=citations[2],
        claimed=Claimed(text="78", citation=citations[0], differs=True),
    )
    case = Case(run_id="r", findings=[finding(type="contradiction", citations=citations)], key_figures=[known])
    assert Story(case).pairs[0].other.quote == "Total borrowings 110"
    # Without the figure, the first quote of the other document is shown, as before.
    assert Story(case.model_copy(update={"key_figures": []})).pairs[0].other.quote == quotes[1]


def test_unrelated_findings_do_not_share_a_question():
    same = "Please explain this point and send supporting documents."
    case = Case(run_id="r", findings=[
        finding(finding_id="f-c1", check_id="C02", follow_up=same),
        finding(finding_id="f-c2", check_id="adverse_subsequent_event", follow_up=same),
        finding(finding_id="f-c3", check_id="significant_change", follow_up="Why?"),
        finding(finding_id="f-c4", check_id="significant_change", follow_up="Why?"),
    ])
    assert case.questions() == [([1], same), ([2], same), ([3, 4], "Why?")]


def test_a_finding_without_words_of_the_writer_gets_a_short_title(log, tmp_path):
    long = "The borrower states total borrowings of 78,000, but the accounts show 110,000."

    def change(event):
        for f in event.get("findings", []):
            if f["check_id"] == "C02":
                f |= {"title": long, "explanation": "See the quotes for this finding."}

    case = Case.from_log(changed(log, tmp_path, change))
    found = next(f for f in case.findings if f.check_id == "C02")
    assert found.title == "Borrowings: loan application vs balance sheet vs notes" and found.explanation == long


def test_a_doubted_statement_is_not_listed_as_checked(log, tmp_path):
    def change(event):
        if event["event"] == "waiting_for_human":
            next(c for c in event["claims"] if c["text"] == "Ms Demo Chan is the chairperson")["skeptic_verdict"] = "partly_supports"

    text = "Ms Demo Chan is the chairperson"
    assert text in Case.from_log(log).passed.values()
    case = Case.from_log(changed(log, tmp_path, change))
    assert text not in case.passed.values()
    assert any(text in reason for reason in case.not_checked.values())


def changed(log, folder, change):
    """A copy of a log with some events changed."""
    events = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
    for event in events:
        change(event)
    path = folder / "changed.jsonl"
    path.write_text("\n".join(json.dumps(e) for e in events), encoding="utf-8")
    return path
