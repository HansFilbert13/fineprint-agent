"""D. Night Desk: dark navy, gold and coral. Every finding is a dot with its number. AREA 5."""
from __future__ import annotations

from math import cos, pi, sin

from fineprint.outputs.case import shorten
from fineprint.outputs.memo_kit import Memo
from fineprint.outputs.slide_kit import Deck
from fineprint.outputs.story import NO_LOAN, place, signed, year_change
from fineprint.outputs.widths import fit_size

NIGHT, CREAM, GOLD, CORAL, MIST, LINE = "0E1B2C", "F3EEE3", "D9B567", "F2785C", "93A3B8", "2C4059"
# The same colours, for white paper
INK, SOFT, CORAL_INK, GOLD_INK, GOLD_BAR, RULE = "16202B", "5C6876", "C2452C", "9A7420", "B8902F", "3A4F6A"
SERIF = "Georgia"
COLORS = {"high": CORAL, "medium": GOLD, "low": MIST, "skipped": CREAM}


class SlideDeck(Deck):
    background = NIGHT
    text_style = {"font": "Arial", "size": 12, "color": CREAM}
    high, grey = CORAL, MIST
    left, right, table_top, table_bottom = 0.7, 12.63, 1.6, 6.8
    table_head = {"bold": True, "size": 12, "color": GOLD}
    table_body = {"size": 14}
    table_lines = (GOLD, LINE)

    def bottom(self, note: str, page: str = "") -> None:
        self.line(0.7, 6.95, 12.63, 6.95, LINE)
        self.note_box = self.small(0.7, 7.04, 9.2, note, 10)
        mark = f"{self.sample_mark()}   " if self.case.is_sample else ""
        self.text(9.23, 7.04, 3.4, 0.25, [(mark, {"color": CORAL}), (page, {"bold": True})], size=10, align="r")

    def page(self, title, note="", kicker="", short=""):
        self.start(title, 0.7, 0.55, 11.9, 1.0, size=fit_size(title, 11.8, 2, 29, 18, SERIF), font=SERIF, line=0.98)
        self.place_title()
        self.bottom(note, str(len(self.file.slides)))

    def cover(self):
        story, name = self.story, shorten(self.case.borrower, 130)
        self.start(name, 0.7, 1.35, 6.9, 2.6, size=fit_size(name, 6.8, 3, 46, 22, SERIF, track=-0.5), font=SERIF, track=-0.5, line=0.95)
        self.text(0.7, 0.55, 6.0, 0.3, [("Credit due diligence", {"bold": True, "color": GOLD}), f"   {story.date}"], color=MIST)
        self.place_title()
        loan = f"“{shorten(story.loan(), 170)}.”" if story.loan() else "No amount and term could be read from an application."
        self.text(0.7, 3.75, 5.9, 1.0, loan, size=fit_size(loan, 5.8, 3, 18, 12, SERIF), italic=True, color=GOLD, font=SERIF, line=1.08)
        self.ring()
        self.line(0.7, 5.35, 12.63, 5.35, LINE)
        for n, (number, kind, words) in enumerate(story.tallies()):
            x = 0.7 + 3.02 * n
            if n:
                self.line(x - 0.25, 5.6, x - 0.25, 6.65, LINE)
            self.text(x, 5.45, 2.7, 0.85, number, size=48, color=COLORS[kind], font=SERIF, line=0.9)
            self.text(x, 6.32, 2.7, 0.3, words, size=13.5, color=MIST)
        dots = "The number in each dot is the finding in the memo. " if 0 < story.total <= 60 else ""
        self.bottom(dots + self.no_decision())

    def ring(self):
        """One dot for each finding, the most serious first."""
        order = [nf for kind in ("high", "medium", "low") for nf in self.case.numbered() if nf[1].severity == kind]
        total = len(order)
        middle_x, middle_y, radius = 10.25, 2.8939, 2.1186
        dot = min(0.43, 2 * pi * radius / max(total, 1) * 0.88)
        for n, (number, finding) in enumerate(order):
            angle = 2 * pi * n / total
            x, y = middle_x + radius * sin(angle), middle_y - radius * cos(angle)
            self.shape("oval", x - dot / 2, y - dot / 2, dot, dot, COLORS[finding.severity])
            if total <= 60:
                self.text(x - 0.3, y - 0.12, 0.6, 0.24, str(number), size=10.5 if dot > 0.42 else max(5, 24 * dot), bold=True, color=NIGHT, align="ctr", anchor="ctr")
        self.text(8.85, 2.08, 2.8, 1.1, str(total), size=66, font=SERIF, align="ctr", line=0.95)
        self.text(8.85, 3.22, 2.8, 0.3, "finding" if total == 1 else "findings", size=15, color=MIST, align="ctr")

    def figures(self):
        story, top = self.story, self.story.bar_top()
        self.page(story.headline(), self.figures_note("Bars share one scale"))
        for number, m in enumerate(story.mismatches[:2]):
            y = 1.85 + 1.85 * number
            self.text(0.7, y, 3.0, 1.0, [(m.label, {"bold": True, "size": 17})], [(m.words, {"italic": True, "size": 20, "color": CORAL, "font": SERIF})], line=1.12)
            for row, (which, value, name, color) in enumerate((("claimed", m.claimed, "Application", CORAL), ("actual", m.actual, "Accounts", GOLD))):
                share, bar = m.share(which, top), y + 0.06 + 0.7 * row
                room = 7.0 if self.width_of(value, 32, font=SERIF) < 2 else 5.6
                wide = max(1.35, share * room) if share is not None else 1.35
                self.rect(3.9, bar, wide, 0.52, color)
                self.text(4.05, bar, 2.0, 0.52, name, bold=True, color=NIGHT, anchor="ctr")
                self.text(3.9 + wide + 0.15, bar - 0.06, max(2.4, 8.6 - wide), 0.64, value, size=32, color=color, font=SERIF, anchor="ctr")
        others = story.other_figures()
        if not others:
            return
        self.line(0.7, 5.55, 12.63, 5.55, LINE)
        for n, figure in enumerate(others):
            x, change = 0.7 + 3.02 * n, year_change(figure)
            color = CORAL if change is not None and change <= -0.5 else MIST
            self.text(x, 5.68, 2.8, 0.3, figure.label, color=MIST)
            size = fit_size(figure.current, 1.9, 1, 24, 12, SERIF)
            moved = [(f"   {signed(change)}", {"size": 13, "bold": True, "color": color})] if change is not None else []
            self.text(x, 5.92, 2.9, 0.5, [(figure.current, {"size": size, "font": SERIF}), *moved])
            self.text(x, 6.43, 2.8, 0.3, f"{figure.prior} the year before" if figure.prior else "the year before was not read", size=11, color=MIST)

    def evidence(self):
        shown = self.story.pairs[:4]
        self.page(self.story.contradictions_title(), self.evidence_note(shown=len(shown)))
        self.text(0.7, 1.4, 5.3, 0.3, "One document says", bold=True, color=CORAL, align="r")
        self.text(7.32, 1.4, 5.3, 0.3, "Another says", bold=True, color=GOLD)
        self.line(6.67, 1.75, 6.67, 1.75 + 4.9 * len(shown) / 4, GOLD, 1)
        for number, pair in enumerate(shown):
            y = 1.95 + 1.22 * number
            self.shape("oval", 6.4, y, 0.54, 0.54, NIGHT, GOLD, 1.25)
            self.text(6.37, y, 0.6, 0.54, str(pair.number), size=17 if pair.number < 100 else 12, color=GOLD, font=SERIF, align="ctr", anchor="ctr")
            quotes = [f"“{shorten(c.quote, 170)}”" for c in (pair.one, pair.other)]
            size = min(fit_size(q, 5.25, 1, 20, 15, SERIF) for q in quotes)
            size = 20 if size > 19 else min(fit_size(q, 5.25, 3, 15, 11, SERIF) for q in quotes)
            top = y - (0.02 if size == 20 else 0.08)
            for x, align, quote, cited in ((0.7, "r", quotes[0], pair.one), (7.32, "l", quotes[1], pair.other)):
                self.text(x, top, 5.32, 1.15, [(quote, {"size": size, "font": SERIF})],
                          [(place(cited, 70), {"size": 10.5, "color": MIST})], line=1.03, after=3, align=align)

    def warnings(self):
        story, shown = self.story, self.story.shown_gauges()
        if not shown:
            return self.plain_warnings()
        total = len(story.calculated)
        self.page(story.warnings_title(), (f"Showing {len(shown)} of {total}. " if total > len(shown) else "") + self.limits_note)
        zero = 7.6
        self.text(zero - 1, 1.42, 2.0, 0.25, "Limit", bold=True, color=GOLD, align="ctr")
        for number, g in enumerate(shown):
            y = 1.78 + 0.7 * number
            color, high = (CORAL, True) if g.severity == "high" else (CREAM, False)
            self.line(0.7, y + 0.7, 12.63, y + 0.7, LINE, 0.5)
            self.text(0.7, y + 0.13, 3.6, 0.5, [(shorten(g.title, 40), {"size": 14.5, "bold": high})],
                      [(f"{g.result}, flagged {g.limit}", {"size": 10.5, "color": MIST})], line=1.02)
            wide = max(0.02, abs(g.past) * 2.75)
            end = zero - wide if g.past < 0 else zero + wide
            self.rect(min(zero, end), y + 0.33, wide, 0.07, color)
            self.shape("oval", end - 0.11, y + 0.255, 0.22, 0.22, color)
            x, align = (end - 1.4, "r") if g.past < 0 else (end + 0.22, "l")
            self.text(x, y + 0.17, 1.18, 0.4, signed(g.past), size=18, color=color, font=SERIF, align=align, anchor="ctr")
        self.line(zero, 1.72, zero, 1.8 + 0.7 * len(shown), GOLD, 1.5)


