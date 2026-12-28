"""P. High Ground: fog, forest and snow with a classic book typeface. One chart is drawn as mountain peaks. AREA 5."""
from __future__ import annotations

from fineprint.outputs.case import shorten
from fineprint.outputs.designs.common import AnnualReport, FramedDeck
from fineprint.outputs.photos import photo
from fineprint.outputs.widths import fit_size

LIME, INK, GREEN, GREY, LINE = "D5E3A8", "1C2B25", "2F5D4A", "56645D", "8FA097"
FONT = "Book Antiqua"


class SlideDeck(FramedDeck):
    background = "FFFFFF"
    text_style = {"font": FONT, "size": 13, "color": INK}
    high, grey = GREEN, GREY
    left, right, table_top, table_bottom = 0.667, 12.65, 1.5, 6.5
    table_head = {"bold": True, "size": 12, "color": GREEN}
    table_body = {"size": 13.5}
    table_lines = (INK, "C3CCC7")
    foot_color, mark_color, number_color = "46544D", GREEN, INK

    def page(self, title, note="", kicker="", short=""):
        self.head(title, 0.667, 0.5, 12, 1, 33, 17)
        self.photo(photo("high-ground-3", shades=(("down", "FFFFFF", ((0, 0.8), (1, 0.8))),)))
        self.place_title()
        self.foot(note)

    def cover(self):
        story = self.story
        self.head(shorten(self.case.borrower, 130), 1.4, 0.85, 10.533, 3, 46, 24, color="FFFFFF", align="ctr", line=0.98)
        shade = ((0, 0.6), (0.35, 0.25), (0.55, 0), (0.7, 0.55), (1, 0.93))
        self.photo(photo("high-ground-1", middle=(0.5, 0.4), shades=(("down", "0F1B16", shade),)))
        self.place_title()
        self.text(0, 0.48, 13.333, 0.3, f"Credit due diligence   {story.date}", size=15, color="FFFFFF", align="ctr")
        loan = self.loan_words()
        self.text(1.4, 5.0, 10.533, 0.68, loan, size=fit_size(loan, 10.4, 2, 16.5, 11, FONT), color="FFFFFF", italic=True, align="ctr", anchor="b")
        for n, (number, kind, words) in enumerate(story.tallies()):
            x = 2.6 + 2.08 * n
            self.text(x, 5.78, 1.9, 0.7, number, size=43, color=LIME if kind == "high" else "FFFFFF", align="ctr", line=0.95)
            self.text(x, 6.48, 1.9, 0.27, words, size=13, color="FFFFFF", align="ctr")
        self.cover_foot(1.4, 7.07, 10.533, "D5DDD8", LIME, align="ctr")

    def figures(self):
        story, top = self.story, self.story.bar_top()
        self.head(story.headline(short=True), 1.9, 0.42, 9.533, 2, 31, 17, align="ctr")
        self.photo(photo("high-ground-2", middle=(0.5, 0), shades=(("down", "FFFFFF", ((0, 0.35), (0.25, 0))), ("down", INK, ((0.3, 0), (0.75, 0.35), (0.85, 0.85), (1, 0.93))))))
        self.place_title()
        shown = story.mismatches[:2]
        start = 1.98 if len(shown) > 1 else 4.58
        for n, m in enumerate(shown):
            x = start + 5.19 * n
            for k, (which, value, color, who) in enumerate((("claimed", m.claimed, LIME, "Application"), ("actual", m.actual, "FFFFFF", "Accounts"))):
                left, share = x + 2.2 * k, m.share(which, top)
                tall = 3.44 * share if share is not None else 0
                if share is not None:
                    self.rect(left, 6.16 - max(0.02, tall), 1.98, max(0.02, tall), color)
                inside = tall > 0.6
                y = 6.16 - tall + 0.05 if inside else 6.16 - tall - 0.5
                self.text(left, y, 1.98, 0.45, value, size=fit_size(value, 1.85, 1, 25, 10, FONT, True), bold=True, color=INK if inside else "FFFFFF", align="ctr")
                self.text(left, 6.2, 1.98, 0.25, who, size=13, color="FFFFFF", align="ctr")
            self.text(x, 6.45, 4.18, 0.3, [(m.label, {"bold": True}), (f"  {m.words}", {"size": 14, "color": LIME})], size=16.5, color="FFFFFF", align="ctr")
        self.foot(foot="FFFFFF", mark="FFFFFF", number="FFFFFF")
        note = self.figures_note("Bars start at zero")
        self.text(0.667, 6.8, 11.98, 0.22, note, size=fit_size(note, 11.9, 1, 10.5, 7, FONT), color="FFFFFF", align="ctr")

    def evidence(self):
        shown = self.story.pairs[:4]
        self.head(self.story.contradictions_title(), 0.667, 0.42, 4.9, 3, 31, 17, line=1.0)
        self.photo(photo("high-ground-3", shades=(("across", "FFFFFF", ((0, 0), (0.38, 0.35), (0.47, 0.92), (1, 0.97))), ("down", "FFFFFF", ((0.7, 0), (0.92, 0.75), (1, 0.9))))))
        self.place_title()
        for x, words in zip((6.24, 9.53), self.sides_say(shown)):
            self.text(x, 0.55, 3.1, 0.25, words, size=12.5, bold=True, color=GREEN)
        for n, pair in enumerate(shown):
            y = 0.89 + 1.46 * n
            self.rect(6.25, y, 6.4, 0.014, LINE)
            self.text(5.72, y + 0.1, 0.48, 0.35, str(pair.number), size=17, bold=True, color=GREEN)
            for x, cited in ((6.24, pair.one), (9.53, pair.other)):
                self.quote(x, y + 0.11, 3.08, 1.3, cited, 4, 19, 14.5, {"size": 11, "color": GREY})
        self.foot(self.evidence_note(shown=len(shown)), note_y=6.78)

    def warnings(self):
        shown = self.ranked()
        if not shown:
            return self.plain_warnings()
        self.head(self.story.warnings_title(), 0.667, 0.42, 12, 1, 34, 18, color="FFFFFF")
        self.photo(photo("high-ground-4", middle=(0.5, 0.6), shades=(("down", "14221D", ((0, 0.72), (0.45, 0.5), (0.72, 0.7), (1, 0.9))),)))
        self.place_title()
        words = self.shown_of(len(shown), "Peak height shows how far each result is past its warning level.")
        self.text(0.667, 1.07, 12, 0.3, words, size=fit_size(words, 11.9, 1, 14, 9, FONT), color="FFFFFF")
        for n, g in enumerate(shown):
            x, tall, color = 0.68 + 1.715 * n, max(0.03, 3.68 * abs(g.past)), LIME if g.severity == "high" else "FFFFFF"
            self.poly([(x, 5.63), (x + 0.83, 5.63 - tall), (x + 1.66, 5.63)], color)
            self.text(x, 5.63 - tall - 0.43, 1.66, 0.4, self.past(g), size=20.5, bold=True, color=color, align="ctr")
            title = shorten(g.title, 44)
            size = fit_size(title, 1.6, 2, 12.5, 8, FONT, True)
            self.text(x, 5.74, 1.66, 0.85, [(title, {"bold": True, "size": size})], f"{g.result}, {g.limit}", size=11, color="FFFFFF", align="ctr", line=0.98)
        self.rect(0.68, 5.63, 11.95, 0.02, "FFFFFF")
        self.foot(foot="FFFFFF", mark="FFFFFF", number="FFFFFF")


