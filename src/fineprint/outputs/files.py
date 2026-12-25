"""Makes the memo and the slides at the end of a run. AREA 5."""
from __future__ import annotations

from pathlib import Path

from fineprint import config
from fineprint.agent.run import CreditReview
from fineprint.outputs.case import Case
from fineprint.outputs.memo import build_memo, to_pdf
from fineprint.outputs.report import save_report
from fineprint.outputs.slides import build_slides


def save_files(review: CreditReview) -> list[str]:
    """Write the memo and the slides of a finished review. Returns their paths.

    A run takes minutes and a person's time, so a problem here must not lose it: the
    plain report is written instead, and scripts/make_outputs.py can try again later.
    """
    # The log does not say which model and folder were used, and the memo needs both.
    review.trace.add("settings", model=f"{config.LLM_MODEL} on {config.LLM_PROVIDER}", folder=config.UPLOAD_DIR)
    try:
        return make_files(Case.from_log(review.trace.path), review.trace.path.parent)
    except Exception as error:
        print(f"\nThe memo could not be made ({type(error).__name__}: {error}). Here is the plain report instead.")
        print(f"The run is safe. Try again later: python scripts/make_outputs.py --log {review.trace.path}")
        path = review.trace.path.with_suffix(".docx")
        return [str(save_report(path, review.findings, review.measures, review.passed, review.not_checked))]


def make_files(case: Case, folder: Path) -> list[str]:
    """The memo and the slides, with a PDF copy of each if LibreOffice is installed."""
    made = [build_memo(case, folder=folder), build_slides(case, folder=folder)]
    return made + [pdf for path in made if (pdf := to_pdf(path))]
