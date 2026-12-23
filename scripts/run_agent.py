"""Run the real agent on the borrower. Needs Ollama running."""
from fineprint import config
from fineprint.agent.run import CreditReview
from fineprint.agent.state import Claim, Decision

config.UPLOAD_DIR = config.ROOT / "data" / "eval" / "package"


def ask_human(claims: list[Claim]) -> dict[str, Decision]:
    """Show each claim and ask whether the agent's result is right."""
    decisions: dict[str, Decision] = {}
    for claim in claims:
        print(f"\n{claim.claim_id}: {claim.text}")
        print(f"  Label: {claim.status}")
        if claim.skeptic_verdict:
            print(f"  Skeptic: {claim.skeptic_verdict} - {claim.skeptic_note}")
        for e in claim.evidence:
            side = "for" if e.supports else "against"
            print(f'  {side}: "{e.citation.quote}" ({e.citation.source_id} {e.citation.locator})')
        answer = input("Is the agent's result right? (y/n) ").strip().lower()
        if answer in ("y", "n"):
            decisions[claim.claim_id] = "confirmed" if answer == "y" else "rejected"
    return decisions


print(f"Running {config.LLM_MODEL}. This can take several minutes...")
review = CreditReview()
waiting = review.start("Check this loan application before we lend.")
while waiting:
    waiting = review.decide(ask_human(waiting))

print(f"\n{len(review.findings)} findings")
for f in review.findings:
    print(f"\n[{f.severity}] {f.title} ({f.type}, {f.check_id or 'no check'})")
    print(f"  {f.explanation}")
    print(f"  Ask the borrower: {f.follow_up}")
print("\nNot checked:")
for name, reason in review.not_checked.items():
    print(f"  {name}: {reason}")
print(f"\nLog files are in {config.RUN_DIR}")