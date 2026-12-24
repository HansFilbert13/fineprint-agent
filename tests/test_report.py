import pytest

from fineprint.agent.console import ask_human
from fineprint.agent.state import Claim
from fineprint.contract import Citation, Finding
from fineprint.outputs.report import save_report

docx = pytest.importorskip("docx")


def test_the_report_shows_the_evidence_the_rule_and_what_was_not_checked(tmp_path):
    citation = Citation(source_id="report.pdf", kind="upload", locator="p.4", quote="Total equity 52,686")
    finding = Finding(
        finding_id="f1", type="red_flag", title="High gearing", explanation="Too much debt.", severity="medium",
        status="single_source", citations=[citation], follow_up="How will you repay?", check_id="gearing_high",
    )
    path = save_report(tmp_path / "out" / "r.docx", [finding], {"Quick ratio": "0.56"}, {}, {"file a.jpg": "a photo"})
    text = "\n".join(p.text for p in docx.Document(str(path)).paragraphs)
    for words in ("High gearing", "report.pdf, p.4", "How will you repay?", "S&P", "0.56", "file a.jpg", "does not decide"):
        assert words in text


def test_the_reviewer_can_go_back(monkeypatch, capsys):
    answers = iter(["y", "b", "n", "what", "y"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    claims = [Claim(claim_id="c1", text="a"), Claim(claim_id="c2", text="b")]
    assert ask_human(claims) == {"c1": "rejected", "c2": "confirmed"}