class PageMemo(AnnualReport):
    text_style = {"font": FONT, "size": 10, "color": INK}
    high, grey, accent, body = GREEN, GREY, GREEN, "3A4A43"
    title_style = {}
    subheading_style = {"italic": True, "size": 12.5, "color": GREEN}
    table_style = {"size": 9.5}
    table_lines = (INK, "D0D7D3")
    rule = LINE
    section_size, finding_size = 17, 13
    quote_style = {"size": 10, "italic": True}
    quote_look = {"fill": "F3F6EA", "pad": (0.16, 0.25, 0.16, 0.25)}
    other_look = {"fill": "E9EFEC", "pad": (0.16, 0.25, 0.16, 0.25)}

    light, middle = FONT, "B7A23C"
    group_style, title_look = {"size": 14, "italic": True}, {"size": 11.5}
    section_size, section_color, shade, head_gap = 24.0, "", "F3F6EA", 30
    letters = ("5F7726", GREEN)
    versus, chart, colors = "peaks", "peaks", ("7E9A3C", GREEN)

    def first_page(self):
        doc = self.doc
        shade = (("down", "FFFFFF", ((0, 0.1), (0.55, 0), (1, 1))), ("across", "FFFFFF", ((0.5, 0), (0.85, 0.85), (1, 1))))
        top = self.on_photo(photo("high-ground-3", 21, 6.4, (0, 0.62), shade), 5.7)
        sample = "   SAMPLE" if self.case.is_sample else ""
        self.text(top, f"Credit memo   {self.story.date}{sample}", size=10.5, align="r")
        self.name(doc, 17.2, 28, align="ctr", after=5, before=6)
        self.asks(doc, size=11.5, italic=True, align="ctr", after=10)
        self.flags_in_twos(doc, 17.4, {"top": (LINE, 6), "pad": (0.17, 0, 0.18, 0)}, 0.7, 3, size=11.5, bold=True, color=GREEN, body={"size": 9.5})
        self.key_figures(doc, 17.4, (7.5, 3.62, 3.12, 3.16), before=8)
        self.not_covered(doc)

    def head(self, header):
        """The snow and the trees, faded, behind the head."""
        shade = (("down", "FFFFFF", ((0, 0.45), (0.45, 0.62), (1, 1))),)
        self.head_picture(header, (photo("high-ground-3", 21, 2.6, (0, 0.7), shade), 0, 0, 21, 2.6))
        self.gap(header, 22)
        self.head_line(header, {"italic": True, "size": 10, "color": INK}, {"color": INK})
