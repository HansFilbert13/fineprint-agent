"""M. Harbour Dusk: Hong Kong harbour at full size, from sunset to night as the deck goes on. AREA 5."""
from __future__ import annotations

from fineprint.outputs.case import shorten
from fineprint.outputs.designs.common import FramedDeck, Letter
from fineprint.outputs.photos import photo
from fineprint.outputs.widths import fit_size

NAVY, PEACH, MIST, INK, RUST, BODY = "0D1430", "FFB9A3", "C3CAE0", "0D1430", "B4442A", "454C66"
LIGHT, SEMI = "Aptos Light", "Aptos SemiBold"


class SlideDeck(FramedDeck):
    background = NAVY
    text_style = {"font": "Aptos", "size": 13, "color": "FFFFFF"}
    high, grey = PEACH, MIST
    left, right, table_top, table_bottom = 0.667, 12.65, 1.45, 6.5
    table_head = {"font": SEMI, "size": 12, "color": PEACH}
    table_body = {"size": 13.5}
    table_lines = (PEACH, "3B4468")
    foot_color, mark_color, number_color = MIST, PEACH, "FFFFFF"

    def severity(self, word):
        return (word, {"color": PEACH, "font": SEMI}) if word == "high" else word

    def page(self, title, note="", kicker="", short=""):
        self.head(title, 0.667, 0.52, 12, 1, 33, 18, font=LIGHT)
        self.photo(photo("harbour-dusk-4", shades=(("down", NAVY, ((0, 0.72), (0.2, 0.9), (1, 0.93))),)))
        self.place_title()
        self.foot(note)

    def cover(self):
        story = self.story
        self.head(shorten(self.case.borrower, 130), 0.667, 0.9, 9.6, 3, 49, 24, font=LIGHT, line=0.95)
        self.photo(photo("harbour-dusk-1", shades=(("down", NAVY, ((0, 0.72), (0.26, 0.45), (0.45, 0), (0.6, 0.05), (0.8, 0.88), (1, 0.97))),)))
        self.place_title()
        self.text(0.667, 0.5, 8, 0.3, [("Credit due diligence", {"bold": True}), f"  {story.date}"], size=15)
        loan = self.loan_words()
        self.text(0.667, 5.86, 6.0, 1.1, loan, size=fit_size(loan, 5.9, 3, 17, 10, "Aptos"), line=1.1, anchor="ctr")
        self.tally(7.18, 5.78, 1.435, 45, {"size": 12.5}, 0.86, PEACH, "FFFFFF", font=LIGHT)
        self.cover_foot(0.667, 7.09, 11.9, MIST, PEACH)

    def figures(self):
        story, top = self.story, self.story.bar_top()
        self.head(story.headline(short=True), 0.667, 0.55, 5.95, 3, 30, 17, font=LIGHT, line=1.12)
        self.photo(photo("harbour-dusk-2", shades=(("across", NAVY, ((0, 0.94), (0.5385, 0.94), (0.5386, 0), (1, 0))),)))
        self.place_title()
        for n, m in enumerate(story.mismatches[:2]):
            y = 2.62 + 2.04 * n
            self.text(0.667, y, 4.5, 0.35, [(m.label, {"font": SEMI}), (f"   {m.words}", {"size": 14, "color": PEACH})], size=18)
            for k, (which, value, color, who) in enumerate((("claimed", m.claimed, PEACH, "Application"), ("actual", m.actual, "FFFFFF", "Accounts"))):
                at, share = y + 0.51 + 0.575 * k, m.share(which, top)
                self.text(0.667, at, 1.3, 0.39, who, size=14, color=MIST, anchor="ctr")
                wide = 3.13 * share if share is not None else 0
                if share is not None:
                    self.rect(1.98, at, max(0.02, wide), 0.39, color)
                self.text(1.98 + wide + 0.13, at, 6.95 - 2.11 - wide, 0.39, value, size=fit_size(value, 1.7, 1, 21, 10, SEMI), font=SEMI, color=color, anchor="ctr")
        self.foot(self.figures_note("Bars share one scale"), end=6.75, note_y=6.5, note_w=6.0)

    def evidence(self):
        shown = self.story.pairs[:4]
        self.head(self.story.contradictions_title(), 0.667, 2.72, 12, 1, 33, 18, font=LIGHT)
        self.photo(photo("harbour-dusk-3", shades=(("down", NAVY, ((0, 0.1), (0.22, 0.25), (0.42, 0.9), (1, 0.96))),)))
        self.place_title()
        one, other = self.sides(shown)
        source = {"size": 10, "color": MIST, "font": "Aptos"}
        for n, pair in enumerate(shown):
            x = 0.667 + 3.055 * n
            self.rect(x, 3.54, 2.82, 0.03, PEACH)
            for y, cited, who, font in ((3.68, pair.one, f"{pair.number}  {one}", "Aptos"), (5.12, pair.other, other, SEMI)):
                self.text(x, y, 2.82, 0.22, who, size=11, font=SEMI, color=PEACH)
                self.quote(x, y + 0.24, 2.82, 1.15, cited, 4, 17, 13, source, font=font)
        self.foot(self.evidence_note(shown=len(shown)), note_y=6.72)

    def warnings(self):
        shown = self.ranked()
        if not shown:
            return self.plain_warnings()
        self.head(self.story.warnings_title(), 0.667, 0.55, 4.7, 4, 34, 18, font=LIGHT, line=1.08)
        self.photo(photo("harbour-dusk-4", shades=(("across", NAVY, ((0, 0.42), (0.4, 0.72), (0.5, 0.86), (1, 0.88))), ("down", NAVY, ((0, 0.45), (0.45, 0), (0.9, 0), (1, 0.6))))))
        self.place_title()
        self.text(0.667, 2.75, 4.4, 1.6, self.shown_of(len(shown), "How far each result is past its warning level."), size=15, line=1.1)
        for n, g in enumerate(shown):
            y, color = 0.62 + 0.873 * n, PEACH if g.severity == "high" else "FFFFFF"
            title = shorten(g.title, 50)
            self.text(6.14, y, 3.45, 0.3, title, size=fit_size(title, 3.4, 1, 15, 10, "Aptos", True), bold=True)
            self.text(6.14, y + 0.31, 3.45, 0.25, f"{g.result}, flagged {g.limit}", size=12, color=MIST)
            self.rect(9.67, y + 0.19, max(0.03, 2.29 * abs(g.past)), 0.14, color)
            self.text(11.6, y + 0.03, 1.05, 0.4, self.past(g), size=20, font=SEMI, color=color, align="r")
            if n:
                self.see_through(self.rect(6.15, y - 0.18, 6.48, 0.015, "FFFFFF"), 0.25)
        self.foot()


