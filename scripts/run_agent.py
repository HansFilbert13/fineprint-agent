"""Run the real agent on the borrower. Needs Ollama running."""
from fineprint import config
from fineprint.agent.run import run
from fineprint.agent.state import Claim, Decision

config.UPLOAD_DIR = config.ROOT / "data" / "eval" / "package"


def ask_human(claims: list[Claim]) -> dict[str, Decision]:
    """Show each claim and ask whether the agent's result is right."""
    decisions: dict[str, Decision] = {}
    for claim in claims:
        print(f"\n{claim.claim_id}: {claim.text}")
        print(f"  Label: {claim.status}")
        print(f"  Skeptic: {claim.skeptic_verdict} - {claim.skeptic_note}")
        for e in claim.evidence:
            side = "for" if e.supports else "against"
            print(f'  {side}: "{e.citation.quote}" ({e.citation.source_id} {e.citation.locator})')
        answer = input("Is the agent's result right? (y/n) ").strip().lower()
        if answer in ("y", "n"):
            decisions[claim.claim_id] = "confirmed" if answer == "y" else "rejected"
    return decisions


print(f"Running {config.LLM_MODEL}. This can take several minutes...")
findings = run("Check this loan application before we lend.", ask_human)

print(f"\n{len(findings)} findings")
for f in findings:
    print(f"\n[{f.severity}] {f.title} ({f.type}, {f.check_id or 'no check'})")
    print(f"  {f.explanation}")
    print(f"  Ask the borrower: {f.follow_up}")
print(f"\nLog files are in {config.RUN_DIR}")