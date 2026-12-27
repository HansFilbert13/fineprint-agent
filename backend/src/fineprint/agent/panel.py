"""The ratios beside the review: each one with its result, a colour if we can judge it, and why. AREA 4.

A ratio gets a colour only if a source gives a limit, or if it clearly moved since last year.
"Clearly" is the same change that the red flag rule uses, so there is no limit of our own here.
"""
from __future__ import annotations

import re

from fineprint.agent.state import Ratio
from fineprint.contract import Rule
from fineprint.tools.finance import calculate, measured

# (rules from the most to the least serious, name, how to show it, what it means)
LIMITED = (
    (("current_ratio_low",), "Current ratio", "{:.2f}", "Short-term assets against what is due within a year."),
    (("gearing_high",), "Gearing", "{:.1%}", "How much of the business is paid for with borrowings."),
    (("gearing_after_loan_high",), "Gearing with the new loan", "{:.1%}", "The same, after the loan is added."),
    (("interest_not_covered", "interest_cover_low"), "Interest cover", "{:.2f}", "How many times operating profit pays the interest."),
    (("dscr_low",), "Debt service cover", "{:.2f}", "Yearly earnings against all debt payments due, with the new loan."),
    (("debt_to_ebitda_high",), "Debt to earnings", "{:.1f}", "Borrowings in years of earnings before interest, tax and depreciation."),
    (("ffo_to_debt_low",), "Cash earnings to debt", "{:.1%}", "Cash earnings after interest and tax, as a share of borrowings."),
    (("cash_conversion_weak",), "Cash from profit", "{:.2f}", "How much of the profit arrived as cash."),
    (("customer_dependence", "customer_concentration"), "Largest customer", "{:.0%}", "Share of revenue from one customer."),
    (("related_party_exposure_high",), "Due from related parties", "{:.1%}", "Share of total assets, with guarantees given for them."),
)

# The sources in red_flags.yaml, short enough for a narrow panel.
BASED_ON = {
    "current_ratio_low": "HKSA 570, an audit standard",
    "gearing_high": "S&P rating guide",
    "gearing_after_loan_high": "S&P rating guide",
    "interest_not_covered": "IMF report on Hong Kong, 2026",
    "interest_cover_low": "Damodaran's rating table, US companies",
    "dscr_low": "US Small Business Administration, a US loan guide",
    "debt_to_ebitda_high": "S&P rating guide",
    "ffo_to_debt_low": "S&P rating guide",
    "cash_conversion_weak": "Piotroski, a study from 2000",
    "customer_dependence": "HKMA guideline CR-G-8",
    "customer_concentration": "HKFRS 8, a disclosure level",
    "related_party_exposure_high": "HKEX rule 13.16, a disclosure level",
}

# The ratios without a limit, by their name in MEASURES:
# (a short name, what it means, 1 if more is better, -1 if less is better, 0 if it can be either).
MEANING = {
    "Quick ratio": ("Quick ratio", "Can it pay what is due within a year without selling inventory?", 1),
    "Cash / borrowings due within a year": ("Cash for debt due soon", "Cash for each dollar of borrowings due within a year.", 1),
    "Share of borrowings due within a year": (
        "Debt due within a year", "Share of all borrowings. The more is due soon, the more depends on lenders renewing.", -1),
    "Days customers take to pay": ("Customer days", "Days customers take to pay. Longer means that cash comes in later.", -1),
    "Days inventory is held": ("Inventory days", "Days goods are held. Longer means that they sell more slowly.", -1),
    "Days taken to pay suppliers": (
        "Supplier days", "Days taken to pay suppliers. Longer saves cash, but it can also mean trouble paying.", 0),
    "Net profit margin": ("Net profit margin", "Profit left from each dollar of sales.", 1),
    "Operating cash flow after buying property and equipment": (
        "Cash flow after investing", "Operating cash flow after buying property and equipment. Below zero can also mean that it is growing.", 0),
    "Dividends paid / net profit": ("Dividend share", "Share of the profit paid out to the owners.", 0),
    "Equity without goodwill and other intangible assets": (
        "Tangible equity", "What the owners would have without goodwill and other assets that are hard to sell.", 0),
    "Altman Z-score for emerging markets": (
        "Altman Z-score", "A score for the risk of failure. Lower is riskier: 4.15 matches a B rating, 3.20 CCC+, 0 default.", 0),
}


def ratio_panel(results: list[dict], values: dict[str, float], rules: dict[str, Rule]) -> list[Ratio]:
    """Every ratio that could be calculated, once each. results: the answer of run_rules."""
    found = {r["rule_id"]: r for r in results if not r["item"]}
    limited = [_against_limit(found, values, rules, *row) for row in LIMITED]
    change = float(re.sub(r"[^\d.]", "", rules["significant_change"].threshold or "0"))
    return [r for r in limited if r] + [_against_last_year(*row, change) for row in measured(values)]


def _against_limit(
    found: dict[str, dict], values: dict[str, float], rules: dict[str, Rule], ids: tuple[str, ...], name: str, style: str, meaning: str
) -> Ratio | None:
    flagged = [i for i in ids if _is_flagged(found[i])]
    fine = [i for i in ids if found[i]["status"] == "not_flagged"]
    if not flagged and not fine:
        return None  # it is on the list of what was not checked
    chosen = flagged[0] if flagged else fine[-1]  # the worst result, or the strictest limit that it passed
    rule, value = rules[chosen], found[chosen]["value"]
    sign, limit = re.fullmatch(r"([<>]=?) (-?[\d.]+)", rule.threshold or "").groups()
    shown = f"{float(limit):.0%}" if "%" in style else limit
    allowed = {"<": f"{shown} or more", ">": f"{shown} or less", ">=": f"less than {shown}", "<=": f"more than {shown}"}[sign]
    past = "Below the limit" if sign.startswith("<") else "Above the limit"
    return Ratio(
        name=name,
        value=found[chosen]["reason"].capitalize() if value is None else style.format(value),
        before=_last_year(rule, values, style),
        meaning=meaning,
        colour="red" if flagged else "green",
        verdict=past if flagged else "Within the limit",
        based_on=f"{allowed} ({BASED_ON[chosen]})",
    )


def _is_flagged(result: dict) -> bool:
    """A result that a more serious rule already covers is still past its own limit."""
    return result["status"] == "flagged" or (result["reason"] or "").startswith("already covered by")


def _last_year(rule: Rule, values: dict[str, float], style: str) -> str:
    before = {i: values[f"prior_{i}"] for i in rule.inputs if f"prior_{i}" in values}
    answer = calculate(rule.formula, before) if rule.formula and len(before) == len(rule.inputs) else None
    return style.format(answer.data["result"]) if answer and answer.ok else ""


def _against_last_year(name: str, style: str, now: float, before: float | None, change: float) -> Ratio:
    title, meaning, better = MEANING[name.split(" (")[0]]
    ratio = Ratio(name=title, value=style.format(now), before="" if before is None else style.format(before), meaning=meaning)
    if not better or not before or abs(now - before) / abs(before) <= change:
        return ratio
    improved = (now > before) == (better > 0)
    return ratio.model_copy(update={
        "colour": "green" if improved else "red",
        "verdict": "Better than last year" if improved else "Worse than last year",
        "based_on": f"last year. Only a change over {change:.0%} is coloured (US GAO audit manual, an example)",
    })
