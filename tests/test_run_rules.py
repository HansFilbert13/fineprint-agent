from fineprint.tools.finance import run_rules

# The test company, HK$ thousands.
FIGURES = {
    "current_assets": 105000, "current_liabilities": 114314,
    "total_borrowings": 110000, "prior_total_borrowings": 91712,
    "total_equity": 52686, "prior_total_equity": 51100,
    "ebit": 7500, "interest_expense": 5600,
    "operating_cash_flow": -17288,
    "net_profit": 1586, "prior_net_profit": 6012,
    "receivables": 47000, "prior_receivables": 36000,
    "revenue": 184000, "prior_revenue": 200000,
    "gross_profit": 36800, "prior_gross_profit": 42000,
    "inventory": 41000, "prior_inventory": 32000,
    "cash": 1000, "prior_cash": 12000,
    "related_party_exposure": 16000, "total_assets": 185000,
    "total_liabilities": 132314, "depreciation_amortisation": 4000,
    "interest_paid": 5600, "tax_paid": 1188, "largest_customer_percent": 30,
    "debt_service": 109137.5, "borrowings_after_loan": 140000,
}


def run(figures):
    return {(r["rule_id"], r["item"]): r for r in run_rules(figures).data}


def test_test_company_flags():
    flagged = {key for key, r in run(FIGURES).items() if r["status"] == "flagged"}
    assert flagged == {
        ("current_ratio_low", None),
        ("gearing_high", None),
        ("interest_cover_low", None),
        ("cash_conversion_weak", None),
        ("inventory_outpacing_revenue", None),
        ("related_party_exposure_high", None),
        ("significant_change", "cash"),
        ("significant_change", "net_profit"),
        ("significant_change", "receivables"),
        ("significant_change", "inventory"),
        ("significant_change", "total_borrowings"),
        ("dscr_low", None),
        ("debt_to_ebitda_high", None),
        ("ffo_to_debt_low", None),
        ("gross_margin_falling", None),
        ("customer_concentration", None),
    }


def test_missing_figures_are_skipped_not_passed():
    results = run({"cash": 1000, "prior_cash": 12000})
    assert results[("significant_change", "cash")]["status"] == "flagged"
    assert results[("current_ratio_low", None)]["status"] == "skipped"


def test_text_rules_are_left_to_the_model():
    assert run(FIGURES)[("going_concern_doubt", None)]["status"] == "skipped"


def test_negative_equity_is_always_flagged():
    assert run({"total_equity": -5})[("gearing_high", None)]["status"] == "flagged"


def test_loss_with_positive_cash_flow_is_skipped():
    results = run({"operating_cash_flow": 100, "net_profit": -50})
    assert results[("cash_conversion_weak", None)]["status"] == "skipped"


def test_zero_interest_is_skipped():
    results = run({"ebit": 100, "interest_expense": 0})
    assert results[("interest_cover_low", None)]["status"] == "skipped"


def test_from_zero_is_flagged():
    results = run({"cash": 500, "prior_cash": 0})
    assert results[("significant_change", "cash")]["status"] == "flagged"


def test_bad_number_is_refused():
    assert not run_rules({"cash": float("nan")}).ok