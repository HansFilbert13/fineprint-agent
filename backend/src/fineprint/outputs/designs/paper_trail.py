"""H. Paper Trail: every finding is a line from one document to the next, with page numbers. AREA 5."""
from __future__ import annotations

from fineprint.outputs.case import shorten, to_number
from fineprint.outputs.designs.common import AnnualReport, FramedDeck, difference
from fineprint.outputs.photos import circle, drawing
from fineprint.outputs.story import capital, count, count_word, places, short_name
from fineprint.outputs.widths import count_lines, fit_size

TEAL, MAGENTA, INK, GREY, BODY = "0F766E", "BE185D", "10242B", "4B6066", "334A50"
LINE, PALE, RIBBON, PAPER = "D3DEDD", "CFE3E0", "D6E9E6", "F1F6F5"


def curve(x1: float, y1: float, x2: float, y2: float, steps: int = 28) -> list[tuple[float, float]]:
    """A line that leaves and arrives level."""
    points = []
    for n in range(steps + 1):
        t = n / steps
        points.append((x1 + (x2 - x1) * (1.5 * t * (1 - t) + t**3), y1 + (y2 - y1) * (3 * t**2 - 2 * t**3)))
    return points


class SlideDeck(FramedDeck):
    background = "FFFFFF"
    text_style = {"font": "Corbel", "size": 13, "color": INK}
    high, grey = MAGENTA, GREY
    left, right, table_top, table_bottom = 0.667, 12.65, 1.35, 6.55
    table_head = {"bold": True, "size": 12.5, "color": GREY}
    table_body = {"size": 14}
    table_lines = (TEAL, LINE)
    foot_color, mark_color, number_color = GREY, MAGENTA, INK

    def page(self, title, note="", kicker="", short=""):
        self.head(title, 0.667, 0.51, 12, 1, 28.5, 16, bold=True)
        self.place_title()
        self.foot(note)

    def cover(self):
        story, files = self.story, self.case.files
        self.head(shorten(self.case.borrower, 130), 0.667, 1.55, 5.95, 4, 49, 24, bold=True, line=0.95)
        self.place_title()
        self.text(0.667, 0.6, 6, 0.3, [("Credit due diligence", {"bold": True}), f"  {story.date}"], size=15, color=TEAL)
        loan = self.loan_words()
        self.text(0.667, 5.02, 5.6, 1.4, loan, size=fit_size(loan, 5.5, 4, 18, 11, "Corbel"), color=BODY)
        self.cover_foot(0.667, 7.03, 9.5, GREY, MAGENTA)
        shown = files[:3]
        for n, file in enumerate(shown):
            y = 0.95 + 2.0 * n + (3 - len(shown))
            self.poly(curve(9.78, y + 0.78, 10.95, 3.72), line=TEAL, width=2.2)
            self.rect(7.19, y, 2.57, 1.54, "FFFFFF", TEAL, 2)
            self.rect(7.18, y - 0.01, 2.59, 0.39, TEAL)
            name = short_name(file.name, 28)
            self.text(7.34, y + 0.06, 2.3, 0.28, name, size=fit_size(name, 2.25, 1, 13.5, 8, "Corbel", True), bold=True, color="FFFFFF")
            for k, wide in enumerate((2.09, 1.78, 2.2, 1.27)):
                self.rect(7.38, y + 0.61 + 0.18 * k, wide, 0.065, PALE)
            self.shape("oval", 9.71, y + 0.7, 0.15, 0.15, TEAL)
            self.text(7.18, y + 1.6, 2.6, 0.22, count(file.pages, "page") if file.pages else "could not be read", size=12, color=GREY)
        if len(files) > 3:
            self.text(7.18, 6.86, 2.6, 0.22, f"and {count(len(files) - 3, 'more file')}", size=12, color=GREY)
        self.shape("oval", 10.93, 2.79, 1.87, 1.87, MAGENTA)
        high = str(story.counts["high"])
        self.text(10.93, 2.94, 1.87, 1.1, high, size=74 if len(high) < 2 else 56, bold=True, color="FFFFFF", align="ctr", anchor="ctr", line=0.9)
        self.text(10.93, 4.03, 1.87, 0.25, "high severity", size=14, color="FFFFFF", align="ctr")
        skipped = " ".join(story.tallies()[3][::2])
        rest = f"{count(story.total, 'finding')}: {story.counts['medium']} medium, {story.counts['low']} low. {skipped}."
        self.text(10.72, 4.85, 2.3, 0.6, rest, size=13, color=BODY, align="ctr")

    def figures(self):
        story, shown = self.story, self.story.mismatches[:2]
        self.page(f"Follow {count_word(len(shown))} {'figure' if len(shown) == 1 else 'figures'} from one paper to the next", self.figures_note("Ribbon width is to scale"))
        for x, color, words in ((0.68, MAGENTA, f"Application, {self.pages([m.claimed_at for m in shown])}"),
                                (9.22, TEAL, f"Accounts, {self.pages([m.actual_at for m in shown])}")):
            self.rect(x + 0.01, 1.37, 3.39, 5.17, "FFFFFF", color, 2)
            self.rect(x, 1.36, 3.41, 0.39, color)
            self.text(x + 0.16, 1.43, 3.1, 0.28, words, size=13.5, bold=True, color="FFFFFF")
        scale = 1.37 / (story.bar_top() or 1)
        for n, m in enumerate(shown):
            y = 2.05 + 2.38 * n
            off, middle = difference(m), y + 0.69
            if off is not None:
                one, other = (abs(to_number(v)) * scale / 2 for v in (m.claimed, m.actual))
                self.poly([(4.1, middle - one), (9.21, middle - other), (9.21, middle + other), (4.1, middle + one)], RIBBON)
                less = f"{abs(off):,.10g} {'not in the accounts' if off > 0 else 'left out'}"
                self.text(4.3, middle + 0.03, 4.7, 0.3, less, size=14, align="ctr")
            self.text(4.3, middle - 0.36, 4.7, 0.42, m.words, size=24, bold=True, color=MAGENTA, align="ctr")
            for x, value, color in ((0.96, m.claimed, MAGENTA), (9.51, m.actual, INK)):
                self.text(x, y, 3.0, 0.3, m.label, size=16.5)
                self.text(x, y + 0.31, 3.05, 0.8, value, size=fit_size(value, 2.95, 1, 46, 16, "Corbel", True), bold=True, color=color)

    @staticmethod
    def pages(cited) -> str:
        """'p.3 and p.4' if they are all in one file."""
        return places(cited).rpartition(", ")[2] if len({c.source_id for c in cited}) == 1 else "two files"

    def evidence(self):
        shown = self.story.pairs[:4]
        many = len(shown)
        self.page(f"{capital(count_word(many))} {'place' if many == 1 else 'places'} where the trail breaks", self.evidence_note(shown=many))
        for x, words, color in zip((0.667, 7.77), self.sides_say(shown), (MAGENTA, TEAL)):
            self.text(x, 1.16, 4.9, 0.27, words, size=13.5, bold=True, color=color)
        for n, pair in enumerate(shown):
            y = 1.52 + 1.29 * n
            self.line(5.57, y + 0.58, 7.77, y + 0.58, INK, 1.5).line.dash_style = 4
            for x, cited, color in ((0.667, pair.one, MAGENTA), (7.77, pair.other, TEAL)):
                self.rect(x, y, 4.88, 1.17, PAPER)
                self.rect(x, y, 0.06, 1.17, color)
                self.quote(x + 0.24, y + 0.09, 4.5, 1.05, cited, 3, 19.5, 14.5, {"size": 11, "color": GREY})
            self.shape("oval", 6.39, y + 0.3, 0.56, 0.56, MAGENTA)
            self.text(6.39, y + 0.3, 0.56, 0.56, str(pair.number), size=20 if pair.number < 10 else 16, bold=True, color="FFFFFF", align="ctr", anchor="ctr")

    def warnings(self):
        shown = self.ranked()
        if not shown:
            return self.plain_warnings()
        self.page(self.story.warnings_title(), self.shown_of(len(shown), "Line length shows how far each result is past its warning level."))
        for x, words in ((0.667, "Ratio"), (4.48, "Result"), (10.77, "Flagged")):
            self.text(x, 1.17, 3, 0.25, words, size=12.5, bold=True, color=GREY)
        for n, g in enumerate(shown):
            y, color = 1.57 + 0.732 * n, MAGENTA if g.severity == "high" else TEAL
            title = shorten(g.title, 50)
            self.text(0.667, y, 3.7, 0.41, title, size=fit_size(title, 3.6, 1, 15.5, 10, "Corbel", True), bold=True, anchor="ctr")
            self.rect(4.48, y, 0.99, 0.41, color)
            self.text(4.48, y, 0.99, 0.41, g.result, size=fit_size(g.result, 0.9, 1, 16.5, 8, "Corbel", True), bold=True, color="FFFFFF", align="ctr", anchor="ctr")
            end = 5.47 + 3.64 * abs(g.past)
            self.line(5.47, y + 0.205, end, y + 0.205, color, 3)
            self.shape("oval", end - 0.085, y + 0.12, 0.17, 0.17, "FFFFFF", color, 3)
            self.text(end + 0.22, y, 1.7, 0.41, f"{self.past(g)} past the level", size=14, color=BODY, anchor="ctr")
            self.text(10.77, y, 1.9, 0.41, g.limit, size=16.5, anchor="ctr")
            if n:
                self.line(0.667, y - 0.16, 12.65, y - 0.16, LINE)


