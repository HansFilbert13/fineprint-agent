"""Run the real agent on the borrower. Needs Ollama running, or LLM_PROVIDER=scnet."""
from fineprint import config
from fineprint.agent.console import ask_human, show_result
from fineprint.agent.run import CreditReview
from fineprint.outputs.files import save_files

config.UPLOAD_DIR = config.ROOT / "data" / "eval" / "package"

print(f"Running {config.LLM_MODEL} on {config.LLM_PROVIDER}. This can take several minutes...")
review = CreditReview(observe=True)  # synthetic company, so this is allowed
waiting = review.start("Check this loan application before we lend.")
while waiting:
    waiting = review.decide(ask_human(waiting))

show_result(review)
print("\nFiles:", *save_files(review), sep="\n  ")
print(f"Log files are in {config.RUN_DIR}")
