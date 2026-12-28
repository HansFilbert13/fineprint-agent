"""Reads one PDF page that is hard to read. AREA 2 owns this file.

- a scan is read with Tesseract, if that free program is installed. It runs on this
  computer, so no picture is sent anywhere. Each scan is read twice, and a figure is
  kept only if both readings agree. If not, it is shown as [unclear]. A person must
  still check: in our test on 40 pages of Hong Kong filings, 4 of 3,400 amounts were
  wrong and 1 in 8 was unclear or missing
- a page whose letters have no names in the file, such as (cid:12), is read like a scan
- a page printed sideways is turned first
- text nobody can see, such as white on white, is taken out and marked
- two columns of sentences are read one after the other
- words printed close together are split, and the dots before a figure are dropped
"""
from __future__ import annotations

import io
import math
import re
import shutil
import subprocess
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

SCAN_NOTE = "[Read from a scan by a program, so check every figure against the original]"
HIDDEN_NOTE = "[Hidden text on this page:"
UNREAD_NOTE = "[This page is a picture and we could not read the words in it]"
LITTLE_TEXT = 20  # words. A scan can still carry a page number or a stamp
OCR_SECONDS = 90
# Each scan is read at two sizes. At the same size, both readings make the same
# mistake: on 40 pages of Hong Kong filings, 12 wrong amounts got through and not 1.
OCR_READS = ((300, "11"), (220, "6"))  # (dots per inch, Tesseract page mode)
# A gap wider than 12% of the letter size starts a new word. The default of 3 points
# glues words together in many Hong Kong filings ("TheStockExchangeofHongKong").
SPACING = {"x_tolerance_ratio": 0.12}


# ------------------------------------ scans ------------------------------------


@lru_cache(maxsize=1)
def _ocr_languages() -> str:
    """Languages Tesseract can read here, such as eng+chi_tra. "" if it is not installed."""
    if not shutil.which("tesseract"):
        return ""
    listed = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True, timeout=20)
    known = (listed.stdout + listed.stderr).split()
    return "+".join(name for name in ("eng", "chi_tra", "chi_sim") if name in known)


def _is_picture(page, text: str) -> bool:
    """True if the words are only in a picture, or if the file does not say which letters it shows."""
    if _has_unnamed_letters(text):
        return True
    size = max((i["width"] * i["height"] for i in page.images), default=0)
    is_large = size > 0.5 * page.width * page.height
    return size > 0 and (not text.strip() or (is_large and len(text.split()) < LITTLE_TEXT))


def _has_unnamed_letters(text: str) -> bool:
    unnamed = text.count("(cid:")
    return unnamed > 20 and unnamed * 5 > len(re.sub(r"\(cid:\d+\)|\s", "", text))


def can_read_scans() -> bool:
    return bool(_ocr_languages())


@lru_cache(maxsize=500)
def _scan_words(path: Path, modified: int, number: int) -> list[dict]:
    """Read a scanned page twice. Returns words in reading order, or [] without Tesseract."""
    if not _ocr_languages():
        return []
    import pdfplumber

    readings = []
    with pdfplumber.open(path) as pdf:
        for dpi, mode in OCR_READS:
            picture = io.BytesIO()
            _without_lines(pdf.pages[number - 1].to_image(resolution=dpi).original.convert("L")).save(picture, "PNG")
            try:
                readings.append(_run_tesseract(picture.getvalue(), mode, dpi))
            except subprocess.SubprocessError:  # it failed or took too long
                return []
    first, second = readings
    for word in first:
        if re.search(r"\d", word["text"]) and not _agrees(word, second):
            word["text"] = "[unclear]"  # a missing figure is safer than a wrong one
    # A figure that only the second reading saw must not go missing without a trace.
    only_second = []
    for word in (w for w in second if re.search(r"\d", w["text"])):
        there = [f for f in first if _same_place(word, f)]
        if not there:
            only_second.append(word)
        elif len(there) == 1 and len(there[0]["text"]) <= 2 and not re.search(r"\d", there[0]["text"]):
            there[0]["text"] = "[unclear]"  # one reading says 5, the other says a letter
    return _in_rows(first + [{**w, "text": "[unclear]"} for w in only_second])


