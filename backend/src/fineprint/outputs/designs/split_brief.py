"""G. Split Brief: the claim sits on a deep green panel, the proof beside it on white. AREA 5."""
from __future__ import annotations

from fineprint.outputs.case import shorten
from fineprint.outputs.designs.common import AnnualReport, FramedDeck
from fineprint.outputs.photos import drawing
from fineprint.outputs.widths import fit_size

GREEN, GOLD, INK, GREY = "12372A", "C9A45C", "17211C", "5B6B63"
DARK_GOLD, MIST, PALE, LEAF, LINE, TRACK, BODY = "8C6A1F", "C4D2CB", "DDE6E1", "8FA79B", "B9C6BF", "EDF1EE", "47564E"
SERIF, SANS, DEMI = "Century Schoolbook", "Franklin Gothic Book", "Franklin Gothic Demi"
PANEL = 4.47


class SlideDeck(FramedDeck):
    background = "FFFFFF"
    text_style = {"font": SANS, "size": 13, "color": INK}
    high, grey = DARK_GOLD, GREY
    left, right, table_top, table_bottom = 0.667, 12.65, 1.75, 6.55
    table_head = {"font": DEMI, "size": 12, "color": GREEN}
    table_body = {"size": 13.5}
    table_lines = (GREEN, LINE)
    foot_style = {"size": 10.5}
    foot_color, mark_color, number_color = LEAF, DARK_GOLD, GREY

    def severity(self, word):
        return (word, {"color": self.high, "font": DEMI}) if word == "high" else word

    def panel(self, title: str, kicker: str, note: str) -> None:
        """The green side: what this slide says."""
        self.head(title, 0.5, 0.95, 3.55, 6, 29, 17, font=SERIF, color="FFFFFF", line=1.0)
        self.rect(0, 0, PANEL, 7.5, GREEN)
        self.place_title()
        self.text(0.5, 0.52, 3.5, 0.25, kicker, size=12.5, font=DEMI, color=GOLD)
        name = shorten(self.case.borrower, 45)
        self.text(0.5, 6.95, 3.7, 0.2, name, size=fit_size(name, 3.6, 1, 10.5, 7, SANS), color=LEAF)
        self.text(4.95, 6.95, 4, 0.2, self.sample_mark(), size=10.5, color=DARK_GOLD)
        self.text(11.65, 6.95, 1.23, 0.2, str(len(self.file.slides)), size=10.5, color=GREY, align="r")
        size = fit_size(note, 3.55, 4, 13, 9, SANS)
        self.note_box = self.text(0.5, 5.6, 3.55, 1.05, note, size=size, color=MIST, anchor="b", line=1.05)

    def page(self, title, note="", kicker="", short=""):
        """A table needs the whole width, so the green lies on top here."""
        self.head(title, 0.667, 0.62, 12, 1, 28, 16, font=SERIF, color="FFFFFF")
        self.rect(0, 0, 13.333, 1.42, GREEN)
        self.place_title()
        self.text(0.667, 0.32, 6, 0.25, kicker, size=12.5, font=DEMI, color=GOLD)
        self.foot(note, foot=GREY)

    def cover(self):
        story = self.story
        self.head(shorten(self.case.borrower, 130), 0.667, 1.7, 7.7, 4, 54, 26, font=SERIF, color="FFFFFF", line=0.98)
        self.rect(0, 0, 8.83, 7.5, GREEN)
        self.place_title()
        self.text(0.667, 0.58, 7, 0.3, [("Credit due diligence", {"font": DEMI, "color": GOLD}), f"   {story.date}"], size=14, color=MIST)
        self.rect(0.667, 5.42, 0.93, 0.02, GOLD)
        loan = self.loan_words()
        self.text(0.667, 5.66, 6.4, 0.95, loan, size=fit_size(loan, 6.3, 3, 17, 11, SANS), color=PALE, line=1.12)
        self.cover_foot(0.667, 6.95, 7.9, LEAF, GOLD)
        for n, (number, kind, words) in enumerate(story.tallies()):
            y = 0.48 + 1.56 * n
            if n:
                self.rect(9.52, y - 0.1, 3.13, 0.02, "D5DDD8")
            color = {"high": DARK_GOLD, "skipped": "7C8A83"}.get(kind, GREEN)
            self.text(9.52, y, 1.6, 1.2, number, size=66 if len(number) < 3 else 44, font=SERIF, color=color, line=0.95)
            self.text(11.02, y + 0.7, 2.1, 0.35, words, size=17 if len(words) < 16 else 14, color="33433B")

    def figures(self):
        story, top = self.story, self.story.bar_top()
        self.panel(story.headline(short=True), "Key figures", self.figures_note("All bars share one scale"))
        for n, m in enumerate(story.mismatches[:2]):
            x = 5.19 + 3.97 * n
            self.text(x, 0.6, 3.6, 0.4, m.label, size=22, font=SERIF)
            self.text(x, 1.0, 3.6, 0.3, m.words, size=14, font=DEMI, color=DARK_GOLD)
            for k, (which, value, color, words) in enumerate((("claimed", m.claimed, GOLD, "Application"), ("actual", m.actual, GREEN, "Accounts"))):
                left, share = x + 1.57 * k, m.share(which, top)
                tall = 4.06 * share if share is not None else 0
                if share is not None:
                    self.rect(left, 6.16 - max(0.02, tall), 1.42, max(0.02, tall), color)
                self.text(left - 0.15, 6.16 - tall - 0.42, 1.72, 0.38, value, size=fit_size(value, 1.4, 1, 20, 9, DEMI), font=DEMI, align="ctr", anchor="b")
                self.text(left - 0.15, 6.24, 1.72, 0.3, words, size=13, color="33433B", align="ctr")
        self.rect(5.19, 6.16, 6.96, 0.02, INK)

    def evidence(self):
        shown = self.story.pairs[:4]
        self.panel(self.story.contradictions_title(), "Evidence", self.evidence_note("Every quote is on the page it cites.", len(shown)))
        one, other = self.sides(shown)
        self.text(5.62, 0.46, 3.4, 0.25, one, size=12.5, font=DEMI, color=DARK_GOLD)
        self.text(9.26, 0.46, 3.4, 0.25, other, size=12.5, font=DEMI, color=GREEN)
        source = {"size": 10, "color": GREY, "font": SANS}
        for n, pair in enumerate(shown):
            y = 0.86 + 1.495 * n
            self.rect(4.95, y, 7.9, 0.02, LINE)
            self.text(4.95, y + 0.08, 0.65, 0.5, str(pair.number), size=29 if pair.number < 10 else 22, font=SERIF, color=GOLD)
            for x, cited in ((5.62, pair.one), (9.26, pair.other)):
                self.quote(x, y + 0.13, 3.5, 1.3, cited, 4, 18, 14.5, source, font=SERIF)

    def warnings(self):
        shown = self.ranked()
        if not shown:
            return self.plain_warnings()
        self.panel(self.story.warnings_title(), "Warning signs", self.shown_of(len(shown), "How far each ratio is past its warning level."))
        for n, g in enumerate(shown):
            y, high = 0.54 + 0.885 * n, g.severity == "high"
            self.text(4.95, y, 3.5, 0.3, shorten(g.title, 40), size=14, font=DEMI)
            self.text(4.95, y + 0.29, 3.5, 0.3, f"{g.result}, flagged {g.limit}", size=12, color=GREY)
            self.rect(8.52, y + 0.07, 3.33, 0.35, TRACK)
            self.rect(8.52, y + 0.07, max(0.02, 3.33 * abs(g.past)), 0.35, GOLD if high else GREEN)
            self.text(11.9, y + 0.07, 0.98, 0.35, self.past(g), size=18, font=DEMI, color=DARK_GOLD if high else INK, align="r", anchor="ctr")


