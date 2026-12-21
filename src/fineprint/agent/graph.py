"""The LangGraph workflow. AREA 1 owns this folder.

Planned flow: discuss with the user, plan the checks, gather from the upload
lane and the web lane, cross-check claims against sources, flag contradictions
and gaps, then hand a structured findings object to outputs.

Done when: a request with two uploaded PDFs returns findings where every claim
has a Citation, using only functions from fineprint.tools.TOOLS. Start with
the tools stubbed and fill in as areas 2 to 4 finish.
"""
from __future__ import annotations


def build_graph():
    """Return the compiled LangGraph app."""
    raise NotImplementedError("area 1")
