"""Scorer for the seeded-error test set. AREA 5 owns this folder.

The test set is a synthetic borrower package (fake company, fake documents)
with a known list of planted errors in data/eval/answer_key.yaml. The scorer
compares what the agent flagged with that key.

A planted error counts as found only if the finding has the right check and
cites a page that proves it. Red flags are matched by rule (and item) only.
"""
from __future__ import annotations

import re

from fineprint.contract import Citation, Finding
from fineprint.tools.documents import get_page
from fineprint.verify import quote_in_text


def _page(citation: Citation) -> int | None:
    match = re.match(r"p\.(\d+)", citation.locator)
    return int(match.group(1)) if match else None


def _is_valid(citation: Citation) -> bool:
    """True if the quote really is on the page it cites."""
    page = _page(citation)
    if page is None:
        return False
    result = get_page(citation.source_id, page)
    return result.ok and quote_in_text(citation.quote, result.data)


def _proves(finding: Finding, error: dict) -> bool:
    """True if the finding has the right check and cites a page that proves it."""
    pages = {(e["doc"], e["page"]) for e in error["evidence"]}
    cited = {(c.source_id, _page(c)) for c in finding.citations}
    return finding.check_id == error["check"] and bool(pages & cited)


def _item(finding: Finding) -> str | None:
    """Which figure a finding is about, such as cash. None if it does not say.

    The ratio step puts it at the end of the id: f-rule-significant_change-cash.
    """
    prefix = f"f-rule-{finding.check_id}-"
    if finding.finding_id.startswith(prefix):
        return finding.finding_id.removeprefix(prefix)
    return None


def _share(part: int, whole: int) -> float | None:
    return round(part / whole, 3) if whole else None


def score(findings: list[Finding], answer_key: dict) -> dict:
    """Compare the agent's findings with the answer key.

    Questions are counted on their own: they are not errors found, and not
    false alarms. Unclear means a finding needs an item, such as cash, but has none.
    """
    errors = answer_key["planted_errors"]
    flags = {(f["rule_id"], f.get("item")) for f in answer_key["expected_rule_flags"]}
    needs_item = {rule_id for rule_id, item in flags if item}
    # True, but a matter of judgement: no credit if reported, no penalty either.
    optional = {f["rule_id"] for f in answer_key.get("optional_rule_flags", [])}

    found_errors, found_flags = set(), set()
    correct, false_alarms, unclear, questions, extra = [], [], [], [], []
    for finding in findings:
        flag = (finding.check_id, _item(finding))
        proved = {e["id"] for e in errors if _proves(finding, e)}
        if finding.type == "question":
            questions.append(finding.finding_id)
        elif proved:
            found_errors |= proved
            correct.append(finding.finding_id)
        elif flag in flags:
            found_flags.add(flag)
            correct.append(finding.finding_id)
        elif finding.check_id in optional:
            extra.append(finding.finding_id)
        elif finding.check_id in needs_item and flag[1] is None:
            unclear.append(finding.finding_id)
        else:
            false_alarms.append(finding.finding_id)

    cited = [f for f in findings if any(c.kind == "upload" for c in f.citations)]
    valid = [
        f for f in cited if all(_is_valid(c) for c in f.citations if c.kind == "upload")
    ]
    return {
        "errors_found": len(found_errors),
        "errors_total": len(errors),
        "recall": _share(len(found_errors), len(errors)),
        "errors_missed": [e["id"] for e in errors if e["id"] not in found_errors],
        "flags_found": len(found_flags),
        "flags_total": len(flags),
        "flags_missed": sorted(f"{r} ({i})" if i else r for r, i in flags - found_flags),
        "precision": _share(len(correct), len(correct) + len(false_alarms)),
        "false_alarms": false_alarms,
        "unclear": unclear,
        "questions": questions,
        "optional_flags": extra,
        "valid_citations": _share(len(valid), len(findings)),
    }
