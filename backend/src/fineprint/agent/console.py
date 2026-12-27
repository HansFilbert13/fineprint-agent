"""Shows a run in the terminal. The scripts share it until there is a real screen."""
from __future__ import annotations

from fineprint.agent.run import CreditReview
from fineprint.agent.state import Claim, Decision


def show_claim(claim: Claim) -> None:
    print(f"\n{claim.claim_id}: {claim.text}")
    print(f"  About: {claim.rule_id or claim.check_id or 'no check'}")
    print(f"  Label: {claim.status}")
    if claim.unproven:
        print(f"  Check these numbers, the quoted pages do not print them: {', '.join(claim.unproven)}")
    if claim.skeptic_verdict:
        print(f"  Skeptic: {claim.skeptic_verdict} - {claim.skeptic_note}")
    for e in claim.evidence:
        side = "for" if e.supports else "against"
        print(f'  {side}: "{e.citation.quote}" ({e.citation.source_id} {e.citation.locator})')


def ask_human(claims: list[Claim]) -> dict[str, Decision]:
    """List what is kept without asking. Show each other claim and ask whether it is right."""
    print("\nCheck each result. y = correct, keep it in the report. n = wrong, remove it. b = go back one.")
    print("'against' means a document disagrees with the borrower, not that the agent is wrong.")
    decisions: dict[str, Decision] = {}
    rest = [c for c in claims if c.handling in ("kept", "unsure")]
    claims = [c for c in claims if c not in rest]
    if rest:
        unsure = [c for c in rest if c.handling == "unsure"]
        print(f"\n{len(rest)} results are kept without asking you, {len(unsure)} of them not fully confirmed:")
        for claim in rest:
            print(f"  {'(not fully confirmed) ' if claim in unsure else ''}{claim.text}")
    number = 0
    while number < len(claims):
        claim = claims[number]
        show_claim(claim)
        answer = input("Is this correct, and do the quotes prove it? (y = keep, n = remove, b = back) ").strip().lower()
        if answer == "b":
            number = max(0, number - 1)
        elif answer in ("y", "n"):
            decisions[claim.claim_id] = "confirmed" if answer == "y" else "rejected"
            number += 1
    return decisions


def show_result(review: CreditReview) -> None:
    print(f"\n{len(review.findings)} findings")
    for f in review.findings:
        print(f"\n[{f.severity}] {f.title} ({f.type}, {f.check_id or 'no check'})")
        print(f"  {f.explanation}")
        print(f"  Ask the borrower: {f.follow_up}")
    for heading, items in (
        ("Extra ratios, shown without a judgement", review.measures),
        ("Checked, no issue found", review.passed),
        ("Not checked", review.not_checked),
    ):
        print(f"\n{heading}:")
        for name, text in items.items():
            print(f"  {name}: {text}")


def take_questions(review: CreditReview) -> None:
    """Let the user ask about the finished review until they press Enter."""
    while question := input("\nAsk a question about this review, or press Enter to finish: ").strip():
        answered = review.ask(question)
        print(answered.answer)
        for c in answered.citations:
            print(f'  "{c.quote}" ({c.source_id} {c.locator})')
