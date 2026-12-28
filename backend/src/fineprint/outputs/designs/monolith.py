"""N. Monolith: black and white towers, big plain type and one yellow. AREA 5."""
from __future__ import annotations

from fineprint.outputs.case import shorten
from fineprint.outputs.designs.common import AnnualReport, FramedDeck
from fineprint.outputs.photos import drawing, photo
from fineprint.outputs.story import signed
from fineprint.outputs.widths import fit_size

YELLOW, BLACK, GREY = "FFD21F", "111111", "555555"
FONT = "Tw Cen MT"


class SlideDeck(FramedDeck):
    background = BLACK
    text_style = {"font": FONT, "size": 15, "color": "FFFFFF"}
    high, grey = YELLOW, "D0D0D0"
    left, right, table_top, table_bottom = 0.667, 12.65, 1.45, 6.45
    table_head = {"bold": True, "size": 14, "color": YELLOW}
    table_body = {"size": 16}
    table_lines = (YELLOW, "4A4A4A")
    foot_style = {"size": 12.5}
    foot_color, mark_color, number_color = "FFFFFF", "FFFFFF", "FFFFFF"

    def dark(self, name: str, shade: float, bottom: float = 0.75) -> None:
        self.photo(photo(name, shades=(("down", BLACK, ((0, shade), (0.8, shade), (1, max(shade, bottom)))),)))

    def page(self, title, note="", kicker="", short=""):
        self.head(title, 0.667, 0.5, 12, 1, 37, 20, bold=True)
        self.dark("monolith-4", 0.88, 0.9)
        self.place_title()
        self.foot(note)

    def cover(self):
        story = self.story
        self.head(shorten(self.case.borrower, 130), 7.29, 1.75, 5.4, 4, 50, 24, bold=True, line=0.95, anchor="b")
        self.dark("monolith-1", 0.12, 0.35)
        self.place_title()
        self.rect(0.667, 0.43, 4.1, 0.39, BLACK)
        self.text(0.8, 0.43, 3.9, 0.39, [("Credit due diligence", {"bold": True}), f"  {story.date}"], size=15.5, anchor="ctr")
        number, of, words = story.score()
        self.rect(7.29, 5.34, 5.36, 0.99, YELLOW)
        wide = self.width_of(number, 61, True) + 0.25
        self.text(7.5, 5.34, 1.6, 0.99, number, size=61, bold=True, color=BLACK, anchor="ctr", line=0.9)
        said = f"{of} {words}"
        self.text(7.5 + wide, 5.34, 5.0 - wide, 0.99, said, size=fit_size(said, 4.95 - wide, 2, 20, 12, FONT, True), bold=True, color=BLACK, anchor="ctr")
        loan = self.loan_words()
        self.text(7.29, 6.5, 5.36, 0.85, loan, size=fit_size(loan, 5.3, 3, 15.5, 9, FONT))
        wide = min(6.2, self.width_of(f"{self.sample_mark()}   {self.no_decision()}", 10.5) + 0.6)
        self.rect(0.667, 6.96, wide, 0.29, BLACK)
        self.cover_foot(0.77, 7.0, wide - 0.15, "FFFFFF", YELLOW)

    def figures(self):
        self.head(self.mismatch_title(), 0.667, 0.5, 12, 1, 37, 20, bold=True)
        self.photo(photo("monolith-2", shades=(("down", BLACK, ((0, 0.5), (0.42, 0.35), (0.6, 0.05), (0.85, 0.3), (1, 0.85))),)))
        self.place_title()
        for n, m in enumerate(self.story.mismatches[:2]):
            x = 0.68 + 6.23 * n
            self.rect(x, 1.48, 5.72, 0.025, YELLOW)
            self.text(x, 1.63, 3.9, 0.35, m.label, size=20.5, bold=True)
            self.text(x + 2.7, 1.63, 3.02, 0.35, m.words, size=20.5, bold=True, color=YELLOW, align="r")
            for left, value, color, where in ((x, m.claimed, YELLOW, "in the application"), (x + 3.01, m.actual, "FFFFFF", "in the accounts")):
                self.text(left, 2.05, 2.95, 0.9, value, size=fit_size(value, 2.75, 1, 52, 18, FONT, True), bold=True, color=color)
                self.text(left, 3.02, 2.9, 0.3, where, size=17)
        self.foot(self.figures_note())

    def evidence(self):
        shown = self.story.pairs[:4]
        self.background = "FFFFFF"
        self.head(self.story.contradictions_title(), 4.42, 0.46, 8.3, 1, 31, 18, bold=True, color=BLACK)
        self.background = type(self).background
        self.photo(photo("monolith-3", 3.74, 7.5), 0, 0, 3.74, 7.5)
        self.rect(3.74, 0, 0.14, 7.5, YELLOW)
        self.place_title()
        for x, words in zip((5.04, 8.95), self.sides_say(shown)):
            self.text(x, 1.24, 3.7, 0.25, words, size=13.5, bold=True, color=BLACK)
        for n, pair in enumerate(shown):
            y = 1.57 + 1.31 * n
            self.rect(4.42, y, 8.23, 0.025, BLACK)
            self.text(4.42, y + 0.08, 0.62, 0.6, str(pair.number), size=32 if pair.number < 10 else 24, bold=True, color=BLACK)
            for x, cited in ((5.04, pair.one), (8.95, pair.other)):
                self.quote(x, y + 0.11, 3.68, 1.2, cited, 3, 22, 16.5, {"size": 12, "color": GREY}, color=BLACK)
        self.foot(self.evidence_note(shown=len(shown)), x=4.42, note_y=6.78, foot="444444", mark="444444", number="444444")

    def warnings(self):
        shown = self.ranked()
        if not shown:
            return self.plain_warnings()
        self.head(self.story.warnings_title(), 0.667, 0.5, 12, 1, 37, 20, bold=True)
        self.dark("monolith-4", 0.68)
        self.place_title()
        for n, g in enumerate(shown):
            y, color = 1.45 + 0.73 * n, YELLOW if g.severity == "high" else "FFFFFF"
            title = shorten(g.title, 50)
            self.text(0.667, y, 3.85, 0.42, title, size=fit_size(title, 3.8, 1, 19, 11, FONT, True), bold=True, anchor="ctr")
            self.text(4.58, y, 2.55, 0.42, f"{g.result}, flagged {g.limit}", size=15, anchor="ctr")
            self.rect(7.16, y, max(0.03, 4.49 * abs(g.past)), 0.42, color)
            self.text(11.7, y, 0.95, 0.42, self.past(g), size=25, bold=True, color=color, align="r", anchor="ctr")
        self.foot(self.shown_of(len(shown), "Bars show how far each result is past its warning level."))


