"""Tests for the points from the chat in the memo and the slides. No model and no internet."""
import pytest

pytest.importorskip("pdfplumber")
pytest.importorskip("langgraph")
docx = pytest.importorskip("docx")
pptx = pytest.importorskip("pptx")

from fineprint.contract import Citation  # noqa: E402
from fineprint.outputs.additions import NOT_CHECKED, TITLE, Addition, points_for  # noqa: E402
from fineprint.outputs.case import Case  # noqa: E402
from fineprint.outputs.designs import DESIGNS  # noqa: E402
from fineprint.outputs.memo import build_memo  # noqa: E402
from fineprint.outputs.slides import build_slides  # noqa: E402

LONG = "The report links the new borrowings to a loan that the application does not mention. " * 9
every_design = pytest.mark.parametrize("design", DESIGNS)


def cite(quote="Revenue 184,000 200,000", source="annual_report.pdf", locator="p.3"):
    return Citation(source_id=source, kind="upload", locator=locator, quote=quote)


def point(number=1, text="Ask for the latest accounts.", where="both", citations=()):
    return Addition(number=number, text=text, where=where, citations=list(citations))


def words_in(element):
    return "\n".join("".join(t.text or "" for t in p.iter("{*}t")) for p in element.iter("{*}p"))


def memo_text(folder, design, *points):
    return words_in(docx.Document(build_memo(Case(run_id="r", additions=points), design, folder)).element.body)


def slide_texts(folder, design, *points):
    deck = pptx.Presentation(build_slides(Case(run_id="r", additions=points), design, folder))
    return [words_in(slide._element) for slide in deck.slides]


@every_design
def test_short_and_long_points_are_in_both_files(tmp_path, design):
    points = point(), point(2, LONG.strip(), citations=[cite(), cite("Borrowings 78,000", "loan_application.pdf", "p.1")])
    memo, slides = memo_text(tmp_path, design, *points), "\n".join(slide_texts(tmp_path, design, *points))
    for text in (memo, slides):
        assert TITLE.lower() in text.lower() and "P1" in text and "P2" in text
        assert points[0].text in text and points[1].text in text
        assert "annual_report.pdf, p.3" in text and "loan_application.pdf, p.1" in text
        assert text.count(NOT_CHECKED) == 1  # only for the point without a quote
    assert "“Revenue 184,000 200,000”" in memo and "“Borrowings 78,000”" in memo


@every_design
def test_without_points_there_is_no_section(tmp_path, design):
    assert TITLE.lower() not in memo_text(tmp_path, design).lower()
    assert TITLE.lower() not in "".join(slide_texts(tmp_path, design)).lower()


def test_a_point_is_only_where_it_was_asked_for(tmp_path):
    points = point(1, "For the memo.", "memo"), point(2, "For the slides.", "slides")
    assert [[p.number for p in points_for(kind, points)] for kind in ("memo", "slides")] == [[1], [2]]
    memo, slides = memo_text(tmp_path, "ledger", *points), "".join(slide_texts(tmp_path, "ledger", *points))
    assert "For the memo." in memo and "For the slides." not in memo
    assert "For the slides." in slides and "For the memo." not in slides
    assert TITLE not in memo_text(tmp_path, "ledger", points[1])


@every_design
def test_many_points_go_on_the_next_slide(tmp_path, design):
    points = [point(n, f"{n} {LONG}") for n in range(1, 8)]
    pages = [p for p in slide_texts(tmp_path, design, *points) if TITLE.lower() in p.lower()]
    assert 1 < len(pages) < 8 and all(f"{n} {LONG}".strip() in "".join(pages) for n in range(1, 8))


@every_design
def test_a_point_longer_than_a_slide_is_cut_and_the_slide_says_so(tmp_path, design):
    text = "".join(slide_texts(tmp_path, design, point(text=LONG * 6)))
    assert " …" in text and "The memo has the full text" in text
    assert "is cut here" in "".join(slide_texts(tmp_path, design, point(text=LONG * 6, where="slides")))
    assert (LONG * 6).strip() in memo_text(tmp_path, design, point(text=LONG * 6))


@every_design
def test_difficult_text_does_not_break_the_files(tmp_path, design):
    nasty = "銀行貸款 <b>&\x0c\x00\ufffe" + "銀行" * 300
    points = [point(1, nasty, citations=[cite(nasty[:300], "很長的文件名稱" * 12 + ".pdf")])]
    assert "銀行貸款 <b>&" in memo_text(tmp_path, design, *points)
    assert "銀行貸款 <b>&" in "".join(slide_texts(tmp_path, design, *points))
