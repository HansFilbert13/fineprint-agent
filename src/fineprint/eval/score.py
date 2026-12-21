"""Scorer for the seeded-error test set. AREA 5 owns this folder.

The test set is a synthetic borrower package (fake company, fake documents)
with a known list of planted errors in data/eval/answer_key.yaml. The scorer
compares what the agent flagged with that key.

Done when: score(findings, answer_key) returns recall (planted errors found),
precision (flags that were real) and the share of flags with a valid citation.
"""
from __future__ import annotations


def score(findings: dict, answer_key: dict) -> dict:
    raise NotImplementedError("area 5")
