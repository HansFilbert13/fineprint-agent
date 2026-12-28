"""Q. Coastline: sea against sand. The water line separates one side of the story from the other. AREA 5."""
from __future__ import annotations

from fineprint.outputs.case import shorten
from fineprint.outputs.designs.common import AnnualReport, FramedDeck
from fineprint.outputs.photos import photo
from fineprint.outputs.story import place
from fineprint.outputs.widths import fit_size

INK, SEA, RUST, GREY, LINE = "0E3138", "0B6E75", "BF3B14", "54666A", "C9D3D2"
FONT = "Trebuchet MS"


class SlideDeck(FramedDeck):
    background = "FFFFFF"
    text_style = {"font": FONT, "size": 13, "color": INK}
    high, grey = RUST, GREY
    left, right, table_top, table_bottom = 0.667, 12.65, 1.6, 6.5
    table_head = {"bold": True, "size": 11.5, "color": SEA}
    table_body = {"size": 13}
    table_lines = (SEA, LINE)
    foot_style = {"size": 11.5}
    foot_color, mark_color, number_color = GREY, RUST, INK

    def page(self, title, note="", kicker="", short=""):
        self.head(title, 0.667, 0.42, 12, 1, 29, 16, bold=True, color="FFFFFF")
        self.photo(photo("coastline-1", 13.333, 1.25, (0.5, 0.95), (("down", "083B40", ((0, 0.5), (1, 0.5))),)), 0, 0, 13.333, 1.25)
        self.place_title()
        self.foot(note)

    def pill(self, x: float, y: float, w: float, h: float, words: str, size: float, color: str) -> None:
        self.round(x, y, w, h, h / 2, "FFFFFF")
        self.text(x, y, w, h, words, size=fit_size(words, w - 0.16, 1, size, 8, FONT, True), bold=True, color=color, align="ctr", anchor="ctr")

    def cover(self):
        story = self.story
        self.head(shorten(self.case.borrower, 130), 0.667, 0.8, 11.9, 2, 44, 20, bold=True, line=0.98)
        shades = (("down", "FFFFFF", ((0, 0.5), (0.3, 0.35), (0.42, 0))), ("down", "083B40", ((0.6, 0), (0.75, 0.35), (1, 0.6))))
        self.photo(photo("coastline-1", shades=shades))
        self.place_title()
        self.text(0.667, 0.44, 8, 0.3, [("Credit due diligence", {"bold": True}), f"  {story.date}"], size=15.5)
        loan = self.loan_words()
        self.text(0.667, 2.4, 11.9, 0.7, loan, size=fit_size(loan, 11.8, 2, 15.5, 10, FONT))
        self.tally(0.667, 5.38, 3.025, 55, {"size": 15, "color": "FFFFFF"}, 0.9, "FFFFFF", "FFFFFF", bold=True)
        self.cover_foot(0.667, 7.05, 11.9, "FFFFFF", "FFFFFF")

    def figures(self):
        shown = self.story.mismatches[:2]
        self.head(self.mismatch_title(), 0.667, 0.42, 5.0, 2, 28, 16, bold=True, color="FFFFFF")
        shades = (("across", "06404F", ((0, 0.4), (0.38, 0.3), (0.5, 0))), ("across", "F7E3BE", ((0.66, 0), (0.75, 0.45), (1, 0.45))))
        self.photo(photo("coastline-2", shades=shades))
        self.place_title()
        self.text(0.667, 2.13, 4.5, 0.32, "The application says", size=16.5, color="FFFFFF")
        self.text(9.67, 2.13, 3.4, 0.32, "The accounts show", size=16.5)
        for n, m in enumerate(shown):
            y = 2.7 + 1.84 * n
            for x, value, color in ((0.667, m.claimed, "FFFFFF"), (9.67, m.actual, INK)):
                self.text(x, y, 3.4, 0.3, m.label, size=15.5, bold=True, color=color)
                self.text(x, y + 0.26, 3.4, 0.9, value, size=fit_size(value, 3.3, 1, 53, 18, FONT, True), bold=True, color=color)
            self.pill(6.2, y + 0.42, 1.9, 0.47, m.words, 16, RUST)
        note = self.figures_note()
        self.foot(note, foot="FFFFFF", mark=INK, number=INK, note_y=6.5, note_w=5.6)

    def evidence(self):
        shown = self.story.pairs[:4]
        self.head(self.story.contradictions_title(), 0.667, 0.36, 12, 1, 30, 16, bold=True)
        self.photo(photo("coastline-3", shades=(("down", "FFFFFF", ((0, 0.3), (0.3, 0))),)))
        self.place_title()
        step, says = 1.13, self.sides_say(shown)
        for x, who, color, side in ((0.667, says[0], RUST, "one"), (6.733, says[1], SEA, "other")):
            self.see_through(self.rect(x, 1.17, 5.92, 0.55 + step * len(shown), "FFFFFF"), 0.94)
            self.text(x + 0.25, 1.27, 5.4, 0.32, who, size=16, bold=True, color=color)
            for n, pair in enumerate(shown):
                y, cited = 1.66 + step * n, getattr(pair, side)
                self.rect(x + 0.25, y, 5.42, 0.016, LINE)
                self.text(x + 0.25, y + 0.1, 0.4, 0.35, str(pair.number), size=15, bold=True, color=color)
                words = shorten(cited.quote, 170)
                self.text(x + 0.65, y + 0.1, 5.0, 1.0, f"“{words}”", [(place(cited, 60), {"size": 10.5, "color": GREY})],
                          size=self.quote_size(words, 5.0, 3, 17, 13), after=2)
        self.foot(self.evidence_note(shown=len(shown)), foot=INK, mark=INK, note_y=6.76)

    def warnings(self):
        shown = self.ranked()
        if not shown:
            return self.plain_warnings()
        self.head(self.story.warnings_title(), 0.667, 0.3, 12, 1, 30, 16, bold=True)
        # The horizon of the photo is where the bars start.
        self.photo(photo("coastline-4", 13.333, 7.5, (0.5, 0.8), (("down", "FFFFFF", ((0, 0.4), (0.35, 0.3), (0.41, 0))), ("down", INK, ((0.75, 0), (1, 0.75))))))
        self.place_title()
        words = self.shown_of(len(shown), "Depth below the horizon shows how far each result is past its warning level.")
        self.text(0.667, 0.9, 12, 0.28, words, size=fit_size(words, 11.9, 1, 13.5, 9, FONT))
        for n, g in enumerate(shown):
            x, deep, high = 0.68 + 1.715 * n, max(0.03, 3.32 * abs(g.past)), g.severity == "high"
            title = shorten(g.title, 44)
            self.text(x, 2.0, 1.62, 1.0, [(title, {"bold": True, "size": fit_size(title, 1.55, 2, 12, 8, FONT, True)})], f"{g.result}, {g.limit}", size=11, anchor="b", line=0.98)
            self.rect(x, 3.12, 0.75, deep, RUST if high else INK)
            self.pill(x, 3.12 + deep + 0.04, 0.75, 0.36, self.past(g), 16, RUST if high else INK)
        self.foot(foot="FFFFFF", mark="FFFFFF", number="FFFFFF")


