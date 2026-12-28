"""L. Gallery: large light type, lots of space, and circles sized to the numbers. AREA 5."""
from __future__ import annotations

from math import sqrt

from fineprint.outputs.case import shorten, to_number
from fineprint.outputs.designs.common import AnnualReport, FramedDeck, difference
from fineprint.outputs.photos import circle, drawing
from fineprint.outputs.story import capital, count_word, place
from fineprint.outputs.widths import fit_size

WALL, WINE, INK, GREY, BODY = "DDE1E4", "7D1F2E", "22262A", "4A5258", "3A4147"
FONT = "Garamond"


class SlideDeck(FramedDeck):
    background = WALL
    text_style = {"font": FONT, "size": 15, "color": INK}
    high, grey = WINE, GREY
    left, right, table_top, table_bottom = 0.667, 12.65, 1.5, 6.45
    table_head = {"italic": True, "size": 14, "color": GREY}
    table_body = {"size": 15.5}
    table_lines = (INK, "BFC6CB")
    foot_style = {"size": 12.5}
    foot_color, mark_color, number_color = GREY, WINE, INK

    def page(self, title, note="", kicker="", short=""):
        self.head(title, 0.667, 0.48, 12, 1, 43, 22)
        self.place_title()
        self.foot(note, note_y=6.62, note_style={"italic": True, "size": 13.5})

    def disc(self, x: float, bottom: float, size: float, color: str) -> None:
        """A circle that stands on a line. x is its middle."""
        self.shape("oval", x - size / 2, bottom - size, size, size, color)

    def cover(self):
        story = self.story
        self.head(shorten(self.case.borrower, 130), 0.667, 1.6, 6.1, 4, 55, 24, line=0.95)
        self.place_title()
        self.text(0.667, 0.62, 6, 0.35, f"Credit due diligence, {story.date}", size=18, italic=True, color=GREY)
        loan = self.loan_words()
        self.text(0.667, 5.3, 5.7, 1.4, loan, size=fit_size(loan, 5.6, 4, 20, 12, FONT), color=BODY)
        self.cover_foot(0.667, 6.99, 8, GREY, WINE, size=11.5)
        self.shape("oval", 7.07, 0.95, 5.61, 5.61, "FFFFFF")
        high, total = story.counts["high"], story.total
        self.text(7.07, 1.32, 5.61, 1.5, str(total), size=96, align="ctr", anchor="ctr", line=0.9)
        self.text(7.07, 2.86, 5.61, 0.35, "finding" if total == 1 else "findings", size=19, align="ctr")
        # The area is to scale, but the circle stays large enough for its words.
        size = min(3.1, max(2.3, 5.61 * sqrt(high / total))) if high else 0
        if high:
            self.disc(9.875, 6.42, size, WINE)
        middle = 6.42 - (size or 3) / 2
        color = "FFFFFF" if high else GREY
        self.text(8.4, middle - 1.02, 2.95, 1.5, str(high), size=size / 3.06 * 108 if high else 72, color=color, align="ctr", anchor="ctr", line=0.9)
        self.text(8.4, middle + 0.5, 2.95, 0.35, "high severity", size=18 if size > 2.6 or not high else 15, color=color, align="ctr")

    def figures(self):
        story, shown = self.story, self.story.mismatches[:2]
        self.page(self.title_of(shown), self.figures_note("Circle areas are to scale"))
        top = story.bar_top()
        for n, m in enumerate(shown):
            x, off = 2.6 + 6.1 * n, difference(m)
            words = x + 2.0
            if off is not None and top:
                claimed, actual = (3.6 * sqrt(abs(to_number(v)) / top) for v in (m.claimed, m.actual))
                more = off > 0
                self.disc(x, 6.21, max(claimed, actual), WINE if more else "FFFFFF")
                inner = min(claimed, actual)
                self.disc(x, 6.21, inner, "FFFFFF" if more else WINE)
                value, where, color = (m.actual, "in the accounts", INK) if more else (m.claimed, "in the application", "FFFFFF")
                if inner > 1.3:
                    size = fit_size(value, inner * 0.76, 1, 49, 12, FONT)
                    middle = 6.21 - inner / 2
                    self.text(x - inner / 2, middle - 0.55, inner, 0.65, value, size=size, color=color, align="ctr", anchor="b")
                    self.text(x - inner / 2, middle + 0.12, inner, 0.3, where, size=min(17, inner * 7.6), color=color, align="ctr")
                words = x + max(claimed, actual) / 2 + 0.25
            wide = (6.55 if n == 0 and len(shown) > 1 else 12.65) - words
            self.text(words, 2.75, wide, 0.4, m.label, size=fit_size(m.label, wide, 2, 24, 14, FONT))
            self.text(words, 3.27, wide, 1.6, [(m.claimed, {"color": WINE}), " in the application."], f"{m.actual} in the accounts.",
                      [("The application ", {}), (f"is {m.words}." if off is not None else f"{m.words}.", {"color": WINE})], size=17)

    def title_of(self, shown) -> str:
        """'More revenue claimed, less debt admitted', if that is what the figures show."""
        found = {m.label: difference(m) for m in shown}
        sales, debt = found.get("Revenue"), found.get("Total borrowings")
        if len(found) == 2 and len(self.story.mismatches) == 2 and sales and debt and sales > 0 > debt:
            return "More revenue claimed, less debt admitted"
        return self.mismatch_title()

    def evidence(self):
        shown = self.story.pairs[:4]
        many = len(shown)
        other = self.sides(shown)[1]
        says = "what the accounts say" if other == "The accounts" else "what another document says"
        self.page(f"{capital(count_word(many))} statement{'' if many == 1 else 's'}, and {says}")
        for n, pair in enumerate(shown):
            x = 0.667 + 3.055 * n
            self.see_through(self.rect(x + 0.05, 1.63, 2.82, 2.73, INK), 0.13)
            self.rect(x, 1.57, 2.82, 2.73, "FFFFFF", "C9CFD3", 1)
            words = f"“{shorten(pair.one.quote, 170)}”"
            self.text(x + 0.2, 1.67, 2.42, 2.3, words, size=fit_size(words, 2.35, 6, 26 if len(words) < 32 else 18.5, 9, FONT), italic=True, align="ctr", anchor="ctr", line=1.0)
            where = place(pair.one, 34)
            self.text(x + 0.1, 4.03, 2.62, 0.2, where, size=10, color=GREY, align="ctr")
            title = f"{pair.number}. {shorten(pair.finding.title, 90)}"
            size = fit_size(title, 2.8, 2, 18.5, 11, FONT)
            self.text(x, 4.5, 2.85, 0.65, title, size=size, color=WINE, line=0.95)
            self.quote(x, 5.18, 2.85, 1.55, pair.other, 4, 16, 15.5, {"size": 12, "color": GREY})
        self.foot(self.evidence_note("", len(shown)).strip(), note_y=6.76, note_style={"italic": True, "size": 12})

    def warnings(self):
        shown = self.ranked()
        if not shown:
            return self.plain_warnings()
        apart = sum(f.severity == "high" for _, f in self.story.calculated)
        title = self.story.warnings_title()
        if apart and apart < len(self.story.calculated):
            title = f"{capital(count_word(apart))} warning sign{' stands' if apart == 1 else 's stand'} apart"
        self.page(title)
        words = self.shown_of(len(shown), "Sized by how far each is past its warning level. The dark ones are high severity.")
        self.text(0.667, 1.27, 12, 0.35, words, size=fit_size(words, 11.9, 1, 18, 11, FONT), italic=True, color=GREY)
        self.rect(0.667, 5.21, 11.98, 0.016, INK)
        sizes = [2.33 * sqrt(max(0.004, abs(g.past))) for g in shown]
        slots = [max(1.33, s + 0.07) for s in sizes]
        shrink = min(1, 11.98 / sum(slots))
        x = 0.667
        for g, size, slot in zip(shown, sizes, slots):
            size, slot = size * shrink, slot * shrink
            middle, high = x + slot / 2, g.severity == "high"
            self.disc(middle, 5.21, size, WINE if high else "FFFFFF")
            if size > 1.1:
                self.text(middle - size / 2, 5.21 - size, size, size, self.past(g), size=min(31, size * 21), color="FFFFFF" if high else INK, align="ctr", anchor="ctr")
            else:
                self.text(x, 5.21 - size - 0.48, slot, 0.42, self.past(g), size=23, align="ctr", anchor="b")
            title = shorten(g.title, 44)
            self.text(x + 0.03, 5.38, slot - 0.06, 1.2, (title if not high else [(title, {"color": WINE})]),
                      [(f"{g.result}, flagged {g.limit}", {"size": 13, "color": GREY})], size=15, align="ctr", line=0.95)
            x += slot


