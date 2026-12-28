"""K. Ledger: set like a page of accounts, with ruled lines and an amber column for problems. AREA 5."""
from __future__ import annotations

from fineprint.outputs.case import shorten, split_result, to_number
from fineprint.outputs.designs.common import AnnualReport, FramedDeck, difference
from fineprint.outputs.memo_kit import READABLE
from fineprint.outputs.story import LIMITS, page, short_name, signed, year_change
from fineprint.outputs.widths import fit_size

INK, LINE, GREY, BODY = "1B2A28", "B5CBC4", "4F625E", "33443F"
AMBER, EDGE, BROWN = "FFF0D2", "E0A450", "8F4E00"
FONT = "Cambria"
TOTALS = ("Profit for the year", "Cash")  # accounts rule off a total with a line above and two below


def off_by(m) -> str:
    off = difference(m)
    return m.words if off is None else f"{abs(off):,.10g} {'over' if off > 0 else 'under'}"


class SlideDeck(FramedDeck):
    background = "FCFDFB"
    text_style = {"font": FONT, "size": 13, "color": INK}
    high, grey = BROWN, GREY
    x, end = 0.6, 12.733
    left, right, table_top, table_bottom = 0.6, 12.733, 1.35, 6.5
    table_head = {"bold": True, "size": 12.5, "color": GREY}
    table_body = {"size": 14.5}
    table_lines = (INK, LINE)
    foot_color, mark_color, number_color = GREY, BROWN, INK

    def rules(self) -> None:
        self.rect(0.6, 0.46, 12.13, 0.028, INK)
        self.rect(0.6, 0.52, 12.13, 0.028, INK)

    def page(self, title, note="", kicker="", short="", side=""):
        self.head(title, 0.6, 0.67, 10.2, 1, 27, 15, bold=True)
        self.place_title()
        self.rules()
        self.text(9.7, 0.77, 3.03, 0.25, side, size=12.5, color=GREY, align="r")
        self.foot(note)

    def amber(self, x: float, top: float, bottom: float) -> None:
        self.rect(x, top, 12.733 - x, bottom - top, AMBER)
        self.rect(x - 0.015, top, 0.025, bottom - top, EDGE)

    def across(self, y: float, color: str = LINE) -> None:
        self.rect(0.6, y, 12.133, 0.022, color)

    def cell(self, x: float, y: float, w: float, h: float, words: str, size: float, **style) -> None:
        """A figure ends at x + w."""
        look = {"align": "r", "anchor": "ctr", **style}
        self.text(x, y, w, h, words, size=fit_size(words, w * 0.98, 1, size, 8, FONT, look.get("bold", False)), **look)

    def cover(self):
        story, shown = self.story, self.story.mismatches[:3]
        self.head(shorten(self.case.borrower, 130), 0.6, 1.26, 12.1, 2, 45, 24, bold=True, line=0.98)
        self.place_title()
        self.rules()
        self.text(0.6, 0.69, 6, 0.3, "Credit due diligence", size=15, bold=True)
        self.text(8.7, 0.69, 4.03, 0.3, story.date, size=15, color=GREY, align="r")
        loan = self.loan_words()
        self.text(0.6, 2.82, 12.1, 0.65, loan, size=fit_size(loan, 12, 2, 17, 11, FONT), color=BODY)
        if shown:
            self.amber(9.1, 3.87, 4.33 + 0.65 * len(shown))
            unit = story.unit or "As printed"
            for x, w, words, style in ((0.6, 3.8, unit, {"align": "l"}), (4.45, 2.2, "Application", {}), (6.8, 2.1, "Accounts", {}), (9.2, 3.35, "Difference", {"color": BROWN})):
                self.cell(x, 3.87, w, 0.45, words, 16, **{"bold": True, "color": GREY, **style})
            self.across(4.32, INK)
            for n, m in enumerate(shown):
                y = 4.34 + 0.65 * n
                self.cell(0.6, y, 3.8, 0.63, m.label, 24, align="l")
                self.cell(4.45, y, 2.2, 0.63, m.claimed, 24)
                self.cell(6.8, y, 2.1, 0.63, m.actual, 24)
                self.cell(9.2, y, 3.35, 0.63, off_by(m), 24, bold=True, color=BROWN)
                self.across(y + 0.63)
        else:
            self.text(0.6, 4.2, 12, 0.6, f"{' '.join(story.score())}.", size=26, bold=True)
        counts = [f"{number} {words}" for number, _, words in story.tallies()]
        self.text(0.6, 6.42, 12, 0.35, [(counts[0], {"bold": True}), "".join(f"    {c}" for c in counts[1:])], size=18)
        self.cover_foot(0.6, 7.02, 12.1, GREY, BROWN)

    def figures(self):
        rows = self.case.key_figures[:10]
        now, before = self.story.years()
        gone = any(f.claimed and f.claimed.dismissed for f in rows)
        note = f"Applied is the figure in the loan application, shown where it gives one.{self.story.red_note if gone else ''} {self.story.figure_places()}."
        self.page(self.story.trend_title(), note, side=self.story.unit)
        step = min(0.62, 4.78 / max(1, len(rows)))
        bottom = 1.72 + step * len(rows)
        self.amber(10.46, 1.39, bottom)
        for x, w, words, style in ((0.6, 3.9, "From the accounts", {"align": "l"}), (4.5, 2.0, before, {}), (6.65, 1.95, now, {}),
                                   (8.75, 1.55, "Change", {}), (10.55, 2.05, "Applied", {"color": BROWN})):
            self.cell(x, 1.39, w, 0.31, words, 12.5, **{"bold": True, "color": GREY, **style})
        self.across(1.7, INK)
        for n, f in enumerate(rows):
            y = 1.72 + step * n
            self.cell(0.6, y, 3.9, step, f.label, 18.5, align="l")
            self.cell(4.5, y, 2.0, step, f.prior or "not read", 18.5)
            self.cell(6.65, y, 1.95, step, f.current, 18.5)
            self.cell(8.75, y, 1.55, step, signed(year_change(f)), 18.5)
            if f.claimed:
                wrong = f.claimed.differs
                self.cell(10.55, y, 2.05, step, f.claimed.text, 18.5, bold=wrong, color=BROWN if wrong else INK)
            if f.label in TOTALS:
                wide = min(1.9, self.width_of(f.current, 18.5) + 0.12)
                for at in (y + step / 2 - 0.17, y + step / 2 + 0.15):
                    self.rect(8.6 - wide, at, wide, 0.02, INK)
            self.across(y + step - 0.02)

    def evidence(self):
        shown, total = self.story.pairs[:4], len(self.story.pairs)
        files = {tuple(short_name(c.source_id, 40) for c in (p.one, p.other)) for p in shown}
        note = "Page: first the document on the left, then the one on the right. Code found every quote on its page."
        if len(files) == 1:
            ((one, other),) = files
            note = f"Page: first {one}, then {other}. Code found every quote on its page."
        self.page(self.story.contradictions_title(), note, side=f"{len(shown)} of {total} entries shown" if total > len(shown) else "")
        step = 1.17
        self.amber(11.75, 1.38, 1.68 + step * len(shown))
        one, other = (words[:1].lower() + words[1:] for words in self.sides(shown))
        for x, w, words, style in ((0.6, 0.5, "No.", {}), (1.05, 5.2, f"Entered in {one}", {}), (6.45, 5.2, f"Found in {other}", {}), (11.87, 0.85, "Page", {"color": BROWN})):
            self.cell(x, 1.38, w, 0.28, words, 12, **{"bold": True, "color": GREY, "align": "l", **style})
        self.across(1.66, INK)
        for n, pair in enumerate(shown):
            y = 1.68 + step * n
            self.text(0.6, y + 0.12, 0.45, 0.3, str(pair.number), size=15, bold=True)
            for x, cited in ((1.05, pair.one), (6.45, pair.other)):
                words = shorten(cited.quote, 170)
                self.text(x, y + 0.12, 5.1, 1.0, f"“{words}”", size=self.quote_size(words, 5.1, 3, 19, 15.5))
            self.text(11.87, y + 0.12, 0.85, 0.6, page(pair.one), [(page(pair.other), {"bold": True})], size=14, color=BROWN)
            self.across(y + step - 0.02)

    def warnings(self):
        shown, total = self.ranked(), len(self.story.calculated)
        if not shown:
            return self.plain_warnings()
        self.page(self.story.warnings_title(), LIMITS, side=f"{len(shown)} of {total} shown" if total > len(shown) else "")
        step = 0.637
        self.amber(10.55, 1.4, 1.78 + step * len(shown))
        for x, w, words, style in ((0.6, 5, "Ratio", {"align": "l"}), (5.6, 1.4, "Result", {}), (7.1, 2.9, "Flagged when", {}), (10.65, 1.95, "Past the level by", {"color": BROWN})):
            self.cell(x, 1.4, w, 0.36, words, 14, **{"bold": True, "color": GREY, **style})
        self.across(1.76, INK)
        for n, g in enumerate(shown):
            y = 1.78 + step * n
            self.cell(0.6, y, 5, step, g.title, 20.5, align="l", bold=g.severity == "high")
            self.cell(5.6, y, 1.4, step, g.result, 20.5)
            self.cell(7.1, y, 2.9, step, g.limit, 20.5)
            self.cell(10.65, y, 1.95, step, self.past(g), 20.5, bold=True, color=BROWN)
            self.across(y + step - 0.02)


