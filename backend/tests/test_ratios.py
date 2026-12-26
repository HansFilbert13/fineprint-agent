from fakes import FakeLLM

from fineprint.agent.ratios import Figure, Figures, Part, check_ratios, printed_value
from fineprint.agent.state import RunState, Source
from fineprint.agent.writer import write
from fineprint.contract import Citation

PAGE = """HK$ thousands 2025 2024
Inventory 41,000 32,000
Trade receivables 47,000 36,000
Total assets 88,000 68,000
Trade payables 100,000 24,000
Borrowings 50,000 50,000
Operating profit 7,500 12,000
Interest expense (5,600) (4,800)
Net cash used in operating activities (17,288)"""


def source(doc_id="annual_report.pdf", text=PAGE):
    citation = Citation(source_id=doc_id, kind="upload", locator="p.4", quote=text[:50])
    return Source(citation=citation, text=text)


def figure(name, *parts, source=1):
    return Figure(name=name, parts=[Part(source=source, quote=q, value=v) for q, v in parts])


INVENTORY = ("Inventory 41,000 32,000", 41000)
RECEIVABLES = ("Trade receivables 47,000 36,000", 47000)
PAYABLES = ("Trade payables 100,000 24,000", 100000)
LIABILITIES = figure("current_liabilities", PAYABLES)
# Code cannot tell if these are current, so only the LLM can sort them.
UNKNOWN = [source(text=PAGE.replace("Trade receivables", "Other items"))]
OTHER_ITEMS = ("Other items 47,000 36,000", 47000)
TOTAL_ASSETS = figure("total_assets", ("Total assets 88,000 68,000", 88000))


def run(*figures, sources=None, second=None):
    """Run the step. second is the LLM's answer if it is asked again."""
    state = RunState(request="Check ABC Ltd", sources=sources or [source()])
    answers = [figures] if second is None else [figures, second]
    replies = [Figures(origin="auditor", figures=list(a)) for a in answers]
    return check_ratios(state, FakeLLM({"accountant": replies}))


def test_code_adds_the_parts_and_flags_the_ratio():
    result = run(figure("current_assets", INVENTORY, RECEIVABLES), LIABILITIES, TOTAL_ASSETS)
    claim = result["claims"][0]
    assert claim.rule_id == "current_ratio_low"
    assert "0.88" in claim.text and "current assets 88,000" in claim.text
    assert claim.status == "single_source"
    assert len(claim.evidence) == 3


def test_one_bad_part_drops_the_whole_figure():
    invented = ("Cash 1,000", 1000)
    result = run(figure("current_assets", INVENTORY, invented), LIABILITIES)
    assert result["claims"] == []
    assert result["not_checked"]["current_ratio_low"] == "missing: current_assets"


def test_the_number_must_be_in_the_quote():
    wrong = ("Inventory 41,000 32,000", 99000)
    result = run(figure("current_assets", wrong), LIABILITIES)
    assert "current_ratio_low" in result["not_checked"]


def test_figures_from_another_document_are_dropped():
    loan = source("loan_application.pdf", "Total borrowings: 78,000")
    borrowings = figure("total_borrowings", ("Total borrowings: 78,000", 78000), source=2)
    assets = figure("current_assets", INVENTORY)
    result = run(assets, LIABILITIES, borrowings, sources=[source(), loan])
    assert result["not_checked"]["gearing_high"] == "missing: total_borrowings, total_equity"


def test_brackets_mean_negative_but_expenses_stay_positive():
    assert printed_value(17288, "Net cash used (17,288)") == -17288
    result = run(
        figure("ebit", ("Operating profit 7,500 12,000", 7500)),
        figure("interest_expense", ("Interest expense (5,600) (4,800)", 5600)),
    )
    assert "1.339" in result["claims"][0].text


def test_nothing_read_means_nothing_checked():
    state = RunState(request="Check ABC Ltd")
    result = check_ratios(state, FakeLLM({}))
    assert result["claims"] == []
    assert "red flag rules" in result["not_checked"]


def test_writer_makes_the_finding_without_the_llm():
    claim = run(figure("current_assets", INVENTORY), LIABILITIES)["claims"][0]
    claim.human_decision = "confirmed"
    finding = write(RunState(request="x", claims=[claim]), FakeLLM({}))["findings"][0]
    assert finding.type == "red_flag"
    assert finding.check_id == "current_ratio_low"
    assert finding.title == "Low current ratio"
    assert "0.41" in finding.explanation


def test_a_failed_reply_does_not_stop_the_run():
    class BrokenLLM:
        def ask(self, role, prompt, reply_type):
            raise TimeoutError("Request timed out.")

    result = check_ratios(RunState(request="x", sources=[source()]), BrokenLLM())
    assert "claims" not in result  # the Researcher's claims stay as they were
    assert "timed out" in result["not_checked"]["red flag rules"]


def test_a_missed_row_is_noticed_and_asked_again():
    missed = figure("current_assets", INVENTORY)
    complete = figure("current_assets", INVENTORY, OTHER_ITEMS)
    fixed = run(missed, LIABILITIES, TOTAL_ASSETS, sources=UNKNOWN, second=[complete, LIABILITIES, TOTAL_ASSETS])
    assert "current assets 88,000" in fixed["claims"][0].text

    still_wrong = run(missed, LIABILITIES, TOTAL_ASSETS, sources=UNKNOWN, second=[missed, LIABILITIES, TOTAL_ASSETS])
    assert still_wrong["claims"] == []
    assert "a row is missing or wrong" in still_wrong["not_checked"]["current_ratio_low"]


