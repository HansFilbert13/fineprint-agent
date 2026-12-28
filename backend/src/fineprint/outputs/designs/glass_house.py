"""R. Glass House: blue glass offices, white panels and a slanted edge. AREA 5."""
from __future__ import annotations

from fineprint.outputs.case import shorten
from fineprint.outputs.designs.common import AnnualReport, FramedDeck
from fineprint.outputs.photos import photo
from fineprint.outputs.widths import fit_size

NAVY, BLUE, CYAN, STEEL, SKY, GREY = "0A2342", "0A66AD", "1FB0D8", "A9BACB", "7FD6F0", "4A5B70"
FONT = "Calibri"


class SlideDeck(FramedDeck):
    background = "FFFFFF"
    text_style = {"font": FONT, "size": 14, "color": NAVY}
    high, grey = BLUE, GREY
    left, right, table_top, table_bottom = 0.667, 12.65, 1.55, 6.5
    table_head = {"bold": True, "size": 13, "color": BLUE}
    table_body = {"size": 15}
    table_lines = (NAVY, "D3DBE4")
    foot_style = {"size": 12}
    foot_color, mark_color, number_color = GREY, BLUE, NAVY

    def slant(self, top: float, bottom: float, high: float = 7.5) -> None:
        """White on the left, with a cyan edge."""
        self.poly([(0, 0), (top, 0), (bottom, high), (0, high)], "FFFFFF")
        self.poly([(top, 0), (top + 0.27, 0), (bottom + 0.2, high), (bottom, high)], CYAN)

    def page(self, title, note="", kicker="", short=""):
        self.head(title, 0.667, 0.42, 10.4, 1, 33, 18, bold=True)
        self.photo(photo("glass-house-2", 2.4, 1.2, (0.3, 0.3)), 10.94, 0, 2.4, 1.2)
        self.slant(11.4, 11.12, 1.22)
        self.place_title()
        self.foot(note)

    def cover(self):
        story = self.story
        self.head(shorten(self.case.borrower, 130), 0.667, 1.42, 6.3, 3, 49, 24, bold=True, line=0.92)
        self.photo(photo("glass-house-1", 7.034, 7.5, (0.87, 0.5)), 6.3, 0, 7.034, 7.5)
        self.slant(8.13, 6.42)
        self.place_title()
        self.text(0.667, 0.57, 7, 0.3, [("Credit due diligence", {"bold": True}), f"  {story.date}"], size=15.5, color=BLUE)
        loan = self.loan_words()
        self.text(0.667, 3.82, 6.2, 1.1, loan, size=fit_size(loan, 6.1, 3, 18, 11, FONT))
        self.tally(0.667, 5.12, 1.478, 45, {"size": 14}, 0.77, BLUE, NAVY, bold=True)
        self.cover_foot(0.667, 7.0, 5.6, GREY, BLUE)

    def figures(self):
        self.head(self.mismatch_title(), 5.0, 0.38, 7.65, 1, 33, 18, bold=True, align="r")
        self.photo(photo("glass-house-2", middle=(0.5, 0)))
        self.see_through(self.rect(0, 6.55, 13.333, 0.95, NAVY), 0.9)
        self.place_title()
        for n, m in enumerate(self.story.mismatches[:2]):
            x, y, second, size = ((4.58, 1.22, 8.61, 58), (6.97, 3.08, 9.81, 49))[n]
            self.rect(x, y, 12.65 - x, 0.025, NAVY)
            self.text(x, y + 0.08, 4, 0.33, m.label, size=18.5, bold=True)
            where = " in the application" if m.change is not None else ""
            self.text(8.4, y + 0.1, 4.25, 0.3, f"{m.words}{where}", size=15, bold=True, align="r")
            for left, end, value, who in ((x, second, m.claimed, "Application"), (second, 12.95, m.actual, "Accounts")):
                room = end - left - 0.3
                self.text(left, y + 0.36, room + 0.2, 0.95, value, size=fit_size(value, room, 1, size, 18, FONT, True), bold=True)
                self.text(left, y + (1.29 if n == 0 else 1.17), 2.5, 0.28, who, size=15)
        self.foot(self.figures_note(), foot="FFFFFF", mark="FFFFFF", number="FFFFFF", note_y=6.7, y=7.05)

    def evidence(self):
        shown = self.story.pairs[:4]
        self.head(self.story.contradictions_title(), 0.667, 0.36, 12, 1, 34, 18, bold=True)
        self.photo(photo("glass-house-3", middle=(0.5, 0.84), shades=(("down", "FFFFFF", ((0, 0.25), (0.6, 0))),)))
        self.see_through(self.rect(0, 6.6, 13.333, 0.9, NAVY), 0.9)
        self.place_title()
        says = self.sides_say(shown)
        for n, pair in enumerate(shown):
            x = 0.667 + 3.01 * n
            for y, tall, cited, who, fill, color, soft in (
                (1.23, 2.1, pair.one, f"{pair.number}  {says[0]}", "FFFFFF", NAVY, BLUE), (3.38, 2.25, pair.other, says[1], NAVY, "FFFFFF", SKY)):
                self.rect(x, y, 2.96, tall, fill)
                self.text(x + 0.19, y + 0.12, 2.65, 0.25, who, size=fit_size(who, 2.6, 1, 12.5, 8, FONT, True), bold=True, color=soft)
                self.quote(x + 0.19, y + 0.4, 2.62, 1.65, cited, 5, 20, 15, {"size": 11, "color": soft}, color=color)
        self.foot(self.evidence_note(shown=len(shown)), foot="FFFFFF", mark="FFFFFF", number="FFFFFF", note_y=6.74, y=7.06)

    def warnings(self):
        shown = self.ranked()
        if not shown:
            return self.plain_warnings()
        self.head(self.story.warnings_title(), 0.667, 0.38, 8.9, 1, 33, 18, bold=True)
        self.photo(photo("glass-house-4", 4.834, 7.5, (0.59, 0.5)), 8.5, 0, 4.834, 7.5)
        self.slant(10.33, 8.62)
        self.place_title()
        words = self.shown_of(len(shown), "How far each result is past its warning level.")
        self.text(0.667, 0.99, 8.7, 0.5, words, size=fit_size(words, 8.6, 1, 15, 11, FONT), color=GREY)
        for n, g in enumerate(shown):
            y, high = 1.56 + 0.733 * n, g.severity == "high"
            title = shorten(g.title, 50)
            self.text(0.667, y, 3.35, 0.3, title, size=fit_size(title, 3.3, 1, 16.5, 11, FONT, True), bold=True)
            self.text(0.667, y + 0.27, 3.35, 0.25, f"{g.result}, flagged {g.limit}", size=12.5, color=GREY)
            wide = max(0.03, 3.72 / 0.91 * 0.88 * abs(g.past))
            self.rect(4.09, y + 0.09, wide, 0.31, BLUE if high else STEEL)
            self.text(4.09 + wide + 0.12, y + 0.04, 0.95, 0.4, self.past(g), size=20.5, bold=True, color=BLUE if high else NAVY, anchor="ctr")
        self.foot(end=8.45)