class PageMemo(AnnualReport):
    text_style = {"font": FONT, "size": 11, "color": BLACK}
    high, grey, accent, body = BLACK, GREY, BLACK, "333333"
    small_style = {"size": 9}
    subheading_style = {"bold": True, "size": 13}
    table_style = {"size": 10.5}
    table_lines, table_line_width = (BLACK, "D0D0D0"), 6
    rule = BLACK
    section_size, finding_size = 18, 13
    quote_style = {"size": 11}
    quote_look = {"left": (YELLOW, 30), "pad": (0.08, 0.25, 0.08, 0.15)}
    other_look = {"left": (BLACK, 30), "pad": (0.08, 0.25, 0.08, 0.15)}

    light, middle = FONT, "8A8A8A"
    heading, group_style, title_look = {"bold": True}, {"size": 15, "bold": True}, {"size": 13}
    section_size, shade, first_indent, head_gap = 27.0, "F0F0F0", 3.87, 26
    versus, chart, colors, track, bar_height = "bars", "bars", (YELLOW, BLACK), "ECECEC", 0.28

    def red(self, words):
        """Yellow letters cannot be read on white, so what stands out gets a yellow ground."""
        return words, {"bold": True, "mark": YELLOW}

    def severity(self, word):
        return self.red(word) if word == "high" else word

    def first_page(self):
        doc, story = self.doc, self.story
        start = self.text(doc, "", size=2)
        self.backdrop(start, photo("monolith-3", 3.96, 29.75), -1.8, -1.8, 3.96, 29.75)
        self.backdrop(start, drawing(0.21, 29.75, YELLOW), 2.16, -1.8, 0.21, 29.75)
        wide = 13.53
        _, page = self.row(self.grid(doc, [3.87, wide]), {}, {}, split=True)  # not an indent, the view in the app ignores that
        self.kicker(page, BLACK, size=12, after=2)
        self.name(page, wide, 30, 2, after=7, line=0.95)
        number, of, words = story.score()
        band = {"fill": YELLOW, "valign": "center"}
        first = 1.6 if len(number) < 2 else 2.3
        left, right = self.row(self.grid(page, [first, wide - first]), {**band, "pad": (0, 0.37, 0, 0)}, band, height=1.5)
        self.text(left, number, size=38, bold=True, line=0.9)
        self.text(right, f"{of} {words}", size=15, bold=True)
        self.text(page, self.loan_words(), size=12, before=8, after=5)
        table = self.grid(page, [1.17, wide - 1.17])
        for n, finding, words in self.flags():
            line = {"top": (BLACK, 6), "pad": (0.09, 0, 0.1, 0)}
            left, cell = self.row(table, line, line)
            self.text(left, str(n), size=19, bold=True, line=0.9)
            self.text(cell, shorten(finding.title, 110), size=13, bold=True)
            self.text(cell, words, size=11)
        if more := self.more_flags():
            self.small(page, more)
        self.key_figures(page, wide, (5.52, 2.61, 2.7, 2.7), before=6, size=10)
        self.not_covered(page, size=9.5, color=BLACK)

    def head(self, header):
        """The tower goes on as a thin side, with its yellow edge."""
        self.head_picture(header, (photo("monolith-3", 0.85, 29.75), 0, 0, 0.85, 29.75), (drawing(0.12, 29.75, YELLOW), 0.85, 0, 0.12, 29.75))
        self.gap(header, 22)
        self.head_line(header, {"bold": True, "size": 10, "color": BLACK}, {"color": GREY}, under=BLACK, line_width=8)

    def compare(self, into, width, quotes, values):
        """The figure of the application stands on yellow, the other one on black."""
        half = width / 2
        looks = [{"fill": YELLOW, "pad": (0.2, 0.35, 0.22, 0.3)}, {"fill": BLACK, "pad": (0.2, 0.35, 0.22, 0.3)}]
        for cell, cited, value, color in zip(self.row(self.grid(into, [half, half]), *looks), quotes, values, (BLACK, "FFFFFF")):
            self.source(cell, cited, color=color)
            self.text(cell, value, size=fit_size(value, (half - 0.8) / 2.54, 1, 30, 11, FONT, True), bold=True, color=color, line=0.9)
            self.small(cell, f"“{cited.quote}”", color=color)
        self.gap(into, 3)

    def _percent(self, cell, g, sign=False, align="r", size=15):
        """Yellow letters cannot be read on white."""
        words = signed(abs(g.past)).removeprefix("+")
        self.text(cell, self.red(words) if g.severity == "high" else words, align=align, keep=True, size=size, bold=True)