class PageMemo(AnnualReport):
    text_style = {"font": FONT, "size": 11, "color": INK}
    high, grey, accent, body = WINE, GREY, WINE, BODY
    title_style = {}
    small_style = {"size": 9}
    subheading_style = {"size": 14, "italic": True}
    table_style = {"size": 10.5}
    table_lines = (INK, "D5D9DC")
    rule = INK
    section_size, finding_size = 20, 14.5
    quote_style = {"size": 11.5, "italic": True}
    quote_look = {"pad": (0.08, 0.1, 0.08, 0.25)}

    light, middle = FONT, "B08A4A"
    group_style, title_look = {"size": 16, "italic": True}, {"size": 14, "bold": False}
    section_size, rule, shade, head_gap = 29.0, "BFC6CB", "EEF0F2", 34
    quote_look, quote_style = {}, {"size": 13, "italic": True}
    letters = (WINE, GREY)
    versus, chart, colors = "circles", "circles", (WINE, "9BA4AB")

    def first_page(self):
        doc, story = self.doc, self.story
        left, right = self.row(self.grid(doc, [12.3, 5.1]), {}, {}, height=5.0)
        sample = " SAMPLE" if self.case.is_sample else ""
        self.text(left, f"Credit memo, {story.date}.{sample}", size=12, italic=True, color=GREY, after=5)
        self.name(left, 11.9, 31, 3)
        self.text(left, self.loan_words(), size=12.5, color=BODY, before=12)
        number, of, words = story.score()
        first = self.text(right, number, size=60 if len(number) < 3 else 40, color="FFFFFF", align="ctr", before=18, line=0.85)
        self.backdrop(first, drawing(5.1, 5.1, "FFFFFF", (WINE, circle(2.55, 2.55, 2.5))), 0, -0.45, 5.1, 5.1)
        for line in (of, words):
            self.text(right, line, size=11.5, color="FFFFFF", align="ctr")
        self.gap(doc, 14)
        self.flags_in_twos(doc, 17.4, {"top": (INK, 6), "pad": (0.2, 0, 0.15, 0)}, 0.85, 5, size=15, body={"size": 11.5})
        self.key_figures(doc, 17.4, (7.37, 3.54, 3.24, 3.25), before=8, size=10.5)
        self.not_covered(doc, size=10)

    def head(self, header):
        """A wine circle that leaves the page in the corner."""
        self.head_picture(header, (drawing(2.6, 2.6, "FFFFFF", (WINE, circle(2.6, 0, 1.9))), 18.4, 0, 2.6, 2.6))
        self.gap(header, 24)
        self.head_line(header, {"italic": True, "size": 11, "color": GREY}, {"italic": True, "color": GREY}, 15.8)
