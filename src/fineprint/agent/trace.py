from __future__ import annotations

import functools
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from pydantic_core import to_jsonable_python

from fineprint.agent.llm import LLM, Reply

"""Logs every LLM reply, tool call and human decision."""

class Trace:
    """Writes each event to a file straight away, so a crash loses nothing."""

    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)

    def add(self, event: str, **details) -> None:
        line = {"time": datetime.now(timezone.utc), "event": event, **details}
        with self.path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(to_jsonable_python(line), ensure_ascii=False) + "\n")


class TracedLLM:
    """Wraps any LLM and logs its replies."""

    def __init__(self, llm: LLM, trace: Trace):
        self.llm = llm
        self.trace = trace

    def ask(self, role: str, prompt: str, reply_type: type[Reply]) -> Reply:
        start = time.time()
        print(f"  {role} is working...", end=" ", flush=True)
        try:
            reply = self.llm.ask(role, prompt, reply_type)
        except Exception as error:
            self.trace.add("llm_error", role=role, error=str(error))
            raise
        seconds = round(time.time() - start, 1)
        print(f"{seconds}s", flush=True)
        self.trace.add("llm", role=role, seconds=seconds, reply=reply)
        return reply


def trace_tools(tools: dict, trace: Trace) -> dict:
    """Wrap each tool so its calls and results are logged."""

    def wrap(name, tool):
        @functools.wraps(tool)
        def traced(*args, **kwargs):
            try:
                result = tool(*args, **kwargs)
            except Exception as error:
                trace.add("tool_error", tool=name, arguments=kwargs, error=str(error))
                raise
            trace.add("tool", tool=name, arguments=kwargs, result=result)
            return result

        return traced

    return {name: wrap(name, tool) for name, tool in tools.items()}