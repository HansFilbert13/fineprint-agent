from __future__ import annotations

import functools
import json
import threading
import time
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from pydantic_core import to_jsonable_python

from fineprint import config
from fineprint.agent.llm import LLM, Reply
from fineprint.agent.observe import Observer

"""Logs every LLM reply, tool call and human decision."""

class Trace:
    """Writes each event to a file straight away, so a crash loses nothing."""

    def __init__(self, path: Path, observer: Observer | None = None):
        self.path = path
        self.observer = observer or Observer(path.stem)
        self.listener: Callable[[str, dict], None] | None = None  # told about each event, for the screen
        self._lock = threading.Lock()  # several LLM calls can finish at the same time
        path.parent.mkdir(parents=True, exist_ok=True)

    def add(self, event: str, screen_only: dict | None = None, **details) -> None:
        """screen_only goes to the listener but not to the file, because it is long."""
        line = {"time": datetime.now(timezone.utc), "event": event, **details}
        with self._lock:
            with self.path.open("a", encoding="utf-8") as file:
                file.write(json.dumps(to_jsonable_python(line), ensure_ascii=False) + "\n")
            if self.listener:
                self.listener(event, details | (screen_only or {}))


class TracedLLM:
    """Wraps any LLM and logs its replies."""

    def __init__(self, llm: LLM, trace: Trace):
        self.llm = llm
        self.trace = trace
        self.parallel = getattr(llm, "parallel", 1)

    def ask(self, role: str, prompt: str, reply_type: type[Reply]) -> Reply:
        start = time.time()
        observer = self.trace.observer
        # The log shows what really leaves this computer, see privacy.py.
        sent = self.llm.sent(prompt) if hasattr(self.llm, "sent") else prompt
        step = observer.start(role, "generation", sent, model=config.LLM_MODEL)
        try:
            reply = self.llm.ask(role, prompt, reply_type)
        except Exception as error:
            print(f"  {role} did not answer: {type(error).__name__}", flush=True)
            self.trace.add("llm_error", {"request": sent}, role=role, error=str(error), tokens=self._tokens())
            observer.end(step, error=str(error), usage_details=self._tokens())
            raise
        seconds = round(time.time() - start, 1)
        print(f"  {role}: {seconds}s", flush=True)
        self.trace.add("llm", {"request": sent}, role=role, seconds=seconds, tokens=self._tokens(), reply=reply)
        observer.end(step, reply, usage_details=self._tokens())
        return reply

    def _tokens(self) -> dict[str, int] | None:
        """Tokens used by the last call, if the LLM counts them."""
        return getattr(self.llm, "usage", None)


def trace_tools(tools: dict, trace: Trace) -> dict:
    """Wrap each tool so its calls and results are logged."""

    def wrap(name, tool):
        @functools.wraps(tool)
        def traced(*args, **kwargs):
            step = trace.observer.start(name, "tool", {"args": args, **kwargs} if args else kwargs)
            try:
                result = tool(*args, **kwargs)
            except Exception as error:
                trace.add("tool_error", tool=name, arguments=kwargs, error=str(error))
                trace.observer.end(step, error=str(error))
                raise
            trace.add("tool", tool=name, arguments=kwargs, result=result)
            trace.observer.end(step, result)
            return result

        return traced

    return {name: wrap(name, tool) for name, tool in tools.items()}