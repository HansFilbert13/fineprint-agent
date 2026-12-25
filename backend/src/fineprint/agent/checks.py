"""The contradiction checks, in short. Full text: docs/contradiction_checks.md."""
from __future__ import annotations

from fineprint.contract import Severity

CHECKS = {
    "C01": "Revenue: loan application vs audited accounts",
    "C02": "Borrowings: loan application vs balance sheet vs notes",
    "C03": "Directors: loan application vs annual report and announcements",
    "C04": "Audit opinion: how management describes it vs the auditor's report",
    "C05": "Pledged assets: 'no pledged assets' claims vs notes on charges",
    "C06": "Profit trend: what the narrative says vs the figures",
    "C07": "Events after year end: going concern statement vs announcements",
    "C08": "Related party balances: the notes vs the loan application",
}

# Checks about something the application leaves out. No quote can disagree with a silence.
OMISSIONS = {"C08"}

# How serious each check is when it fails. Set by area 4, not by the LLM.
CHECK_SEVERITY: dict[str, Severity] = {
    "C01": "high",
    "C02": "high",
    "C03": "medium",
    "C04": "high",
    "C05": "high",
    "C06": "medium",
    "C07": "high",
    "C08": "medium",
}