def _without_lines(picture):
    """Erase the ruled lines of tables, which Tesseract mistakes for letters."""
    import numpy as np
    from PIL import Image

    grey = np.array(picture)
    dark, longest_letter = grey < 150, 90  # dots
    for marks, image in ((dark, grey), (dark.T, grey.T)):
        for n in np.flatnonzero(marks.sum(1) >= longest_letter):
            edges = np.flatnonzero(np.diff(np.concatenate(([0], marks[n].astype(np.int8), [0]))))
            for start, end in zip(edges[::2], edges[1::2]):
                if end - start >= longest_letter:
                    image[max(0, n - 1) : n + 2, start:end] = 255
    return Image.fromarray(grey)


_UNIT = re.compile(r"\b(HK|US|RMB)([S$§]{0,2})([’'‘]?)[O0]{3}\b")  # HKS'O00 and HKS$000 are a badly read HK$'000
_SPLIT_FIGURE = re.compile(r"\(?\d{1,3}(, \d{3})+\)?")


def _run_tesseract(picture: bytes, mode: str, dpi: int) -> list[dict]:
    done = subprocess.run(
        ["tesseract", "stdin", "stdout", "-l", _ocr_languages(), "--psm", mode, "--dpi", str(dpi), "tsv"],
        input=picture, capture_output=True, check=True, timeout=OCR_SECONDS,
    )
    words = []
    for line in done.stdout.decode("utf-8", errors="replace").splitlines()[1:]:
        parts = line.split("\t")
        if len(parts) > 11 and parts[11].strip() and float(parts[10]) >= 0:
            left, top, width, height = (int(x) * 72 / dpi for x in parts[6:10])
            text = _UNIT.sub(lambda m: f"{m[1]}{m[2] and '$'}{m[3]}000", parts[11].strip())
            words.append({"text": text, "x0": left, "x1": left + width, "top": top, "bottom": top + height})
    return _join_figures(words)


def _join_figures(words: list[dict]) -> list[dict]:
    """Join "12," and "400", which is how Tesseract reads 12,400 in some fonts.

    Only if no other word is near, because "sections 336, 352 and 571" is a list.
    """

    def gap(a: dict, b: dict) -> float:
        """Space between two words, in letter heights. Large if they are on different lines."""
        if min(a["bottom"], b["bottom"]) <= max(a["top"], b["top"]):
            return 99
        return max(b["x0"] - a["x1"], a["x0"] - b["x1"]) / max(a["bottom"] - a["top"], 1)

    joined: list[dict] = []
    n = 0
    while n < len(words):
        end = n + 1
        while end < len(words) and words[end - 1]["text"][-1] == "," and 0 <= gap(words[end - 1], words[end]) < 0.9:
            end += 1
        parts = words[n:end]
        text = " ".join(w["text"] for w in parts)
        others = words[max(0, n - 3) : n] + words[end : end + 3]
        if _SPLIT_FIGURE.fullmatch(text) and all(min(gap(o, parts[0]), gap(parts[-1], o)) > 1.2 for o in others):
            joined.append({
                "text": text.replace(" ", ""), "x0": parts[0]["x0"], "x1": parts[-1]["x1"],
                "top": min(w["top"] for w in parts), "bottom": max(w["bottom"] for w in parts),
            })
            n = end
        else:
            joined.append(words[n])
            n += 1
    return joined


def _same_place(a: dict, b: dict) -> bool:
    """True if two words cover at least half of each other."""

    def overlap(low: str, high: str) -> bool:
        shared = min(a[high], b[high]) - max(a[low], b[low])
        return shared > 0.5 * min(a[high] - a[low], b[high] - b[low])

    return overlap("x0", "x1") and overlap("top", "bottom")


# What a badly read figure looks like: $46,141 for 546,141, 0,946,000 or 12,34.
# 4.351 is also nearly always a badly read 4,351.
_MISREAD = re.compile(r"(?<![A-Z])[$§€£&]\d|[A-Za-z][S§]\d|(?<!\d)0\d{0,2},\d|\d\.\d{3},|\d,\d{1,2}(?!\d)|\d,\d{4}")


def _agrees(word: dict, others: list[dict]) -> bool:
    """True if the other reading has the same figure in the same place."""

    def figure(w: dict) -> str:
        return re.sub(r"[^\d.,%]", "", w["text"]).strip(".,")

    if _MISREAD.search(word["text"]) or re.fullmatch(r"\d{1,3}(\.\d{3})+", figure(word)):
        return False
    return any(figure(o) == figure(word) and _same_place(word, o) for o in others)


_CHINESE = re.compile(r"[\u3000-\u303f\u4e00-\u9fff\uff00-\uffef]+")


