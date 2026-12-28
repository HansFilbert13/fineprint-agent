""" Starts the Agent"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.types import Command

from fineprint import config
from fineprint.agent.graph import build_graph
from fineprint.agent.llm import LLM, ChatLLM
from fineprint.agent.observe import Observer, make_client
from fineprint.agent.followup import Answered, answer_question
from fineprint.agent.privacy import Mask, PrivateLLM, learn_from
from fineprint.agent.state import Claim, Decision, Ratio, RunState, Source
from fineprint.agent.trace import Trace, TracedLLM, trace_tools
from fineprint.contract import Finding
from fineprint.tools import TOOLS


WEB_TOOLS = ("web_search", "fetch_url")


def read_everything(tools: dict) -> list[str]:
    """The text of every uploaded page, so the names in it are known before anything is sent."""
    if not {"list_documents", "get_page"} <= tools.keys():
        return []
    documents = tools["list_documents"]()
    texts = [document.name for document in documents.data or []]
    for document in documents.data or []:
        for number in range(1, document.pages + 1):
            page = tools["get_page"](doc_id=document.doc_id, page=number)
            texts.append(page.data if page.ok else "")
    return texts


def ready_tools() -> dict:
    """The tools the LLM may see. Leaves out tools that cannot work yet."""
    hidden = set()
    if not (config.TAVILY_API_KEY or config.FIRECRAWL_API_KEY):
        hidden = set(WEB_TOOLS)  # either key is enough for both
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
        saver: BaseCheckpointSaver | None = None,  # where the state is kept, so a run can be reopened
        run_id: str | None = None,  # only to reopen a run, see reopen()
        hide_names: bool | None = None,  # None: if the model is online
        also_hide: Iterable[str] = (),  # words the user added to what code found
    ):
        self.run_id = run_id or f"{datetime.now():%Y%m%d-%H%M%S}-{uuid4().hex[:4]}"
        self.observer = Observer(self.run_id, group, make_client() if observe else None)
        self.trace = Trace((run_dir or config.RUN_DIR) / f"{self.run_id}.jsonl", self.observer)
        tools = tools or ready_tools()
        self.uses_web = "web_search" in tools
        self.mask: Mask | None = None
        self._tools = tools
        if (llm is None and config.HIDE_NAMES) if hide_names is None else hide_names:
            self.mask = mask = Mask(also_hide)
            llm = PrivateLLM(llm or ChatLLM(), mask)
            tools = {
                name: learn_from(tool, mask.read_web if name in WEB_TOOLS else lambda text: mask.read([text]))
                for name, tool in tools.items()
            }
        self.llm = TracedLLM(llm or ChatLLM(), self.trace)
        self.app = build_graph(self.llm, trace_tools(tools, self.trace), saver)
        self.sources: list[Source] = []
        self.findings: list[Finding] = []
        self.passed: dict[str, str] = {}
        self.not_checked: dict[str, str] = {}
        self.measures: dict[str, str] = {}
        self.ratios: list[Ratio] = []

    def start(self, request: str, missing_report: bool = False, notes: dict[str, str] | None = None) -> list[Claim]:
        """Run until the human pause. Returns the claims to review.

        missing_report: code found no audited annual report. notes: go under "Not checked" in the report.
        """
        self.trace.add("start", request=request)
        if self.mask:
            self.mask.read([*read_everything(self._tools), request])
        return self._continue(RunState(request=request, missing_report=missing_report, not_checked=notes or {}))

    def decide(self, decisions: dict[str, Decision]) -> list[Claim]:
        """Send decisions such as {"c1": "confirmed"}. Returns claims still waiting."""
        self.trace.add("decisions", decisions=decisions)
        self.observer.end(self.observer.start("human review", "span", decisions))
        state = self.app.get_state(self._thread)
        if not state.next:  # The report was written, but the program stopped before it was used.
            return self._keep(state.values)
        if state.next == ("writer",):
            # The program stopped after an earlier answer, before the report was written.
            claims = [
                c.model_copy(update={"human_decision": decisions.get(c.claim_id, "confirmed")}) for c in state.values["claims"]
            ]
            self.app.update_state(self._thread, {"claims": claims}, as_node="human_review")
            return self._continue(None)
        return self._continue(Command(resume=decisions))

    def reopen(self) -> None:
        """Load what a saved run had found. Needs the saver and the run_id it was made with."""
        values = self.app.get_state(self._thread).values
        if not values:
            raise ValueError("The saved state of this review is missing, so it cannot go on.")
        self.sources, self.findings = values.get("sources", []), values.get("findings", [])
        if self.mask:
            self.mask.read(source.text for source in self.sources)

    @property
    def _thread(self) -> RunnableConfig:
        return {"configurable": {"thread_id": self.run_id}}

    def ask(self, question: str) -> Answered:
        """Answer a question about the finished review, from the pages it has read."""
        if self.mask:
            self.mask.read([question])
        answered = answer_question(question, self.llm, self.sources, self.findings)
        self.trace.add("question", question=question, answer=answered)
        return answered

    def _continue(self, value: RunState | Command | None) -> list[Claim]:
        try:
            result = self.app.invoke(value, self._thread)
        except Exception as error:
            self.observer.close(error=str(error))
            raise
        if "__interrupt__" in result:
            waiting = [Claim.model_validate(c) for c in result["__interrupt__"][0].value]
            self._remember(result)  # the analyst sees everything before the report is written
            self.trace.add("waiting_for_human", claims=waiting)
            return waiting
        return self._keep(result)

    def _keep(self, result: dict) -> list[Claim]:
        """Remember what a finished run found."""
        self._remember(result)
        self.trace.add(
            "finished",
            findings=self.findings,
            passed=self.passed,
            not_checked=self.not_checked,
            measures=self.measures,
            ratios=self.ratios,
        )
        self.observer.close({"findings": self.findings, "not_checked": self.not_checked})
        return []

    def _remember(self, result: dict) -> None:
        self.findings = result.get("findings", [])
        self.passed = result.get("passed", {})
        self.measures = result.get("measures", {})
        self.ratios = result.get("ratios", [])
        found = {f.check_id for f in self.findings}
        self.not_checked = {k: v for k, v in result.get("not_checked", {}).items() if k not in found}
        self.sources = result.get("sources", [])
        if not self.uses_web:
            self.not_checked["web sources"] = "web search was off, so only the uploaded files were checked"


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