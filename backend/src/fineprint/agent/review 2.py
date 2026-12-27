"""The human pause: the analyst confirms or rejects every claim."""
from __future__ import annotations

from typing import get_args

from langgraph.types import interrupt

from fineprint.agent.state import Claim, Decision, RunState


def priority(claim: Claim) -> int:
    """0 = look at this first, 1 = weak evidence, 2 = no problem found."""
    if claim.status == "contradicted" or claim.skeptic_verdict in (
        "does_not_support",
        "conflicts",
    ):
        return 0
    if claim.status != "verified" or claim.skeptic_verdict != "supports":
        return 1
    return 2


def human_review(state: RunState) -> dict:
    """Pause until the analyst has decided on every claim."""
    claims = sorted(state.claims, key=priority)
    decisions: dict[str, Decision] = {}
    while waiting := [c for c in claims if c.claim_id not in decisions]:
        answer = interrupt([c.model_dump(mode="json") for c in waiting])
        decisions |= {k: v for k, v in answer.items() if v in get_args(Decision)}
    return {
        "claims": [
            c.model_copy(update={"human_decision": decisions[c.claim_id]}) for c in claims
        ]
    }
    