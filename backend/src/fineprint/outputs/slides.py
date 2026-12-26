"""Slides output (PowerPoint). AREA 5 owns this folder.

A short committee deck from the same case as the memo. Built by code, never by
the LLM. Slides hold less than the memo, so each one says when something is left out.
The content is in slide_kit.py, and how it looks is in designs/.
"""
from __future__ import annotations

from pathlib import Path

from fineprint import config
from fineprint.outputs.case import Case
from fineprint.outputs.designs import DEFAULT_DESIGN, deck_class


def build_slides(case: Case, design: str = DEFAULT_DESIGN, folder: str | Path | None = None) -> str:
    """Write the deck as a PowerPoint file and return its path."""
    deck = deck_class(design)(case)
    deck.build()
    folder = Path(folder or config.RUN_DIR)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{case.run_id}-{design}-slides.pptx"
    deck.file.save(str(path))
    return str(path)
