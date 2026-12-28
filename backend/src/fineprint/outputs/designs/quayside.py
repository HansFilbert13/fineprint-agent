"""O. Quayside: shipping containers, with solid blocks of colour stacked like cargo. AREA 5."""
from __future__ import annotations

from math import ceil

from fineprint.outputs.case import shorten, to_number
from fineprint.outputs.designs.common import AnnualReport, FramedDeck, in_money, unit_size
from fineprint.outputs.photos import drawing, photo
from fineprint.outputs.story import place
from fineprint.outputs.widths import fit_size

RED, AMBER, GREEN, BLUE, INK, STONE, GREY = "B93A17", "F2B632", "1D7A70", "234A80", "1A1D22", "D3D3DA", "555B64"
FONT = "Rockwell"


class SlideDeck(FramedDeck):
    background = "F1F1F4"
    text_style = {"font": FONT, "size": 13, "color": INK}
    high, grey = RED, GREY
    left, right, table_top, table_bottom = 0.667, 12.65, 1.5, 6.5
    table_head = {"bold": True, "size": 11.5, "color": BLUE}
    table_body = {"size": 13}
    table_lines = (INK, "CBCBD3")
    foot_color, mark_color, number_color = GREY, RED, INK

    def page(self, title, note="", kicker="", short=""):
        self.head(title, 0.667, 0.33, 12, 1, 29, 16, bold=True, color="FFFFFF")
        self.rect(0, 0, 13.333, 1.1, INK)
        for n, color in enumerate((RED, AMBER, GREEN, BLUE)):
            self.rect(3.3333 * n, 1.1, 3.3334, 0.09, color)
        self.place_title()
        self.foot(note)

    def cover(self):
        story = self.story
        self.head(shorten(self.case.borrower, 130), 0.667, 0.98, 11.9, 2, 50, 22, bold=True, color="FFFFFF", line=0.95)
        self.photo(photo("quayside-1", shades=(("down", "10141A", ((0, 0.72), (0.4, 0.62), (0.62, 0.15), (1, 0.35))),)))
        self.place_title()
        self.text(0.667, 0.53, 9, 0.3, [("Credit due diligence", {"bold": True}), f"  {story.date}"], size=15, color="FFFFFF")
        loan = self.loan_words()
        self.text(0.667, 3.02, 11.9, 0.7, loan, size=fit_size(loan, 11.8, 2, 17, 11, FONT), color="FFFFFF")
        for n, ((number, _, words), fill, color) in enumerate(zip(story.tallies(), (RED, AMBER, GREEN, BLUE), ("FFFFFF", INK, "FFFFFF", "FFFFFF"))):
            x = 0.667 + 3.025 * n
            self.rect(x, 5.28, 2.94, 1.41, fill)
            self.text(x + 0.21, 5.3, 2.6, 0.9, number, size=53, bold=True, color=color, line=0.95)
            self.text(x + 0.21, 6.24, 2.6, 0.3, words, size=15.5, color=color)
        wide = min(11.9, self.width_of(f"{self.sample_mark()}   {self.no_decision()}", 10.5) + 0.6)
        self.rect(0.667, 6.92, wide, 0.28, INK)
        self.cover_foot(0.77, 6.96, wide - 0.15, "FFFFFF", AMBER)

    def figures(self):
        story = self.story
        self.background = STONE
        self.head(self.mismatch_title(), 0.667, 0.4, 11.9, 1, 32, 18, bold=True)
        self.background = type(self).background
        shade = (("across", STONE, ((0, 1), (0.33, 1), (0.5, 0))), ("down", STONE, ((0, 0.8), (0.2, 0))))
        self.photo(photo("quayside-2", 8.963, 7.5, (0, 0.5), shade), 4.37, 0, 8.963, 7.5)
        self.place_title()
        each = unit_size(story.bar_top(), 22)
        if each:
            self.text(0.667, 1.08, 7, 0.3, f"One block is {in_money(each, story.unit)}.", size=14)
        for n, m in enumerate(story.mismatches[:2]):
            y = 1.66 + 2.5 * n
            where = " in the application" if m.change is not None else ""
            self.text(0.667, y, 6.4, 0.3, [(m.label, {"bold": True}), f"  {m.words}{where}"], size=16)
            for k, (which, value, color, who) in enumerate((("claimed", m.claimed, RED, "Application"), ("actual", m.actual, BLUE, "Accounts"))):
                at = y + 0.38 + 0.98 * k
                if m.change is not None and each:
                    self.blocks(0.68, at, abs(to_number(value)) / each, color)
                self.text(5.6, at - 0.06, 2.2, 0.4, value, size=fit_size(value, 2.1, 1, 22, 11, FONT, True), bold=True, color=color)
                self.text(5.6, at + 0.32, 2.2, 0.25, who, size=12.5, color=color)
        wide = 2.6 if self.case.is_sample else 0.6
        self.rect(12.75 - wide, 6.98, wide, 0.28, INK)
        self.foot(self.figures_note(), foot=INK, mark="FFFFFF", number="FFFFFF", note_y=6.62, note_w=6.3)

    def blocks(self, x: float, y: float, many: float, color: str) -> None:
        """Containers in rows of 11. The last one is cut to the exact size."""
        for n in range(ceil(many - 1e-9)):
            part = min(1, many - n)
            self.rect(x + 0.434 * (n % 11), y + 0.375 * (n // 11), max(0.02, 0.39 * part), 0.33, color)

    def evidence(self):
        shown = self.story.pairs[:4]
        self.head(self.story.contradictions_title(), 0.667, 0.3, 12, 1, 29, 16, bold=True, color="FFFFFF")
        self.photo(photo("quayside-3", 13.333, 7.5, (0.5, 0.4)))
        self.rect(0, 0, 13.333, 1.08, INK)
        self.rect(0, 6.74, 13.333, 0.76, INK)
        self.place_title()
        says = self.sides_say(shown)
        for n, pair in enumerate(shown):
            x, y = 0.667 + 6.065 * (n % 2), 1.4 + 2.65 * (n // 2)
            self.rect(x, y, 5.92, 2.49, "FFFFFF")
            self.rect(x, y, 0.63, 2.49, RED)
            self.text(x, y + 0.1, 0.63, 0.55, str(pair.number), size=29 if pair.number < 10 else 21, bold=True, color="FFFFFF", align="ctr")
            for left, cited, who, color in ((x + 0.83, pair.one, says[0], RED), (x + 3.37, pair.other, says[1], BLUE)):
                self.text(left, y + 0.16, 2.42, 0.22, who, size=fit_size(who, 2.4, 1, 12, 8, FONT, True), bold=True, color=color)
                words = shorten(cited.quote, 170)
                self.text(left, y + 0.42, 2.42, 1.65, f"“{words}”", size=self.quote_size(words, 2.42, 6, 19, 13))
                self.text(left, y + 2.16, 2.42, 0.2, place(cited, 34), size=10, color=GREY)
        self.foot(self.evidence_note(shown=len(shown)), foot="FFFFFF", mark="FFFFFF", number="FFFFFF", note_y=6.82, y=7.09, note_style={"color": "D3D3DA"})

    def warnings(self):
        shown = self.signs()
        if not shown:
            return self.plain_warnings()
        self.head(self.story.warnings_title(), 0.667, 0.52, 3.45, 6, 31, 17, bold=True, color="FFFFFF", line=1.0)
        self.photo(photo("quayside-1", shades=(("down", "10141A", ((0, 0.8), (1, 0.8))),)))
        self.place_title()
        note = f"{self.signs_note(len(shown), 'Each block is one sign, with the result and the level that sets it off.')} {self.limits_note}"
        self.text(0.667, 3.5, 3.3, 2.4, note, size=14, color="FFFFFF", line=1.08)
        rows = max(2, ceil(len(shown) / 4))
        h = min(2.0, (6.09 - 0.08 * (rows - 1)) / rows)
        for n, (_, severity, title, value, limit) in enumerate(shown):
            x, y, high = 4.37 + 2.087 * (n % 4), 0.61 + (h + 0.08) * (n // 4), severity == "high"
            self.rect(x, y, 2.0, h, RED if high else "FFFFFF")
            soft = "FFFFFF" if high else "444A53"
            self.text(x + 0.14, y + 0.08, 1.8, 0.5, title, size=fit_size(title, 1.76, 2, 13, 8, FONT, True), bold=True, color="FFFFFF" if high else INK)
            self.text(x + 0.14, y + h - 0.71, 1.8, 0.3, value, size=fit_size(value, 1.76, 1, 15.5, 9, FONT, True), bold=True, color=soft)
            flagged = f"flagged {limit}"
            self.text(x + 0.14, y + h - 0.37, 1.8, 0.22, flagged, size=fit_size(flagged, 1.8, 1, 11, 8, FONT), color=soft)
        self.foot(foot="FFFFFF", mark="FFFFFF", number="FFFFFF")


class PageMemo(AnnualReport):
    text_style = {"font": FONT, "size": 9.5, "color": INK}
    high, grey, accent, body = RED, GREY, RED, "33373E"
    small_style = {"size": 7.5}
    subheading_style = {"bold": True, "size": 11, "color": BLUE}
    table_style = {"size": 9}
    table_lines = (INK, "D0D0D8")
    rule = "C4C4CE"
    section_size, finding_size = 14.5, 11
    quote_style = {"size": 9}
    quote_look = {"fill": "EEEEF1", "left": (RED, 36), "pad": (0.17, 0.25, 0.17, 0.2)}
    other_look = {"fill": "EEEEF1", "left": (BLUE, 36), "pad": (0.17, 0.25, 0.17, 0.2)}

    light, middle = FONT, AMBER
    heading, group_style, title_look = {"bold": True}, {"size": 12, "bold": True, "color": INK}, {"size": 10.5}
    section_size, shade, badges = 20.0, "EEEEF1", True
    versus, chart, colors = "squares", "tiles", (RED, BLUE)
    tile_colors = {"high": (RED, "FFFFFF"), "medium": ("EEEEF1", INK), "low": ("FFFFFF", GREY)}

    def first_page(self):
        doc = self.doc
        ink = (INK, ((0, 0.497), (1, 0.497), (1, 1), (0, 1)))
        top = self.on_photo(photo("quayside-3", 21, 7.08, (0.5, 0.36), shapes=(ink,)), 7.08)
        self.kicker(top, "FFFFFF", size=10.5, before=56, after=3)
        self.name(top, 16.4, 23.5, color="FFFFFF", line=1.05)
        self.gap(doc, 9)
        self.asks(doc, size=11, after=9)
        flags = self.flags()
        block = {"fill": RED, "pad": (0.17, 0, 0, 0)}
        words_look = {"fill": "EEEEF1", "pad": (0.2, 0.2, 0.22, 0.3)}
        table = self.grid(doc, [0.92, 7.6, 0.35, 0.92, 7.61])
        for n in range(0, len(flags), 2):
            pair = flags[n : n + 2]
            cells = self.row(table, block, words_look, {}, *([block, words_look] if len(pair) > 1 else []))
            for left, cell, (number, finding, words) in zip(cells[::3], cells[1::3], pair):
                self.text(left, str(number), size=14, bold=True, color="FFFFFF", align="ctr")
                self.text(cell, shorten(finding.title, 90), size=10.5, bold=True, after=1)
                self.text(cell, words, size=9, line=1.1)
            self.gap(self.row(table)[0], 6)
        if more := self.more_flags():
            self.small(doc, more)
        self.key_figures(doc, 17.4, (7.28, 3.57, 3.27, 3.28), before=6)
        self.not_covered(doc)

    def head(self, header):
        """Four blocks of colour across the page, like stacked containers."""
        blocks = [(c, ((5.25 * n, 0), (5.25 * n + 5.25, 0), (5.25 * n + 5.25, 0.45), (5.25 * n, 0.45))) for n, c in enumerate((RED, AMBER, GREEN, BLUE))]
        self.head_picture(header, (drawing(21, 0.45, INK, *blocks), 0, 0, 21, 0.45))
        self.gap(header, 24)
        self.head_line(header, {"bold": True, "color": INK}, {"color": GREY})

    def badge(self, cell, number, finding):
        ground, letters = {"high": (RED, "FFFFFF"), "medium": (AMBER, INK)}.get(finding.severity, (GREEN, "FFFFFF"))
        block = {"fill": ground, "valign": "center"}
        self.text(self.row(self.grid(cell, [1.4]), block, height=1.0)[0], str(number), size=17, bold=True, color=letters, align="ctr", line=0.95)
