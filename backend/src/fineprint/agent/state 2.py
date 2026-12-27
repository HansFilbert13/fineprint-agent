"""Data passed between the steps of the agent. AREA 1 owns this file."""
from __future__ import annotations
from typing import Literal
from pydantic import BaseModel, Field
from fineprint.contract import Citation, Finding, Status

Verdict = Literal["supports", "partly_supports", "does_not_support", "conflicts"]
Decision = Literal["confirmed", "rejected"]


class Evidence(BaseModel):
    """One quote for or against a claim, and who originally said it."""

    citation: Citation
    origin: str = Field(description="Who said it, for example 'borrower' or 'auditor'")
    supports: bool = Field(description="True if it agrees with the claim")


class Source(BaseModel):
    """Text the LLM has read, and where it came from."""

    citation: Citation
    text: str
    is_page: bool = Field(default=False, description="True if text is a whole uploaded page")


class Claim(BaseModel):
    """One statement to check, plus everything we learn about it."""

    claim_id: str
    rule_id: str | None = Field(default=None, description="Set when code made it from a rule")
    check_id: str | None = Field(default=None, description="The check or red flag it is about")
    text: str
    evidence: list[Evidence] = Field(default_factory=list)
    unproven: list[str] = Field(default_factory=list, description="Numbers in text that no quoted page prints")
    status: Status = "unverifiable"
    skeptic_verdict: Verdict | None = None
    skeptic_note: str = ""
    human_decision: Decision | None = None


class RunState(BaseModel):
    """Everything the agent knows during one run."""

    request: str
    plan: list[str] = Field(default_factory=list)
    sources: list[Source] = Field(default_factory=list)
    claims: list[Claim] = Field(default_factory=list)
    tool_calls: int = 0
    documents_read: list[str] = Field(default_factory=list)
    passed: dict[str, str] = Field(default_factory=dict)
    not_checked: dict[str, str] = Field(default_factory=dict)
    measures: dict[str, str] = Field(default_factory=dict, description="Shown to the user, never judged")
    findings: list[Finding] = Field(default_factory=list)