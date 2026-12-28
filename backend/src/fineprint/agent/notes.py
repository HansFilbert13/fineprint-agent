"""What every agent left behind, as numbered notes for the main agent in the chat. AREA 1.

The Researcher's claims, the doubts of the Skeptic, the answers of the reviewer, the Writer's findings, each
ratio with its limit, what passed, what was not checked, and what was done. Code writes the notes from the
saved result, so an answer that names a note rests on what really happened.
"""
from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping

from pydantic import BaseModel, Field

from fineprint.agent.checks import CHECKS
from fineprint.agent.state import Claim, Decision, Ratio
from fineprint.contract import Citation, Finding, Rule
from fineprint.tools.finance import load_rules

HOW_IT_WORKS = (
    "How a review works. The Researcher reads the files and makes a claim for each statement of the borrower, with quotes. "
    "In a long package, every page is read in groups first, and the Researcher then studies the pages that matter. "
    "Code checks that each quote is printed on its page. The Skeptic sees only the claims and their quotes, and tries to find what "
    "is wrong. It can lower the trust in a claim, never raise it. The model copies the figures from the accounts, and code "
    "calculates the ratios and compares them with limits. A person answers the serious claims that are in doubt. The Writer words "
    "the findings. Code sets their severity and sources. The main agent, in the chat, answers questions and suggests actions, and "
    "changes nothing without the user's approval. Nobody here says whether to lend."
)
STATUS = {
    "verified": "backed by independent sources", "single_source": "only one side says it",
    "contradicted": "a source disagrees with the borrower", "unverifiable": "cannot be verified",
}
VERDICT = {
    "supports": "agrees that the quotes prove it", "partly_supports": "says the quotes prove only a part",
    "does_not_support": "says the quotes do not prove it", "conflicts": "says a quote or another claim disagrees",
}
HANDLING = {
    "ask": "a question for the reviewer, because it is serious and in doubt",
    "unsure": "kept without asking, but not fully confirmed", "kept": "kept without asking, because nothing raised a doubt",
}


class Note(BaseModel):
    title: str = Field(description="Shown under an answer that rests on it")
    text: str
    citations: list[Citation] = Field(default_factory=list)


def review_notes(
    claims: list[Claim], decisions: Mapping[str, Decision], findings: list[Finding], ratios: list[Ratio],
    measures: Mapping[str, str], passed: Mapping[str, str], not_checked: Mapping[str, str], ignored: Mapping[str, str],
    log: Iterable[str], tokens: int = 0, model: str = "",
) -> list[Note]:
    """Every note about one review. Only the first one if there was no review yet."""
    notes = [Note(title="How a review works", text=HOW_IT_WORKS)]
    rules = load_rules()
    written = {f.finding_id: (number, f) for number, f in enumerate(findings, 1)}  # numbered as on the screen
    if claims:
        notes.append(_totals(claims, decisions, findings))
    for claim in claims:
        notes.append(_claim(claim, decisions.get(claim.claim_id), written.pop(f"f-{claim.claim_id}", None), bool(findings), rules))
    notes += [Note(title=f"Finding {number}", text=_finding(number, f), citations=f.citations) for number, f in written.values()]
    for r in ratios:
        parts = [f"{r.name}: {r.value}", f"last year {r.before}" if r.before else "", r.verdict, f"compared with {r.based_on}" if r.based_on else ""]
        notes.append(Note(title=r.name, text=f"Ratio. {'. '.join(filter(None, parts))}. {r.meaning}"))
    if not ratios:  # a review from before there was a panel
        notes += [Note(title=name, text=f"Ratio. {name}: {value}") for name, value in measures.items()]
    known = {c.claim_id for c in claims}
    for name, result in passed.items():
        rule = rules.get(name.split(" (")[0])
        source = f" The limit comes from: {rule.source}" if rule else ""
        notes.append(Note(title="Checked, no issue found", text=f"Checked, no issue found. {'' if name in known else f'{_plain(name)}: '}{result}{source}"))
    notes += [
        Note(title="Not checked", text=f"Not checked. {_plain(name)}: {why}")
        for name, why in not_checked.items() if name not in known  # a removed claim already says so
    ]
    notes += [Note(title="Not read", text=f"Not read. {name}: {why}") for name, why in ignored.items()]
    if done := _work(log, tokens, model):
        notes.append(done)
    return notes


