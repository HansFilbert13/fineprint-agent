"""Memo output (Word and PDF). AREA 5 owns this folder.

Built by code, never by the LLM: the agent returns structured findings and this
module lays them into a template. The user picks the template from a dropdown.

Done when: a findings object produces a .docx in the BREN-style template and a
PDF copy, with every finding showing its Citation.
"""
from __future__ import annotations


def build_memo(findings: dict, template: str = "bren") -> str:
    """Write the memo and return its file path."""
    raise NotImplementedError("area 5")
