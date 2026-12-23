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


def calculate(expression: str, variables: dict[str, float] | None = None) -> ToolResult:
    """Evaluate arithmetic safely, for example 'ebit / interest' with variables.

    data: {"expression": str, "result": float}. No attribute access, no imports.
    """
    if not isinstance(expression, str):
        return failure("expression must be text, for example 'ebit / interest'")
    try:
        tree = ast.parse(expression.strip(), mode="eval")
        result = _eval(tree.body, variables or {})
    except ZeroDivisionError:
        return failure("division by zero")
    except (ValueError, SyntaxError, TypeError, OverflowError):
        return failure("could not evaluate expression")
    return success({"expression": expression, "result": result})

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
    adverse_subsequent_event, assets_pledged, significant_change.
    """
    rules = load_rules()
    if rule_id not in rules:
        return failure(f"unknown rule_id '{rule_id}'. Available: {', '.join(rules)}")
    return success(rules[rule_id])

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
        return _result(rule.rule_id, "skipped", reason=answer.error, item=item)

    value = answer.data["result"]
    sign, limit = rule.threshold.split()
    hit = round(value, 9) > float(limit) if sign == ">" else round(value, 9) < float(limit)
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
        else:
            results.append(_check(rule, figures))
    return success(results)

def compare_numbers(
    claimed: float,
    documented: float,
    claimed_unit: str,
    documented_unit: str,
    tolerance: float = 0.01,
) -> ToolResult:
    """Check whether a borrower's claimed figure matches the documented one.

    Units should name the currency, scale and financial year, for example
    "HKD thousands FY2025". Figures with different units are not compared.

    data: {"difference": float or None, "mismatch": bool}. A difference of 0.15
    means 15% of the documented figure.
    """
    if claimed_unit.strip().lower() != documented_unit.strip().lower():
        return failure(f"units differ: {claimed_unit!r} and {documented_unit!r}")
    if not all(abs(x) < float("inf") for x in (claimed, documented, tolerance)):
        return failure("values must be finite numbers")
    if tolerance < 0:
        return failure("tolerance cannot be negative")

    if documented == 0:
        return success({"difference": None, "mismatch": claimed != 0})

    difference = abs(claimed - documented) / abs(documented)
    return success({"difference": difference, "mismatch": round(difference, 9) > tolerance})

    