"""What the designs from Split Brief to Glass House share: the foot of a slide, the size of a quote, the plain parts of a memo. AREA 5.

It is not a design itself.
"""
from __future__ import annotations

import re
from math import floor, log10
from typing import Any

from fineprint.contract import Citation, Finding
from fineprint.outputs.case import shorten, split_result, to_number
from fineprint.outputs.memo_kit import Memo
from fineprint.outputs.slide_kit import Deck, Run
from fineprint.outputs.story import NO_FINDINGS, NO_LOAN, Gauge, Mismatch, Pair, Story, capital, count_word, place, short_name, signed
from fineprint.outputs.widths import count_lines, fit_size

SHORT = 45  # letters. A quote up to this long is shown large


def together(words: str, width: float, size: float, font: str, bold: bool = False) -> str:
    """Keep one word from standing alone on the second line: "… Trading / Holdings Limited"."""
    start, _, last = words.rpartition(" ")
    if start.count(" ") > 1 and count_lines(words, width, size, font, bold) == 2 and count_lines(start, width, size, font, bold) == 1:
        return f"{start}\u00a0{last}"
    return words


def in_money(value: float, unit: str) -> str:
    """28,000 in HK$ thousands is 'HK$28 million'. Without a known unit it stays '28,000'."""
    found = re.match(r"\s*(HK\$|US\$|[A-Z]{3}|RMB|[$€£¥])", unit)
    if not found:
        return f"{value:,.10g}"
    value *= 1000 if re.search(r"thousand|['’]000", unit) else 1_000_000 if re.search(r"million|['’]m", unit) else 1
    size, word = next(((s, w) for s, w in ((1e9, " billion"), (1e6, " million")) if value >= s), (1, ""))
    gap = " " if found[1].isalpha() else ""
    digits = f"{value / size:,.1f}" if word else f"{value:,.0f}"
    return f"{found[1]}{gap}{digits.removesuffix('.0')}{word}"


def difference(m: Mismatch) -> float | None:
    """How much more the application says than the accounts. None if they cannot be compared."""
    claimed, actual = to_number(m.claimed), to_number(m.actual)
    return None if m.change is None or claimed is None or actual is None else claimed - actual


def gap_title(story: Story) -> str:
    """'HK$28 million of claimed revenue is not in the accounts'."""
    m = story.mismatches[0]
    off = difference(m)
    if off is None or len(story.mismatches) > 2:
        return story.headline()
    name, money = m.label[:1].lower() + m.label[1:], in_money(abs(off), story.unit)
    return f"{money} of claimed {name} is not in the accounts" if off > 0 else f"{money} of {name} is left out of the application"


def unit_size(top: float, most: int) -> float:
    """What one square or block stands for: 1, 2 or 5 with zeros, so that there are at most this many of them."""
    if not top:
        return 0
    size = 10 ** floor(log10(top / most))
    return next(size * k for k in (1, 2, 5, 10, 20) if top / (size * k) <= most)


def loan_line(story: Story) -> tuple[str, str]:
    """('The borrower asks for HK$30 million.', 'Its papers do not agree.')."""
    amounts = set(re.findall(r"((?:HK\$|US\$|RMB|HKD|USD)\s?)([\d,]+(?:\.\d+)?)(\s(?:thousand|million|billion))?", story.loan()))
    asks = "The borrower asks for a loan." if story.loan() else ""
    if len(amounts) == 1:
        ((money, digits, size),) = amounts
        value = to_number(digits)
        asks = f"The borrower asks for {money}{digits}{size}."
        if value is not None and size.strip() != "billion":
            asks = f"The borrower asks for {in_money(value, money.strip() + size)}."
    if story.pairs:
        return asks, "Its papers do not agree."
    return asks, f"{' '.join(story.score())}." if story.total else NO_FINDINGS.split(".")[0] + "."


