"""A plain Word report of one run. AREA 5 owns this folder.

Built by code from the finished findings, never by the LLM. It is a first
version, so the user has a file to keep. The memo template is in memo.py.
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

from fineprint.contract import Finding, Rule
from fineprint.tools.finance import load_rules

NOTICE = (
    "This report lists what the documents show. It does not decide whether to lend. "
    "Limits are general warning levels, not rules for one industry. They suit banks, insurers and "
    "property developers less well."
)


def _add_finding(document, number: int, finding: Finding, rules: dict[str, Rule]) -> None:
    document.add_heading(f"{number}. {finding.title}", level=2)
    kind = finding.type.replace("_", " ")
    document.add_paragraph(f"Severity: {finding.severity}. Type: {kind}. Evidence: {finding.status.replace('_', ' ')}.")
    document.add_paragraph(finding.explanation)
    for citation in finding.citations:
        document.add_paragraph(f'"{citation.quote}" ({citation.source_id}, {citation.locator})', style="List Bullet")
    ask = document.add_paragraph()
    ask.add_run("Ask the borrower: ").bold = True
    ask.add_run(finding.follow_up)
    if finding.check_id in rules:
        document.add_paragraph(f"Where the rule comes from: {rules[finding.check_id].source}")


def save_report(
    path: Path,
    findings: list[Finding],
    measures: dict[str, str],
    passed: dict[str, str],
    not_checked: dict[str, str],
) -> Path:
    """Write the report and return its path."""
    import docx

    rules = load_rules()
    document = docx.Document()
    document.add_heading("Credit check report", level=0)
    document.add_paragraph(f"Date: {date.today():%d %B %Y}")
    document.add_paragraph(NOTICE)

    counts = [f"{sum(f.severity == s for f in findings)} {s}" for s in ("high", "medium", "low")]
    document.add_heading("Findings", level=1)
    document.add_paragraph(f"{len(findings)} findings: {', '.join(counts)}.")
    for number, finding in enumerate(findings, start=1):
        _add_finding(document, number, finding, rules)

    # What was not checked comes before what passed, so nobody misses it.
    for heading, items in (
        ("Not checked", not_checked),
        ("Extra ratios, shown without a judgement", measures),
        ("Checked, no issue found", passed),
    ):
        document.add_heading(heading, level=1)
        if not items:
            document.add_paragraph("Nothing to list.")
        for name, text in items.items():
            document.add_paragraph(f"{name}: {text}", style="List Bullet")

    path.parent.mkdir(parents=True, exist_ok=True)
    document.save(str(path))
    return path
