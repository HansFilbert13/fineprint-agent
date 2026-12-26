"""A. Swiss Grid: one number for each idea, one red, a visible grid. AREA 5."""
from __future__ import annotations

from fineprint.outputs.case import shorten
from fineprint.outputs.memo_kit import Memo
from fineprint.outputs.slide_kit import WIDE, Deck
from fineprint.outputs.story import NO_LOAN, count_word, place, signed
from fineprint.outputs.widths import fit_size

RED, INK, GREY, PALE = "E4002B", "111111", "6E6E6E", "E4E4E4"
STEP = 12.133 / 12  # inches between two lines of the grid


def column(number: int) -> float:
    return 0.6 + number * STEP


class SlideDeck(Deck):
    text_style = {"font": "Arial", "size": 12, "color": INK}
    high, grey = RED, GREY
    left, right, table_top, table_bottom = 0.6, 12.733, 1.95, 6.75
    table_head = {"bold": True, "size": 11, "color": GREY}
    table_body = {"size": 14}
    table_lines = (INK, "D9D9D9")

    def grid(self, lines: int) -> None:
        for number in range(lines):
            self.line(column(number), 0, column(number), 7.5, PALE, 0.5)

    def page(self, title, note="", kicker="", short=""):
        size = fit_size(title, 9.7, 2, 26, 18, bold=True, track=-0.4)
        self.start(title, 0.6, 1.2, 9.706, 1.0, size=size, bold=True, track=-0.4, line=0.95)
        self.grid(13)
        self.line(0.6, 0.55, 12.733, 0.55, INK, 1.5)
        self.text(0.6, 0.68, 7.9, 0.25, shorten(self.case.borrower, 90), size=10.5, bold=True)
        if self.case.is_sample:
            self.text(column(8), 0.68, 3.033, 0.25, self.sample_mark(), size=10.5, color=RED)
        self.text(column(11), 0.68, STEP, 0.25, str(len(self.file.slides)), size=10.5, bold=True, align="r")
        self.place_title()
        self.note_box = self.small(0.6, 6.95, 12.1, note, 10.5)

    def cover(self):
        story, name = self.story, shorten(self.case.borrower, 130)
        size = fit_size(name, 7.785, 4, 50, 22, bold=True, track=-1.4)
        self.start(name, 0.6, 1.5, 7.785, 3.0, size=size, bold=True, track=-1.4, line=0.92)
        self.grid(9)
        self.rect(column(8), 0, WIDE - column(8), 7.5, RED)
        self.line(0.6, 0.55, 8.389, 0.55, INK, 1.5)
        self.text(0.6, 0.68, 4.0, 0.25, "Credit due diligence", bold=True)
        self.text(column(4), 0.68, 3.741, 0.25, story.date)
        self.place_title()
        self.line(0.6, 5.55, 8.389, 5.55, INK)
        self.text(0.6, 5.7, 1.82, 0.6, "Loan requested", bold=True)
        self.text(column(2), 5.68, 5.561, 0.9, shorten(story.loan(), 170) + "." if story.loan() else NO_LOAN, size=16, line=1.05)
        number, of, are = story.score()
        big = 480.0
        while self.width_of(number, big, bold=True) > 4.3:
            big -= 5
        self.text(8.789, -0.35 + (480 - big) / 72 * 0.45, 4.4, 6.0, number, size=big, bold=True, color="FFFFFF", line=0.8)
        self.text(9.039, 6.0, 4.0, 0.9, of, are, size=24, bold=True, color="FFFFFF", line=1.0)
        mark = [(f"{self.sample_mark()}   ", {"color": RED})] if self.case.is_sample else []
        self.text(0.6, 6.85, 7.785, 0.25, [*mark, self.no_decision()], size=10.5, color=GREY)

    def figures(self):
        story, top = self.story, self.story.bar_top()
        self.page(story.headline(), self.figures_note("Bars share one scale"))
        self.text(column(3), 2.35, 3.0, 0.3, "The application says", size=13, bold=True, color=RED)
        self.text(column(8), 2.35, 4.0, 0.3, "The audited accounts say", size=13, bold=True)
        for number, m in enumerate(story.mismatches[:2]):
            y = 2.75 + 2.1 * number
            self.line(0.6, y, 12.733, y, INK)
            self.text(0.6, y + 0.2, 2.831, 0.9, m.label, [(m.words, {"color": RED})], size=17, bold=True, line=1.1)
            for which, value, x, color in (("claimed", m.claimed, column(3), RED), ("actual", m.actual, column(8), INK)):
                size = fit_size(value, 4.0, 1, 72, 24, bold=True, track=-3)
                self.text(x, y + 0.05 + (72 - size) / 72 * 0.6, 4.449, 1.2, value, size=size, bold=True, color=color, track=-3, line=0.95)
                if (share := m.share(which, top)) is not None:
                    self.rect(x, y + 1.45, max(0.02, share * 3.943), 0.22, color)

    def evidence(self):
        shown = self.story.pairs[:4]
        extra = "Code found every quote on the page it cites."
        total = len(self.story.pairs)
        note = f"Showing {len(shown)} of {total}, most serious first. {extra}" if total > len(shown) else extra
        self.page(self.story.contradictions_title(), note)
        self.text(column(1), 1.95, 4.0, 0.3, "One document says", size=13, bold=True, color=RED)
        self.text(column(7), 1.95, 4.0, 0.3, "Another says", size=13, bold=True)
        for number, pair in enumerate(shown):
            y = 2.25 + 1.14 * number
            self.line(0.6, y, 12.733, y, INK)
            self.text(0.6, y + 0.08, STEP, 0.8, str(pair.number), size=38 if pair.number < 100 else 26, bold=True, line=0.9)
            for x, cited, bold in ((column(1), pair.one, True), (column(7), pair.other, False)):
                quote = f"“{shorten(cited.quote, 190)}”"
                size = fit_size(quote, 4.75, 3, 14, 10, bold=bold)
                self.text(x, y + 0.13, 4.803, 0.95, [(quote, {"bold": bold, "size": size})],
                          [(place(cited, 70), {"size": 10.5, "color": GREY})], line=1.02, after=2)

    def warnings(self):
        story, shown = self.story, self.story.shown_gauges()
        if not shown:
            return self.plain_warnings()
        self.page(story.warnings_title())
        total = len(story.calculated)
        size = 190 if total < 100 else 130
        self.text(0.52, 1.85, 3.64, 3.0, str(total), size=size, bold=True, track=-12, line=0.85)
        words = "How far each ratio is past the level where it is flagged."
        if len(shown) < total:
            words += f" {count_word(len(shown)).capitalize()} of the {count_word(total)} {'fits' if len(shown) == 1 else 'fit'} on this scale."
        self.text(0.6, 5.05, 2.73, 1.5, words, size=13, color=GREY, line=1.1)
        zero = 9.447
        self.text(zero - 1, 1.95, 2.0, 0.25, "Limit", size=11, bold=True, align="ctr")
        for number, g in enumerate(shown):
            y = 2.35 + 0.63 * number
            color = RED if g.severity == "high" else INK
            self.line(column(4), y, 12.733, y, PALE)
            self.text(column(4), y + 0.11, 2.629, 0.45, [(shorten(g.title, 36), {"bold": True, "size": 11.5})],
                      [(f"{g.result}, flagged {g.limit}", {"size": 10, "color": GREY})], line=1.0)
            wide = max(0.02, abs(g.past) * 2.0225)
            start = zero - wide if g.past < 0 else zero
            self.rect(start, y + 0.14, wide, 0.34, color)
            x, align = (start - 1.1, "r") if g.past < 0 else (zero + wide + 0.1, "l")
            self.text(x, y + 0.2, 1.0, 0.25, signed(g.past), bold=True, color=color, align=align)
        self.line(zero, 2.2, zero, 2.34 + 0.63 * len(shown), INK, 1.5)
        self.small(column(4), 6.95, 8.0, self.limits_note, 10.5)


