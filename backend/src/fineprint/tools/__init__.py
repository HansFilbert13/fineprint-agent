"""The eight tools the agent can call. Add a tool here only after the team agrees."""
from __future__ import annotations

from collections.abc import Callable

from fineprint.contract import ToolResult
from fineprint.tools.documents import get_page, get_table, list_documents, search_text
from fineprint.tools.finance import calculate, lookup_rule
from fineprint.tools.web import fetch_url, web_search

TOOLS: dict[str, Callable[..., ToolResult]] = {
    "list_documents": list_documents,
    "get_page": get_page,
    "search_text": search_text,
    "get_table": get_table,
    "calculate": calculate,
    "lookup_rule": lookup_rule,
    "web_search": web_search,
    "fetch_url": fetch_url,
}
