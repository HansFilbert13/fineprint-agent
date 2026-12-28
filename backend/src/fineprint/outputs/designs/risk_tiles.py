"""I. Risk Tiles: plum squares. The darker and bigger the tile, the more it matters. AREA 5."""
from __future__ import annotations

from math import ceil

from fineprint.outputs.case import shorten, to_number
from fineprint.outputs.designs.common import AnnualReport, FramedDeck, difference, gap_title, in_money, unit_size
from fineprint.outputs.story import LIMITS
from fineprint.outputs.widths import fit_size

PLUM, MAUVE, PALE, INK, GREY, BODY, DASH = "5B1A45", "C68AAE", "EBD8E3", "2A1522", "6A5963", "463A41", "A08C98"
FILL = {"high": (PLUM, "FFFFFF"), "medium": (MAUVE, "2A0F20"), "low": (PALE, INK)}
FONT = "Gill Sans MT"


class SlideDeck(FramedDeck):
    background = "FFFFFF"
    text_style = {"font": FONT, "size": 13, "color": INK}
    high, grey = PLUM, GREY
    x, end = 0.6, 12.733
    left, right, table_top, table_bottom = 0.6, 12.733, 1.3, 6.5
    table_head = {"bold": True, "size": 12.5, "color": PLUM}
    table_body = {"size": 14}
    table_lines = (PLUM, PALE)
    foot_color, mark_color, number_color = GREY, PLUM, INK

    def severity(self, word):
        return (word, {"color": PLUM, "bold": True}) if word == "high" else word

    def page(self, title, note="", kicker="", short=""):
        self.head(title, 0.6, 0.44, 12.1, 1, 28.5, 16, bold=True)
        self.place_title()
        self.foot(note)

    def cover(self):
        story = self.story
        self.head(shorten(self.case.borrower, 130), 0.6, 1.5, 5.3, 5, 45, 22, bold=True, line=0.98)
        self.place_title()
        self.text(0.6, 0.6, 5.4, 0.3, [("Credit due diligence", {"bold": True}), f"  {story.date}"], size=15, color=PLUM)
        loan = self.loan_words()
        self.text(0.6, 4.72, 5.2, 1.5, loan, size=fit_size(loan, 5.1, 4, 18, 11, FONT), color=BODY)
        self.cover_foot(0.6, 7.03, 5.5, GREY, PLUM)
        self.tiles()
        words = ["high severity", "medium", "low", "not checked"]
        for x, (number, kind, _), what in zip((6.25, 8.34, 10.0, 11.15), story.tallies(), words):
            if kind == "skipped":
                self.rect(x + 0.01, 6.87, 0.16, 0.18, "", DASH, 1.5)
            else:
                self.rect(x, 6.86, 0.17, 0.2, FILL[kind][0])
            self.text(x + 0.26, 6.82, 1.8, 0.28, f"{number} {what}", size=13)

    def tiles(self) -> None:
        """One tile for every finding, and an empty one for every check that was not done."""
        numbered = self.case.numbered()
        high = [(n, f) for n, f in numbered if f.severity == "high"]
        rest = [(str(n), f.severity) for level in ("medium", "low") for n, f in numbered if f.severity == level]
        rest += [("–", "skipped")] * len(self.story.skipped)
        x, top, tall = 6.25, 0.6, 5.98
        if high:
            across = 2 if len(high) <= 10 else 3
            wide = 3.44 if rest else 6.49
            rows = ceil(len(high) / across)
            w, h = (wide - 0.09 * (across - 1)) / across, min(2.0, (tall - 0.08 * (rows - 1)) / rows)
            for n, (number, finding) in enumerate(high):
                left, y = x + (w + 0.09) * (n % across), top + (h + 0.08) * (n // across)
                self.rect(left, y, w, h, PLUM)
                title = shorten(finding.title, 70)
                self.text(left + 0.14, y + 0.08, w - 0.2, 0.45, str(number), size=28 if h > 1.1 else 18, bold=True, color="FFFFFF")
                step = 0.52 if h > 1.1 else 0.34
                lines = max(1, int((h - step - 0.05) / 0.2))
                self.text(left + 0.14, y + step, w - 0.2, h - step, title, size=fit_size(title, w - 0.24, min(lines, 4), 13.5, 7, FONT), color="FFFFFF", line=0.95)
            x += wide + 0.17
        if rest:
            wide = 12.74 - x
            across = 4 if high else 7
            while ceil(len(rest) / across) * 0.55 > tall:
                across += 1
            rows = ceil(len(rest) / across)
            w, h = (wide - 0.08 * (across - 1)) / across, min(1.13, (tall - 0.08 * (rows - 1)) / rows)
            for n, (number, kind) in enumerate(rest):
                left, y = x + (w + 0.08) * (n % across), top + (h + 0.08) * (n // across)
                if kind == "skipped":
                    self.rect(left + 0.01, y + 0.01, w - 0.02, h - 0.02, "", DASH, 1.75).line.dash_style = 4
                else:
                    self.rect(left, y, w, h, FILL[kind][0])
                self.text(left + 0.1, y + 0.07, w - 0.12, 0.3, number, size=17 if h > 0.6 and w > 0.5 else 11, bold=True, color="3A1230")
        if not numbered:
            self.text(6.25, 0.6, 6.4, 1, "No issue was confirmed. This does not mean that the borrower is safe.", size=20, color=PLUM)

    def figures(self):
        story, shown = self.story, self.story.mismatches[:2]
        self.page(gap_title(story))
        each = unit_size(story.bar_top(), 110)
        for n, m in enumerate(shown):
            x, off = 0.6 + 6.44 * n, difference(m)
            self.text(x, 1.26, 5.6, 0.35, m.label, size=20, bold=True)
            self.text(x, 1.63, 5.6, 0.3, f"Application {m.claimed}    Accounts {m.actual}", size=15.5, color=BODY)
            if off is None or not each:
                self.text(x, 3.3, 5.6, 0.6, m.words, size=28, bold=True, color=PLUM)
                continue
            claimed, actual = (round(to_number(v) / each) for v in (m.claimed, m.actual))
            for k in range(max(claimed, actual)):
                left, y = x + 0.2815 * (k % 20), 2.15 + 0.2815 * (k // 20)
                if k < min(claimed, actual):
                    self.rect(left, y, 0.235, 0.235, MAUVE)
                elif off > 0:
                    self.rect(left, y, 0.235, 0.235, PLUM)
                else:
                    self.rect(left + 0.012, y + 0.012, 0.21, 0.21, "", PLUM, 1.75)
            words = f"{abs(off):,.10g}"
            self.text(x, 4.0, 5.8, 1.35, words, size=fit_size(words, 5.2, 1, 84, 30, FONT, True), bold=True, color=PLUM, line=0.95)
            self.text(x, 5.4, 5.8, 0.4, "in the application, but not in the accounts" if off > 0 else "in the accounts, but left out of the application", size=19)
        if len(shown) > 1:
            self.line(6.67, 1.3, 6.67, 5.8, "D9C3D0", 1)
        square = f"Each square is about {in_money(each, story.unit)}. Light squares are in both papers" if each else ""
        self.foot(self.figures_note(square), note_y=6.42)

    def evidence(self):
        shown = self.story.pairs[:4]
        self.page(self.story.contradictions_title())
        self.foot()
        self.text(0.6, 1.13, 9, 0.3, self.evidence_note(shown=len(shown)), size=14, color=GREY)
        one, other = self.sides(shown)
        size = min(fit_size(f"{p.number}  {shorten(p.finding.title, 90)}", 2.8, 2, 16.5, 10, FONT, True) for p in shown)
        for n, pair in enumerate(shown):
            x = 0.6 + 3.078 * n
            title = shorten(pair.finding.title, 90)
            self.text(x, 1.6, 2.9, 0.75, [(f"{pair.number}  ", {"color": PLUM}), title], size=size, bold=True)
            for y, cited, who, fill, color in ((2.47, pair.one, one, PALE, INK), (4.67, pair.other, other, PLUM, "FFFFFF")):
                self.rect(x, y, 2.91, 2.11, fill)
                self.text(x + 0.18, y + 0.15, 2.6, 0.22, who, size=11, bold=True, color=color)
                self.quote(x + 0.18, y + 0.42, 2.6, 1.62, cited, 5, 20, 14.5, {"size": 10.5, "color": color}, color=color, after=5)

    def warnings(self):
        shown = self.signs()
        if not shown:
            return self.plain_warnings()
        note = self.signs_note(len(shown), "Dark is high severity, mid is medium, pale is low.")
        self.page(self.story.warnings_title(), f"{note} {LIMITS}")
        rows = max(2, ceil(len(shown) / 4))
        h = min(1.7, (5.42 - 0.08 * (rows - 1)) / rows)
        for n, (number, severity, title, value, limit) in enumerate(shown):
            x, y = 0.6 + 3.053 * (n % 4), 1.17 + (h + 0.085) * (n // 4)
            fill, color = FILL.get(severity, FILL["medium"])
            self.rect(x, y, 2.98, h, fill)
            self.text(x + 0.16, y + 0.1, 2.75, 0.28, [(f"{number}  ", {"bold": True}), title], size=fit_size(f"{number}  {title}", 2.65, 1, 13.5, 8, FONT), color=color)
            self.text(x + 0.16, y + 0.37, 2.75, 0.5, value, size=fit_size(value, 2.65, 1, 27, 12, FONT, True), bold=True, color=color)
            self.text(x + 0.16, y + h - 0.32, 2.75, 0.24, f"flagged {limit}", size=12, color=color)


class PageMemo(AnnualReport):
    text_style = {"font": FONT, "size": 10, "color": INK}
    high, grey, accent, body = PLUM, GREY, PLUM, BODY
    subheading_style = {"bold": True, "size": 11.5, "color": PLUM}
    table_lines = (INK, "D9CDD4")
    rule = "D9C3D0"
    quote_look = {"fill": PALE, "pad": (0.2, 0.25, 0.2, 0.2)}
    other_look = {"fill": PLUM, "pad": (0.2, 0.25, 0.2, 0.2)}
    other_style = {"color": "FFFFFF"}

    light, middle = FONT, MAUVE
    heading, group_style, title_look = {"bold": True}, {"size": 13, "bold": True}, {"size": 12}
    section_size, shade, badges = 22.0, PALE, True
    versus, chart, colors, tile_colors = "squares", "tiles", (PLUM, "FFFFFF"), FILL

    def first_page(self):
        doc, story = self.doc, self.story
        self.kicker(doc, PLUM, size=10.5, after=3)
        self.name(doc, 17.4, 26, after=6)
        self.text(doc, self.loan_words(), size=11, color=BODY, after=8)
        dashed = {side: (DASH, 8) for side in ("top", "left", "bottom", "right")}
        looks: list[dict] = []
        for kind in ("high", "medium", "low", "skipped"):
            look = {"pad": (0.22, 0.28, 0.2, 0.1), **({"fill": FILL[kind][0]} if kind in FILL else dashed)}
            looks += [look, {}]
        cells = self.row(self.grid(doc, [6.1, 0.2, 4.7, 0.2, 2.95, 0.2, 3.05]), *looks[:7], height=2.05)[::2]
        for cell, (number, kind, words) in zip(cells, story.tallies()):
            color = FILL.get(kind, ("", INK))[1]
            self.text(cell, number, size=24, bold=True, color=color, line=0.95)
            self.text(cell, "not checked" if kind == "skipped" else words, size=10.5, color=color)
        self.text(doc, "Read these first", size=14, bold=True, before=10, after=5)
        self.number_color = "FFFFFF"
        self.flags_in_twos(doc, 17.4, {"fill": PLUM, "pad": (0.25, 0.35, 0.25, 0.3)}, 0.25, 5, size=11.5, color="FFFFFF", body={"size": 9.5, "color": "FFFFFF"})
        self.number_color = ""
        self.key_figures(doc, 17.4, (7.28, 3.62, 3.24, 3.26), before=8)
        self.not_covered(doc)

    def head(self, header):
        """A row of tiles, from the darkest to the lightest."""
        row = self.grid(header, [2.4, 0.12, 1.2, 0.12, 0.6, self.width - 4.44])
        self.row(row, {"fill": PLUM}, {}, {"fill": MAUVE}, {}, {"fill": PALE}, height=0.6, exact=True)
        self.gap(header, 7)
        self.head_line(header, {"bold": True, "color": PLUM}, {"color": GREY})

    def badge(self, cell, number, finding):
        ground, letters = FILL[finding.severity]
        tile = {"fill": ground, "valign": "center"}
        self.text(self.row(self.grid(cell, [1.3]), tile, height=1.3)[0], str(number), size=20, bold=True, color=letters, align="ctr", line=0.95)
