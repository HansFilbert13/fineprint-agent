"""Finance logic tools. AREA 4 owns lookup_rule and the rule library.

calculate is written already as the reference for style: small, safe, tested.
The LLM must never do arithmetic itself. It calls calculate.

Done when (lookup_rule): rules load from data/rules/*.yaml, an unknown rule
returns a clear failure, every Rule has a real source, and tests are in
tests/test_rules.py.
"""
from __future__ import annotations

import ast
import operator
import re

import yaml

from fineprint import config
from fineprint.contract import Rule, ToolResult, failure, success

def _power(base: float, exponent: float) -> float:
    """Refuse huge powers, which would freeze the program."""
    if abs(base) > 1_000_000 or abs(exponent) > 10:
        raise ValueError("power too large")
    return operator.pow(base, exponent)


_BIN = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: _power,
    ast.Mod: operator.mod,
}
_UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}
_FUNCS = {"round": round, "min": min, "max": max, "abs": abs}


def _eval(node: ast.AST, variables: dict[str, float]) -> float:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.Name) and node.id in variables:
        return variables[node.id]
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN:
        return _BIN[type(node.op)](_eval(node.left, variables), _eval(node.right, variables))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
        return _UNARY[type(node.op)](_eval(node.operand, variables))
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in _FUNCS
        and not node.keywords
    ):
        return _FUNCS[node.func.id](*[_eval(a, variables) for a in node.args])
    raise ValueError("unsupported expression")


_NUMBER = r"\d[\d,]*(?:\.\d+)?"


def _clean(expression: str) -> str:
    """Turn numbers as printed, such as 1,000 and 10%, into numbers Python reads."""
    text = expression.strip().replace("\u2212", "-").replace("\u00d7", "*").replace("\u00f7", "/")
    # 10% with no space before the sign is a percentage. 10 % 3 is a remainder.
    text = re.sub(r"(\d[\d,]*(?:\.\d+)?)%(?=\s*(?:[-+*/),]|$))", r"(\1 / 100)", text)
    if any(f"{name}(" in text.replace(" ", "") for name in _FUNCS):
        return text  # in max(100,200) the comma separates two numbers
    return re.sub(r"(?<![\w.,])\d{1,3}(?:,\d{3})+(?![\d,])", lambda m: m[0].replace(",", ""), text)