class FramedDeck(Deck):
    x, end = 0.667, 12.65  # where text starts and ends
    foot_style: dict[str, Any] = {"size": 11}
    foot_color = mark_color = number_color = "555555"  # the borrower, SAMPLE, the number of the slide

    def head(self, title: str | list[Run], x: float, y: float, w: float, lines: int, size: float, smallest: float = 14, **style: Any) -> None:
        """A new slide. Draw what is behind the title, then call place_title(). A list has words in other colours."""
        look = {**self.text_style, **style}
        words = title if isinstance(title, str) else "".join(r if isinstance(r, str) else r[0] for r in title)
        size = fit_size(words, w * 0.98, lines, size, smallest, look["font"], look.get("bold", False))
        if isinstance(title, str):
            title = together(title, w * 0.98, size, look["font"], look.get("bold", False))
        self.start(title, x, y, w, lines * size * 1.25 / 72, **{**style, "size": size})

    def foot(self, note: str = "", x: float | None = None, end: float | None = None, note_y: float = 6.68, note_w: float | None = None,
             y: float = 7.03, note_style: dict[str, Any] | None = None, **colors: str) -> None:
        """The borrower, the mark of a sample and the number of the slide, with a note above them."""
        x, end = self.x if x is None else x, self.end if end is None else end
        color, mark, number = (colors.get(n, getattr(self, f"{n}_color")) for n in ("foot", "mark", "number"))
        size = self.foot_style["size"]
        side = 2.7 if self.case.is_sample else 0.8
        room = end - x - side
        self.text(x, y, room, 0.22, shorten(self.case.borrower, int(room * 125 / size)), **self.foot_style, color=color)
        runs: list[Run] = [(f"{self.sample_mark()}      ", {"color": mark})] if self.case.is_sample else []
        self.text(end - side, y, side, 0.22, [*runs, str(len(self.file.slides))], **self.foot_style, color=number, align="r")
        wide = (end - x) if note_w is None else note_w
        look = {**self.foot_style, "color": color, **(note_style or {})}
        self.note_box = self.text(x, note_y, wide, 0.24, note, **{**look, "size": fit_size(note, wide, 2 if note_w else 1, look["size"], 8, self.text_style["font"])})

    def cover_foot(self, x: float, y: float, w: float, color: str, mark: str, **style: Any) -> None:
        """Every first slide says that this is not a decision."""
        sample = [(f"{self.sample_mark()}   ", {"color": mark})] if self.case.is_sample else []
        words = self.no_decision()
        size = fit_size(f"{self.sample_mark()}   {words}", w, 1, 10.5, 7, self.text_style["font"])
        self.text(x, y, w, 0.24, [*sample, words], **{"size": size, "color": color, **style})

    # Quotes

    def sides(self, pairs: list[Pair]) -> tuple[str, str]:
        """What to write above the two quotes. It names a document only if that is true for all of them."""
        accounts = self.case.key_figures[0].citation.source_id if self.case.key_figures else ""
        one = "The application" if all(self.story.speaker(p.one) == "application" for p in pairs) else "One document"
        other = "The accounts" if accounts and all(p.other.source_id == accounts for p in pairs) else "Another document"
        return one, other

    def sides_say(self, pairs: list[Pair]) -> tuple[str, str]:
        one, other = self.sides(pairs)
        return f"{one} says", f"{other} {'say' if other == 'The accounts' else 'says'}"

    def quote_size(self, quote: str, width: float, lines: int, large: float, size: float, smallest: float = 8, **style: Any) -> float:
        """Short quotes are large. A long one gets the largest size at which it fits."""
        look = {**self.text_style, **style}
        words, font = f"“{quote}”", (look["font"], look.get("bold", False))
        if len(quote) <= SHORT and count_lines(words, width * 0.97, large, *font) <= 2:
            return large
        return fit_size(words, width * 0.97, lines, size, smallest, *font)

    def quote(self, x: float, y: float, w: float, h: float, cited: Citation, lines: int, large: float, size: float, source: dict[str, Any], **style: Any) -> None:
        """A quote with the place where it is printed under it."""
        words = shorten(cited.quote, 170)
        look = self.quote_size(words, w, lines, large, size, **{k: v for k, v in style.items() if k in ("font", "bold")})
        where = place(cited, int(w * 150 / source["size"]))
        self.text(x, y, w, h, f"“{words}”", [(where, source)], **{"line": 1.0, "after": 3, **style, "size": look})

    # Warning signs

    def ranked(self, limit: int = 7) -> list[Gauge]:
        """The ratios to draw: high severity first, then the furthest past its level."""
        return sorted(self.story.gauges, key=lambda g: (g.severity != "high", -abs(g.past)))[:limit]

    def signs(self, limit: int = 16) -> list[tuple[int, str, str, str, str]]:
        """(number, severity, 'Net profit', 'fell 73.6%', 'above 15%') for every warning sign that has a result."""
        rows = []
        for number, finding in self.story.calculated:
            if result := split_result(finding.explanation):
                title = capital(result.title.rpartition(" change in ")[2] or result.title)
                rows.append((number, finding.severity, title, result.result.partition(" (")[0], result.limit))
        return rows[:limit]

    def signs_note(self, shown: int, words: str) -> str:
        total = len(self.story.calculated)
        return f"Showing {shown} of {total}. {words}" if total > shown else words

    def shown_of(self, shown: int, words: str) -> str:
        """'How far each ratio is past its warning level. 7 of 16 shown. The limits are general …'."""
        total = len(self.story.calculated)
        some = f" {shown} of {total} shown." if total > shown else ""
        return f"{words}{some} {self.limits_note}"

    @staticmethod
    def past(gauge: Gauge) -> str:
        return signed(abs(gauge.past)).removeprefix("+")

    # Figures

    def mismatch_title(self) -> str:
        """'Two figures do not match the accounts'."""
        many = len(self.story.mismatches)
        return f"{capital(count_word(many))} figure{' does' if many == 1 else 's do'} not match the accounts"

    def loan_words(self, limit: int = 220) -> str:
        return shorten(f"{self.story.loan()}." if self.story.loan() else NO_LOAN, limit)

    def tally(self, x: float, y: float, step: float, size: float, words: dict[str, Any], gap: float, high: str, color: str, **style: Any) -> None:
        """The four counts next to each other."""
        for n, (number, kind, what) in enumerate(self.story.tallies()):
            left = x + step * n
            self.text(left, y, step, gap, number, **{"size": size, "color": high if kind == "high" else color, **style})
            self.text(left, y + gap, step, 0.3, what, **words)


