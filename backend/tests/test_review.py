"""Which claims a person must look at, and what happens to the others."""
import pytest

from fineprint.agent.review import handling, is_likely_true, sort_claims
from fineprint.agent.skeptic import NO_ANSWER
from fineprint.agent.state import Claim, Evidence
from fineprint.contract import Citation
from fineprint.tools.finance import load_rules

QUOTE = Evidence(citation=Citation(source_id="a.pdf", kind="upload", locator="p.1", quote="Revenue 1"), origin="auditor", supports=True)


def claim(**values) -> Claim:
    return Claim(**{"claim_id": "c1", "text": "x", "evidence": [QUOTE], "status": "single_source", "skeptic_verdict": "supports"} | values)


@pytest.mark.parametrize("values, expected", [
    ({}, True),
    ({"status": "contradicted"}, True),  # the documents disagree, and the quotes prove it
    ({"skeptic_verdict": "partly_supports"}, False),
    ({"skeptic_verdict": "does_not_support", "status": "unverifiable"}, False),
    ({"unproven": ["12"]}, False),
    ({"evidence": []}, False),
    ({"skeptic_verdict": None, "claim_id": "rule-gearing_high", "rule_id": "gearing_high"}, True),
    ({"skeptic_verdict": None, "claim_id": "compare-revenue", "check_id": "C01"}, True),
    ({"skeptic_verdict": None, "skeptic_note": NO_ANSWER}, False),  # the second check failed, so nobody questioned it
])
def test_likely_true(values, expected):
    assert is_likely_true(claim(**values)) == expected


@pytest.mark.parametrize("check, verdict, expected", [
    ("C04", "partly_supports", "ask"),
    ("going_concern_doubt", "conflicts", "ask"),
    ("C04", "supports", "kept"),
    ("C03", "partly_supports", "unsure"),
    ("C03", "supports", "kept"),
    (None, "partly_supports", "ask"),  # nobody knows how serious it is
    (None, "supports", "kept"),
])
def test_only_serious_doubts_are_questions(check, verdict, expected):
    assert sort_claims([claim(check_id=check, skeptic_verdict=verdict)])[0].handling == expected


def test_questions_first_and_no_fixed_number():
    doubts = [claim(claim_id=f"c{n}", check_id="C04", skeptic_verdict="conflicts") for n in range(40)]
    found = sort_claims([claim(claim_id="fine"), claim(claim_id="d", check_id="C03", skeptic_verdict="conflicts"), *doubts])
    assert [c.handling for c in found] == ["ask"] * 40 + ["unsure", "kept"]


def test_every_text_rule_has_a_severity():
    """Without one, each doubt about it would be a question."""
    assert all(rule.severity for rule in load_rules().values())
    assert handling(claim(skeptic_verdict="conflicts"), "low") == "unsure"