class PageMemo(AnnualReport):
    text_style = {"font": "Corbel", "size": 10, "color": INK}
    high, grey, accent, body = MAGENTA, GREY, MAGENTA, BODY
    subheading_style = {"bold": True, "size": 11.5, "color": TEAL}
    table_style = {"size": 9.5}
    table_lines = (INK, "D5DAD8")
    rule = LINE
    quote_look = {"fill": PAPER, "left": (MAGENTA, 18), "pad": (0.14, 0.25, 0.14, 0.1)}
    other_look = {"fill": PAPER, "left": (TEAL, 18), "pad": (0.14, 0.25, 0.14, 0.1)}

    light, middle = "Corbel", "D98E04"
    heading, group_style, title_look = {"bold": True}, {"size": 13, "bold": True, "color": TEAL}, {"size": 11.5}
    section_size, shade, badges = 21.0, PAPER, True
    versus, chart, colors = "trail", "dots", (MAGENTA, TEAL)

    def first_page(self):
        doc = self.doc
        kicker = self.kicker(doc, TEAL, mark=MAGENTA, size=10.5, after=3)
        self.backdrop(kicker, drawing(21, 0.27, TEAL), -1.8, -1.8, 21, 0.27)
        self.name(doc, 17.4, 25, after=4, line=0.95)
        self.asks(doc, INK, size=11, color=BODY, after=6)
        table = self.grid(doc, [1.1, 10.3, 1.2, 4.8])
        heads = self.row(table)
        for cell, words in ((heads[1], "What we found"), (heads[3], "Where it is written")):
            self.text(cell, words, bold=True, color=TEAL, size=11, after=5)
        flags = self.flags()
        for n, (number, finding, words) in enumerate(flags):
            # The line and the circle are one picture, so the row must be as high as the picture.
            high = max(1.45, 0.72 + 0.44 * count_lines(words, 10.1 / 2.54, 10, "Corbel"))
            line = (TEAL, ((0.37, 0.4), (0.43, 0.4), (0.43, high), (0.37, high)))
            shapes = [line] if n < len(flags) - 1 else []
            badge = drawing(0.8, high, "FFFFFF", *shapes, (MAGENTA, circle(0.4, 0.4, 0.39)))
            cells = self.row(table, height=high)
            anchor = self.text(cells[0], "", size=1)  # it holds the picture, and puts the number in the middle of the circle
            anchor.paragraph_format.line_spacing = _cm(0.17)
            self.backdrop(anchor, badge, 0, 0, 0.8, high)
            mark = self.text(cells[0], str(number), bold=True, size=11.5 if number < 100 else 9, color="FFFFFF", align="ctr")
            mark.paragraph_format.right_indent = _cm(0.3)
            self.text(cells[1], shorten(finding.title, 70), bold=True, size=11.5, after=1)
            self.text(cells[1], words, size=10, color=BODY)
            self.text(cells[2], "——", color=TEAL, size=10, bold=True)
            for where in self.places_of(finding):
                self.text(cells[3], where, size=9.5, color=BODY, before=1)
        if more := self.more_flags():
            self.small(doc, more, before=2)
        self.key_figures(doc, 17.4, (7.28, 3.41, 3.33, 3.38), before=5, size=9)
        self.not_covered(doc)

    def head(self, header):
        self.head_picture(header, (drawing(21, 0.27, TEAL), 0, 0, 21, 0.27))
        self.gap(header, 22)
        self.head_line(header, {"bold": True, "color": TEAL}, {"color": GREY}, under=LINE, line_width=6)

    def badge(self, cell, number, finding):
        self.round_badge(cell, number, MAGENTA if finding.severity == "high" else TEAL)

    def compare(self, into, width, quotes, values):
        """Follow one figure from the first paper to the second."""
        middle, tall = 3.0, 1.5
        side = (width - middle) / 2
        first, between, second = self.row(self.grid(into, [side, middle, side]), {"top": (MAGENTA, 24), "pad": (0.12, 0, 0.1, 0)}, {}, {"top": (TEAL, 24), "pad": (0.12, 0, 0.1, 0)})
        for cell, cited, value, color in ((first, quotes[0], values[0], MAGENTA), (second, quotes[1], values[1], TEAL)):
            self.source(cell, cited)
            self.text(cell, value, size=fit_size(value, (side - 0.3) / 2.54, 1, 25, 11, "Corbel", True), bold=True, color=color, line=0.95)
            self.small(cell, f"“{cited.quote}”")
        one, other = (abs(to_number(v) or 0) for v in values)
        top = max(one, other) or 1
        ends = curve(0, tall * (1 - one / top) / 2, middle - 0.3, tall * (1 - other / top) / 2)
        back = [(x, tall - y) for x, y in reversed(ends)]
        self.gap(between, 5)
        self.picture(between, drawing(middle - 0.3, tall, "FFFFFF", (RIBBON, (*ends, *back))), middle - 0.3, tall)
        words = next((m.words for m in self.story.mismatches if m.claimed == values[0]), "")
        self.text(between, words, size=10, bold=True, color=TEAL, align="ctr")



def _cm(size: float):
    from docx.shared import Cm

    return Cm(size)