def _totals(claims: list[Claim], decisions: Mapping[str, Decision], findings: list[Finding]) -> Note:
    handled = Counter(HANDLING[c.handling or "ask"] for c in claims)
    status = Counter(STATUS[c.status] for c in claims)
    removed = sum(d == "rejected" for d in decisions.values())
    lines = [f"Totals. {len(claims)} claims", _count(status), _count(handled), f"{removed} removed by the reviewer"]
    if findings:
        lines += [f"{len(findings)} findings in the report", _count(Counter(f"{f.severity} severity" for f in findings))]
    return Note(title="Totals of the review", text=". ".join(lines) + ".")


def _count(counted: Counter[str]) -> str:
    return "; ".join(f"{number} {name}" for name, number in counted.most_common())


def _claim(claim: Claim, decision: Decision | None, written: tuple[int, Finding] | None, is_done: bool, rules: Mapping[str, Rule]) -> Note:
    rule = rules.get(claim.rule_id or claim.check_id or "")
    about = rule.title if rule else CHECKS.get(claim.check_id or "", "")
    lines = [f"{'Worked out by code' if claim.rule_id else 'Claim of the Researcher'}: {claim.text}"]
    lines += [f"It is about: {about}"] if about else []
    lines += [f"Severity: {claim.severity or 'not known'}. Result: {STATUS[claim.status]}"]
    if claim.skeptic_verdict or claim.skeptic_note:
        lines.append(f"The Skeptic {VERDICT.get(claim.skeptic_verdict or '', 'gave no verdict')}: {claim.skeptic_note}")
    lines += [f"Numbers that its pages do not print: {', '.join(claim.unproven)}"] if claim.unproven else []
    lines.append(f"Handling: {HANDLING[claim.handling or 'ask']}")
    if decision == "rejected":
        lines.append("The reviewer removed it, so it is not in the findings")
    elif decision == "confirmed":
        lines.append("The reviewer kept it")
    elif claim.handling == "ask" and not is_done:
        lines.append("The reviewer has not answered yet")
    if claim.rule_id and rule:
        lines.append(f"The limit comes from: {rule.source}")
    title = "A claim that the reviewer removed" if decision == "rejected" else "A claim without an issue" if is_done else "A claim in the review"
    if written:
        title = f"Finding {written[0]}"
        lines.append(_finding(*written))
    return Note(title=title, text="\n  ".join(lines), citations=[e.citation for e in claim.evidence])


def _finding(number: int, finding: Finding) -> str:
    return (
        f"Finding {number} in the report ({finding.severity} severity, {finding.type.replace('_', ' ')}): {finding.title}. "
        f"{finding.explanation} Question for the borrower: {finding.follow_up}"
    )


def _work(log: Iterable[str], tokens: int, model: str) -> Note | None:
    """What was done, from the lines of the log. Lines that differ only in their number are counted."""
    done = Counter(re.sub(r" \d+$", "s", line) if line.startswith(("Challenged", "Wrote finding", "Read part")) else line for line in log)
    if not done:
        return None
    lines = "; ".join(f"{line} ({times} times)" if times > 1 else line for line, times in done.items())
    used = f" Tokens used: {tokens:,}." if tokens else ""
    return Note(title="The log of the review", text=f"What the agents did, in order: {lines}.{f' Model: {model}.' if model else ''}{used}")


def _plain(name: str) -> str:
    return name.replace("_", " ").capitalize()
