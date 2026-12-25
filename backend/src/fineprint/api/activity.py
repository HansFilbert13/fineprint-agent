"""Says in plain words what the agent just did, for the progress list on the screen."""
from __future__ import annotations

from fineprint.agent.researcher import NextStep, Plan


def describe(event: str, details: dict, earlier: list[str]) -> str | None:
    """One line for an event in the run's log, or None if it is not worth showing."""
    if event == "tool":
        return _describe_tool(details["tool"], details["arguments"])
    if event == "waiting_for_human":
        return "Ran the red flag rules"
    if event != "llm":
        return None

    role, reply = details["role"], details["reply"]
    if role == "researcher":
        if isinstance(reply, Plan):
            return "Planned the checks"
        if isinstance(reply, NextStep) and reply.tool_call:
            return None  # the tool itself is the next event
        return f"Wrote {len(reply.claims)} claims with quotes" if reply.claims else None
    if role == "accountant":
        return "Copied the figures from the accounts"
    start = {"skeptic": "Challenged claim", "writer": "Wrote finding"}.get(role)
    if not start:
        return None
    return f"{start} {sum(line.startswith(start) for line in earlier) + 1}"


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
