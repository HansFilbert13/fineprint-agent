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

from fineprint.contract import ToolResult, failure, success

_BIN = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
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
    try:
        tree = ast.parse(expression.strip(), mode="eval")
        result = _eval(tree.body, variables or {})
    except ZeroDivisionError:
        return failure("division by zero")
    except (ValueError, SyntaxError, TypeError, OverflowError):
        return failure("could not evaluate expression")
    return success({"expression": expression, "result": result})


def lookup_rule(rule_id: str) -> ToolResult:
    """Return one credit red-flag rule from the rule library. data: Rule."""
    raise NotImplementedError("area 4")
