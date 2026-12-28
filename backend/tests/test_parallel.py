"""Several LLM calls at once, and calls that fail."""
import json
import threading
import time

import pytest

from fineprint import config
from fineprint.agent.llm import ChatLLM, ask_each
from fineprint.agent.skeptic import NO_ANSWER, Review, challenge
from fineprint.agent.state import Claim, Evidence, RunState
from fineprint.agent.trace import Trace, TracedLLM
from fineprint.agent.writer import Draft, write
from fineprint.contract import Citation
from test_llm import Answer, SimpleNamespace


class SlowLLM:
    """Answers after a moment. Fails when the prompt holds a word in fail_on."""

    def __init__(self, parallel=4, fail_on=()):
        self.parallel, self.fail_on = parallel, fail_on
        self.working = self.most = 0
        self.lock = threading.Lock()

    def ask(self, role, prompt, reply_type):
        with self.lock:
            self.working += 1
            self.most = max(self.most, self.working)
        time.sleep(0.02)
        with self.lock:
            self.working -= 1
        if any(word in prompt for word in self.fail_on):
            raise TimeoutError("too slow")
        if reply_type is Review:
            return Review(reason="fine", verdict="supports")
        if reply_type is Draft:
            return Draft(type="question", title="Written by the model", explanation="e", follow_up="f")
        return reply_type(text=prompt)


def claims(count=6, **changes):
    citation = Citation(source_id="a.pdf", kind="upload", locator="p.1", quote="x", tier=1)
    evidence = [Evidence(citation=citation, origin="auditor", supports=True)]
    return [Claim(claim_id=f"c{n}", text=f"Claim number-{n}.", evidence=evidence, **changes) for n in range(count)]


@pytest.mark.parametrize("parallel", [1, 4])
def test_replies_keep_their_order_and_the_limit_is_kept(parallel):
    llm = SlowLLM(parallel)
    replies = ask_each(llm, "skeptic", [f"q{n}" for n in range(12)], Answer)
    assert [r.text for r in replies] == [f"q{n}" for n in range(12)]
    assert llm.most == parallel


def test_one_failed_second_check_does_not_end_the_review():
    state = RunState(request="x", claims=claims(status="verified"))
    result = challenge(state, SlowLLM(fail_on=["Claim: Claim number-2."]))
    checked = result["claims"]
    assert [c.claim_id for c in checked] == [f"c{n}" for n in range(6)]
    assert checked[2].skeptic_verdict is None and checked[2].skeptic_note == NO_ANSWER
    assert [c.status for c in checked] == ["verified", "verified", "single_source", "verified", "verified", "verified"]
    assert list(result["not_checked"]) == ["second check of c2"]


def test_the_review_stops_if_the_service_is_down():
    with pytest.raises(TimeoutError):
        challenge(RunState(request="x", claims=claims()), SlowLLM(fail_on=["Claim"]))


@pytest.mark.parametrize("status, check, kind", [
    ("contradicted", "C01", "contradiction"),
    ("single_source", "C08", "missing"),
    ("single_source", "going_concern_doubt", "red_flag"),
    ("single_source", None, "question"),
])
def test_a_confirmed_claim_stays_in_the_report_if_the_writer_fails(status, check, kind):
    confirmed = claims(2, status=status, check_id=check, human_decision="confirmed")
    result = write(RunState(request="x", claims=confirmed), SlowLLM(fail_on=["number-1"]))
    found = {f.finding_id: f for f in result["findings"]}
    assert found["f-c0"].title == "Written by the model"
    assert "Claim number-1." in (found["f-c1"].title, found["f-c1"].explanation) and found["f-c1"].type == kind
    assert list(result["not_checked"]) == ["wording of c1"]


def test_every_call_counts_its_own_tokens_and_the_log_stays_whole(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LLM_PARALLEL", 8)

    def create(messages, **_):
        number = int(messages[-1]["content"])
        time.sleep(0.001 * (number % 5))
        message = SimpleNamespace(content=json.dumps({"text": str(number)}))
        usage = SimpleNamespace(prompt_tokens=number, completion_tokens=1)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)], usage=usage)

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    trace, heard = Trace(tmp_path / "run.jsonl"), []
    trace.listener = lambda event, details: heard.append(details)
    ask_each(TracedLLM(ChatLLM(client), trace), "skeptic", [str(n) for n in range(60)], Answer)
    lines = [json.loads(line) for line in trace.path.read_text().splitlines()]
    assert len(lines) == len(heard) == 60
    assert all(line["tokens"] == {"input": int(line["reply"]["text"]), "output": 1} for line in lines)
