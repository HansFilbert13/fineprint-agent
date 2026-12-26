"""Check one company from its own folder. Nothing is sent to Langfuse.

python scripts/check_company.py path/to/folder

Use one folder for each borrower, so files of two companies are never mixed.
"""
import argparse
from pathlib import Path

from fineprint import config
from fineprint.agent.console import ask_human, show_result, take_questions
from fineprint.agent.run import CreditReview
from fineprint.outputs.files import save_files

parser = argparse.ArgumentParser()
parser.add_argument("folder", type=Path, help="holds the loan application and the annual report")
folder = parser.parse_args().folder.expanduser().resolve()
if not folder.is_dir():
    raise SystemExit(f"There is no folder at {folder}")
config.UPLOAD_DIR = folder

if config.LLM_PROVIDER != "ollama":
    hidden = "with codes instead of the names that code can find" if config.HIDE_NAMES else "WITH every name in them"
    print(f"The text of these files will be sent to {config.LLM_PROVIDER}, {hidden}.")
    print("Only go on if you are allowed to send them.")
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
print("\nFiles:", *save_files(review), sep="\n  ")
take_questions(review)
