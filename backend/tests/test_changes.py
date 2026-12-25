from fineprint.tools.finance import calculate, lookup_rule


def change(current, prior):
    rule = lookup_rule("significant_change").data
    return calculate(rule.formula, {"current": current, "prior": prior})


def test_big_fall_is_over_the_threshold():
    assert change(1000, 12000).data["result"] > 0.15


def test_small_fall_is_not():
    assert change(184000, 200000).data["result"] < 0.15


def test_profit_turning_into_loss_counts():
    assert change(-500, 1000).data["result"] == 1.5


def test_last_year_zero_cannot_be_divided():
    assert not change(500, 0).ok