class PageMemo(AnnualReport):
    text_style = {"font": FONT, "size": 10.5, "color": NAVY}
    high, grey, accent, body = BLUE, GREY, BLUE, "33475E"
    small_style = {"size": 8.5}
    subheading_style = {"bold": True, "size": 12.5, "color": BLUE}
    table_style = {"size": 10}
    table_lines = (NAVY, "D3DBE4")
    rule = STEEL
    section_size, finding_size = 17, 12.5
    quote_style = {"size": 10}
    quote_look = {"left": (CYAN, 24), "pad": (0.06, 0.25, 0.06, 0.2)}
    other_look = {"left": (NAVY, 24), "pad": (0.06, 0.25, 0.06, 0.2)}

    light, middle = FONT, "E39A1F"
    heading, group_style, title_look = {"bold": True}, {"size": 14, "bold": True}, {"size": 12}
    letters = (BLUE, GREY)
    section_size, shade, versus, chart, colors, track = 24.0, "EAF2F9", "bars", "bars", (BLUE, STEEL), "EEF2F6"

    def first_page(self):
        doc = self.doc
        white = ("FFFFFF", ((0, 0), (0.21, 0), (0, 1)))
        edge = (CYAN, ((0.21, 0), (0.24, 0), (0.03, 1), (0, 1)))
        top = self.on_photo(photo("glass-house-2", 8.6, 6.65, (0.35, 0.2), shapes=(white, edge)), 6.65, 12.4)
        (left, _) = self.row(self.grid(top, [11.0, 6.4]), {}, {})
        self.kicker(left, BLUE, size=11.5, after=5)
        self.name(left, 10.9, 29, 3, line=0.95)
        self.gap(doc, 10)
        self.asks(doc, size=12.5, after=10)
        self.flags_in_twos(doc, 17.4, {"left": (BLUE, 18), "pad": (0.02, 0.35, 0.25, 0.1)}, 0.6, 6, size=12.5, body={"size": 10.5})
        self.key_figures(doc, 17.4, (7.33, 3.45, 3.3, 3.32), before=4, size=10)
        self.not_covered(doc, size=9.5)

    def head(self, header):
        """The slanted edge of the first page, in the corner."""
        white = ("FFFFFF", ((0, 0), (0.42, 0), (0.12, 1), (0, 1)))
        edge = (CYAN, ((0.42, 0), (0.46, 0), (0.16, 1), (0.12, 1)))
        self.head_picture(header, (photo("glass-house-2", 6, 2.1, (0.35, 0.2), shapes=(white, edge)), 15, 0, 6, 2.1))
        self.gap(header, 24)
        self.head_line(header, {"bold": True, "color": BLUE}, {"color": GREY}, 14.0, date=False)

    def compare(self, into, width, quotes, values):
        """A white panel and a navy one."""
        half = width / 2
        line = (STEEL, 6)
        looks = [{"top": line, "left": line, "bottom": line, "pad": (0.2, 0.3, 0.22, 0.3)}, {"fill": NAVY, "pad": (0.2, 0.3, 0.22, 0.3)}]
        for cell, cited, value, color, soft in zip(self.row(self.grid(into, [half, half]), *looks), quotes, values, (BLUE, "FFFFFF"), (GREY, "D3DBE4")):
            self.source(cell, cited, color=soft)
            self.text(cell, value, size=fit_size(value, (half - 0.8) / 2.54, 1, 26, 11, FONT, True), bold=True, color=color, line=0.95)
            self.small(cell, f"“{cited.quote}”", color=soft)
        self.gap(into, 3)
