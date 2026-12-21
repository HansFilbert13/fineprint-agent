"""Web lane tools. AREA 3 owns web_search and fetch_url.

The agent may only use sites on data/allowlist.yaml. Every page it reads is
saved as a snapshot so the memo can point to exactly what was seen.

The allowlist helpers below are already written and tested. Build the two tools.

Done when: both tools refuse any URL that is not on the allowlist, return the
tier on every result, save a snapshot for every fetched page, and have tests in
tests/test_web.py (mock the Firecrawl calls so tests run without a key).
"""
from __future__ import annotations

from functools import lru_cache
from urllib.parse import urlparse

import yaml

from fineprint import config
from fineprint.contract import ToolResult


@lru_cache(maxsize=1)
def load_allowlist() -> dict[str, int]:
    """Return {domain: tier} from data/allowlist.yaml."""
    raw = yaml.safe_load(config.ALLOWLIST_PATH.read_text(encoding="utf-8"))
    out: dict[str, int] = {}
    for tier_name, tier in (("tier1", 1), ("tier2", 2), ("tier3", 3)):
        for entry in raw.get(tier_name, []) or []:
            out[entry["domain"].lower()] = tier
    return out


def tier_for(url: str) -> int | None:
    """Tier of a URL, or None if its domain (or a parent domain) is not allowed."""
    host = (urlparse(url).hostname or "").lower()
    allow = load_allowlist()
    parts = host.split(".")
    for i in range(len(parts) - 1):
        candidate = ".".join(parts[i:])
        if candidate in allow:
            return allow[candidate]
    return None


def web_search(query: str, max_results: int = 5) -> ToolResult:
    """Search the web, keeping only allowlisted domains. data: list[WebResult]."""
    raise NotImplementedError("area 3")


def fetch_url(url: str) -> ToolResult:
    """Read one allowlisted page. data: WebPage. Saves a snapshot, cites the URL."""
    raise NotImplementedError("area 3")