class PageMemo(AnnualReport):
    text_style = {"font": SANS, "size": 10, "color": INK}
    high, grey, accent, body = DARK_GOLD, GREY, "A67F2E", BODY
    title_style = {"font": SERIF}
    section_size, finding_size = 17, 13
    subheading_style = {"size": 12.5, "font": SERIF}
    table_lines, table_line_width = (INK, "D5DAD8"), 6
    rule = LINE
    quote_style = {"size": 10, "font": SERIF}
    quote_look = {"left": (GOLD, 18), "pad": (0.05, 0.25, 0.05, 0.1)}
    other_look = {"left": (GREEN, 18), "pad": (0.05, 0.25, 0.05, 0.1)}

    light, strong, middle = SERIF, {"font": DEMI}, GOLD
    group_style, title_look = {"size": 13, "color": GREEN}, {"size": 11.5}
    section_size, section_color, first_indent = 23.0, GREEN, 5.6
    shade, quote_style = "EDF1EE", {"size": 10.5, "font": SERIF}
    letters = (DARK_GOLD, GREEN)
    versus, chart, colors, track = "columns", "bars", (GOLD, GREEN), TRACK

    def first_page(self):
        story, doc = self.story, self.doc
        self.backdrop(self.text(doc, "", size=2), drawing(6.25, 29.75, GREEN), -1.8, -1.8, 6.25, 29.75)
        panel, _, right = self.row(self.grid(doc, [4.45, 2.05, 11.8], indent=-0.9), {}, {}, {}, split=True)
        self.text(panel, "Credit memo", size=9.5, font=DEMI, color=GOLD, after=3)
        self.text(panel, story.date, size=9.5, color=MIST, after=3)
        self.text(panel, "SAMPLE" if self.case.is_sample else "Confidential", size=9.5, color=MIST, after=20)
        self.name(panel, 4.4, 21, 7, color="FFFFFF", after=26, line=1.06)
        self.text(panel, self.loan_words(), size=10, color=PALE, line=1.25, after=48)
        counts = self.grid(panel, [2.0, 2.45])
        for number, kind, words in story.tallies():
            line = {"top": ("3A5B4D", 6), "pad": (0.12, 0, 0.35, 0)}
            left, words_cell = self.row(counts, line, {**line, "valign": "center"}, height=2.3)
            self.text(left, number, size=36 if len(number) < 3 else 24, font=SERIF, color=GOLD if kind == "high" else "FFFFFF", line=0.95)
            self.text(words_cell, words, size=10, color=MIST)
        self.text(right, "Read these first", size=18, font=SERIF, after=7)
        table = self.grid(right, [1.05, 10.75])
        for number, finding, words in self.flags():
            look = {"top": (LINE, 6), "pad": (0.14, 0, 0.16, 0)}
            left, cell = self.row(table, look, look)
            self.text(left, str(number), size=17, font=SERIF, color=self.accent, line=0.95)
            self.text(cell, shorten(finding.title, 110), size=10, font=DEMI, after=1)
            self.text(cell, words, size=9.5, color=BODY, line=1.1)
        if more := self.more_flags():
            self.small(right, more)
        self.key_figures(right, 11.8, (4.67, 2.44, 2.44, 2.4), before=12)
        self.not_covered(right)

    def head(self, header):
        """The green side goes on as a thin edge."""
        self.head_picture(header, (drawing(0.75, 29.75, GREEN, (GOLD, ((0.67, 0), (0.75, 0), (0.75, 29.75), (0.67, 29.75)))), 0, 0, 0.75, 29.75))
        self.gap(header, 24)
        self.head_line(header, {"font": DEMI, "color": DARK_GOLD}, {"color": GREY}, under=LINE, line_width=6)
