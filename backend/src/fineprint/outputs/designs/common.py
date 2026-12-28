"""What the designs from Split Brief to Glass House share: the foot of a slide, the size of a quote, the plain parts of a memo. AREA 5.

It is not a design itself.
"""
from __future__ import annotations

import re
from math import floor, log10
from typing import Any

from fineprint.contract import Citation, Finding
from fineprint.outputs.case import STATUS_WORDS, TYPE_WORDS, shorten, split_result, to_number
from fineprint.outputs.designs.visuals import Visuals
from fineprint.outputs.memo_kit import LIMITS_NOTE, Memo, assumptions
from fineprint.outputs.slide_kit import Deck, Run
from fineprint.outputs.story import NO_FINDINGS, NO_LOAN, Gauge, Mismatch, Pair, Story, capital, count_word, place, short_name, signed, split_marked, year_change
from fineprint.outputs.widths import count_lines, fit_size
from fineprint.tools.finance import load_rules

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
        self.text(into, "Key figures", before=before, after=3, keep=True, size=min(self.section_size - 1, 15.5),
                  **{**self.title_style, **({"color": self.section_color} if self.section_color else {})})
        if self.case.key_figures:
            self.figures_table(into, width, shares, **{"size": 9, **style})
        self.small(into, self.figures_note(unit=True), size=7.5, before=3)

    def not_covered(self, into, **style: Any) -> None:
        self.text(into, ("Not covered  ", {"bold": True}), " ".join(self.story.open_points()), **{"size": 8.5, "color": self.body, "before": 6, **style})