class PageMemo(Memo):
    text_style = {"font": "Arial", "size": 10, "color": INK}
    margins = (1.8, 1.8, 1.6, 1.7)
    high, grey = CORAL_INK, SOFT
    subheading_style = {"bold": True, "size": 10.5}
    table_lines = (GOLD_BAR, "DAD9D2")

    def setup(self):
        """Dark bands across the top: a tall one on page 1, a thin one on the others."""
        from docx.shared import Cm

        section = self.doc.sections[0]
        section.different_first_page_header_footer = True
        section.header_distance = Cm(0)
        self.footer(section.first_page_footer)
        self.band(section.first_page_header, 1.1, 0.55, self.top)
        self.band(section.header, 0.45, 0.4, self.name_and_date)

    def band(self, header, above: float, below: float, fill) -> None:
        for paragraph in list(header.paragraphs):
            header._element.remove(paragraph._p)
        (cell,) = self.row(self.grid(header, [21.5], indent=-2.0), {"fill": NIGHT, "pad": (above, 2.0, below, 2.1)})
        fill(cell)
        self.gap(header, 10)

    def name_and_date(self, cell) -> None:
        self.text(cell, (shorten(self.case.borrower, 80), {"font": SERIF, "color": CREAM}), f"\t{self.story.date}", size=9, color=MIST, tab=self.width)

    def top(self, cell) -> None:
        story, case = self.story, self.case
        sample = ("\tSAMPLE, prepared answers", {"color": CORAL}) if case.is_sample else ""
        self.text(cell, ("Credit due diligence", {"bold": True, "color": GOLD}), f"   {story.date}", sample, size=9, color=MIST, after=12, tab=self.width)
        name = shorten(case.borrower, 130)
        self.text(cell, name, size=fit_size(name, 6.7, 2, 27, 15, SERIF), font=SERIF, color=CREAM, after=5, line=0.95)
        loan = f"“{story.loan()}.”" if story.loan() else NO_LOAN
        self.text(cell, loan, size=12.5, italic=True, font=SERIF, color=GOLD, after=2)
        self.small(cell, story.loan_places(), color=MIST, after=10)
        looks = [{"top": (RULE, 4), "pad": (0.15, 0.3 if n else 0, 0, 0), **({"left": (RULE, 4)} if n else {})} for n in range(4)]
        for tally, (number, kind, words) in zip(self.row(self.grid(cell, [4.35] * 4), *looks), story.tallies()):
            self.text(tally, number, size=28, font=SERIF, color=COLORS[kind], line=0.95)
            self.text(tally, words, size=8.5, color=MIST)

    def head(self, into, words: str, **style) -> None:
        self.text(into, words, size=14, font=SERIF, **{"after": 4, "keep": True, **style})

    def section(self, title, new_page=False):
        if new_page:
            self.new_page()
        self.head(self.doc, title, heading=1, before=0 if new_page else 14)
        return self.doc, self.width

    def first_page(self):
        left, right = self.row(
            self.grid(self.doc, [10.6, 6.8]), {"pad": (0, 0, 0, 0.5)}, {"left": (GOLD, 8), "pad": (0, 0.5, 0, 0)}, split=True,
        )
        self.head(left, "Read these first")
        table = self.grid(left, [0.95, 9.1])
        for number, finding, words in self.flags():
            first, second = self.row(table, {"pad": (0.04, 0, 0.2, 0)}, {"pad": (0, 0, 0.2, 0)})
            self.text(first, str(number), size=15 if number < 100 else 11, font=SERIF, color=GOLD_INK, line=0.95)
            self.text(second, shorten(finding.title, 120), size=10.5, bold=True)
            self.text(second, words, color=SOFT, line=1.08)
        if more := self.more_flags():
            self.small(left, more)
        self.head(left, "What this review did not cover", before=8)
        for note in self.story.open_points():
            self.text(left, note, color=SOFT, line=1.08)
        self.side(right)

    def side(self, into):
        story, top = self.story, self.story.bar_top()
        if story.mismatches:
            self.head(into, "Claimed and filed")
            for m in story.mismatches:
                self.text(into, (m.label, {"bold": True}), (f"   {m.words}", {"italic": True, "font": SERIF, "color": CORAL_INK}),
                          size=9.5, before=3, after=3, keep=True)
                for which, value, color in (("claimed", m.claimed, CORAL_INK), ("actual", m.actual, GOLD_BAR)):
                    size = fit_size(value, 0.62, 1, 11, 4.5, SERIF)
                    self.value_bar(into, m.share(which, top), value, (4.6, 1.7), 4.5, 0.4, 0.55, color, size=size, font=SERIF)
            self.small(into, ("■ ", {"color": CORAL_INK}), "Application  ", ("■ ", {"color": GOLD_BAR}), "Accounts", before=3, after=9)
        self.head(into, "Key figures")
        if self.case.key_figures:
            self.figures_table(into, 6.3, (2.4, 1.25, 1.35, 1.3), size=8)
        self.small(into, self.figures_note(unit=True), size=7.5, before=3)

    def finding(self, into, width, number, finding, quotes, notes, is_first):
        if is_first:
            self.quotes = self.grid(into, [1.0, 7.6, 1.2, 7.6])
        table = self.quotes
        (cell,) = self.row(table, {"top": (GOLD_BAR, 6), "pad": (0.2, 0, 0.1, 0)}, span=4)
        tag = (f"    {finding.severity}", {"bold": True, "font": "Arial", "size": 9, "color": CORAL_INK if finding.severity == "high" else SOFT})
        self.text(cell, (f"{number}   ", {"color": GOLD_INK}), finding.title, tag, size=13, font=SERIF, keep=True)
        self.small(cell, self.facts(finding).partition("  |  ")[2], after=2, keep=True)
        self.text(cell, finding.explanation, keep=bool(quotes))
        for one, other in self.in_twos(quotes):
            _, left, _, right = self.row(table, *[{"pad": (0.04, 0, 0.28, 0)}] * 4)
            for cell, cited in ((left, one), (right, other)):
                if cited:
                    self.text(cell, f"“{cited.quote}”", italic=True, font=SERIF, after=1, line=1.05)
                    self.source(cell, cited)
        if notes:
            (cell,) = self.row(table, {"pad": (0, 0, 0.25, 0)}, span=4)
            self.small(cell, notes)
