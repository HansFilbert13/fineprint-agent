import json
import sys

import pytest
from fakes import FAKE_TOOLS
from test_run import make_llm

from fineprint import config
from fineprint.agent import run
from fineprint.agent.observe import make_client
from fineprint.agent.run import CreditReview


@pytest.fixture
def sent(monkeypatch):
    """The real Langfuse client, but it keeps everything in memory and sends nothing."""
    langfuse = pytest.importorskip("langfuse")
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

    exporter, scores = InMemorySpanExporter(), []
    client = langfuse.Langfuse(
        public_key="pk-test",
        secret_key="sk-test",
        base_url="http://localhost:1",
        span_exporter=exporter,
        tracer_provider=TracerProvider(),
    )
    monkeypatch.setattr(client, "create_score", lambda **score: scores.append(score))
    monkeypatch.setattr(run, "make_client", lambda: client)
    return exporter, scores


def test_a_run_becomes_one_trace_with_every_step(sent, tmp_path):
    exporter, scores = sent
    llm = make_llm()
    llm.usage = {"input": 10, "output": 2}
    review = CreditReview(llm, FAKE_TOOLS, tmp_path, observe=True, group="eval-1")
    review.start("Check ABC Ltd")
    review.decide({"c1": "confirmed"})
    review.observer.score("recall", 1)

    spans = exporter.get_finished_spans()
    names = [s.name for s in spans]
    assert len({s.context.trace_id for s in spans}) == 1
    assert names.count("researcher") == 3 and names.count("get_page") == 2
    assert {"skeptic", "accountant", "human review", "writer", "credit review"} <= set(names)
    assert all(s.attributes["session.id"] == "eval-1" for s in spans)
    skeptic = spans[names.index("skeptic")].attributes
    assert json.loads(skeptic["langfuse.observation.usage_details"]) == {"input": 10, "output": 2}
    assert scores[0]["name"] == "recall"
    assert scores[0]["trace_id"] == format(spans[0].context.trace_id, "032x")


def test_nothing_is_sent_unless_asked(sent, tmp_path):
    exporter, _ = sent
    CreditReview(make_llm(), FAKE_TOOLS, tmp_path).start("Check ABC Ltd")
    assert exporter.get_finished_spans() == ()


def test_no_keys_means_no_client(monkeypatch):
    monkeypatch.setattr(config, "LANGFUSE_PUBLIC_KEY", "")
    assert make_client() is None


def test_keys_without_the_package_do_not_stop_a_review(monkeypatch):
    monkeypatch.setattr(config, "LANGFUSE_PUBLIC_KEY", "test")
    monkeypatch.setattr(config, "LANGFUSE_SECRET_KEY", "test")
    monkeypatch.setitem(sys.modules, "langfuse", None)  # as if it is not installed
    assert make_client() is None
