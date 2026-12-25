from fineprint.tools.finance import calculate


def test_basic_math():
    assert calculate("2 + 3 * 4").data["result"] == 14


def test_variables_and_ratio():
    r = calculate("ebit / interest", {"ebit": 300.0, "interest": 100.0})
    assert r.ok and r.data["result"] == 3.0


def test_functions():
    assert calculate("round(10 / 3, 2)").data["result"] == 3.33


def test_division_by_zero_fails_cleanly():
    r = calculate("1 / 0")
    assert not r.ok and r.error == "division by zero"


def test_blocks_code_injection():
    for bad in ["__import__('os').system('ls')", "open('x')", "().__class__", "a.b"]:
        assert not calculate(bad, {"a": 1.0}).ok


def test_unknown_variable_fails():
    assert not calculate("x + 1").ok

def test_a_number_instead_of_text_is_refused():
    assert not calculate(5).ok


def test_huge_powers_are_refused():
    assert not calculate("9**9**9").ok


def test_growth_rates_still_work():
    assert round(calculate("(121 / 100) ** (1 / 2) - 1").data["result"], 6) == 0.1
