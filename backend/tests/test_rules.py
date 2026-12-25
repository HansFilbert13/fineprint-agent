import pytest

from fineprint import config
from fineprint.tools.finance import calculate, load_rules, lookup_rule


def test_known_rule():
    r = lookup_rule("current_ratio_low")
    assert r.ok and r.data.threshold == "< 1.0"


def test_unknown_rule_lists_available_ids():
    r = lookup_rule("nope")
    assert not r.ok and "current_ratio_low" in r.error


def test_every_rule_id_is_in_the_docstring():
    for rule_id in load_rules():
        assert rule_id in lookup_rule.__doc__


def test_rule_without_source_is_rejected(tmp_path, monkeypatch):
    (tmp_path / "bad.yaml").write_text(
        "- {rule_id: x, title: t, description: d, source: TBD}\n", encoding="utf-8"
    )
    monkeypatch.setattr(config, "RULES_DIR", tmp_path)
    with pytest.raises(ValueError):
        load_rules()


def test_formula_works_with_calculate():
    r = calculate("current_assets / current_liabilities",
                  {"current_assets": 80, "current_liabilities": 100})
    assert r.data["result"] == 0.8

def test_rule_keeps_its_formula_inputs_and_severity():
    rule = lookup_rule("current_ratio_low").data
    assert rule.formula == "current_assets / current_liabilities"
    assert rule.inputs == ["current_assets", "current_liabilities"]
    assert rule.severity == "medium"