def _in_rows(words: list[dict]) -> list[dict]:
    """Sort words into printed rows, also when the page was scanned slightly tilted."""
    rows: list[list[dict]] = []
    for word in sorted(words, key=lambda w: w["x0"]):
        middle = (word["top"] + word["bottom"]) / 2
        height = word["bottom"] - word["top"]
        near = [(abs((r[-1]["top"] + r[-1]["bottom"]) / 2 - middle), n) for n, r in enumerate(rows)]
        distance, n = min(near, default=(math.inf, -1))
        if distance < 0.5 * max(height, 6):
            rows[n].append(word)
        else:
            rows.append([word])
    rows.sort(key=lambda r: sum(w["top"] for w in r) / len(r))
    for row in rows:
        top, bottom = min(w["top"] for w in row), max(w["bottom"] for w in row)
        for word in row:
            word["top"], word["bottom"] = top, bottom
    ordered: list[dict] = []
    for word in (word for row in rows for word in row):
        last = ordered[-1] if ordered else None
        # Tesseract splits Chinese into single characters. Join them again.
        if (
            last and last["top"] == word["top"] and _CHINESE.fullmatch(last["text"]) and _CHINESE.fullmatch(word["text"])
            and word["x0"] - last["x1"] < 0.8 * (word["bottom"] - word["top"])
        ):
            last["text"], last["x1"] = last["text"] + word["text"], word["x1"]
        else:
            ordered.append(word)
    return ordered


def _scan_text(words: list[dict]) -> str:
    rows: dict[float, list[str]] = {}
    for word in words:  # already in reading order. Words in a row have the same top
        rows.setdefault(word["top"], []).append(word["text"])
    return "\n".join(" ".join(row) for row in rows.values())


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


def _may_be_white(char: dict) -> bool:
    color = char.get("non_stroking_color")
    if color is None:
        return False
    values = tuple(color) if isinstance(color, (list, tuple)) else (color,)
    if not values or not all(isinstance(v, (int, float)) for v in values):
        return False
    if char.get("ncs") in ("Separation", "DeviceN"):
        # The number is an amount of ink, and the ink can have any color. The picture decides.
        return max(values) < 0.05 or min(values) > 0.95
    return max(values) < 0.05 if len(values) == 4 else min(values) > 0.95


def _hidden_letters(path: Path, page) -> set[tuple]:
    """Letters that are tiny, or white with nothing behind them.

    White on a dark heading is normal, so we look at how the page is drawn.
    """
    letters = [c for c in page.chars if c["text"].strip()]
    hidden = {_place(c) for c in letters if c["size"] < 2}
    white = [c for c in letters if _may_be_white(c) and _place(c) not in hidden]
    if not white or page.rotation:
        return hidden
    import pymupdf

    zoom = 2
    with pymupdf.open(path) as pdf:
        sheet = pdf[page.page_number - 1]
        # Letters are measured from the edge of the paper, so draw the print margin too.
        sheet.set_cropbox(sheet.mediabox)
        drawn = sheet.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), colorspace=pymupdf.csGRAY)
    samples, stride = drawn.samples, drawn.stride  # each read copies the whole picture
    for c in white:
        x0, x1 = max(0, int(c["x0"] * zoom)), min(drawn.width, int(c["x1"] * zoom) + 1)
        y0, y1 = max(0, int(c["top"] * zoom)), min(drawn.height, int(c["bottom"] * zoom) + 1)
        shades = [v for y in range(y0, y1) for v in samples[y * stride + x0 : y * stride + x1]]
        if shades and min(shades) > 235:
            hidden.add(_place(c))
    return hidden


def _place(char: dict) -> tuple:
    return round(char["x0"], 2), round(char["top"], 2), char["text"]


# ------------------------------------ dots ---------------------------------------


def _without_leaders(page):
    """Remove the dots that lead from a label to its figure: "Inventories ........ 41,000".

    Some files draw them with a sign that has no letter, which reads as (cid:3).
    """
    runs: list[list[dict]] = []
    for char in page.chars:
        if char["text"].isspace():
            continue
        last = runs[-1][-1] if runs else None
        if last and char["text"] == last["text"] and abs(char["top"] - last["top"]) < 1:
            runs[-1].append(char)
        else:
            runs.append([char])
    dots = {id(c) for run in runs if len(run) > 3 and run[0]["text"] in ".·…․" for c in run}
    signs = {(c["text"], c["fontname"]) for run in runs if len(run) > 3 and run[0]["text"][:5] == "(cid:" for c in run}
    if not dots and not signs:
        return page
    return page.filter(lambda o: id(o) not in dots and (o.get("text"), o.get("fontname")) not in signs)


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


