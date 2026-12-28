"""B. Data Desk: a financial newspaper. The headline is the finding, small charts carry the page. AREA 5."""
from __future__ import annotations

from fineprint.outputs.case import KeyFigure, shorten, to_number
from fineprint.outputs.designs.common import AnnualReport
from fineprint.outputs.slide_kit import WIDE, Deck
from fineprint.outputs.story import NO_LOAN, count_word, place, short_name, places, signed, split_marked, year_change
from fineprint.outputs.widths import fit_size

BLUE, RED, INK, GREY = "1D4E89", "C1272D", "14202E", "5A6673"
LINE, PALE, PANEL = "C9D3DD", "E3E9EF", "EDF2F7"
SERIF = "Georgia"
PANELS = [(0.65 + 3.05 * n) for n in range(4)]  # where the four columns start
PANEL_WIDTH = 2.88


class SlideDeck(Deck):
    text_style = {"font": "Arial", "size": 12, "color": INK}
    high, grey = RED, GREY
    left, right, table_top, table_bottom = 0.65, 12.68, 2.0, 6.75
    table_head = {"bold": True, "size": 11, "color": GREY}
    table_body = {"size": 13}
    table_lines = (INK, LINE)

    def bottom(self, note: str, page: str = "") -> None:
        self.line(0.65, 6.92, 12.68, 6.92, LINE)
        self.note_box = self.small(0.65, 7.0, 9.6, note, 10)
        mark = f"{self.sample_mark()}   " if self.case.is_sample else ""
        self.text(9.68, 7.0, 3.0, 0.25, [(mark, {"color": RED}), (page, {"bold": True})], size=10, align="r")

    def page(self, title, note="", kicker="", short="", under=""):
        self.start(title, 0.65, 0.86, 11.9, 0.6, size=fit_size(title, 11.8, 1, 27, 16, SERIF, True), bold=True, font=SERIF, line=0.98)
        self.rect(0.65, 0.42, 0.55, 0.09, BLUE)
        self.text(0.65, 0.6, 6.0, 0.25, kicker, size=11, bold=True, color=BLUE)
        self.place_title()
        if under:
            self.text(0.65, 1.42, 11.0, 0.35, under, size=14, color=GREY)
        self.bottom(note, str(len(self.file.slides)))

    def cover(self):
        story, case = self.story, self.case
        title = story.headline()
        self.start(title, 0.65, 0.98, 7.6 if story.mismatches else 11.9, 3.0, size=fit_size(title, 7.6, 4, 37, 24, SERIF, True), bold=True,
                   font=SERIF, line=0.98)
        self.rect(0, 0, WIDE, 0.16, BLUE)
        self.text(0.65, 0.5, 8.0, 0.3, [("Credit due diligence", {"bold": True, "color": BLUE}), f"   {story.date}"], color=GREY)
        self.place_title()
        asks = f" asks for “{shorten(story.loan_in_sentence(), 170)}”." if story.loan() else f". {NO_LOAN}"
        name = shorten(case.borrower, 110)
        size = fit_size(name + asks, 6.9, 3, 15, 11)
        self.text(0.65, 4.0, 7.0, 0.9, [(name, {"bold": True}), asks], size=size, color=GREY, line=1.12)
        if story.mismatches:
            self.claimed_and_filed()
        self.line(0.65, 5.25, 12.68, 5.25, INK, 1.5)
        for n, (number, kind, words) in enumerate(story.tallies()):
            x = 0.65 + 3.03 * n
            if n:
                self.line(x - 0.2, 5.45, x - 0.2, 6.6, LINE)
            self.text(x, 5.32, 2.7, 0.95, number, size=54, bold=True, font=SERIF, color=RED if kind == "high" else INK, line=0.9)
            self.text(x, 6.3, 2.7, 0.3, "high severity findings" if kind == "high" else words, size=13, color=GREY)
        cited = f"Sources: {story.mismatch_places()}. " if story.mismatches else ""
        self.bottom(cited + self.no_decision())

    def claimed_and_filed(self):
        """The panel on the first slide. Bars share one scale."""
        story, top = self.story, self.story.bar_top()
        self.rect(8.75, 0.55, 3.93, 4.4, PANEL)
        self.text(8.98, 0.72, 3.5, 0.55, [("Claimed and filed", {"bold": True, "size": 13})],
                  [(story.unit or "As printed", {"size": 10.5, "color": GREY})])
        for number, m in enumerate(story.mismatches[:2]):
            y = 1.43 + 1.45 * number
            self.text(8.98, y, 3.4, 0.25, m.label, bold=True)
            for row, (which, value, color) in enumerate((("claimed", m.claimed, RED), ("actual", m.actual, BLUE))):
                wide = m.share(which, top)
                x = 8.98
                if wide is not None:
                    wide = max(0.02, wide * 2.21)
                    self.rect(x, y + 0.32 + 0.38 * row, wide, 0.3, color)
                    x += wide + 0.08
                room = 12.6 - x
                size = fit_size(value, room, 1, 13, 8, SERIF, True)
                self.text(x, y + 0.32 + 0.38 * row, room, 0.3, value, size=size, bold=True, font=SERIF, color=color, anchor="ctr")
        self.text(8.98, 4.5, 3.6, 0.25, [("■ ", {"color": RED}), "Application   ", ("■ ", {"color": BLUE}), "Audited accounts"],
                  size=10.5, color=GREY)

    def has_figures(self):
        return bool(self.charted())  # also useful when nothing is wrong

    def figures(self):
        """Up to eight small charts."""
        story = self.story
        now, before = story.years()
        shown = self.charted()
        under = f"{before} and {now} from the audited accounts" if before.isdigit() and now.isdigit() else "From the audited accounts"
        if any(f.claimed for f in shown):
            under += ", with the application where it gives a figure"
        cited = places([f.citation for f in shown] + [f.claimed.citation for f in shown if f.claimed])
        note = f"{story.unit + '. ' if story.unit else ''}Each panel has its own scale. Source: {cited}."
        self.page(story.trend_title(), note, "Key figures", under=under)
        for number, figure in enumerate(shown):
            self.panel(PANELS[number % 4], 2.0 + 2.47 * (number // 4), figure, now, before)

    def charted(self) -> list[KeyFigure]:
        figures = [f for f in self.case.key_figures if to_number(f.current) is not None]
        if len(figures) > 8:
            figures = [f for f in figures if f.label != "Total liabilities"]
        return figures[:8]

    def panel(self, x: float, y: float, figure: KeyFigure, now: str, before: str) -> None:
        wrong = bool(figure.claimed and figure.claimed.differs)
        self.line(x, y, x + PANEL_WIDTH, y, RED if wrong else INK, 2.25 if wrong else 1)
        self.text(x, y + 0.08, PANEL_WIDTH, 0.25, figure.label, size=12.5, bold=True)
        bars = [(figure.prior, before, LINE, INK, False), (figure.current, now, BLUE, INK, True)]
        if figure.claimed and to_number(figure.claimed.text) is not None:
            bars.append((figure.claimed.text, "Applied", RED, RED, True))
        values = [to_number(b[0]) for b in bars]
        above = max([v for v in values if v is not None and v > 0], default=0)
        below = -min([v for v in values if v is not None and v < 0], default=0)
        scale = 1.12 / ((above + below) or 1)
        zero = y + 2.0 - below * scale  # losses hang under this line
        for n, ((printed, name, fill, color, bold), value) in enumerate(zip(bars, values)):
            left = x + 0.88 * n
            high = max(0.01, abs(value or 0) * scale)
            if value is not None:
                self.rect(left, zero - high if value >= 0 else zero, 0.74, high, fill)
            label = zero - high - 0.24 if (value or 0) >= 0 else zero - 0.24
            size = fit_size(printed or "not read", 0.86, 1, 11, 7, bold=bold)
            self.text(left - 0.1, label, 0.94, 0.22, printed or "not read", size=size, bold=bold, color=color, align="ctr")
            self.text(left, y + 2.05, 0.74, 0.2, name if len(name) < 9 else name.split()[0], size=10, color=GREY, align="ctr")
        change = signed(year_change(figure))
        if len(bars) == 2 and change:
            self.text(x + 1.85, y + 1.5, 1.0, 0.5, change, size=fit_size(change, 1.0, 1, 20, 12, SERIF, True), bold=True, font=SERIF, align="r", anchor="b")

    def evidence(self):
        story, shown = self.story, self.story.pairs[:4]
        total = len(story.pairs)
        serious = "" if total <= len(shown) else f"The {count_word(len(shown))} most serious. "
        note = f"Showing {len(shown)} of {total}. The rest are in the memo." if total > len(shown) else ""
        self.page(story.contradictions_title(), note, "Evidence", under=f"{serious}Code found every quote on the page it cites")
        for x, pair in zip(PANELS, shown):
            self.line(x, 2.05, x + PANEL_WIDTH, 2.05, INK, 2.25)
            title = f"{pair.number}  {shorten(pair.finding.title, 90)}"
            size = fit_size(title, 2.8, 3, 14.5, 10, SERIF, True)
            self.text(x, 2.15, PANEL_WIDTH, 0.85, [(f"{pair.number}  ", {"color": RED}), title.partition("  ")[2]],
                      size=size, bold=True, font=SERIF, line=1.0)
            one, other = self.names(pair)
            self.text(x, 3.1, PANEL_WIDTH, 0.25, one, size=10.5, bold=True, color=RED)
            quote = f"“{shorten(pair.one.quote, 170)}”"
            self.text(x, 3.33, 2.83, 1.35, [(quote, {"italic": True, "size": fit_size(quote, 2.75, 5, 13, 8.5, SERIF)})],
                      [(place(pair.one, 44), {"size": 9.5, "color": GREY})], font=SERIF, line=1.03, after=3)
            self.rect(x, 4.78, PANEL_WIDTH, 1.9, PANEL)
            self.text(x + 0.14, 4.88, 2.68, 0.25, other, size=10.5, bold=True, color=BLUE)
            quote = f"“{shorten(pair.other.quote, 190)}”"
            self.text(x + 0.14, 5.11, 2.64, 1.5, [(quote, {"size": fit_size(quote, 2.6, 6, 12.5, 8.5)})],
                      [(place(pair.other, 44), {"size": 9.5, "color": GREY})], line=1.03, after=3)

    def names(self, pair) -> tuple[str, str]:
        """Who says what. Plain words if neither of the two is the application."""
        if self.story.speaker(pair.one) == "application":
            return "The application", "The filings"
        return "One document", "The application" if self.story.speaker(pair.other) == "application" else "Another document"

    def warnings(self):
        story, shown, changes = self.story, self.story.shown_gauges(), self.story.yearly_changes()
        if not shown:
            return self.plain_warnings()
        total = len(story.calculated)
        first = story.calculated[0][1].citations
        source = f" from {short_name(first[0].source_id, 50)}" if first else ""
        note = f"Calculated by code{source}." + (f" The memo lists all {count_word(total)}." if total > len(shown) else "")
        self.page(story.warnings_title(), note, "Warning signs", under="How far each ratio is past the level where it is flagged")
        zero = 6.2
        self.text(zero - 1, 1.95, 2.0, 0.22, "Limit", size=11, bold=True, align="ctr")
        for number, g in enumerate(shown):
            y = 2.35 + 0.62 * number
            color = RED if g.severity == "high" else BLUE
            self.text(0.65, y, 3.3, 0.3, shorten(g.title, 40), size=13, bold=g.severity == "high")
            self.line(0.65, y + 0.45, 8.75, y + 0.45, PALE)
            wide = max(0.02, abs(g.past) * 2.0)
            start = zero - wide if g.past < 0 else zero
            self.rect(start, y, wide, 0.32, color)
            x, align = (start - 1.08, "r") if g.past < 0 else (zero + wide + 0.08, "l")
            self.text(x, y + 0.02, 1.0, 0.28, signed(g.past), bold=True, color=color, align=align)
        self.line(zero, 2.2, zero, 2.21 + 0.62 * len(shown), INK, 1.25)
        self.rect(9.1, 2.0, 3.58, 4.7, PANEL)
        self.text(9.3, 2.14, 3.2, 0.3, "Year on year", size=14, bold=True, font=SERIF)
        for number, (name, change) in enumerate(changes[:5]):
            y = 2.6 + 0.58 * number
            self.line(9.3, y, 12.48, y, LINE)
            self.text(9.3, y + 0.13, 2.0, 0.3, shorten(name, 26), size=fit_size(name, 1.75, 1, 13, 9))
            size = fit_size(change, 1.48, 1, 16, 9, SERIF, True)
            self.text(11.0, y + 0.08, 1.48, 0.35, change, size=size, bold=True, font=SERIF, align="r")
        words = f"Any change {story.change_limit()} is flagged. " if changes else ""
        if len(changes) > 5:
            words = f"Showing 5 of {len(changes)}. {words}"
        self.text(9.3, 5.62 if changes else 2.75, 3.2, 1.0, words + self.limits_note, size=11, color=GREY, line=1.08)


class PageMemo(AnnualReport):
    text_style = {"font": "Arial", "size": 10, "color": INK}
    high, grey = RED, GREY
    subheading_style = {"bold": True, "size": 12, "font": SERIF}
    table_lines = (INK, LINE)
    footer_line = LINE

    accent, body, light, middle = BLUE, "34414F", SERIF, "C98A1B"
    heading, strong = {"bold": True, "under": INK, "line_width": 10}, {"bold": True}
    group_style = {"size": 12.5, "bold": True}
    section_size, shade = 20.0, PANEL
    versus, chart, colors, track = "bars", "middle", (RED, BLUE), PALE

    def first_page(self):
        story, case, doc = self.story, self.case, self.doc
        self.bar(doc, 1, 1.4, 0.2, BLUE)
        sample = ("SAMPLE", {"bold": True, "color": RED}) if case.is_sample else ""
        self.text(doc, ("Credit memo", {"bold": True, "color": BLUE}), f"   {shorten(case.borrower, 90)}   {story.date}   ", sample,
                  size=9, color=GREY, before=5, after=5)
        title = story.headline()
        self.text(doc, title, size=fit_size(title, 6.75, 4, 25, 16, SERIF, True), bold=True, font=SERIF, after=6, line=0.96)
        asks = f"The borrower asks for “{story.loan_in_sentence()}” ({story.loan_places()})." if story.loan() else NO_LOAN
        self.text(doc, asks, size=10.5, color=GREY, after=9, line=1.1)

        looks = [{"top": (INK, 10), "pad": (0.12, 0.3 if n else 0, 0.12, 0), **({"left": (LINE, 4)} if n else {})} for n in range(4)]
        for cell, (number, kind, words) in zip(self.row(self.grid(doc, [4.35] * 4), *looks), story.tallies()):
            self.text(cell, number, size=30, bold=True, font=SERIF, color=RED if kind == "high" else INK, line=0.95)
            self.text(cell, "high severity findings" if kind == "high" else words, size=8.5, color=GREY)
        self.gap(doc, 8)

        left, _, right = self.row(
            self.grid(doc, [10.2, 0.5, 6.7]), {"top": (INK, 10), "pad": (0.2, 0, 0, 0)}, {},
            {"fill": PANEL, "pad": (0.3, 0.35, 0.3, 0.35)}, split=True,
        )
        for position, (number, finding, words) in enumerate(self.flags()):
            self.text(left, (f"{number}  ", {"color": RED}), shorten(finding.title, 120), size=12, bold=True, font=SERIF,
                      before=8 if position else 0, after=2)
            self.text(left, words, after=3, line=1.1)
        if more := self.more_flags():
            self.small(left, more, before=4)
        self.text(left, "What this review did not cover", size=12, bold=True, font=SERIF, before=9, after=2)
        for note in story.open_points():
            self.text(left, note, line=1.1)
        self.side(right)

    def side(self, into):
        """The panel on the right: what was claimed against what was filed, and the key figures."""
        story, top = self.story, self.story.bar_top()
        if story.mismatches:
            self.text(into, "Claimed and filed", size=11, bold=True, font=SERIF)
            self.small(into, story.unit or "As printed", after=3)
            for m in story.mismatches:
                self.text(into, m.label, size=9, bold=True, before=5, after=2, keep=True)
                for which, value, color in (("claimed", m.claimed, RED), ("actual", m.actual, BLUE)):
                    size = fit_size(value, 0.62, 1, 10, 4.5, SERIF, True)
                    self.value_bar(into, m.share(which, top), value, (4.3, 1.7), 4.2, 0.38, 0.5, color, size=size, bold=True, font=SERIF)
            self.small(into, ("■ ", {"color": RED}), "Application  ", ("■ ", {"color": BLUE}), "Audited accounts", before=4, after=8)
        self.text(into, "Key figures", size=11, bold=True, font=SERIF, after=3, keep=True)
        if self.case.key_figures:
            self.figures_table(into, 6.0, (2.35, 1.2, 1.25, 1.2), size=8)
        self.small(into, self.figures_note(unit=not story.mismatches), size=7, before=4)

    def finding(self, into, width, number, finding, quotes, notes, is_first):
        widths = [7.2, 0.4, 4.7, 0.4, 4.7]
        if self.group(finding.severity, is_first):
            self.pairs = self.grid(into, widths)
            for cell, words, color in zip(self.row(self.pairs, *[{"pad": (0, 0, 0.1, 0)}] * 5),
                                          ("", "", "One document says", "", "Another says"), (INK, INK, RED, INK, BLUE)):
                self.text(cell, words, size=8.5, bold=True, color=color, keep=True)
        cells = self.row(self.pairs, *[{"top": (LINE, 6), "pad": (0.2, 0, 0.28, 0)}] * 5)
        self.text(cells[0], (f"{number}  ", {"color": RED}), finding.title, size=11.5, bold=True, font=SERIF, after=2)
        self.text(cells[0], finding.explanation, size=9.5, line=1.1)
        if notes:
            self.small(cells[0], notes, before=3)
        disagree = finding.type == "contradiction"
        for n, cited in enumerate(quotes):
            cell = cells[4] if disagree and n % 2 else cells[2]
            if self.is_figure(finding, quotes):
                self.text(cell, split_marked(cited.quote, finding)[1], size=20, bold=True, font=SERIF, color=BLUE if n else RED, line=0.95)
            self.text(cell, *self.quoted(cited, finding, color=BLUE if cell is cells[4] else RED), size=9.5, font=SERIF, after=2, line=1.05, before=5 if n > 1 or (n and not disagree) else 0)
            self.source(cell, cited)

    def head(self, header):
        """The blue mark of the newspaper, and a line under the words."""
        self.gap(header, 22)
        self.bar(header, 1, 1.4, 0.2, BLUE)
        self.head_line(header, {"bold": True, "color": BLUE}, {"color": GREY}, before=5, under=LINE, line_width=6)