class PageMemo(AnnualReport):
    text_style = {"font": FONT, "size": 9.5, "color": INK}
    high, grey, accent, body = RUST, GREY, SEA, "2C474D"
    small_style = {"size": 7.5}
    subheading_style = {"bold": True, "size": 11, "color": SEA}
    table_style = {"size": 9}
    table_lines = (INK, LINE)
    rule = LINE
    section_size, section_color = 22.0, SEA
    quote_style = {"size": 9}
    quote_look = {"fill": "FBF3E4", "pad": (0.16, 0.25, 0.16, 0.25)}
    other_look = {"fill": "E4F1F1", "pad": (0.16, 0.25, 0.16, 0.25)}

    light, middle = FONT, "E0A03A"
    heading, group_style, title_look = {"bold": True}, {"size": 12.5, "bold": True}, {"size": 10.5}
    shade = "E4F1F1"
    versus, chart, colors = "tide", "depth", (RUST, "0F4A52")

    def setup(self):
        """The sea is part of the footer of page 1, so the text always ends above it."""
        from docx.shared import Cm

        section = self.doc.sections[0]
        super().setup()
        footer = section.first_page_footer
        water = footer.paragraphs[0]
        for run in list(water.runs):
            water._p.remove(run._r)
        water.style = self.doc.styles["Normal"]
        water.paragraph_format.line_spacing = Cm(2.75)
        last = footer.add_paragraph()
        self.footer(_Last(last), "FFFFFF")
        shade = (("down", "083B40", ((0, 0), (0.45, 0.1), (1, 0.6))),)
        self.backdrop(water, photo("coastline-1", 21, 4.3, (0.5, 0.62), shade), -1.8, 0, 21, 4.3)

    def first_page(self):
        doc = self.doc
        self.kicker(doc, SEA, size=11, after=3)
        self.name(doc, 17.2, 28, color=SEA, after=6)
        self.asks(doc, RUST, size=11, after=7)
        self.flags_in_twos(doc, 17.4, {"pad": (0.08, 0, 0.12, 0)}, 0.7, 3, size=11, color=SEA, body={"size": 9})
        self.key_figures(doc, 17.4, (7.41, 3.54, 3.2, 3.25), before=6)
        self.not_covered(doc)

    def head(self, header):
        """A strip of sea across the page."""
        shade = (("down", "083B40", ((0, 0.45), (1, 0.45))),)
        self.head_picture(header, (photo("coastline-1", 21, 1.5, (0.5, 0.95), shade), 0, 0, 21, 1.5))
        self.gap(header, 16)
        self.head_line(header, {"bold": True, "color": "FFFFFF"}, {"color": "FFFFFF"})

    def compare(self, into, width, quotes, values):
        """The claim is on the sand, the accounts are in the sea, and the difference is on the water line."""
        middle = 2.7
        side = (width - middle) / 2
        sand, water = {"fill": "FBF3E4"}, {"fill": "E4F1F1"}
        first, line, second = self.row(self.grid(into, [side, middle, side]), {**sand, "pad": (0.2, 0, 0.2, 0.25)}, {"left": (SEA, 12), "right": (SEA, 12), "valign": "center"},
                                       {**water, "pad": (0.2, 0.1, 0.2, 0.3)})
        for cell, cited, value, color in ((first, quotes[0], values[0], RUST), (second, quotes[1], values[1], INK)):
            self.source(cell, cited)
            self.text(cell, value, size=fit_size(value, (side - 0.5) / 2.54, 1, 23, 10, FONT, True), bold=True, color=color, line=0.95)
            self.small(cell, f"“{cited.quote}”")
        words = next((m.words for m in self.story.mismatches if m.claimed == values[0]), "against")
        self.text(line, words, size=10, bold=True, color=RUST, align="ctr")
        self.gap(into, 3)



class _Last:
    """Lets footer() write in a paragraph that is not the first one."""

    def __init__(self, paragraph):
        self.paragraphs = [paragraph]
