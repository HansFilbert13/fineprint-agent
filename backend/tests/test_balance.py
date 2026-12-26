"""Code sorts the rows of a balance sheet, and only when the total proves it."""
import pytest

from fineprint.agent.balance import sort_rows
from fineprint.agent.ratios import check_ratios
from fineprint.agent.state import RunState
from fineprint.agent.ratios import Figures
from fineprint.contract import Citation
from fineprint.agent.state import Source
from fakes import FakeLLM
from test_ratios import figure

PAGE = """Consolidated Statement of Financial Position at 31 December
HK$ thousands 2025 2024
Property, plant and equipment 80,000 82,000
Inventory 41,000 32,000
Trade receivables 47,000 36,000
Amount due from a related company 16,000 6,000
Cash and cash equivalents 1,000 12,000
Total assets 185,000 168,000
Trade payables 22,000 24,000
Tax payable 314 1,188
Borrowings due within one year 92,000 55,712
Borrowings due after one year 18,000 36,000
Total liabilities 132,314 116,900"""
ASSETS = "Total assets 185,000 168,000"


def totals(result):
    return tuple(sum(value for _, value in rows) for rows in result)


def test_the_rows_are_sorted_and_add_up():
    assert totals(sort_rows(PAGE, ASSETS, 185000)) == (105000, 80000)
    assert totals(sort_rows(PAGE, ASSETS, 168000)) == (86000, 82000)  # last year's column
    assert totals(sort_rows(PAGE, "Total liabilities 132,314 116,900", 132314)) == (114314, 18000)


def test_note_numbers_headings_and_dashes_are_understood():
    page = "Non-current assets\nGoodwill 12 500 –\nCurrent assets\nInventories 14 (a) 1,000 900\nBank overdraft – 5\nCash (20) 95\nTotal assets 1,480 1,000"
    assert totals(sort_rows(page, "Total assets 1,480 1,000", 1480)) == (980, 500)


def test_a_chinese_balance_sheet():
    page = "物業、廠房及設備 80,000 82,000\n存貨 41,000 32,000\n現金及現金等價物 1,000 12,000\n資產總值 122,000 126,000"
    assert totals(sort_rows(page, "資產總值 122,000 126,000", 122000)) == (42000, 80000)


@pytest.mark.parametrize("old, new", [
    ("Trade receivables", "Other items"),  # a name that does not say
    ("Trade receivables", "Properties held for sale"),
    ("Trade receivables 47,000", "Trade receivables 46,000"),  # does not add up
    ("Trade receivables 47,000 36,000", "Trade receivables 47,000"),  # a column is missing
    ("Cash and cash equivalents", "Long-term cash deposits"),  # says both
    ("Inventory 41,000 32,000\n", ""),  # a row could not be read
])
def test_nothing_is_guessed(old, new):
    assert old in PAGE
    assert sort_rows(PAGE.replace(old, new), ASSETS, 185000) is None


def test_the_mistakes_of_a_real_run_are_repaired():
    """26 Dec: cash was put under non-current assets, and the inventory quote had the wrong page."""
    page = Source(citation=Citation(source_id="annual_report.pdf", kind="upload", locator="p.4", quote="x"), text=PAGE)
    other = Source(citation=Citation(source_id="annual_report.pdf", kind="upload", locator="p.6", quote="x"), text="Notes")
    given = [
        figure("total_assets", (ASSETS, 185000)),
        figure("total_liabilities", ("Total liabilities 132,314 116,900", 132314)),
        figure("current_assets", ("Inventory 41,000 32,000", 41000), source=2),
        figure("non_current_assets", ("Property, plant and equipment 80,000 82,000", 80000), ("Cash and cash equivalents 1,000 12,000", 1000)),
        figure("non_current_liabilities", ("Borrowings due after one year 18,000 36,000", 18000)),
    ]
    llm = FakeLLM({"accountant": [Figures(origin="auditor", figures=given), Figures()]})
    result = check_ratios(RunState(request="x", sources=[page, other]), llm)
    (claim,) = [c for c in result["claims"] if c.rule_id == "current_ratio_low"]
    assert "0.919" in claim.text and "current assets 105,000, current liabilities 114,314" in claim.text
    assert len(claim.evidence) == 7  # every row that was added up can be checked
