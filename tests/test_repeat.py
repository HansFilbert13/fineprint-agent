import pytest
from fakes import FakeLLM
from test_run import make_llm

from fineprint import config
from fineprint.eval.repeat import run_once, summarize

pytest.importorskip("pdfplumber")

KEY = {
    "planted_errors": [{"id": "E1", "check": "C01", "evidence": []}],
    "expected_rule_flags": [{"rule_id": "gearing_high"}],
}


@pytest.fixture(autouse=True)
def use_test_package(monkeypatch):
    monkeypatch.setattr(config, "UPLOAD_DIR", config.ROOT / "data" / "eval" / "package")


def test_a_run_needs_no_person_and_gets_a_score(tmp_path):
    llm = make_llm()
    llm.usage = {"input": 10, "output": 2}
    result = run_once(KEY, tmp_path, "eval-1", llm, observe=False)
    assert result["error"] is None
    assert result["errors_missed"] == ["E1"] and result["flags_missed"] == ["gearing_high"]
    assert result["tokens"]["input"] % 10 == 0 and result["tokens"]["input"] > 0


def test_a_crash_is_reported_and_does_not_stop_the_eval(tmp_path):
    result = run_once(KEY, tmp_path, "eval-1", FakeLLM({}), observe=False)
    assert "no reply left" in result["error"]
    assert summarize([result]) == {
        "runs": 1, "finished": 0, "errors_missed": {}, "flags_missed": {}, "false_alarms": {},
    }


def test_the_summary_shows_the_spread():
    def result(recall, missed):
        return {
            "error": None, "recall": recall, "flag_recall": 1, "precision": None,
            "valid_citations": 1, "errors_missed": missed, "flags_missed": [], "false_alarms": [],
        }

    summary = summarize([result(1, []), result(0.5, ["E1"])])
    assert summary["recall"] == {"average": 0.75, "lowest": 0.5, "highest": 1}
    assert summary["errors_missed"] == {"E1": 1} and "precision" not in summary
