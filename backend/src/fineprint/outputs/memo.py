"""Memo output (Word and PDF). AREA 5 owns this folder.

Built by code, never by the LLM: the agent returns structured findings and this
module lays them out. The memo never says whether to lend. That is the bank's call.
The content is in memo_kit.py, and how it looks is in designs/.
"""
from __future__ import annotations

import shutil
import subprocess
import threading
from pathlib import Path

from fineprint import config
from fineprint.outputs.case import Case
from fineprint.outputs.designs import DEFAULT_DESIGN, memo_class

_converting = threading.Lock()  # LibreOffice cannot run twice at the same time


def build_memo(case: Case, design: str = DEFAULT_DESIGN, folder: str | Path | None = None) -> str:
    """Write the memo as a Word file and return its path."""
    memo = memo_class(design)(case)
    memo.build()
    memo.finish()
    folder = Path(folder or config.RUN_DIR)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{case.run_id}-{design}-memo.docx"
    memo.doc.save(str(path))
    return str(path)


def to_pdf(path: str | Path) -> str | None:
    """Make a PDF copy next to a Word or PowerPoint file. None if LibreOffice cannot do it."""
    mac = "/Applications/LibreOffice.app/Contents/MacOS/soffice"
    program = shutil.which("soffice") or (mac if Path(mac).exists() else None)
    if program is None:
        return None
    path = Path(path)
    try:
        with _converting:
            subprocess.run(
                [program, "--headless", "--convert-to", "pdf", "--outdir", str(path.parent), str(path)],
                check=True, capture_output=True, timeout=180,
            )
    except subprocess.SubprocessError:
        return None
    pdf = path.with_suffix(".pdf")
    return str(pdf) if pdf.exists() else None
