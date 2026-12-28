"""The memo or the slides after the user has changed them by hand. AREA 5.

The file that code made is never overwritten. The edited one is next to it, with "-edited" in its
name, and says that nobody has checked the changes against the sources.
"""
from __future__ import annotations

import io
from pathlib import Path

NOTE = "Edited by hand after the review. The changes were not checked against the sources."
KINDS = ("-memo", "-slides")  # how the names of the files end, see memo.py and slides.py


class CannotSave(Exception):
    """The message is for the user."""


def can_edit(path: Path) -> bool:
    return path.suffix in (".docx", ".pptx") and path.stem.endswith(KINDS)


def edited_path(path: Path) -> Path:
    """run-ledger-memo.docx becomes run-ledger-edited-memo.docx. The end stays, because it says what the file is."""
    start, kind = path.stem.rsplit("-", 1)
    return path.with_name(f"{start}-edited-{kind}{path.suffix}")


def save_edited(path: Path, content: bytes) -> Path:
    """Save what the editor gave back, next to the original at path."""
    target = edited_path(path)
    try:
        document = _open(path.suffix, content)
        _say_so(path.suffix, document)
        part = target.with_name(f"{target.name}.part")
        document.save(str(part))
    except Exception as error:  # a damaged file raises many kinds of errors
        raise CannotSave("The edited file could not be read, so nothing was saved. Your last saved version is still here.") from error
    part.replace(target)  # in one step, so a problem never leaves half a file
    return target


def _open(suffix: str, content: bytes):
    if suffix == ".docx":
        from docx import Document

        return Document(io.BytesIO(content))
    from pptx import Presentation

    slides = Presentation(io.BytesIO(content))
    if not len(slides.slides):
        raise ValueError("there are no slides left")
    return slides


def _say_so(suffix: str, document) -> None:
    """One small line at the end, once."""
    if suffix == ".docx":
        from docx.shared import Pt, RGBColor

        if any(NOTE in paragraph.text for paragraph in document.paragraphs):
            return
        run = document.add_paragraph().add_run(NOTE)
        run.italic, run.font.size, run.font.color.rgb = True, Pt(8), RGBColor(0x76, 0x76, 0x76)
        return
    from pptx.dml.color import RGBColor as Color
    from pptx.util import Inches, Pt as Points

    if any(shape.has_text_frame and NOTE in shape.text_frame.text for slide in document.slides for shape in slide.shapes):
        return
    last = document.slides[len(document.slides) - 1]
    box = last.shapes.add_textbox(Inches(0.3), Inches(0.05), Inches(9), Inches(0.28))
    box.text_frame.word_wrap = True  # or some programs center it
    run = box.text_frame.paragraphs[0].add_run()
    run.text = NOTE
    run.font.italic, run.font.size, run.font.color.rgb = True, Points(9), Color(0x8A, 0x8A, 0x8A)
