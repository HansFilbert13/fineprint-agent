"""The ratios beside the review: one row each, and a colour only with a reason."""
from fineprint.agent.panel import BASED_ON, LIMITED, MEANING, ratio_panel
from fineprint.tools.finance import MEASURES, load_rules, run_rules

RULES = load_rules()


def panel(**values):
    return {r.name: r for r in ratio_panel(run_rules(values).data, values, RULES)}


def test_a_limit_gives_a_colour_and_its_source():
    found = panel(current_assets=105, current_liabilities=114)["Current ratio"]
    assert (found.value, found.colour, found.verdict) == ("0.92", "red", "Below the limit")
    assert found.based_on == "1.0 or more (HKSA 570, an audit standard)"
    fine = panel(current_assets=2, current_liabilities=1, prior_current_assets=3, prior_current_liabilities=2)["Current ratio"]
    assert (fine.colour, fine.verdict, fine.before) == ("green", "Within the limit", "1.50")


def test_two_rules_about_one_ratio_are_one_row_with_the_worse_result():
    cover = panel(ebit=5, interest_expense=10)["Interest cover"]
    assert cover.colour == "red" and cover.based_on.startswith("1.0 or more (IMF")
    assert panel(ebit=13, interest_expense=10)["Interest cover"].based_on.startswith("1.5 or more")
    assert panel(ebit=20, interest_expense=10)["Interest cover"].colour == "green"
    assert panel(largest_customer_percent=60)["Largest customer"].based_on.startswith("less than 50%")
    assert panel(largest_customer_percent=30)["Largest customer"].based_on.startswith("less than 10%")


def test_a_ratio_past_its_limit_is_never_green_because_another_rule_says_it():
    found = panel(total_borrowings=60, total_equity=40, borrowings_after_loan=90)
    assert found["Gearing"].colour == found["Gearing with the new loan"].colour == "red"


def test_results_without_a_number():
    assert panel(total_borrowings=60, total_equity=-10)["Gearing"].value == "Negative equity"
    assert panel(operating_cash_flow=-5, net_profit=10)["Cash from profit"].value == "-0.50"
    assert "Debt service cover" not in panel(ebit=1)  # not calculated, so it is under "Not checked"


def test_without_a_limit_only_a_clear_change_has_a_colour():
    now = {"receivables": 47, "revenue": 184}
    days = "Customer days"
    worse = panel(**now, prior_receivables=36, prior_revenue=200)[days]
    assert (worse.value, worse.before, worse.colour, worse.verdict) == ("93 days", "66 days", "red", "Worse than last year")
    assert panel(**now, prior_receivables=60, prior_revenue=184)[days].colour == "green"
    small = panel(**now, prior_receivables=46, prior_revenue=184)[days]
    assert small.colour is None and not small.based_on and small.meaning
    assert panel(**now)[days].colour is None


def test_a_change_that_can_mean_either_has_no_colour():
    found = panel(operating_cash_flow=-17, capital_expenditure=2, prior_operating_cash_flow=20, prior_capital_expenditure=2)
    assert found["Cash flow after investing"].colour is None


def test_every_ratio_has_a_description():
    assert {name.split(" (")[0] for name in MEASURES} == set(MEANING)
    assert {i for ids, *_ in LIMITED for i in ids} == set(BASED_ON) <= set(RULES)


def test_names_are_short_enough_for_a_tile():
    assert max(len(name) for name in [row[1] for row in LIMITED] + [row[0] for row in MEANING.values()]) <= 25
