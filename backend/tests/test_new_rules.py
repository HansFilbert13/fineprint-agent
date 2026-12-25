import pytest

from fineprint.tools.finance import key_measures, run_rules


def result(rule_id, **figures):
    return next(r for r in run_rules(figures).data if r["rule_id"] == rule_id)


@pytest.mark.parametrize(
    "rule_id, over, not_over",
    [
        ("dscr_low", dict(ebit=80, depreciation_amortisation=20, debt_service=100),
         dict(ebit=95, depreciation_amortisation=20, debt_service=100)),
        ("interest_not_covered", dict(ebit=9, interest_expense=10), dict(ebit=10, interest_expense=10)),
        ("debt_to_ebitda_high", dict(total_borrowings=501, ebit=80, depreciation_amortisation=20),
         dict(total_borrowings=500, ebit=80, depreciation_amortisation=20)),
        ("ffo_to_debt_low",
         dict(ebit=20, depreciation_amortisation=5, interest_paid=10, tax_paid=4, total_borrowings=100),
         dict(ebit=20, depreciation_amortisation=5, interest_paid=10, tax_paid=3, total_borrowings=100)),
        ("loss_latest_year", dict(net_profit=-1), dict(net_profit=0)),
        ("gross_margin_falling", dict(gross_profit=29, revenue=100, prior_gross_profit=30, prior_revenue=100),
         dict(gross_profit=30, revenue=100, prior_gross_profit=30, prior_revenue=100)),
        ("accounts_do_not_balance", dict(total_assets=103, total_liabilities=60, total_equity=40),
         dict(total_assets=102, total_liabilities=60, total_equity=40)),
        ("customer_concentration", dict(largest_customer_percent=10), dict(largest_customer_percent=9.9)),
        ("customer_dependence", dict(largest_customer_percent=50), dict(largest_customer_percent=49)),
        ("gearing_after_loan_high", dict(borrowings_after_loan=101, total_equity=100),
         dict(borrowings_after_loan=100, total_equity=100)),
    ],
)
def test_the_limit_of_each_new_rule(rule_id, over, not_over):
    assert result(rule_id, **over)["status"] == "flagged"
    assert result(rule_id, **not_over)["status"] == "not_flagged"


def test_negative_earnings_do_not_make_debt_look_low():
    r = result("debt_to_ebitda_high", total_borrowings=100, ebit=-30, depreciation_amortisation=10)
    assert r["status"] == "flagged" and "not positive" in r["reason"]


def test_the_same_problem_is_not_flagged_twice():
    r = result("interest_cover_low", ebit=5, interest_expense=10)
    assert r["status"] == "skipped" and "interest_not_covered" in r["reason"]
    assert result("interest_cover_low", ebit=12, interest_expense=10)["status"] == "flagged"


def test_zero_is_explained_in_plain_words():
    r = result("interest_cover_low", ebit=100, interest_expense=0)
    assert r["reason"] == "cannot be worked out because this is zero: interest expense"


def test_extra_ratios_are_shown_with_last_year():
    shown = key_measures({
        "receivables": 47000, "revenue": 184000, "prior_receivables": 36000, "prior_revenue": 200000,
    })
    assert shown == {"Days customers take to pay": "93 days, last year 66 days"}


def test_a_payout_share_of_a_loss_is_not_shown():
    assert key_measures({"dividends_paid": 10, "net_profit": -5}) == {}
