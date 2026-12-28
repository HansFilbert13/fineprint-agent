import pytest
from fineprint.verify import quote_in_text
from fineprint.agent.state import Evidence, Source
from fineprint.contract import Citation
from fineprint.verify import label_claim, quote_in_text

PAGE = "Revenue was HK$120\nmillion in 2025.  Total borrowings were 12,000."


@pytest.mark.parametrize(
    "quote",
    [
        "Revenue was HK$120\nmillion",  # exact
        "revenue was HK$120 million",   # capital letter and line break
        "Total borrowings were 12,000",  # ends with a full number
    ],
)
def test_real_quotes_are_found(quote):
    assert quote_in_text(quote, PAGE)


@pytest.mark.parametrize(
    "quote",
    [
        "Revenue was HK$95 million",  # invented number
        "Revenue was HK$12",          # part of 120
        "Total borrowings were 12",   # part of 12,000
        "",                           # empty
        "   ",                        # only spaces
    ],
)
def test_bad_quotes_are_rejected(quote):
    assert not quote_in_text(quote, PAGE)

def ev(origin, supports=True, tier=1):
    citation = Citation(source_id="doc", kind="upload", locator="p.1", quote="x", tier=tier)
    return Evidence(citation=citation, origin=origin, supports=supports)

@pytest.mark.parametrize(
    "evidence, expected",
    [
        ([], "unverifiable"),
        ([ev("borrower")], "single_source"),
        ([ev("borrower"), ev("borrower")], "single_source"),
        ([ev("borrower"), ev("auditor")], "verified"),
        ([ev("borrower"), ev("news", tier=2)], "single_source"),
        ([ev("borrower"), ev("auditor", supports=False)], "contradicted"),
    ],
)
def test_label_claim(evidence, expected):
    assert label_claim(evidence) == expected

def test_an_auditors_report_with_its_title_over_two_lines_is_audited():
    from fineprint.verify import is_audited

    def page(number, text):
        citation = Citation(source_id="ar.pdf", kind="upload", locator=f"p.{number}", quote="")
        return Source(citation=citation, text=text, is_page=True)

    pages = [page(1, "Chairman"), page(2, "INDEPENDENT\nAUDITOR’S REPORT\nIn our opinion, true and fair"), page(3, "Revenue 1,000")]
    assert [is_audited(p, pages) for p in pages] == [False, True, True]
