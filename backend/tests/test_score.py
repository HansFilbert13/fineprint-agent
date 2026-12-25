import pytest
import yaml

from fineprint import config
from fineprint.contract import Citation, Finding
from fineprint.eval.score import score
from fineprint.tools.finance import CHANGE_ITEMS, load_rules

pytest.importorskip("pdfplumber")

KEY = yaml.safe_load(
    (config.ROOT / "data" / "eval" / "answer_key.yaml").read_text(encoding="utf-8")
)
REVENUE = ("annual_report.pdf", 3, "Revenue 184,000 200,000")


@pytest.fixture(autouse=True)
def use_test_package(monkeypatch):
    monkeypatch.setattr(config, "UPLOAD_DIR", config.ROOT / "data" / "eval" / "package")


def finding(check_id="C01", source=REVENUE, type="contradiction", finding_id="f1"):
    doc, page, quote = source
    citation = Citation(source_id=doc, kind="upload", locator=f"p.{page}", quote=quote)
    return Finding(
        finding_id=finding_id, type=type, title="t", explanation="e", severity="high",
        status="contradicted", citations=[citation], follow_up="Why?", check_id=check_id,
    )


def test_right_check_and_page_counts_as_found():
    result = score([finding()], KEY)
    assert result["errors_found"] == 1 and "E1" not in result["errors_missed"]
    assert result["precision"] == 1 and result["valid_citations"] == 1


def test_right_check_but_wrong_page_does_not_count():
    wrong = ("annual_report.pdf", 4, "Inventory 41,000 32,000")
    result = score([finding(source=wrong)], KEY)
    assert result["errors_found"] == 0 and result["false_alarms"] == ["f1"]


def test_same_error_twice_is_counted_once():
    result = score([finding(), finding(finding_id="f2")], KEY)
    assert result["errors_found"] == 1 and result["precision"] == 1


def test_red_flags_and_false_alarms():
    flags = [
        finding("gearing_high", type="red_flag"),
        finding("audit_opinion_modified", type="red_flag", finding_id="f2"),
    ]
    result = score(flags, KEY)
    assert result["flags_found"] == 1
    assert result["false_alarms"] == ["f2"] and result["precision"] == 0.5


def test_significant_change_without_an_item_is_unclear():
    result = score([finding("significant_change", type="red_flag")], KEY)
    assert result["unclear"] == ["f1"] and result["false_alarms"] == []


def test_questions_are_not_errors_found_or_false_alarms():
    result = score([finding(type="question")], KEY)
    assert result["errors_found"] == 0 and result["false_alarms"] == []
    assert result["questions"] == ["f1"]


def test_invented_quote_is_not_a_valid_citation():
    fake = ("annual_report.pdf", 3, "Revenue 999,000")
    assert score([finding(source=fake)], KEY)["valid_citations"] == 0


def test_no_findings():
    result = score([], KEY)
    assert result["recall"] == 0 and result["precision"] is None


def test_answer_key_uses_real_rules_and_items():
    for flag in KEY["expected_rule_flags"] + KEY["should_not_flag"]:
        assert flag["rule_id"] in load_rules()
        assert flag.get("item") in (None, *CHANGE_ITEMS)


def test_significant_change_is_matched_by_its_figure():
    changes = [
        finding("significant_change", type="red_flag", finding_id="f-rule-significant_change-cash"),
        finding("significant_change", type="red_flag", finding_id="f-rule-significant_change-revenue"),
    ]
    result = score(changes, KEY)
    assert result["flags_found"] == 1 and result["unclear"] == []
    assert result["false_alarms"] == ["f-rule-significant_change-revenue"]


def test_profit_claim_can_be_proved_by_the_business_review():
    review = ("annual_report.pdf", 1, "Revenue and profit declined during the year")
    assert score([finding("C06", source=review)], KEY)["errors_found"] == 1