class Dossier(Letter):
    """A memo that reads as one argued document, not as a stack of cards. The design draws the top of page 1.

    Every page shares one grid: numbers hang in the margin column, words start next to it. Findings are
    grouped by severity, so no finding repeats a line of labels. Who checked what is one table at the end.
    """

    margin_column = 1.35  # cm
    light = "Arial"  # the font of large words and of numbers in the margin
    strong: dict[str, Any] = {"bold": True}  # titles inside the text, and the words that carry a quote
    number_size = 17.0
    section_size, finding_size = 21.0, 12.0
    lead_size = 17.0

    def setup(self) -> None:
        """From page 2 on, the borrower and the date are at the top."""
        self.first_footer(0)
        header = self.doc.sections[0].header.paragraphs[0]
        header.style = self.doc.styles["Normal"]
        self.write(header, f"{shorten(self.case.borrower, 70)}\tCredit memo, {self.story.date}", tab=self.width, after=12,
                   under=self.table_lines[1], line_width=4, line_space=5, **{**self.small_style, "color": self.grey})

    def hanging(self, into, number: int, *runs: Run, heading: int = 0, **style: Any):
        """A line whose number hangs in the margin column."""
        from docx.shared import Cm

        paragraph = self.text(into, (f"{number} ", {"font": self.light, "size": self.number_size, "color": self.number_color or self.accent, "bold": False}),
                              "\t", *runs, heading=heading, **style)
        layout = paragraph.paragraph_format
        layout.left_indent, layout.first_line_indent = Cm(self.margin_column), Cm(-self.margin_column)
        layout.tab_stops.add_tab_stop(Cm(self.margin_column))
        return paragraph

    def section(self, title, new_page=False):
        if new_page:
            self.new_page()
        self.text(self.doc, title, heading=1, before=0 if new_page else 26, after=8, keep=True, size=self.section_size, font=self.light,
                  **({"color": self.section_color} if self.section_color else {}))
        return self.doc, self.width

    # Page 1, under the photo

    def opening(self) -> None:
        """The answer first, then the reasons, then the figures."""
        doc, story = self.doc, self.story
        self.text(doc, f"{story.headline()}.", size=self.lead_size, font=self.light, line=1.0, after=5)
        words = f"{story.loan()}. {' '.join(story.score())}."
        normal = self.text_style["size"]
        self.asks(doc, size=fit_size(words, self.width / 2.54 * 0.96, 1, normal, normal - 1, self.text_style["font"], True), after=7)
        flags = self.flags()
        table = self.grid(doc, [self.width])
        for number, finding, words in flags:
            (cell,) = self.row(table, {"top": (self.table_lines[1], 4), "pad": (0.02, 0, 0.1, 0)})
            self.hanging(cell, number, (f"{shorten(finding.title, 110)}. ", self.strong), (words, {"color": self.body}), size=self.text_style["size"] - 0.5)
        if more := self.more_flags():
            self.small(doc, more, before=2)
        self.text(doc, story.trend_title() if self.case.key_figures else "Key figures", before=9, after=4, keep=True, size=self.lead_size - 2, font=self.light)
        if self.case.key_figures:
            self.figures_table(doc, self.width, (7.2, 3.4, 3.4, 3.4))
        self.small(doc, self.figures_note(), before=3)
        self.not_covered(doc, size=self.text_style["size"] - 1, before=4)

    def figures_note(self, unit: bool = False) -> str:
        if not self.case.key_figures:
            return super().figures_note(unit)
        start = f"{self.story.unit}, from" if self.story.unit else "From"
        applied = " Applied: in the application." if any(f.claimed for f in self.case.key_figures) else ""
        return f"{start} {self.story.figure_places()}.{applied}{self.story.red_note}"

    # Findings

    def finding(self, into, width, number, finding, quotes, notes, is_first):
        self.group(finding.severity, is_first)
        inner = width - self.margin_column
        table = self.grid(into, [self.margin_column, inner])
        long = sum(len(c.quote) for c in quotes) + len(finding.explanation) > 900  # longer than a page can hold
        (cell,) = self.row(table, {"top": (self.table_lines[1], 4), "pad": (0.12, 0, 0.05, 0)}, span=2, split=long)
        self.hanging(cell, number, (finding.title, {**self.strong, "size": self.finding_size}), keep=True)
        _, cell = self.row(table, {}, {"pad": (0, 0, 0.16, 0)}, split=long)
        self.text(cell, finding.explanation, color=self.body, line=1.1, keep=bool(quotes or notes))
        if quotes:
            self.exhibit(self.row(table, {}, {"pad": (0, 0, 0.12, 0)}, split=long)[1], inner, finding, quotes, long)
        if notes:
            _, cell = self.row(table, {}, {"pad": (0.02, 0, 0.1, 0)})
            self.small(cell, notes, line=1.08)
        self.gap(into, 9)

    def group(self, severity: str, is_first: bool) -> None:
        """'High severity' once above its findings."""
        if is_first:
            self.severity_now = ""
        if severity != self.severity_now:
            self.severity_now = severity
            many = sum(f.severity == severity for _, f in self.case.numbered(calculated=False))
            self.text(self.doc, f"{severity.capitalize()} severity", (f"   {many}", {"color": self.grey}), heading=2, before=4 if is_first else 12, after=5, keep=True,
                      **{**self.subheading_style, "color": self.high if severity == "high" else self.text_style["color"]})

    def exhibit(self, into, width: float, finding: Finding, quotes: list[Citation], long: bool) -> None:
        """The quotes under the place where they are printed. Two that disagree are next to each other."""
        gap = 0.45
        for one, other in self.in_twos(quotes):
            widths = [width / 2 - gap, width / 2 + gap] if other else [width]
            table = self.grid(into, widths)
            looks = [{"pad": (0, 0, 0.05, gap if other else 0)}]
            if other:
                looks.append({"left": (self.accent, 6), "pad": (0, gap, 0.05, 0)})
            for cell, cited in zip(self.row(table, *looks, split=long), (one, other)):
                self.source(cell, cited, after=2, keep=True)
                before, telling, after = split_marked(cited.quote, finding)
                if money := re.search(r"(?:HK\$|US\$|[$€£¥])\s?$", before):  # never half of an amount
                    before, telling = before[: money.start()], money[0] + telling
                self.text(cell, f"“{before}", (telling, self.strong), f"{after}”", line=1.1, **self.quote_style)
            self.gap(into, 3)

    # Warning signs, in the order of their severity

    def warning_signs(self) -> None:
        found = self.story.calculated
        if not found:
            return
        into, width = self.section(self.story.warnings_title())
        self.text(into, f"Code worked these out from the accounts. {LIMITS_NOTE} The appendix has the figures and the quotes.", color=self.body, line=1.1, after=8, keep=True)
        table = self.table(into, width, [self.margin_column, width - self.margin_column - 5.8, 3.2, 2.6], ["", "Sign", "Result", "Flagged when"], right=(2, 3))
        rules, now = load_rules(), ""
        for number, finding in found:
            if finding.severity != now:
                now = finding.severity
                (cell, *_) = self.row(table, {"bottom": table.line, "pad": (0.28, 0, 0.1, 0)}, span=4)
                self.text(cell, f"{now.capitalize()} severity", keep=True, **{**table.look, **self.strong, "color": self.high if now == "high" else self.text_style["color"]})
            result, no = split_result(finding.explanation), (str(number), {"color": self.accent})
            if result is None:  # a new kind of sentence is shown whole, never dropped
                self.add(table, no, finding.explanation, "", "")
                continue
            cells = self.add(table, no, (result.title, self.strong), self.red(result.result) if now == "high" else (result.result, self.strong), result.limit)
            rule = rules.get(finding.check_id or "")
            if rule and rule.rule_id != "significant_change":
                assumed = " The appendix says what was assumed." if assumptions(result, rule, self.story.unit) else ""
                self.text(cells[1], rule.description + assumed, **{**table.look, "color": self.body, "line": 1.05})

    # Who checked what

    def coverage(self) -> None:
        super().coverage()
        found = self.case.numbered(calculated=False)
        if not found:
            return
        self.subheading(self.doc, "How each finding was checked")
        table = self.table(self.doc, self.width, [self.margin_column, 6.65, 2.4, 3.0, 4.0], ["", "Finding", "Type", "Evidence", "Check"])
        for number, finding in found:
            self.add(table, (str(number), {"color": self.accent}), shorten(finding.title, 90), TYPE_WORDS[finding.type], STATUS_WORDS[finding.status], self.case.checked(finding))


