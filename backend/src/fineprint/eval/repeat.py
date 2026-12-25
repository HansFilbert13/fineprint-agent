"""Runs the agent on the test company several times and scores each run.

Every claim is kept without asking a person, so two runs can be compared. This
measures the agent alone. Only the scorer sees the answer key.
"""
from __future__ import annotations

import json
import time
from collections import Counter
from pathlib import Path

from fineprint.agent.llm import LLM
from fineprint.agent.run import CreditReview
from fineprint.eval.score import score

REQUEST = "Check this loan application before we lend."
SCORES = ("recall", "flag_recall", "precision", "valid_citations")


def count_tokens(log: Path) -> dict[str, int]:
    """Add up the tokens of every model call in a log, failed ones too."""
    total = {"input": 0, "output": 0}
    for line in log.read_text(encoding="utf-8").splitlines():
        for name, count in (json.loads(line).get("tokens") or {}).items():
            total[name] += count
    return total


def run_once(
    answer_key: dict, run_dir: Path, group: str, llm: LLM | None = None, observe: bool = True
) -> dict:
    """One full run. If it crashes, the result has an error instead of a score."""
    start = time.time()
    review = CreditReview(llm, run_dir=run_dir, observe=observe, group=group)
    result: dict = {"run_id": review.run_id, "error": None}
    try:
        waiting = review.start(REQUEST)
        while waiting:
            waiting = review.decide({c.claim_id: "confirmed" for c in waiting})
        result |= score(review.findings, answer_key)
        # c10 is a different claim in every run, so show the check and title instead.
        names = {f.finding_id: f"{f.check_id}: {f.title}" for f in review.findings}
        result["false_alarms"] = [names[i] for i in result["false_alarms"]]
        result["flag_recall"] = round(result["flags_found"] / result["flags_total"], 3)
        result["not_checked"] = review.not_checked
    except Exception as error:
        result["error"] = f"{type(error).__name__}: {error}"
    result["seconds"] = round(time.time() - start)
    result["tokens"] = count_tokens(review.trace.path)

    review.observer.score("finished", result["error"] is None)
    for name in SCORES:
        if result.get(name) is not None:
            review.observer.score(name, result[name])
    review.observer.flush()
    return result


def summarize(results: list[dict]) -> dict:
    """Average, lowest and highest score, and what was missed in how many runs."""
    done = [r for r in results if not r["error"]]
    summary: dict = {"runs": len(results), "finished": len(done)}
    for name in SCORES:
        values = [r[name] for r in done if r[name] is not None]
        if values:
            summary[name] = {
                "average": round(sum(values) / len(values), 3),
                "lowest": min(values),
                "highest": max(values),
            }
    for name in ("errors_missed", "flags_missed", "false_alarms"):
        summary[name] = dict(Counter(item for r in done for item in r[name]).most_common())
    return summary
