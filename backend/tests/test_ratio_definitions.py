from fineprint import config
from fineprint.tools.finance import CHANGE_ITEMS, load_rules

TEXT = (config.ROOT / "docs" / "ratio_definitions.md").read_text(encoding="utf-8")


def test_every_figure_and_ratio_is_defined():
    rules = [rule for rule in load_rules().values() if rule.formula]
    names = {name.removeprefix("prior_") for rule in rules for name in rule.inputs}
    names = (names | set(CHANGE_ITEMS)) - {"current", "prior"}
    for name in names | {rule.rule_id for rule in rules}:
        assert f"| `{name}` |" in TEXT, name
