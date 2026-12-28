"""Data passed between the steps of the agent. AREA 1 owns this file."""
from __future__ import annotations
from typing import Literal
from pydantic import BaseModel, Field
from fineprint.contract import Citation, Finding, Severity, Status

Verdict = Literal["supports", "partly_supports", "does_not_support", "conflicts"]
Decision = Literal["confirmed", "rejected"]
Handling = Literal["ask", "unsure", "kept"]  # who must look at a claim, see review.py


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
    severity: Severity | None = Field(default=None, description="Set before the review. None: not known")
    handling: Handling | None = Field(default=None, description="ask: a person must decide. unsure: kept, with a doubt")
    human_decision: Decision | None = None


class Ratio(BaseModel):
    """One ratio for the panel beside the review."""

    name: str
    value: str
    before: str = Field(default="", description="Last year, if it is known")
    meaning: str
    colour: Literal["green", "red"] | None = Field(default=None, description="None: no clear sign either way")
    verdict: str = Field(default="", description="The colour in words, for people who cannot see it")
    based_on: str = Field(default="", description="What the colour rests on")


class RunState(BaseModel):
    """Everything the agent knows during one run."""

    request: str
    missing_report: bool = Field(default=False, description="Code found no audited annual report in the files")
    plan: list[str] = Field(default_factory=list)
    sources: list[Source] = Field(default_factory=list)
    claims: list[Claim] = Field(default_factory=list)
    tool_calls: int = 0
    documents_read: list[str] = Field(default_factory=list)
    passed: dict[str, str] = Field(default_factory=dict)
    not_checked: dict[str, str] = Field(default_factory=dict)
    measures: dict[str, str] = Field(default_factory=dict, description="Shown to the user, never judged")
    ratios: list[Ratio] = Field(default_factory=list, description="Every ratio for the panel, see panel.py")
    findings: list[Finding] = Field(default_factory=list)