def _as_number(value) -> float | None:
    """A figure given as text. Brackets around a printed figure mean it is negative."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return value
    text = re.sub(r"HK\$|US\$|RMB|\$|\s", "", str(value))
    match = re.fullmatch(rf"(\()?(-)?({_NUMBER})(%)?(\))?", text)
    if not match or bool(match[1]) != bool(match[5]):
        return None
    number = float(match[3].replace(",", "")) / (100 if match[4] else 1)
    return -number if match[1] or match[2] else number


def calculate(expression: str, variables: dict[str, float] | None = None) -> ToolResult:
    """Evaluate arithmetic safely, for example 'ebit / interest' with variables.

    Numbers may be written as printed: 1,000 and 10% both work. Write a negative
    as -7500. In variables, "(7,500)" also works and means -7500.

    data: {"expression": str, "result": float}. No attribute access, no imports.
    """
    if not isinstance(expression, str):
        return failure("expression must be text, for example 'ebit / interest'")
    values = {}
    for name, value in (variables or {}).items():
        number = _as_number(value)
        if number is None:
            return failure(f"the value of {name} is not a number: {value!r}")
        values[name] = number
    if re.search(rf"(?<![\w])\(\s*{_NUMBER}\s*\)", expression):
        return failure("a number alone in brackets is unclear. Write -7500 for a loss, or 7500 without brackets")
    if "^" in expression:
        return failure("use ** for a power, for example 1.05 ** 3")
    try:
        tree = ast.parse(_clean(expression), mode="eval")
        called = {id(n.func) for n in ast.walk(tree) if isinstance(n, ast.Call)}
        names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and id(n) not in called}
        if missing := sorted(names - set(values)):
            return failure(f"no value was given for: {', '.join(missing)}")
        result = _eval(tree.body, values)
    except ZeroDivisionError:
        return failure("division by zero")
    except (ValueError, SyntaxError, TypeError, OverflowError):
        return failure(
            f"could not evaluate expression. Use numbers, names, + - * / ** and {', '.join(sorted(_FUNCS))}"
        )
    return success({"expression": expression, "result": result})


# ------------------------------- currency and scale -------------------------------

CURRENCIES = (
    (r"HK\$|HKD|港元|港幣|港币", "HK$"), (r"US\$|USD|美元", "US$"), (r"RMB|CNY|人民幣|人民币", "RMB"),
)
SCALES = (
    (r"billion|\bbn\b|十億|十亿", 1e9), (r"億|亿", 1e8), (r"千萬|千万", 1e7),
    (r"million|\bmn\b|\d\s?m\b|百萬|百万", 1e6), (r"萬|万", 1e4),
    (r"thousand|[\u2019']000|\d\s?k\b|千", 1e3),
)


def find_currency(text: str) -> str | None:
    return next((name for pattern, name in CURRENCIES if re.search(pattern, text, re.IGNORECASE)), None)


def find_scale(text: str) -> float | None:
    """1000 for "HK$ thousands", "HK$'000" or "千港元". None if no scale is written."""
    return next((scale for pattern, scale in SCALES if re.search(pattern, text, re.IGNORECASE)), None)


def load_rules() -> dict[str, Rule]:
    """Read every data/rules/*.yaml file. Reject rules without a real source."""
    rules: dict[str, Rule] = {}
    for path in sorted(config.RULES_DIR.glob("*.yaml")):
        for entry in yaml.safe_load(path.read_text(encoding="utf-8")) or []:
            rule = Rule(**entry)
            source = rule.source.strip().lower()
            if not source or source.startswith(("placeholder", "tbd")):
                raise ValueError(f"rule {rule.rule_id} has no source")
            if rule.rule_id in rules:
                raise ValueError(f"duplicate rule_id {rule.rule_id}")
            rules[rule.rule_id] = rule
    return rules


def lookup_rule(rule_id: str) -> ToolResult:
    """Return one credit red-flag rule from the rule library. data: Rule.

    Available rule_id values: current_ratio_low, gearing_high, interest_cover_low,
    cash_conversion_weak, receivables_outpacing_revenue, inventory_outpacing_revenue,
    related_party_exposure_high, going_concern_doubt, audit_opinion_modified,
    adverse_subsequent_event, assets_pledged, significant_change, dscr_low,
    gearing_after_loan_high, interest_not_covered, debt_to_ebitda_high, ffo_to_debt_low,
    loss_latest_year, gross_margin_falling, accounts_do_not_balance,
    customer_concentration, customer_dependence, different_companies,
    repayment_source_unclear, loan_terms_breached, refinancing_risk,
    contingent_liabilities, third_party_loans, profit_quality_weak, asset_values_weak,
    restricted_cash, accounts_restated, accounts_old_or_unaudited,
    ownership_or_management_change, supplier_or_market_dependence,
    related_party_trading, future_commitments, auditor_warning.

    A usual name such as "DSCR" or "current ratio" also works if only one rule fits.
    """
    rules = load_rules()
    if rule_id in rules:
        return success(rules[rule_id])
    fits = _similar_rules(str(rule_id), rules)
    if len(fits) == 1:
        return success(rules[fits[0]])
    if fits:
        return failure(f"several rules fit '{rule_id}'. Choose one: {', '.join(fits)}")
    return failure(f"unknown rule_id '{rule_id}'. Available: {', '.join(rules)}")


# Names people use that are not in a rule's own name.
RULE_NAMES = {
    "debt service coverage ratio": "dscr_low", "debt service coverage": "dscr_low",
    "interest coverage ratio": "interest_cover_low", "interest coverage": "interest_cover_low",
    "leverage": "gearing_high", "debt to ebitda": "debt_to_ebitda_high",
}


def _similar_rules(name: str, rules: dict[str, Rule]) -> list[str]:
    words = re.findall(r"[a-z]+", name.lower())
    plain = " ".join(words)
    if plain in RULE_NAMES:
        return [RULE_NAMES[plain]]
    exact = [i for i, rule in rules.items() if plain and plain in (i.replace("_", " "), rule.title.lower())]
    if exact:
        return exact
    return [
        i for i, rule in rules.items()
        if words and set(words) <= set(re.findall(r"[a-z]+", f"{i} {rule.title}".lower()))
    ]


# Used when the application gives no interest rate. Update it when the rate moves.
ASSUMED_RATE = 5.125  # percent a year
ASSUMED_RATE_SOURCE = "HSBC Hong Kong dollar best lending rate from 11 December 2026"

COMPARE = {
    "<": operator.lt, "<=": operator.le, ">": operator.gt, ">=": operator.ge,
}
# Two rules about the same thing: {weaker rule: the rule that already says it}.
ALREADY_SAID = {
    "interest_cover_low": "interest_not_covered",
    "customer_concentration": "customer_dependence",
    "gearing_after_loan_high": "gearing_high",
}

CHANGE_ITEMS = (
    "revenue", "gross_profit", "net_profit", "cash",
    "inventory", "receivables", "total_borrowings", "total_equity",
)


def _result(rule_id: str, status: str, value: float | None = None,
            reason: str | None = None, item: str | None = None) -> dict:
    return {"rule_id": rule_id, "item": item, "status": status,
            "value": value, "reason": reason}


def _check(rule: Rule, variables: dict[str, float], item: str | None = None) -> dict:
    """Run one rule's formula and compare it with its threshold."""
    missing = [name for name in rule.inputs if name not in variables]
    if missing:
        return _result(rule.rule_id, "skipped", reason=f"missing: {', '.join(missing)}", item=item)

    answer = calculate(rule.formula, variables)
    if not answer.ok:
        reason = answer.error
        if reason == "division by zero":
            zero = [name.replace("_", " ") for name in rule.inputs if variables[name] == 0]
            reason = f"cannot be worked out because this is zero: {', '.join(zero)}"
        return _result(rule.rule_id, "skipped", reason=reason, item=item)

    value = answer.data["result"]
    sign, limit = rule.threshold.split()
    hit = COMPARE[sign](round(value, 9), float(limit))
    return _result(rule.rule_id, "flagged" if hit else "not_flagged", value, item=item)


def _check_change(rule: Rule, figures: dict[str, float], item: str) -> dict:
    """Compare one headline figure with last year."""
    prior_item = f"prior_{item}"
    missing = [name for name in (item, prior_item) if name not in figures]
    if missing:
        return _result(rule.rule_id, "skipped", reason=f"missing: {', '.join(missing)}", item=item)

    current, prior = figures[item], figures[prior_item]
    if prior == 0:
        status = "flagged" if current != 0 else "not_flagged"
        return _result(rule.rule_id, status, reason="last year was zero", item=item)
    return _check(rule, {"current": current, "prior": prior}, item=item)


def run_rules(figures: dict[str, float]) -> ToolResult:
    """Run every red flag rule that can be calculated from the figures.

    Use the input names in the rule library, for example "total_equity".
    Last year's figures start with "prior_". Use one currency and scale, and
    give expenses such as interest_expense as positive numbers.

    data: a list of {"rule_id", "item", "status", "value", "reason"}, where
    status is "flagged", "not_flagged" or "skipped". Skipped means the rule was
    not checked, so it must never be reported as fine.
    """
    for name, number in figures.items():
        if not isinstance(number, (int, float)) or not abs(number) < float("inf"):
            return failure(f"{name} must be a finite number")

    results = []
    for rule in load_rules().values():
        if rule.rule_id == "significant_change":
            results += [_check_change(rule, figures, item) for item in CHANGE_ITEMS]
        elif not rule.formula:
            results.append(_result(rule.rule_id, "skipped", reason="needs a reading of the text"))
        elif rule.rule_id == "gearing_high" and figures.get("total_equity", 0) < 0:
            results.append(_result(rule.rule_id, "flagged", reason="negative equity"))
        elif rule.rule_id == "cash_conversion_weak" and figures.get("operating_cash_flow", 0) < 0:
            checked = _check(rule, figures) if figures.get("net_profit", 0) > 0 else None
            value = checked["value"] if checked else None
            results.append(_result(rule.rule_id, "flagged", value, "negative operating cash flow"))
        elif rule.rule_id == "cash_conversion_weak" and figures.get("net_profit", 1) <= 0:
            results.append(_result(rule.rule_id, "skipped", reason="net profit is not positive"))
        elif rule.rule_id == "interest_cover_low" and figures.get("interest_expense", 1) < 0:
            results.append(_result(rule.rule_id, "skipped", reason="interest_expense must be positive"))
        elif rule.rule_id == "debt_to_ebitda_high" and _no_earnings(rule, figures):
            # A negative ratio would look low, but there is nothing to repay the debt from.
            results.append(_result(
                rule.rule_id, "flagged", reason="earnings before interest, tax and depreciation are not positive"))
        else:
            results.append(_check(rule, figures))

    flagged = {r["rule_id"] for r in results if r["status"] == "flagged"}
    for n, result in enumerate(results):
        stronger = ALREADY_SAID.get(result["rule_id"])
        if result["status"] == "flagged" and stronger in flagged:
            results[n] = _result(result["rule_id"], "skipped", result["value"], f"already covered by {stronger}")
    return success(results)


def _no_earnings(rule: Rule, figures: dict[str, float]) -> bool:
    return (
        all(name in figures for name in rule.inputs)
        and figures["total_borrowings"] > 0
        and figures["ebit"] + figures["depreciation_amortisation"] <= 0
    )


# Useful numbers with no limit from a source we trust, so they are shown and
# never flagged: {name: (formula, inputs, how to show it)}.
_COST = "(revenue - gross_profit)"
MEASURES = {
    "Quick ratio (current assets without inventory / current liabilities)": (
        "(current_assets - inventory) / current_liabilities",
        ["current_assets", "inventory", "current_liabilities"], "{:.2f}"),
    "Cash / borrowings due within a year": (
        "cash / short_term_borrowings", ["cash", "short_term_borrowings"], "{:.2f}"),
    "Share of borrowings due within a year": (
        "short_term_borrowings / total_borrowings", ["short_term_borrowings", "total_borrowings"], "{:.0%}"),
    "Days customers take to pay": (
        "receivables / revenue * 365", ["receivables", "revenue"], "{:.0f} days"),
    "Days inventory is held": (
        f"inventory / {_COST} * 365", ["inventory", "revenue", "gross_profit"], "{:.0f} days"),
    "Days taken to pay suppliers": (
        f"trade_payables / {_COST} * 365", ["trade_payables", "revenue", "gross_profit"], "{:.0f} days"),
    "Net profit margin": ("net_profit / revenue", ["net_profit", "revenue"], "{:.1%}"),
    "Operating cash flow after buying property and equipment": (
        "operating_cash_flow - capital_expenditure",
        ["operating_cash_flow", "capital_expenditure"], "{:,.0f}"),
    "Dividends paid / net profit": ("dividends_paid / net_profit", ["dividends_paid", "net_profit"], "{:.0%}"),
    "Equity without goodwill and other intangible assets": (
        "total_equity - intangible_assets", ["total_equity", "intangible_assets"], "{:,.0f}"),
    "Altman Z-score for emerging markets (4.15 matches a B rating, 3.20 CCC+, 0 default)": (
        "3.25 + 6.56 * (current_assets - current_liabilities) / total_assets"
        " + 3.26 * retained_earnings / total_assets + 6.72 * ebit / total_assets"
        " + 1.05 * total_equity / total_liabilities",
        ["current_assets", "current_liabilities", "total_assets", "retained_earnings", "ebit",
         "total_equity", "total_liabilities"], "{:.2f}"),
}


def measured(figures: dict[str, float]) -> list[tuple[str, str, float, float | None]]:
    """(name, how to show it, this year, last year if we have it) for each of MEASURES that can be calculated."""
    found = []
    for name, (formula, inputs, style) in MEASURES.items():
        if "net_profit" in inputs and "dividends_paid" in inputs and figures.get("net_profit", 0) <= 0:
            continue  # a payout share of a loss means nothing
        results = []
        for prefix in ("", "prior_"):
            values = {i: figures[prefix + i] for i in inputs if prefix + i in figures}
            answer = calculate(formula, values) if len(values) == len(inputs) else None
            results.append(answer.data["result"] if answer and answer.ok else None)
        if results[0] is not None:
            found.append((name, style, *results))
    return found


def key_measures(figures: dict[str, float]) -> dict[str, str]:
    """Extra ratios for the analyst, with last year next to them if we have it.

    There is no credible limit for these, so the agent does not judge them.
    """
    return {
        name: style.format(now) + ("" if before is None else f", last year {style.format(before)}")
        for name, style, now, before in measured(figures)
    }


def measure_inputs() -> set[str]:
    """Every figure the extra ratios use."""
    return {name for _, inputs, _ in MEASURES.values() for name in inputs}

def compare_numbers(
    claimed: float,
    documented: float,
    claimed_unit: str,
    documented_unit: str,
    tolerance: float = 0.01,
) -> ToolResult:
    """Check whether a borrower's claimed figure matches the documented one.

    Units should name the currency, scale and financial year, for example
    "HKD thousands FY2025". "HK$'000" and "HKD thousands" are the same unit, and
    millions are converted to thousands. Different currencies or years, or a unit
    we cannot read, are never compared.

    data: {"difference": float or None, "mismatch": bool}. A difference of 0.15
    means 15% of the documented figure.
    """
    claimed, documented = _as_number(claimed), _as_number(documented)
    if claimed is None or documented is None:
        return failure("both figures must be numbers")
    if claimed_unit.strip().lower() != documented_unit.strip().lower():
        factor = _conversion(claimed_unit, documented_unit)
        if factor is None:
            return failure(f"units differ: {claimed_unit!r} and {documented_unit!r}")
        claimed *= factor
    if not all(abs(x) < float("inf") for x in (claimed, documented, tolerance)):
        return failure("values must be finite numbers")
    if tolerance < 0:
        return failure("tolerance cannot be negative")

    if documented == 0:
        return success({"difference": None, "mismatch": claimed != 0})

    difference = abs(claimed - documented) / abs(documented)
    return success({"difference": difference, "mismatch": round(difference, 9) > tolerance})


def _conversion(first: str, second: str) -> float | None:
    """What to multiply by to go from the first unit to the second. None if we cannot."""
    currency = find_currency(first)
    years = [re.findall(r"(?:19|20)\d\d", unit) for unit in (first, second)]
    scales = [find_scale(unit) for unit in (first, second)]
    if currency is None or currency != find_currency(second) or years[0] != years[1]:
        return None
    if (scales[0] is None) != (scales[1] is None):
        return None  # one says thousands and the other says nothing, so we would be guessing
    return (scales[0] or 1) / (scales[1] or 1)
