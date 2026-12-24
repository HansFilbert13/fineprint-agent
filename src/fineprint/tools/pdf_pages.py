"""Reads one PDF page that is hard to read. AREA 2 owns this file.

- a scan is read with Tesseract, if that free program is installed
- a page printed sideways is turned first
- text nobody can see, such as white on white, is taken out and marked
- two columns of sentences are read one after the other
"""
from __future__ import annotations

import io
import re
import shutil
import subprocess
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

SCAN_NOTE = "[Read from a scan by a program, so check every figure against the original]"
HIDDEN_NOTE = "[Hidden text on this page:"
LITTLE_TEXT = 20  # characters. A scan can still carry a page number
OCR_DPI = 300
OCR_SECONDS = 90


# ------------------------------------ scans ------------------------------------


@lru_cache(maxsize=1)
def _ocr_languages() -> str:
    """Languages Tesseract can read here, such as eng+chi_tra. "" if it is not installed."""
    if not shutil.which("tesseract"):
        return ""
    listed = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True, timeout=20)
    known = (listed.stdout + listed.stderr).split()
    return "+".join(name for name in ("eng", "chi_tra", "chi_sim") if name in known)


@lru_cache(maxsize=512)
def _read_scan(path: Path, modified: int, number: int) -> str:
    languages = _ocr_languages()
    if not languages:
        return ""
    import pymupdf

    with pymupdf.open(path) as pdf:
        picture = pdf[number - 1].get_pixmap(dpi=OCR_DPI).tobytes("png")
    try:
        done = subprocess.run(
            ["tesseract", "-", "-", "-l", languages, "--psm", "6"],
            input=picture, capture_output=True, timeout=OCR_SECONDS,
        )
    except subprocess.TimeoutExpired:
        return ""
    text = done.stdout.decode("utf-8", errors="replace").strip()
    return f"{SCAN_NOTE}\n{text}" if done.returncode == 0 and text else ""


# ------------------------------- sideways pages -------------------------------


def _reads_normally(char: dict) -> bool:
    a, b, *_ = char["matrix"]
    return a > 0 and abs(b) < abs(a) / 10


def _share_normal(page) -> float:
    letters = [c for c in page.chars if c["text"].strip()]
    return sum(map(_reads_normally, letters)) / len(letters) if letters else 1.0


@contextmanager
def upright(path: Path, page):
    """The page itself, or a turned copy if most of its text is sideways."""
    if _share_normal(page) >= 0.5:
        yield page
        return
    import pdfplumber
    import pymupdf

    best = (0.0, None)
    with pymupdf.open(path) as pdf:
        for turn in (0, 90, 180, 270):
            single = pymupdf.open()
            single.insert_pdf(pdf, from_page=page.page_number - 1, to_page=page.page_number - 1)
            single[0].set_rotation(turn)
            copy = single.tobytes()
            single.close()
            with pdfplumber.open(io.BytesIO(copy)) as turned:
                share = _share_normal(turned.pages[0])
            if share > best[0]:
                best = (share, copy)
    if best[1] is None:
        yield page
        return
    with pdfplumber.open(io.BytesIO(best[1])) as turned:
        yield turned.pages[0]


# ---------------------------------- hidden text ----------------------------------


def _is_white(color) -> bool:
    if color is None:
        return False
    values = tuple(color) if isinstance(color, (list, tuple)) else (color,)
    if not values or not all(isinstance(v, (int, float)) for v in values):
        return False
    return max(values) < 0.05 if len(values) == 4 else min(values) > 0.95


