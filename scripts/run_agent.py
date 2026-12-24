"""Run the real agent on the borrower. Needs Ollama running, or LLM_PROVIDER=scnet."""
from fineprint import config
from fineprint.agent.run import CreditReview
from fineprint.agent.state import Claim, Decision

config.UPLOAD_DIR = config.ROOT / "data" / "eval" / "package"


def ask_human(claims: list[Claim]) -> dict[str, Decision]:
    """Show each claim and ask whether the agent's result is right."""
    decisions: dict[str, Decision] = {}
    print("\nCheck each result. y = correct, keep it in the report. n = wrong, remove it.")
    print("'against' means a document disagrees with the borrower, not that the agent is wrong.")
    for claim in claims:
        print(f"\n{claim.claim_id}: {claim.text}")
        print(f"  About: {claim.rule_id or claim.check_id or 'no check'}")
        print(f"  Label: {claim.status}")
        if claim.skeptic_verdict:
            print(f"  Skeptic: {claim.skeptic_verdict} - {claim.skeptic_note}")
        for e in claim.evidence:
            side = "for" if e.supports else "against"
            print(f'  {side}: "{e.citation.quote}" ({e.citation.source_id} {e.citation.locator})')
        answer = input("Is this correct, and do the quotes prove it? (y = keep, n = remove) ").strip().lower()
        if answer in ("y", "n"):
            decisions[claim.claim_id] = "confirmed" if answer == "y" else "rejected"
    return decisions


print(f"Running {config.LLM_MODEL} on {config.LLM_PROVIDER}. This can take several minutes...")
review = CreditReview(observe=True)  # synthetic company, so this is allowed
waiting = review.start("Check this loan application before we lend.")
while waiting:
    waiting = review.decide(ask_human(waiting))

print(f"\n{len(review.findings)} findings")
for f in review.findings:
    print(f"\n[{f.severity}] {f.title} ({f.type}, {f.check_id or 'no check'})")
    print(f"  {f.explanation}")
    print(f"  Ask the borrower: {f.follow_up}")
print("\nChecked, no issue found:")
for name, text in review.passed.items():
    print(f"  {name}: {text}")
print("\nNot checked:")
for name, reason in review.not_checked.items():
    print(f"  {name}: {reason}")
print(f"\nLog files are in {config.RUN_DIR}")