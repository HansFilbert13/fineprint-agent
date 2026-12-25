"""The lines and details of the log on the screen."""
import json

import pytest

from fineprint.agent.trace import Trace, TracedLLM, trace_tools
from fineprint.api.activity import describe


class BrokenLLM:
    def ask(self, role, prompt, reply_type):
        raise TimeoutError("too slow")


def listen(tmp_path):
    trace, seen = Trace(tmp_path / "run.jsonl"), []
    trace.listener = lambda event, details: seen.append(describe(event, details, []))
    return trace, seen


def test_a_model_that_does_not_answer_is_shown_as_failed(tmp_path):
    trace, seen = listen(tmp_path)
    with pytest.raises(TimeoutError):
        TracedLLM(BrokenLLM(), trace).ask("skeptic", "Is it true?", dict)
    ((step, parts),) = seen
    assert step.failed and step.text == "The model did not answer the skeptic"
    assert [part.text for part in parts] == ["Is it true?", "too slow"]


def test_the_request_is_for_the_screen_and_not_in_the_file(tmp_path):
    trace, _ = listen(tmp_path)
    with pytest.raises(TimeoutError):
        TracedLLM(BrokenLLM(), trace).ask("skeptic", "Is it true?", dict)
    (line,) = trace.path.read_text().splitlines()
    assert "request" not in json.loads(line)


def test_a_tool_that_finds_nothing_or_crashes_is_shown_as_failed(tmp_path):
    def crash(page):
        raise ValueError("no such page")

    trace, seen = listen(tmp_path)
    tools = trace_tools({"get_page": lambda **_: {"ok": False, "error": "not found"}, "get_table": crash}, trace)
    tools["get_page"](doc_id="a.pdf", page=9)
    with pytest.raises(ValueError):
        tools["get_table"](page=9)
    assert [step.failed for step, _ in seen] == [True, True]
    assert "not found" in seen[0][1][1].text and seen[1][1][1].text == "no such page"