def test_last_year_cannot_be_a_copy_of_this_year():
    now = figure("inventory", INVENTORY)
    result = run(now, figure("prior_inventory", INVENTORY))
    assert "copy" in result["not_checked"]["significant_change (inventory)"]
    result = run(now, figure("prior_inventory", ("Inventory 41,000 32,000", 32000)))
    assert [c.claim_id for c in result["claims"]] == ["rule-significant_change-inventory"]


def test_two_equal_years_are_allowed_when_both_are_printed():
    row = ("Borrowings 50,000 50,000", 50000)
    result = run(figure("total_borrowings", row), figure("prior_total_borrowings", row))
    assert "total borrowings 50,000" in result["passed"]["significant_change (total_borrowings)"]


def test_periods_of_different_length_are_put_on_12_months():
    from fineprint.agent.ratios import annualise

    values = {"revenue": 75000, "prior_revenue": 40000, "cash": 5000}
    result = annualise(values, 15, 12)
    assert round(result["revenue"]) == 60000
    assert result["prior_revenue"] == 40000 and result["cash"] == 5000
    assert annualise(values, 6, 6) == values


def test_an_unusual_period_must_be_printed_in_a_source():
    from fineprint.agent.ratios import months_printed

    pages = [source(text="For the fifteen\nmonths ended 31 March 2026")]
    assert months_printed(15, pages)
    assert not months_printed(6, pages)


def test_a_quote_without_the_number_is_asked_for_again():
    bad = figure("current_assets", ("Inventory", 41000))
    good = figure("current_assets", INVENTORY, RECEIVABLES)
    result = run(bad, LIABILITIES, TOTAL_ASSETS, second=[good, LIABILITIES, TOTAL_ASSETS])
    assert result["claims"][0].rule_id == "current_ratio_low"


def test_a_dash_is_zero_only_in_a_number_column():
    assert printed_value(0, "Due from related parties - 4,000") == 0
    assert printed_value(0, "Due from related parties 4,000 –") == 0
    assert printed_value(0, "Trade receivables - net 7,000 3,000") is None


def test_the_unit_is_read_from_the_page():
    from fineprint.agent.ratios import find_unit

    assert find_unit([source(text="2026 2025 HK$’000 HK$’000")]) == "HK$'000"
    assert find_unit([source(text="Inventory 41,000")]) == ""


def test_no_figures_gives_one_warning():
    result = run()
    assert list(result["not_checked"]) == ["red flag rules"]
    assert "audited annual report" in result["not_checked"]["red flag rules"]


def test_a_missing_figure_is_asked_for_again():
    """The LLM sometimes leaves out a total that is not printed."""
    second = [figure("current_assets", INVENTORY, RECEIVABLES)]
    result = run(LIABILITIES, TOTAL_ASSETS, second=second)
    assert "current assets 88,000" in result["claims"][0].text
    assert "current_ratio_low" not in result["not_checked"]


def test_the_second_question_names_only_what_is_needed():
    llm = FakeLLM({"accountant": [Figures(origin="auditor", figures=[LIABILITIES]), Figures()]})
    check_ratios(RunState(request="x", sources=[source()]), llm)
    question = llm.prompts[1][1].split("give only these figures: ")[1].split(".")[0].split(", ")
    # The totals are needed too, or a sum could not be checked.
    assert {"current_assets", "non_current_assets", "total_assets"} <= set(question)
    assert "current_liabilities" not in question  # we already have it
    assert "dividends_paid" not in question  # only an extra ratio uses it


def test_a_shorter_second_answer_never_loses_a_good_figure():
    borrowings = figure("total_borrowings", ("Borrowings 50,000 50,000", 50000))
    changed = figure("current_liabilities", ("Borrowings 50,000 50,000", 50000))
    first = [figure("current_assets", INVENTORY, RECEIVABLES), LIABILITIES, TOTAL_ASSETS]
    result = run(*first, second=[borrowings, changed])
    assert "current assets 88,000, current liabilities 100,000" in result["claims"][0].text


def test_a_figure_that_is_really_not_there_is_listed_as_not_checked():
    result = run(LIABILITIES, TOTAL_ASSETS, sources=UNKNOWN, second=[])
    assert result["not_checked"]["current_ratio_low"] == "missing: current_assets"


def test_a_customer_amount_is_enough():
    from fineprint.agent.ratios import missing_figures

    needed = {"largest_customer_percent"}
    assert missing_figures({"largest_customer_revenue": 5.0}, needed) == set()
    assert missing_figures({}, needed) == needed


def test_liabilities_in_brackets_are_not_negative():
    """A five-year summary prints them like this. Read as negative, nothing would add up."""
    page = """HK$ thousands 2024 2025
Total current assets 100,000 120,000
Total non-current assets 30,000 30,000
Total current liabilities 70,000 80,000
Total non-current liabilities 5,000 10,000
Total assets 130,000 150,000
Total liabilities (75,000) (90,000)
Total equity 55,000 60,000"""
    result = run(
        figure("current_assets", ("Total current assets 100,000 120,000", 120000)),
        figure("non_current_assets", ("Total non-current assets 30,000 30,000", 30000)),
        figure("current_liabilities", ("Total current liabilities 70,000 80,000", 80000)),
        figure("non_current_liabilities", ("Total non-current liabilities 5,000 10,000", 10000)),
        figure("total_assets", ("Total assets 130,000 150,000", 150000)),
        figure("total_liabilities", ("Total liabilities (75,000) (90,000)", 90000)),
        figure("total_equity", ("Total equity 55,000 60,000", 60000)),
        sources=[source(text=page)],
    )
    assert "1.5" in result["passed"]["current_ratio_low"]
    assert "accounts_do_not_balance" in result["passed"]
