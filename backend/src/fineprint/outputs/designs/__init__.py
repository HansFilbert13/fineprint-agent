"""The designs an analyst can choose for the memo and the slides. AREA 5.

A design changes how the files look, never what they say. Each one is a file in this folder
with a SlideDeck and a PageMemo. To add one: write that file, add it to DESIGNS, and add it to
frontend/src/lib/designs.ts with a picture in frontend/public/designs/. The menu there shows them
in groups of six.
"""
from __future__ import annotations

from importlib import import_module
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from fineprint.outputs.memo_kit import Memo
    from fineprint.outputs.slide_kit import Deck

DESIGNS = {
    "swiss-grid": "Swiss Grid",
    "data-desk": "Data Desk",
    "redline": "Redline",
    "night-desk": "Night Desk",
    "front-page": "Front Page",
    "house-style": "House Style",
    "split-brief": "Split Brief",
    "paper-trail": "Paper Trail",
    "risk-tiles": "Risk Tiles",
    "one-line": "One Line",
    "ledger": "Ledger",
    "gallery": "Gallery",
    "harbour-dusk": "Harbour Dusk",
    "monolith": "Monolith",
    "quayside": "Quayside",
    "high-ground": "High Ground",
    "coastline": "Coastline",
    "glass-house": "Glass House",
}
DEFAULT_DESIGN = "house-style"  # looks like the website


def _load(design: str):
    if design not in DESIGNS:
        raise ValueError(f"unknown design '{design}'. Choose from {', '.join(DESIGNS)}")
    return import_module(f"fineprint.outputs.designs.{design.replace('-', '_')}")


def memo_class(design: str) -> type[Memo]:
    return _load(design).PageMemo


def deck_class(design: str) -> type[Deck]:
    return _load(design).SlideDeck