def _hidden_letters(path: Path, page) -> set[tuple]:
    """Letters that are tiny, or white with nothing behind them.

    White on a dark heading is normal, so we look at how the page is drawn.
    """
    letters = [c for c in page.chars if c["text"].strip()]
    hidden = {_place(c) for c in letters if c["size"] < 2}
    white = [c for c in letters if _is_white(c.get("non_stroking_color")) and _place(c) not in hidden]
    if not white or page.rotation:
        return hidden
    import pymupdf

    zoom = 2
    with pymupdf.open(path) as pdf:
        drawn = pdf[page.page_number - 1].get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), colorspace=pymupdf.csGRAY)
    for c in white:
        x0, x1 = max(0, int(c["x0"] * zoom)), min(drawn.width, int(c["x1"] * zoom) + 1)
        y0, y1 = max(0, int(c["top"] * zoom)), min(drawn.height, int(c["bottom"] * zoom) + 1)
        shades = [v for y in range(y0, y1) for v in drawn.samples[y * drawn.stride + x0 : y * drawn.stride + x1]]
        if shades and min(shades) > 235:
            hidden.add(_place(c))
    return hidden


def _place(char: dict) -> tuple:
    return round(char["x0"], 2), round(char["top"], 2), char["text"]


# ------------------------------------ columns ------------------------------------


def _line_count(words: list[dict]) -> int:
    return len({round(w["top"] / 3) for w in words})


def _is_sentences(words: list[dict]) -> bool:
    """True for a column of running text. Labels and figures are not sentences."""
    lines = _line_count(words)
    figures = sum(bool(re.match(r"[($\d-]*\d", w["text"])) for w in words)
    # Chinese has no spaces, so count its characters instead of words.
    chinese = sum(len(re.findall(r"[\u3400-\u9fff]", w["text"])) for w in words)
    return lines >= 6 and (
        (len(words) >= 4 * lines and figures <= 0.15 * len(words)) or (chinese >= 10 * lines and figures <= lines / 2)
    )


def _split_columns(page) -> str | None:
    """Text of a page with two columns of sentences, or None if it is not one.

    Accounts also have a gap in the middle, between labels and figures. Those
    must stay on one line, so both sides have to look like sentences.
    """
    words = page.extract_words()
    if sum(len(w["text"]) for w in words) < 200:
        return None
    x0, y0, x1, y1 = page.bbox
    best: tuple[int, float, float, float] | None = None
    for step in range(40, 61):
        x = x0 + page.width * step / 100
        # Headings run across the gap, so look between them.
        crossing = sorted((w["top"], w["bottom"]) for w in words if w["x0"] <= x + 3 and w["x1"] >= x - 3)
        edges = [y0, *(y for top_bottom in crossing for y in top_bottom), y1]
        for top, bottom in zip(edges[::2], edges[1::2]):
            inside = [w for w in words if w["top"] >= top and w["bottom"] <= bottom]
            left = [w for w in inside if w["x1"] < x]
            right = [w for w in inside if w["x0"] > x]
            if _is_sentences(left) and _is_sentences(right) and (best is None or len(inside) > best[0]):
                best = (len(inside), x, top, bottom)
    if best is None:
        return None
    _, x, top, bottom = best
    boxes = [(x0, y0, x1, top), (x0, top, x, bottom), (x, top, x1, bottom), (x0, bottom, x1, y1)]
    texts = [page.crop(box).extract_text() or "" for box in boxes if box[3] - box[1] > 1]
    return "\n".join(text for text in texts if text)


def read_page(path: Path, modified: int, page) -> str:
    """The text of one PDF page, in the order a person would read it."""
    with upright(path, page) as turned:
        hidden = _hidden_letters(path, turned) if turned is page else set()
        shown = turned
        if hidden:
            shown = turned.filter(lambda o: o.get("object_type") != "char" or _place(o) not in hidden)
        text = _split_columns(shown) or shown.extract_text() or ""
        if hidden:
            only = turned.filter(lambda o: o.get("object_type") == "char" and (_place(o) in hidden or o["text"] == " "))
            words = " ".join((only.extract_text() or "").split())
            text += f"\n{HIDDEN_NOTE} {words}]"
    if len(text.strip()) < LITTLE_TEXT and page.images:
        text = _read_scan(path, modified, page.page_number) or text
    return text
