"""Points that the user saved from the chat, for the memo and the slides. AREA 5.

A point is not a finding: no check produced it. One with quotes shows where they are printed, and
one without says that nobody checked it. memo_kit.py and slide_kit.py draw them, for every design.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from fineprint.contract import Citation

TITLE = "Points from the discussion"
ABOUT = "These points were added from the chat. They are not findings of the review."
NOT_CHECKED = "Added by the reviewer. Not checked against the documents."


class Addition(BaseModel):
    number: int = Field(description="To take it out again")
    text: str
    where: Literal["memo", "slides", "both"]
    citations: list[Citation] = Field(default_factory=list, description="Empty: not checked against the documents")

    @property
    def label(self) -> str:
        """'P2', because a number alone would look like the number of a finding."""
        return f"P{self.number}"


def points_for(kind: Literal["memo", "slides"], additions: list[Addition]) -> list[Addition]:
    return [a for a in additions if a.where in (kind, "both")]
