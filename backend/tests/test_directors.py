"""A made-up company. In a real run the model said that the directors match, and one did not."""
import pytest

pytest.importorskip("httpx")

from fineprint.agent.directors import compare_directors, use_comparison  # noqa: E402
from fineprint.agent.state import Claim, Evidence, Source  # noqa: E402
from fineprint.contract import Citation  # noqa: E402

FORM = "Business Loan Application\nDirectors\nMs Amy Au, Chairperson\nMr Ben Bao, Executive Director\nDr Carl Cho, Executive Director\n\nSigned by Mr Sam Sze, accountant"
REPORT = "Annual Report\nDirectors\nMs Amy Au, Chairperson\nMr Ben Bao, Executive Director\nBusiness review"


def compare(report=REPORT, form=FORM, **more):
    pages = {"form.pdf": {1: form}, "report.pdf": {1: "Contents", 2: report}, **more}
    sources = [
        Source(citation=Citation(source_id=i, kind="upload", locator=f"p.{n}", quote="x"), text=t, is_page=True)
        for i, texts in pages.items() for n, t in texts.items()
    ]
    return compare_directors(pages, sources)


def test_a_director_who_is_only_in_the_application():
    claim = compare()
    assert (claim.check_id, claim.status) == ("C03", "contradicted")
    assert "Dr Carl Cho" in claim.text and "Sam Sze" not in claim.text
    form, report = [e.citation for e in claim.evidence]
    assert form.quote == "Dr Carl Cho, Executive Director"
    assert (report.locator, report.quote) == ("p.2", "Ms Amy Au, Chairperson\nMr Ben Bao, Executive Director")


@pytest.mark.parametrize("line", ["Dr Carl Cho", "CHO Carl, retired in May", "Carl K. Cho"])
def test_a_name_can_be_written_in_another_way(line):
    assert compare(f"{REPORT}\n{line}") is None


def test_a_name_on_any_page_counts():
    assert compare(**{"news.pdf": {1: "The board appoints Dr Carl Cho as a director."}}) is None


@pytest.mark.parametrize("report", ["Revenue 100", "Ms Amy Au signed the lease."])
def test_nothing_is_said_if_no_file_names_the_directors(report):
    assert compare(report) is None


def test_nothing_is_said_without_an_application():
    assert compare(form="Letter\nDirectors\nDr Carl Cho") is None


def claim_of_the_model(text, status, *quotes):
    evidence = [
        Evidence(citation=Citation(source_id="form.pdf", kind="upload", locator="p.1", quote=q), origin="borrower", supports=True) for q in quotes
    ]
    return Claim(claim_id="c1", check_id="C03", text=text, evidence=evidence, status=status)


def test_the_comparison_replaces_a_match_that_is_wrong():
    wrong = claim_of_the_model("The directors match", "single_source", "Dr Carl Cho, Executive Director")
    other = wrong.model_copy(update={"check_id": "C01"})
    assert [c.claim_id for c in use_comparison([wrong, other], compare())] == ["c1", "compare-directors"]
    assert use_comparison([wrong], None) == [wrong]


def test_a_difference_that_the_model_found_is_not_repeated():
    found = claim_of_the_model("Dr Carl Cho is not in the report", "contradicted")
    assert use_comparison([found], compare()) == [found]