class PageMemo(Letter):
    text_style = {"font": "Aptos", "size": 10, "color": INK}
    high, grey, accent, body = RUST, "666D82", RUST, BODY
    subheading_style = {"font": SEMI, "size": 11.5}
    table_lines = (INK, "D5D8E2")
    rule = "AEB4C8"
    quote_look = {"fill": "F2F3F8", "left": (PEACH, 24), "pad": (0.15, 0.25, 0.15, 0.15)}
    other_look = {"fill": "F2F3F8", "left": (NAVY, 24), "pad": (0.15, 0.25, 0.15, 0.15)}

    def first_page(self):
        doc = self.doc
        shade = (("down", NAVY, ((0, 0.42), (0.5, 0.42), (0.85, 0.8), (1, 0.97))),)
        top = self.on_photo(photo("harbour-dusk-memo", 21, 7.9, shades=shade), 7.9)
        sample = "SAMPLE" if self.case.is_sample else ""
        self.text(top, ("Credit memo", {"bold": True}), f"  {self.story.date}\t{sample}", size=10.5, color="FFFFFF", tab=17.4, after=54)
        self.name(top, 17.2, 31, font=LIGHT, bold=False, color="FFFFFF", line=1.0)
        self.gap(doc, 9)
        self.asks(doc, size=11.5, after=9)
        self.flags_in_twos(doc, 17.4, {"top": ("AEB4C8", 6), "pad": (0.18, 0, 0.2, 0)}, 0.7, 3, size=11.5, body={"size": 9.5})
        self.key_figures(doc, 17.4, (7.12, 3.45, 3.37, 3.41), before=6)
        self.not_covered(doc)
