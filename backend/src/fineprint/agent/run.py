""" Starts the Agent"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from langgraph.types import Command

from fineprint import config
from fineprint.agent.graph import build_graph
from fineprint.agent.llm import LLM, ChatLLM
from fineprint.agent.observe import Observer, make_client
from fineprint.agent.followup import Answered, answer_question
from fineprint.agent.state import Claim, Decision, RunState, Source
from fineprint.agent.trace import Trace, TracedLLM, trace_tools
from fineprint.contract import Finding
from fineprint.tools import TOOLS


def ready_tools() -> dict:
    """The tools the LLM may see. Leaves out tools that cannot work yet."""
    hidden = set()
    if not (config.TAVILY_API_KEY or config.FIRECRAWL_API_KEY):
        hidden = {"web_search", "fetch_url"}  # either key is enough for both
    return {name: tool for name, tool in TOOLS.items() if name not in hidden}


class CreditReview:
    """One run of the agent. Call start(), then decide() until nothing is waiting."""

    def __init__(
        self,
        llm: LLM | None = None,
        tools: dict | None = None,
        run_dir: Path | None = None,
        observe: bool = False,  # send to Langfuse. Only for the synthetic test company
        group: str | None = None,  # runs with the same group are shown together there
    ):
        self.run_id = f"{datetime.now():%Y%m%d-%H%M%S}-{uuid4().hex[:4]}"
        self.observer = Observer(self.run_id, group, make_client() if observe else None)
        self.trace = Trace((run_dir or config.RUN_DIR) / f"{self.run_id}.jsonl", self.observer)
        tools = tools or ready_tools()
        self.uses_web = "web_search" in tools
        self.llm = TracedLLM(llm or ChatLLM(), self.trace)
        self.app = build_graph(self.llm, trace_tools(tools, self.trace))
        self.sources: list[Source] = []
        self.findings: list[Finding] = []
        self.passed: dict[str, str] = {}
        self.not_checked: dict[str, str] = {}
        self.measures: dict[str, str] = {}

    def start(self, request: str) -> list[Claim]:
        """Run until the human pause. Returns the claims to review."""
        self.trace.add("start", request=request)
        return self._continue(RunState(request=request))

    def decide(self, decisions: dict[str, Decision]) -> list[Claim]:
        """Send decisions such as {"c1": "confirmed"}. Returns claims still waiting."""
        self.trace.add("decisions", decisions=decisions)
        self.observer.end(self.observer.start("human review", "span", decisions))
        return self._continue(Command(resume=decisions))

    def ask(self, question: str) -> Answered:
        """Answer a question about the finished review, from the pages it has read."""
        answered = answer_question(question, self.llm, self.sources, self.findings)
        self.trace.add("question", question=question, answer=answered)
        return answered

    def _continue(self, value: RunState | Command) -> list[Claim]:
        try:
            result = self.app.invoke(value, {"configurable": {"thread_id": self.run_id}})
        except Exception as error:
            self.observer.close(error=str(error))
            raise
        if "__interrupt__" in result:
            waiting = [Claim.model_validate(c) for c in result["__interrupt__"][0].value]
            self.trace.add("waiting_for_human", claims=waiting)
            return waiting
        self.findings = result["findings"]
        self.passed = result["passed"]
        self.measures = result["measures"]
        found = {f.check_id for f in self.findings}
        self.not_checked = {k: v for k, v in result["not_checked"].items() if k not in found}
        self.sources = result["sources"]
        if not self.uses_web:
            self.not_checked["web sources"] = "web search was off, so only the uploaded files were checked"
        self.trace.add(
            "finished",
            findings=self.findings,
            passed=self.passed,
            not_checked=self.not_checked,
            measures=self.measures,
        )
        self.observer.close({"findings": self.findings, "not_checked": self.not_checked})
        return []


def run(
    request: str,
    ask_human: Callable[[list[Claim]], dict[str, Decision]],
    llm: LLM | None = None,
    tools: dict | None = None,
    run_dir: Path | None = None,
) -> list[Finding]:
    """Run the whole agent. ask_human gets the claims and returns the decisions."""
    review = CreditReview(llm, tools, run_dir)
    waiting = review.start(request)
    while waiting:
        waiting = review.decide(ask_human(waiting))
    return review.findings