def _is_one_block(words: list[dict]) -> bool:
    """True if the lines start at the same place and have no wide gaps.

    A table with sentences in its cells has gaps. Splitting it would separate a
    name from the amount in the same row.
    """
    lines: dict[int, list[dict]] = {}
    for word in words:
        lines.setdefault(round(word["bottom"] / 3), []).append(word)
    rows = [sorted(line, key=lambda w: w["x0"]) for line in lines.values()]
    gaps = sum(any(b["x0"] - a["x1"] > 1.5 * (a["bottom"] - a["top"]) for a, b in zip(r, r[1:])) for r in rows)
    starts = [r[0]["x0"] for r in rows]
    edge = max(sum(abs(x - start) < 4 for x in starts) for start in starts)
    return gaps <= 0.1 * len(rows) and edge >= 0.5 * len(rows)


def _text_inside(page, box: tuple) -> str:
    """Text of the letters whose middle is in the box. page.crop would cut letters on the edge in two."""
    left, top, right, bottom = box

    def inside(o: dict) -> bool:
        x, y = (o["x0"] + o["x1"]) / 2, (o["top"] + o["bottom"]) / 2
        return left <= x < right and top <= y < bottom

    return page.filter(lambda o: o.get("object_type") == "char" and inside(o)).extract_text(**SPACING) or ""


def _split_columns(page) -> str | None:
    """Text of a page with two columns of sentences, or None if it is not one.

    Accounts also have a gap in the middle, between labels and figures. Those
    must stay on one line, so both sides have to look like sentences.
    """
    words = page.extract_words(**SPACING)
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
            if best and len(inside) <= best[0]:
                continue
            if all(_is_sentences(side) and _is_one_block(side) for side in (left, right)):
                best = (len(inside), x, top, bottom)
    if best is None:
        return None
    _, x, top, bottom = best
    boxes = [(x0, y0, x1, top), (x0, top, x, bottom), (x, top, x1, bottom), (x0, bottom, x1, y1)]
    texts = [_text_inside(page, box) for box in boxes]
    split = "\n".join(text for text in texts if text)
    # Never lose, repeat or cut a word: the letters must be the same as before.
    whole = page.extract_text(**SPACING) or ""
    return split if sorted("".join(split.split())) == sorted("".join(whole.split())) else None


class _Clean(NamedTuple):
    page: object  # turned upright, without hidden text and leading dots
    text: str
    hidden: str  # the words nobody can see


@contextmanager
def _clean(path: Path, page):
    with upright(path, page) as turned:
        hidden = _hidden_letters(path, turned) if turned is page else set()
        shown, words = turned, ""
        if hidden:
            shown = turned.filter(lambda o: o.get("object_type") != "char" or _place(o) not in hidden)
            only = turned.filter(lambda o: o.get("object_type") == "char" and (_place(o) in hidden or o["text"] == " "))
            words = " ".join((only.extract_text(**SPACING) or "").split())
        shown = _without_leaders(shown)
        yield _Clean(shown, _split_columns(shown) or shown.extract_text(**SPACING) or "", words)


def read_page(path: Path, modified: int, page, read_scans: bool = True) -> str:
    """The text of one PDF page, in the order a person would read it.

    Starts with SCAN_NOTE if a program read it from a picture. Holds UNREAD_NOTE if
    there is a picture of words that could not be read.
    """
    with _clean(path, page) as clean:
        text = clean.text
        if clean.hidden:
            text += f"\n{HIDDEN_NOTE} {clean.hidden}]"
    if not _is_picture(page, text):
        return text
    printed = "" if _has_unnamed_letters(text) else text.strip()  # such as a page number
    scanned = _scan_text(_scan_words(path, modified, page.page_number)) if read_scans else ""
    if not scanned:
        return f"{printed}\n{UNREAD_NOTE}" if printed else ""
    missing = [line for line in printed.splitlines() if "".join(line.split()) not in "".join(scanned.split())]
    return "\n".join([SCAN_NOTE, scanned, *missing])


@contextmanager
def open_page(path: Path, modified: int, page):
    """Yields (page, words) to look for tables. page is None if it is a scan."""
    with _clean(path, page) as clean:
        if _is_picture(page, clean.text):
            yield None, [dict(w) for w in _scan_words(path, modified, page.page_number)]
        else:
            yield clean.page, clean.page.extract_words(**SPACING)
