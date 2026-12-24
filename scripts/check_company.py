"""Check one company from its own folder. Nothing is sent to Langfuse.

python scripts/check_company.py path/to/folder

Use one folder for each borrower, so files of two companies are never mixed.
"""
import argparse
from pathlib import Path

from fineprint import config
from fineprint.agent.console import ask_human, show_result, take_questions
from fineprint.agent.run import CreditReview
from fineprint.outputs.report import save_report

parser = argparse.ArgumentParser()
parser.add_argument("folder", type=Path, help="holds the loan application and the annual report")
folder = parser.parse_args().folder.expanduser().resolve()
if not folder.is_dir():
    raise SystemExit(f"There is no folder at {folder}")
config.UPLOAD_DIR = folder

if config.LLM_PROVIDER != "ollama":
    print(f"The text of these files will be sent to {config.LLM_PROVIDER}.")
    print("Our team rule: only made-up companies. Agree with the team before using anything else.")
    if input("Type yes to go on: ").strip().lower() != "yes":
        raise SystemExit("Stopped. Nothing was sent.")

review = CreditReview()
try:
    waiting = review.start("Check this loan application before we lend.")
except ValueError as error:
    raise SystemExit(str(error))
while waiting:
    waiting = review.decide(ask_human(waiting))

show_result(review)
report = save_report(
    config.RUN_DIR / f"{review.run_id}.docx", review.findings, review.measures, review.passed, review.not_checked
)
print(f"\nReport: {report}")
take_questions(review)