class Letter(Memo):
    """A memo with plain sections. The first page is different in every design."""

    accent = "B3261E"  # numbers and headings
    body = "444444"  # explanations
    title_style: dict[str, Any] = {"bold": True}  # of the borrower, the sections and the findings
    section_size, finding_size = 15.0, 11.5
    section_color = finding_color = ""  # empty: the colour of the text
    number_color = ""  # empty: accent
    rule = ""  # colour of a line above each finding
    quote_look: dict[str, Any] = {}  # of the box around a quote, see row()
    other_look: dict[str, Any] = {}  # of the document that disagrees
    quote_style: dict[str, Any] = {"size": 9.5}
    other_style: dict[str, Any] = {}

    def section(self, title, new_page=False):
        if new_page:
            self.new_page()
        self.text(self.doc, title, heading=1, before=0 if new_page else 15, after=7, keep=True, size=self.section_size,
                  **{**self.title_style, **({"color": self.section_color} if self.section_color else {})})
        return self.doc, self.width

    def first_footer(self, indent: float) -> None:
        """For a first page with a coloured side: its footer starts next to that side."""
        from docx.shared import Cm

        section = self.doc.sections[0]
        section.different_first_page_header_footer = True
        self.footer(section.first_page_footer)
        section.first_page_footer.paragraphs[0].paragraph_format.left_indent = Cm(indent)

    def finding(self, into, width, number, finding, quotes, notes, is_first):
        line = {"top": (self.rule, 6)} if self.rule else {}
        table = self.grid(into, [width / 2 - 0.2, 0.4, width / 2 - 0.2])
        (cell,) = self.row(table, {"pad": (0.18 if self.rule else 0.05, 0, 0.12, 0), **line}, span=3)
        color = {"color": self.finding_color} if self.finding_color else {}
        self.text(cell, (f"{number}  ", {"color": self.number_color or self.accent}), finding.title, keep=True,
                  size=self.finding_size, **{**self.title_style, **color})
        self.small(cell, self.facts(finding), after=2, keep=True)
        self.text(cell, finding.explanation, color=self.body, line=1.08, keep=bool(quotes))
        for one, other in self.in_twos(quotes):
            looks = [{"pad": (0.12, 0, 0.12, 0), **self.quote_look}, {}, {"pad": (0.12, 0, 0.12, 0), **(self.other_look or self.quote_look)} if other else {}]
            left, _, right = self.row(table, *looks)
            for cell, cited, style in ((left, one, {}), (right, other, self.other_style)):
                if cited:
                    look = {**self.quote_style, **style}
                    self.text(cell, f"“{cited.quote}”", after=2, line=1.08, **look)
                    self.source(cell, cited, **({"color": look["color"]} if "color" in style else {}))
            self.gap(self.row(table)[0], 3)
        if notes:
            (cell,) = self.row(table, {"pad": (0.05, 0, 0, 0)}, span=3)
            self.small(cell, notes)
        self.gap(into, 7)

    # Parts of page 1

    def loan_words(self, limit: int = 260) -> str:
        return shorten(f"{self.story.loan()}." if self.story.loan() else NO_LOAN, limit)

    def on_photo(self, picture: bytes, high: float, x: float = 0):
        """The top of page 1 lies on a photo, from x cm to the right edge. Its height is fixed, so use letters that fit."""
        self.backdrop(self.text(self.doc, "", size=1), picture, x - 1.8, -1.8, 21 - x, high)
        (cell,) = self.row(self.grid(self.doc, [17.4]), {}, height=high - 1.8, exact=True)
        return cell

    def kicker(self, into, color: str, soft: str = "", mark: str = "", **style: Any):
        """'Credit memo  26 December 2026  SAMPLE'."""
        sample = [("   SAMPLE", {"color": mark or color})] if self.case.is_sample else []
        return self.text(into, ("Credit memo", {"bold": True}), (f"  {self.story.date}", {"color": soft or color}), *sample, color=color, **style)

    def name(self, into, width: float, size: float, lines: int = 2, **style: Any):
        """The borrower, in letters that fit. width in cm."""
        borrower = shorten(self.case.borrower, 130)
        look = {**self.text_style, **self.title_style, **style}
        size = fit_size(borrower, width / 2.54 * 0.98, lines, size, 13, look["font"], look.get("bold", False))
        borrower = together(borrower, width / 2.54 * 0.98, size, look["font"], look.get("bold", False))
        return self.text(into, borrower, **{"line": 1.0, **self.title_style, **style, "size": size})

    def asks(self, into, accent: str = "", **style: Any):
        """What the borrower asks for, and how many findings are serious."""
        loan = f"{self.story.loan()}." if self.story.loan() else NO_LOAN
        score = " ".join(self.story.score())
        return self.text(into, f"{loan} ", (f"{score}.", {"color": accent or self.accent, "bold": True}), **{"line": 1.12, **style})

    def flags_in_twos(self, into, width: float, look: dict[str, Any], gap: float = 0.7, space: float = 5, **title: Any) -> None:
        """The findings to read first, two next to each other."""
        flags = self.flags()
        table = self.grid(into, [(width - gap) / 2, gap, (width - gap) / 2])
        for n in range(0, len(flags), 2):
            pair = flags[n : n + 2]
            cells = self.row(table, look, {}, look if len(pair) > 1 else {})
            for cell, (number, finding, words) in zip((cells[0], cells[2]), pair):
                self.flag(cell, number, finding.title, words, **title)
            self.gap(self.row(table)[0], space)
        if more := self.more_flags():
            self.small(into, more)

    def places_of(self, finding: Finding) -> list[str]:
        """Where a finding is printed: up to two places, or the files that it was calculated from."""
        if finding.check_id and split_result(finding.explanation):
            return ["Calculated from", *dict.fromkeys(short_name(c.source_id, 26) for c in finding.citations)][:2]
        return list(dict.fromkeys(place(c, 32) for c in finding.citations))[:2]

    def flag(self, into, number: int, title: str, words: str, body: dict[str, Any] | None = None, **style: Any) -> None:
        look = {"size": 10.5, **self.title_style, **style}
        self.text(into, (f"{number}  ", {"color": self.number_color or self.accent}), shorten(title, 110), after=1, keep=True, **look)
        self.text(into, words, **{"size": 9, "color": self.body, "line": 1.08, **(body or {})})

    def key_figures(self, into, width: float, shares=(3.7, 1.7, 1.65, 1.65), before: float = 10, **style: Any) -> None:
        self.text(into, "Key figures", before=before, after=3, keep=True, size=self.section_size - 1,
                  **{**self.title_style, **({"color": self.section_color} if self.section_color else {})})
        if self.case.key_figures:
            self.figures_table(into, width, shares, **{"size": 9, **style})
        self.small(into, self.figures_note(unit=True), size=7.5, before=3)

    def not_covered(self, into, **style: Any) -> None:
        self.text(into, ("Not covered  ", {"bold": True}), " ".join(self.story.open_points()), **{"size": 8.5, "color": self.body, "before": 6, **style})