class PageMemo(AnnualReport):
    text_style = {"font": FONT, "size": 10, "color": INK}
    high, grey, accent, body = BROWN, GREY, INK, BODY
    subheading_style = {"bold": True, "size": 11.5}
    table_style = {"size": 9.5}
    table_lines = (INK, LINE)
    rule = INK
    section_size = 14.5
    quote_look = {"top": (LINE, 6), "bottom": (LINE, 6), "pad": (0.12, 0, 0.12, 0)}
    other_look = {"fill": AMBER, "left": (EDGE, 6), "pad": (0.14, 0.2, 0.14, 0.15)}

    light, middle = FONT, EDGE
    heading, group_style, title_look = {"bold": True}, {"size": 12.5, "bold": True}, {"size": 11.5}
    section_size, shade, badges = 21.0, AMBER, True
    chart, colors = "none", (BROWN, INK)
    result_look = {"fill": AMBER}

    def double_rule(self) -> None:
        self.row(self.grid(self.doc, [17.4]), {"top": (INK, 14), "bottom": (INK, 6)}, height=0.13, exact=True)
        self.gap(self.doc, 3)

    def first_page(self):
        doc, story = self.doc, self.story
        self.double_rule()
        sample = "   SAMPLE" if self.case.is_sample else ""
        self.text(doc, ("Credit memo", {"bold": True}), f"{sample}\t", (story.date, {"color": GREY}), size=10.5, tab=17.4, after=6)
        self.name(doc, 17.4, 26, after=6)
        self.asks(doc, INK, size=10.5, color=BODY, after=8)
        table = self.grid(doc, [0.95, 13.5, 2.95])
        source = {"fill": AMBER, "left": (EDGE, 6), "pad": (0.13, 0.22, 0.13, 0.1)}
        for cell, words, color in zip(self.row(table, {"pad": (0.1, 0, 0.1, 0)}, {"pad": (0.1, 0, 0.1, 0)}, source), ("No.", "Entry", "Source"), (GREY, GREY, BROWN)):
            self.text(cell, words, bold=True, size=9.5, color=color)
        for n, (number, finding, words) in enumerate(self.flags()):
            line = {"top": (INK if not n else LINE, 6), "pad": (0.1, 0, 0.12, 0)}
            left, cell, right = self.row(table, line, line, {**source, "top": line["top"]})
            self.text(left, str(number), bold=True)
            self.text(cell, shorten(finding.title, 110), bold=True, after=1)
            self.text(cell, words, size=9.5, color=BODY)
            if split_result(finding.explanation):
                self.text(right, "Calculated", size=9.5, color=BROWN)
            else:
                last = finding.citations[-1] if finding.citations else None
                self.text(right, page(last) if last else "", size=9.5, color=BROWN)
                self.text(right, short_name(last.source_id, 18) if last else "", size=8, color=BROWN)
        if more := self.more_flags():
            self.small(doc, more, before=2)
        self.ledger_figures()
        self.not_covered(doc)

    def ledger_figures(self) -> None:
        """The key figures with the application in the amber column."""
        figures = self.case.key_figures
        self.text(self.doc, "Key figures", before=10, after=4, keep=True, size=14, bold=True)
        if figures:
            now, before = self.story.years()
            widths = [6.9, 3.4, 3.4, 3.7]
            printed = [t for f in figures for t in (f.prior, f.current, f.claimed.text if f.claimed else "") if t]
            size = min(fit_size(t, 3.0 / 2.54, 1, 9.5, READABLE, FONT, True) for t in printed)
            table = self.grid(self.doc, widths)
            pad = {"pad": (0.06, 0, 0.06, 0)}
            amber = {"fill": AMBER, "left": (EDGE, 6), "pad": (0.06, 0, 0.06, 0.2)}
            rows = [(self.story.unit or "As printed", before, now, "Applied")]
            rows += [(f.label, f.prior or "not read", f.current, f.claimed.text if f.claimed else "") for f in figures]
            for n, values in enumerate(rows):
                line = {"top": (INK if n == 1 else LINE, 6)} if n else {}
                last = {"bottom": (LINE, 6)} if n == len(rows) - 1 else {}
                now_look = {"pad": (0.06, 0, 0.06, 0.25)}
                cells = self.row(table, *[{**pad, **line, **last}] * 2, {**now_look, **line, **last}, {**amber, **line, **last})
                differs = n > 0 and bool(figures[n - 1].claimed and figures[n - 1].claimed.differs)
                for k, (cell, words) in enumerate(zip(cells, values)):
                    color = BROWN if k == 3 and (differs or not n) else GREY if not n else INK
                    side = {"align": "r"} if k else {}
                    self.text(cell, words, size=size, bold=not n or (k == 3 and differs), color=color, keep=n < len(rows) - 1, **side)
        self.small(self.doc, self.figures_note(unit=True), size=7.5, before=3)

    def head(self, header):
        self.gap(header, 22)
        self.row(self.grid(header, [self.width]), {"top": (INK, 14), "bottom": (INK, 6)}, height=0.13, exact=True)
        self.head_line(header, {"bold": True, "color": INK}, {"color": GREY}, before=5)

    def badge(self, cell, number, finding):
        self.text(cell, f"{number}.", size=15, bold=True, color=BROWN if finding.severity == "high" else INK)

    def compare(self, into, width, quotes, values):
        """An entry in the accounts: both figures, and the difference in the amber column."""
        one, other = (to_number(v) for v in values)
        table = self.grid(into, [width - 6.4, 3.2, 3.2])
        amber = {"fill": AMBER, "left": (EDGE, 6), "pad": (0.1, 0.2, 0.1, 0)}
        pad = {"pad": (0.1, 0, 0.1, 0.1)}
        for n, (cited, value) in enumerate(zip(quotes, values)):
            line = {"top": (INK if not n else LINE, 6)}
            cells = self.row(table, {**pad, **line}, {**pad, **line}, {**amber, **line})
            self.text(cells[0], f"“{cited.quote}”", keep=True)
            self.source(cells[0], cited, keep=True)
            self.text(cells[1], value, size=15, bold=True, align="r")
            self.text(cells[2], "")
        off = (one or 0) - (other or 0)
        end = {"top": (INK, 6), "bottom": (INK, 14)}
        cells = self.row(table, {**pad, **end}, {**pad, **end}, {**amber, **end})
        self.text(cells[0], "Difference", bold=True)
        self.text(cells[2], f"{abs(off):,.10g} {'over' if off > 0 else 'under'}", size=12.5, bold=True, color=BROWN, align="r")
