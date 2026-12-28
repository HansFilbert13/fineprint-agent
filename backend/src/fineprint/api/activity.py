"""Says what the agent just did, for the log on the screen.

A Step is one line of the log. Its parts are the technical side: what was sent and what
came back. They can be long, so the screen asks for them only when a step is opened.
"""
from __future__ import annotations

import json
from typing import Literal

from pydantic import BaseModel, Field
from pydantic_core import to_jsonable_python

from fineprint.agent.researcher import NextStep, Plan


class Step(BaseModel):
    text: str
    kind: Literal["model", "tool", "code"]
    failed: bool = False
    seconds: float | None = None
    tokens: dict[str, int] | None = Field(default=None, description="input and output, for a model call")


class Part(BaseModel):
    title: str
    text: str


def describe(event: str, details: dict, earlier: list[Step]) -> tuple[Step, list[Part]] | None:
    """The step for an event in the run's log and its details, or None if it is not worth showing."""
    if event in ("tool", "tool_error"):
        return _tool_step(details)
    if event == "waiting_for_human":
        step = Step(text="Ran the red flag rules", kind="code")
        return step, [Part(title="Every claim, and who must look at it", text=_pretty(details["claims"]))]
    if event not in ("llm", "llm_error"):
        return None

    role, error = details["role"], details.get("error")
    text = f"The model did not answer the {role}" if error else _describe_reply(role, details["reply"], earlier)
    if text is None:
        return None
    step = Step(
        text=text, kind="model", failed=bool(error), seconds=details.get("seconds"), tokens=details.get("tokens")
    )
    answer = Part(title="Error", text=error) if error else Part(title="Reply", text=_pretty(details["reply"]))
    return step, [Part(title=f"Request to the model, as the {role}", text=details["request"]), answer]


def _describe_reply(role: str, reply: object, earlier: list[Step]) -> str | None:
    if role == "researcher":
        if isinstance(reply, Plan):
            return "Planned the checks"
        if isinstance(reply, NextStep) and reply.tool_call:
            return f"Chose a tool: {reply.tool_call.tool}"
        claims = len(getattr(reply, "claims", []))
        return f"Wrote {claims} claims with quotes" if claims else "Wrote no claims"
    if role == "accountant":
        return "Copied the figures from the accounts"
    start = {"skeptic": "Challenged claim", "writer": "Wrote finding", "reader": "Read part"}.get(role)
    if not start:
        return None
    return f"{start} {sum(step.text.startswith(start) for step in earlier) + 1}"


def _tool_step(details: dict) -> tuple[Step, list[Part]]:
    tool, given = details["tool"], details["arguments"]
    result = to_jsonable_python(details.get("result"))
    error = details.get("error")
    failed = bool(error) or (isinstance(result, dict) and result.get("ok") is False)

    call = f"{tool}({', '.join(f'{name}={json.dumps(value, ensure_ascii=False)}' for name, value in given.items())})"
    if not error and isinstance(result, dict) and isinstance(result.get("data"), str):
        result = result["data"]  # the text of a page reads better without the JSON around it
    answer = Part(title="Error", text=error) if error else Part(title="Result", text=_pretty(result))
    return Step(text=_describe_tool(tool, given), kind="tool", failed=failed), [Part(title="Tool call", text=call), answer]


def _describe_tool(tool: str, given: dict) -> str:
    where = f"{given.get('doc_id')}, page {given.get('page')}"
    return {
        "list_documents": "Listed the uploaded files",
        "get_page": f"Read {where}",
        "get_table": f"Read a table in {where}",
        "search_text": f"Searched the files for “{given.get('query')}”",
        "web_search": f"Searched the web for “{given.get('query')}”",
        "fetch_url": f"Read {given.get('url')}",
        "lookup_rule": f"Looked up the rule {str(given.get('rule_id')).replace('_', ' ')}",
    }.get(tool, f"Used {tool.replace('_', ' ')}")


def _pretty(value: object) -> str:
    if isinstance(value, str):
        return value
    return json.dumps(to_jsonable_python(value), ensure_ascii=False, indent=2)
