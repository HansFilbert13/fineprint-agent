"""The human pause: the analyst decides on the claims that need a person."""
from __future__ import annotations

from typing import get_args

from langgraph.types import interrupt

from fineprint.agent.checks import CHECK_SEVERITY
from fineprint.agent.state import Claim, Decision, Handling, RunState
from fineprint.contract import Rule, Severity
from fineprint.tools.finance import load_rules


def claim_severity(claim: Claim, rules: dict[str, Rule]) -> Severity | None:
    """How serious it is if true. None if the claim is about no known check, so nobody can say."""
    known = claim.rule_id or claim.check_id or ""
    rule = rules.get(known)
    return rule.severity if rule else CHECK_SEVERITY.get(known)


def is_calculated(claim: Claim) -> bool:
    """True if code made it from figures it found in the documents, so there was nothing to question."""
    return bool(claim.rule_id) or claim.claim_id.startswith("compare-")


def is_likely_true(claim: Claim) -> bool:
    """The quotes are in the documents, and nothing raised a doubt.

    A second check that did not answer is a doubt. It leaves no verdict, like a calculated claim.
    """
    if not claim.evidence or claim.unproven or claim.status == "unverifiable":
        return False
    return is_calculated(claim) if claim.skeptic_verdict is None else claim.skeptic_verdict == "supports"


def handling(claim: Claim, severity: Severity | None) -> Handling:
    """Who must look at it. Only a serious claim that may be wrong needs a person first.

    There is no fixed number of questions. A claim of unknown severity counts as serious.
    """
    if is_likely_true(claim):
        return "kept"
    return "ask" if severity in ("high", None) else "unsure"


def sort_claims(claims: list[Claim]) -> list[Claim]:
    """Each claim with who must look at it: first the questions, then the doubts, then the rest."""
    rules = load_rules()
    severities = [claim_severity(c, rules) for c in claims]
    sorted_out = [
        c.model_copy(update={"severity": severity, "handling": handling(c, severity)}) for c, severity in zip(claims, severities)
    ]
    return sorted(sorted_out, key=lambda c: ("ask", "unsure", "kept").index(c.handling))


def human_review(state: RunState) -> dict:
    """Pause until the analyst has answered every question and has seen the rest.

    It always pauses, also without questions, so nothing is written before a person says so.
    A claim that needs no answer is kept, unless the analyst removes it.
    """
    claims = sort_claims(state.claims)
    decisions: dict[str, Decision] = {}
    waiting = claims
    while waiting:
        answer = interrupt([c.model_dump(mode="json") for c in waiting])
        decisions |= {k: v for k, v in answer.items() if v in get_args(Decision)}
        waiting = [c for c in claims if c.handling == "ask" and c.claim_id not in decisions]
    return {
        "claims": [
            c.model_copy(update={"human_decision": decisions.get(c.claim_id, "confirmed")}) for c in claims
        ]
    }