MARKS = {"high": "▲", "medium": "●", "low": "○"}  # shapes, so they also work without colour


class AnnualReport(Visuals, Dossier):
    """A memo set like the annual report of a bank. The design draws the top of page 1.

    A heading is in the left column and what it says is next to it. The figures that matter are large, with
    what to compare them to in grey. A tab at the top of every page has the name of the section.
    Every design that uses it draws its own head(), and picks how it draws figures, see visuals.py.
    """

    heading: dict[str, Any] = {}  # how a title looks, apart from its size and font
    group_style: dict[str, Any] = {}  # the line "High severity"
    title_look: dict[str, Any] = {}  # the title of a finding
    first_indent = 0.0  # cm, for a first page with a coloured side
    head_gap = 24  # points between the head of a page and its text
    badges = False  # True: the number stands in a badge, and the title is above the words
    result_look: dict[str, Any] = {}  # of the column with the results

    side, between = 4.7, 0.5  # cm: the left column, and the space next to it
    shade = "F0F1F5"  # behind the latest year
    middle = "D98E04"  # the mark of medium severity
    figure_size = 30.0

    def setup(self) -> None:
        from docx.shared import Cm

        self.first_footer(self.first_indent)
        page = self.doc.sections[0]
        page.header_distance = Cm(0)
        first = page.header.paragraphs[0]._p  # the empty line that every header starts with
        self.head(page.header)
        self.gap(page.header, self.head_gap)
        first.getparent().remove(first)

    def head(self, header) -> None:
        """The top of every page after the first one."""
        table = self.grid(header, [3.2, self.width - 3.2])
        self.gap(self.row(table, {"fill": self.accent}, height=0.55, exact=True)[0], 1)
        look = {**self.small_style, "color": self.text_style["color"]}
        left, right = self.row(table, {"pad": (0.12, 0, 0.1, 0), "bottom": (self.table_lines[1], 4)}, {"pad": (0.12, 0, 0.1, 0)})
        self.text(left, "Credit memo", **{**look, **self.strong})
        self.text(right, f"{shorten(self.case.borrower, 70)}, {self.story.date}", align="r", **{**look, "color": self.grey})
        (left,) = self.row(table, {"pad": (0.1, 0, 0, 0)}, span=2)
        self._field(self.text(left, "", **look), 'STYLEREF "Heading 1"', look)

    def head_line(self, into, section: dict[str, Any], rest: dict[str, Any], width: float = 0, date: bool = True, **style: Any):
        """The section on the left, the borrower and the date on the right. date=False if they do not fit."""
        paragraph = self.text(into, "", tab=width or self.width, **{**self.small_style, **style})
        self._field(paragraph, 'STYLEREF "Heading 1"', {**self.small_style, **section})
        self.write_more(paragraph, f"\t{shorten(self.case.borrower, 45)}{f', {self.story.date}' if date else ''}", {**self.small_style, **rest})
        return paragraph

    def head_picture(self, header, *pictures: tuple[bytes, float, float, float, float]) -> None:
        """Pictures behind the head: (picture, x, y, width, height). x and y are from the corner of the page."""
        paragraph = self.text(header, "", size=1)
        for picture, x, y, width, height in pictures:
            self.backdrop(paragraph, picture, x - self.margins[0], y, width, height)

    def section(self, title, new_page=False):
        """A title that is a little too long for one line gets slightly smaller letters."""
        normal = type(self).section_size
        look = {"font": self.light, **({"color": self.section_color} if self.section_color else {}), **self.heading}
        self.section_size = fit_size(title, self.width / 2.54 * 0.93, 1, normal, normal * 0.65, look["font"], look.get("bold", False))
        if new_page:
            self.new_page()
        self.text(self.doc, title, heading=1, **{"before": 0 if new_page else 24, "after": 8, "keep": True, **look, "size": self.section_size})
        return self.doc, self.width

    def beside(self, into, title: str, after: float = 0.25):
        """A line, a heading in the left column, and the cell next to it."""
        line = {"top": (self.table_lines[1], 6)}
        table = self.grid(into, [self.side, self.between, self.width - self.side - self.between])
        left, _, right = self.row(table, {**line, "pad": (0.2, 0, after, 0)}, {**line}, {**line, "pad": (0.24, 0, after, 0)})
        self.text(left, title, size=14, font=self.light, color=self.accent)
        return right

    # Page 1

    def opening(self) -> None:
        doc, story = self.doc, self.story
        self.text(doc, f"{story.headline()}.", size=self.lead_size, font=self.light, line=1.02, after=7)
        words = f"{story.loan()}. {' '.join(story.score())}."
        normal = self.text_style["size"]
        self.asks(doc, size=fit_size(words, self.width / 2.54 * 0.96, 1, normal, normal - 1, self.text_style["font"], True), after=16)
        right = self.beside(doc, "In numbers", 0.5)
        self.big_figures(right, self.width - self.side - self.between)
        right = self.beside(doc, "Read these first")
        table = self.grid(right, [0.95, self.width - self.side - self.between - 0.95])
        for number, finding, words in self.flags():
            left, cell = self.row(table, {}, {"pad": (0, 0, 0.24, 0)})
            self.text(left, str(number), color=self.accent, **self.strong)
            self.text(cell, (f"{shorten(finding.title, 110)}. ", self.strong), (words, {"color": self.body}), line=1.04)
        if more := self.more_flags():
            self.small(right, more)
        self.text(self.beside(doc, "Not covered"), " ".join(story.open_points()), color=self.body, line=1.04)
        self.figures_later = bool(self.case.key_figures)
        if not self.figures_later:
            self.small(doc, self.figures_note(), before=4)

    def big_figures(self, into, width: float) -> None:
        """What the application says against the accounts, and how many findings are serious."""
        story = self.story
        shown = [(m.label, m.claimed, f"in the application, {m.actual} in the accounts") for m in story.mismatches[:2]]
        number, of, what = story.score()
        shown.append(("High severity", number, of))
        if len(shown) < 3:
            shown += [(g.title, g.result, f"flagged {g.limit}") for g in story.shown_gauges(3 - len(shown))]
        each = width / len(shown)
        room = (each - 0.4) / 2.54
        size = min(fit_size(value, room, 1, self.figure_size, 11, self.light) for _, value, _ in shown)
        cells = self.row(self.grid(into, [each] * len(shown)), *[{"pad": (0, 0, 0, 0.4)}] * len(shown))
        for cell, (label, value, words) in zip(cells, shown):
            self.text(cell, label, **self.strong)
            self.text(cell, value, size=size, font=self.light, line=0.95)
            self.small(cell, words, line=1.05)

    # Page 2: the key figures

    def figures_page(self) -> None:
        into, width = self.section(self.story.trend_title(), new_page=True)
        figures = self.case.key_figures
        now, before = self.story.years()
        changes = [year_change(f) for f in figures]
        columns = [("Applied", [f.claimed.text if f.claimed else "" for f in figures])] if any(f.claimed for f in figures) else []
        columns.append((now, [f.current for f in figures]))
        if any(f.prior for f in figures):
            columns.append((before, [f.prior or "not read" for f in figures]))
            columns.append(("Change", ["" if c is None else signed(c) for c in changes]))
        each = min(2.9, 11.6 / len(columns))
        look = {**self.text_style, **self.table_style}
        size = min(fit_size(p, (each - 0.25) / 2.54, 1, look["size"], 5, look["font"], True) for _, printed in columns for p in printed)
        table = self.table(into, width, [width - each * len(columns), *[each] * len(columns)], size=size)
        table.right = range(1, len(columns) + 1)
        latest = [head for head, _ in columns].index(now) + 1
        rows: list[list[Run]] = [["", *[(head, {"bold": n == latest}) for n, (head, _) in enumerate(columns, 1)]]]
        for n, figure in enumerate(figures):
            values: list[Run] = [figure.label]
            for k, (head, printed) in enumerate(columns, 1):
                differs = head == "Applied" and figure.claimed and figure.claimed.differs
                values.append(self.red(printed[n]) if differs else (printed[n], {"bold": k == latest}))
            rows.append(values)
        for n, values in enumerate(rows):
            line = (self.table_lines[0], 8) if n == 0 else table.line
            looks = [{"bottom": line, "pad": (0.1, 0.12, 0.1, 0), **({"fill": self.shade} if k == latest else {})} for k in range(len(values))]
            for k, (cell, value) in enumerate(zip(self.row(table, *looks), values)):
                self.text(cell, value, **table.look, **({"align": "r"} if k else {}))
        self.keep_together(table)
        self.small(into, self.figures_note(), before=5)

    # Findings: the title on the left, what was found on the right

    def finding(self, into, width, number, finding, quotes, notes, is_first):
        self.group(finding.severity, is_first)
        long = sum(len(c.quote) for c in quotes) + len(finding.explanation) > 900  # longer than a page can hold
        side = 1.5 if self.badges else self.side
        inner = width - side - self.between
        line = {"top": (self.rule or self.table_lines[1], 4)}
        table = self.grid(into, [side, self.between, inner])
        pad = {"pad": (0.22, 0, 0.3, 0)}
        left, _, right = self.row(table, {**line, **pad}, line, {**line, **pad}, split=long)
        look = {**self.strong, "size": 11, "line": 1.02, **self.title_look}
        if self.badges:
            self.badge(left, number, finding)
            self.text(right, finding.title, **{**look, "size": look["size"] + 1}, after=2, keep=True)
        else:
            title = self.text(left, (f"{number} ", {"color": self.number_color or self.accent}), "\t", finding.title, **look)
            self.hang(title, 0.8)
        self.text(right, finding.explanation, color=self.body, line=1.1, after=5 if quotes or notes else 0)
        if quotes and not self.two_figures(right, inner, finding, quotes):
            self.exhibit(right, inner, finding, quotes, long)
        if notes:
            self.small(right, notes, line=1.08, before=3)

    def badge(self, cell, number: int, finding: Finding) -> None:
        """The number of a finding, for a design with badges."""
        self.text(cell, str(number), size=26, line=0.9, **{**self.heading, "font": self.light, "color": self.accent})

    def exhibit(self, into, width: float, finding: Finding, quotes: list[Citation], long: bool) -> None:
        if not self.quote_look:
            super().exhibit(into, width, finding, quotes, long)
            return
        gap = 0.3
        for one, other in self.in_twos(quotes):
            table = self.grid(into, [(width - gap) / 2, gap, (width - gap) / 2] if other else [width])
            looks = [self.quote_look, {}, self.other_look or self.quote_look] if other else [self.quote_look]
            for cell, cited, style in zip(self.row(table, *looks, split=long)[::2], (one, other), ({}, self.other_style)):
                self.source(cell, cited, after=2, keep=True, **({"color": style["color"]} if style else {}))
                self.text(cell, *self.quoted(cited, finding), **{"line": 1.1, **self.quote_style, **style})
            self.gap(into, 4)

    def quoted(self, cited: Citation, finding: Finding, **look: Any) -> list[Run]:
        """A quote with its telling words in bold, or in the look that is given."""
        before, telling, after = split_marked(cited.quote, finding)
        if money := re.search(r"(?:HK\$|US\$|[$€£¥])\s?$", before):  # never half of an amount
            before, telling = before[: money.start()], money[0] + telling
        return [f"“{before}", (telling, look or self.strong), f"{after}”"]

    @staticmethod
    def hang(paragraph, by: float) -> None:
        from docx.shared import Cm

        layout = paragraph.paragraph_format
        layout.left_indent, layout.first_line_indent = Cm(by), Cm(-by)
        layout.tab_stops.add_tab_stop(Cm(by))

    def group(self, severity: str, is_first: bool) -> bool:
        """'High severity' once above its findings. True if this finding is the first below it."""
        if is_first:
            self.severity_now = ""
        if severity == self.severity_now:
            return False
        self.severity_now = severity
        many = sum(f.severity == severity for _, f in self.case.numbered(calculated=False))
        self.text(self.doc, self.mark(severity), f"  {severity.capitalize()} severity", (f"   {many}", {"color": self.grey}), heading=2,
                  **{"before": 2 if is_first else 14, "after": 6, "keep": True, "size": 14, "font": self.light, "color": self.accent, **self.group_style})
        return True

    def mark(self, severity: str) -> Run:
        color = {"high": self.high, "medium": self.middle}.get(severity, self.grey)
        return MARKS[severity], {"font": "Arial", "size": 9 if severity == "high" else 12, "color": color, "bold": False}

    @staticmethod
    def is_figure(finding: Finding, quotes: list[Citation]) -> bool:
        """Two short quotes that disagree about one number."""
        if len(quotes) != 2 or finding.type != "contradiction" or any(len(c.quote) > SHORT for c in quotes):
            return False
        return all(to_number(split_marked(c.quote, finding)[1]) is not None for c in quotes)

    def two_figures(self, into, width: float, finding: Finding, quotes: list[Citation]) -> bool:
        """Two short quotes that disagree about one number: the numbers are large. False if they are other words."""
        if not self.is_figure(finding, quotes):
            return False
        values = [split_marked(c.quote, finding)[1] for c in quotes]
        if self.versus != "none" or self.quote_look:
            self.compare(into, width, quotes, values)
            return True
        room = (width / 2 - 0.4) / 2.54
        size = min(fit_size(v, room, 1, self.figure_size - 8, 11, self.light) for v in values)
        for cell, cited, value in zip(self.row(self.grid(into, [width / 2] * 2), *[{"pad": (0, 0, 0.05, 0.4)}] * 2), quotes, values):
            self.source(cell, cited)
            self.text(cell, value, size=size, font=self.light, line=0.95)
            self.small(cell, f"“{cited.quote}”")
        return True

    # Warning signs: the name, a mark, what it means, the result

    def warning_signs(self) -> None:
        found = self.story.calculated
        if not found:
            return
        into, width = self.section(self.story.warnings_title())
        self.text(into, f"Code worked these out from the accounts. {LIMITS_NOTE} The appendix has the figures and the quotes.", color=self.body, line=1.1, after=10, keep=True)
        self.signs_chart(into, width)
        table = self.table(into, width, [0.9, 4.1, 0.8, 6.4, 2.6, 2.6], ["", "Sign", "", "What it means", "Result", "Flagged when"], right=(4, 5))
        rules = load_rules()
        for number, finding in found:
            result, no = split_result(finding.explanation), (str(number), {"color": self.accent})
            if result is None:  # a new kind of sentence is shown whole, never dropped
                self.add(table, no, finding.title, self.mark(finding.severity), finding.explanation, "", "")
                continue
            rule, words = rules.get(finding.check_id or ""), ""
            if rule and rule.rule_id != "significant_change":
                words = rule.description + (" The appendix says what was assumed." if assumptions(result, rule, self.story.unit) else "")
            elif rule:  # a yearly change needs its two figures, not an explanation
                words = f"{capital(result.figures).rstrip('.')}."
            value = self.red(result.result) if finding.severity == "high" else (result.result, self.strong)
            looks = [{"bottom": table.line, "pad": table.pad, **(self.result_look if n == 4 else {})} for n in range(6)]
            values: list[Run] = [no, (result.title, self.strong), self.mark(finding.severity), (words, {"color": self.body}), value, result.limit]
            for n, (cell, words_in) in enumerate(zip(self.row(table, *looks), values)):
                self.text(cell, words_in, **table.look, **({"align": "r"} if n in table.right else {}))
        used = [s for s in MARKS if any(f.severity == s for _, f in found)]
        self.small(into, *[run for s in used for run in (self.mark(s), f"  {s.capitalize()} severity      ")], before=6)

    # Who checked what is at the very end, with the other details

    def coverage(self) -> None:
        Memo.coverage(self)

    def appendix(self) -> None:
        super().appendix()
        found = self.case.numbered(calculated=False)
        if not found:
            return
        title = "How each finding was checked"
        if self.story.calculated:
            self.subheading(self.doc, title)
        else:
            self.section(title, new_page=True)
        table = self.table(self.doc, self.width, [0.9, 6.5, 2.7, 3.3, 4.0], ["", "Finding", "Type", "Evidence", "Check"])
        for number, finding in found:
            self.add(table, (str(number), {"color": self.accent}), shorten(finding.title, 90), TYPE_WORDS[finding.type], STATUS_WORDS[finding.status], self.case.checked(finding))
        if len(found) < 16:
            self.keep_together(table)