class PageMemo(Memo):
    text_style = {"font": "Arial", "size": 10, "color": INK}
    high, grey = RED, GREY
    table_lines, table_line_width = (INK, "D9D9D9"), 8
    names = {"What does not match, or was left out": "Findings", "Warning signs in the accounts": "Warning signs"}
    label, content = 4.0, 13.4  # cm: the two columns of every page

    def band(self, title: str, bottom: float = 0.4):
        """A line, a label on the left, and room for the content on the right."""
        line = (INK, 8)
        left, right = self.row(
            self.grid(self.doc, [self.label, self.content]),
            {"top": line, "pad": (0.18, 0, 0, 0.3)}, {"top": line, "pad": (0.18, 0, bottom, 0)}, split=True,
        )
        self.text(left, title, bold=True, size=10)
        self.last_band = right
        return right

    def anchor(self) -> None:
        """Keep the label, the headings and the first two rows of a long table on one page.

        Word ignores "keep with next" in a table inside a table, so the other rows get a box of their own.
        """
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn

        cell = self.last_band
        inner, first = cell.tables[0], cell._tc.getparent()
        rows = inner._tbl.tr_lst
        if len(rows) < 5:
            return
        outer = self.doc.tables[-1]
        outer.widths = [self.label, self.content]
        _, rest = self.row(outer, {}, {"pad": (0, 0, 0.4, 0)}, split=True)
        table = self.grid(rest, [c.width.cm for c in inner.columns])
        after = list(inner._tbl.itersiblings())
        for row in rows[3:]:
            table._tbl.append(row)
        for element in after:
            rest._tc.append(element)
        first.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        cell._tc.tcPr.find(qn("w:tcMar")).find(qn("w:bottom")).set(qn("w:w"), "0")

    def warning_signs(self):
        super().warning_signs()
        if self.story.calculated:
            self.anchor()

    def questions(self):
        super().questions()
        if self.case.questions():
            self.anchor()

    def section(self, title, new_page=False):
        if new_page and title.startswith("Appendix"):  # the findings follow the key figures
            self.new_page()
        return self.band(self.names.get(title, title)), self.content

    def first_page(self):
        story, case = self.story, self.case
        line = {"top": (INK, 12), "pad": (0.15, 0, 0.2, 0)}
        cells = self.row(self.grid(self.doc, [4.0, 7.2, 6.2]), line, line, line)
        for cell, words, color in zip(cells, ("Credit memo", story.date, "SAMPLE" if case.is_sample else ""), (INK, INK, RED)):
            self.text(cell, words, bold=True, size=9, color=color)
        left, right = self.row(
            self.grid(self.doc, [12.2, 5.2]), {"pad": (0.5, 0, 0, 0.4)},
            {"fill": RED, "pad": (0.1, 0.4, 0.35, 0.4), "valign": "bottom"}, height=6.2,
        )
        name = shorten(case.borrower, 130)
        self.text(left, name, size=fit_size(name, 4.5, 5, 32, 18, bold=True, track=-0.9), bold=True, track=-0.9, line=0.9)
        number, of, are = story.score()
        self.text(right, number, size={1: 118, 2: 100}.get(len(number), 66), bold=True, color="FFFFFF", track=-4, line=0.82)
        self.text(right, f"{of} {are}", size=11, bold=True, color="FFFFFF", before=4)
        self.gap(self.doc, 10)

        cell = self.band("Loan requested")
        self.text(cell, f"{story.loan()}." if story.loan() else NO_LOAN, size=11)
        if story.loan():
            self.small(cell, story.loan_places(), before=2)
        if story.mismatches:
            self.compare(self.band("Figures that do not match"))
        self.read_first(self.band("Read these first"))
        cell = self.band("Not covered")
        for note in story.open_points():
            self.text(cell, note)
        self.new_page()
        cell = self.band("Key figures")
        if case.key_figures:
            self.figures_table(cell, self.content, (5.6, 2.6, 2.6, 2.6))
        self.small(cell, self.figures_note(unit=True), before=4)

    def compare(self, into):
        """The two figures side by side, each with its bar."""
        table, top = self.grid(into, [3.9, 4.75, 4.75]), self.story.bar_top()
        for cell, words, color in zip(self.row(table), ("", "The application says", "The accounts say"), (INK, RED, INK)):
            self.text(cell, words, bold=True, size=8.5, color=color)
        for m in self.story.mismatches:
            cells = self.row(table, *[{"pad": (0.12, 0, 0.22, 0.2)}] * 3)
            self.text(cells[0], m.label, bold=True, before=6)
            self.text(cells[0], m.words, bold=True, color=RED)
            for cell, which, value, color in ((cells[1], "claimed", m.claimed, RED), (cells[2], "actual", m.actual, INK)):
                self.text(cell, value, size=fit_size(value, 1.72, 1, 27, 12, bold=True, track=-1), bold=True, color=color, track=-1, line=0.95, after=3)
                if (share := m.share(which, top)) is not None:
                    self.bar(cell, share, 4.3, 0.16, color)

    def read_first(self, into):
        table = self.grid(into, [1.3, 12.1])
        for position, (number, finding, words) in enumerate(self.flags()):
            look = {"top": ("D9D9D9", 4), "pad": (0.12, 0, 0.14, 0)} if position else {"pad": (0, 0, 0.14, 0)}
            left, right = self.row(table, look, look)
            self.text(left, str(number), size=17 if number < 100 else 13, bold=True, line=0.95)
            self.text(right, shorten(finding.title, 120), bold=True)
            self.text(right, words, color=GREY)
        if more := self.more_flags():
            self.small(into, more, before=2)

    def finding(self, into, width, number, finding, quotes, notes, is_first):
        if is_first:
            self.halves = self.grid(into, [width / 2, width / 2])
        table = self.halves
        look = {"pad": (0, 0, 0.08, 0)} if is_first else {"top": (INK, 6), "pad": (0.18, 0, 0.08, 0)}
        (cell,) = self.row(table, look, span=2)
        self.text(cell, f"{number}  ", finding.title, bold=True, size=11.5, keep=True)
        self.small(cell, self.facts(finding), after=2, keep=True)
        self.text(cell, finding.explanation, keep=bool(quotes))
        disagree = finding.type == "contradiction"
        for n, pair in enumerate(self.in_twos(quotes)):
            cells = self.row(table, *[{"pad": (0.06, 0, 0.22, 0.3)}] * 2)
            for m, (cell, cited) in enumerate(zip(cells, pair)):
                if cited:
                    self.text(cell, f"“{cited.quote}”", size=9, color=RED if disagree and n == m == 0 else INK)
                    self.source(cell, cited)
        if notes:
            (cell,) = self.row(table, {"pad": (0, 0, 0.22, 0)}, span=2)
            self.small(cell, notes, size=8.5)
