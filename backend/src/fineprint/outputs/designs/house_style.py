"""F. House Style: the cream, orange, logo and quote boxes of the Fine Print website. AREA 5."""
from __future__ import annotations

from fineprint.outputs.case import TYPE_WORDS, shorten, to_number
from fineprint.outputs.designs.common import AnnualReport
from fineprint.outputs.slide_kit import Deck
from fineprint.outputs.story import NO_LOAN, Story, place, short_name, signed, split_marked, year_change
from fineprint.outputs.widths import fit_size

CREAM, INK, ORANGE, LOGO, GREY = "F5F5EE", "16140F", "D9541E", "FF6A13", "6B6758"
LINE, RAISED, CARD, BAD, BAD_SOFT, MARKER = "DCDACB", "E6E5DA", "FBFBF7", "A3161B", "F8DCD8", "FFC79E"
SERIF = "Georgia"
TAGS = {**TYPE_WORDS, "contradiction": "Contradicted"}  # the words on the website


def quoted(quote: str, finding) -> list:
    """The quote with its telling words on orange, inside quotation marks."""
    before, middle, after = split_marked(quote, finding)
    return [f"“{before}", (middle, {"mark": MARKER}), f"{after}”"] if middle else [f"“{before}{after}”"]


def lead(story: Story) -> list:
    """The headline with its differences marked."""
    runs, rest = [], f"{story.headline()}."
    for m in story.mismatches:
        before, found, after = rest.partition(m.words)
        if found and m.change is not None:
            runs += [before, (found, {"mark": MARKER})]
            rest = after
    return [*runs, rest]


class SlideDeck(Deck):
    background = CREAM
    text_style = {"font": "Arial", "size": 12, "color": INK}
    high, grey = ORANGE, GREY
    left, right, table_top, table_bottom = 0.95, 12.38, 1.9, 6.7
    table_head = {"bold": True, "size": 11, "color": GREY}
    table_body = {"size": 14}
    table_lines = (INK, LINE)

    def card(self, x: float, y: float, w: float, h: float, fill: str = CARD):
        return self.round(x, y, w, h, 0.09, fill, LINE, 1)

    def logo(self, x: float, y: float, size: float) -> None:
        self.round(x, y, size, size, 0.2 * size, LOGO)
        self.rect(x + 0.18 * size, y + 0.24 * size, 0.52 * size, 0.07 * size, "FFFFFF")
        self.rect(x + 0.18 * size, y + 0.43 * size, 0.64 * size, 0.17 * size, INK)
        self.rect(x + 0.18 * size, y + 0.67 * size, 0.4 * size, 0.07 * size, "FFFFFF")

    def tag(self, x: float, y: float, words: str, right: bool = False) -> None:
        wide = self.width_of(words, 11) + 0.24
        x = x - wide if right else x
        self.round(x, y, wide, 0.28, 0.04, BAD_SOFT)
        self.text(x, y, wide, 0.28, words, size=11, color=BAD, align="ctr", anchor="ctr")

    def page(self, title, note="", kicker="", short="", size=28):
        self.start(title, 0.6, 0.98, 12.1, 0.6, size=fit_size(title, 12.0, 1, size, 16, SERIF), font=SERIF, line=0.98)
        self.logo(0.6, 0.42, 0.3)
        self.text(1.0, 0.42, 3.0, 0.3, "Fine Print", size=13, font=SERIF, anchor="ctr")
        mark = f"{self.sample_mark()}   " if self.case.is_sample else ""
        self.text(6.73, 0.42, 6.0, 0.3, [(mark, {"color": BAD}), str(len(self.file.slides))], size=10.5, color=GREY, align="r", anchor="ctr")
        self.place_title()
        if kicker:  # one of the slides with a table
            self.card(0.6, 1.75, 12.133, 5.1)
        self.note_box = self.small(0.6, 7.0, 12.1, note, 10.5)

    def cover(self):
        story, case = self.story, self.case
        name = shorten(case.borrower, 130)
        self.start(name, 0.6, 1.55, 6.2, 3.0, size=fit_size(name, 6.1, 4, 44, 22, SERIF, track=-0.6), font=SERIF, track=-0.6, line=0.98)
        self.logo(0.6, 0.5, 0.42)
        self.text(1.15, 0.5, 3.0, 0.42, "Fine Print", size=18, font=SERIF, anchor="ctr")
        if case.is_sample:
            self.text(7.73, 0.5, 5.0, 0.42, self.sample_mark(), size=11, color=BAD, align="r", anchor="ctr")
        self.place_title()
        self.text(0.6, 4.35, 5.7, 1.1, lead(story), size=18, line=1.18)
        for n, file in enumerate(case.files[:3]):
            x, kind = 0.6 + 1.98 * n, file.name.rpartition(".")[2].upper()[:4]
            self.shape("page", x, 5.95, 0.34, 0.42, CARD, INK, 1.25)
            self.text(x, 6.13, 0.34, 0.17, kind, size=6.5, bold=True, color=ORANGE, align="ctr", anchor="ctr")
            pages = f"{file.pages} page{'' if file.pages == 1 else 's'}" if file.pages else "not read"
            named = short_name(file.name, 26)
            self.text(x + 0.45, 5.93, 1.5, 0.5, [(named, {"size": fit_size(named, 1.45, 1, 10.5, 7)})], [(pages, {"size": 10, "color": GREY})], line=1.02)
        more = f", and {len(case.files) - 3} more files" if len(case.files) > 3 else ""
        self.text(0.6, 6.75, 6.4, 0.3, f"Credit due diligence, {story.date}{more}", color=GREY)
        self.small(0.6, 7.05, 6.4, self.no_decision(), 9)
        self.first_card()

    def first_card(self):
        """The most serious finding, as the website shows it."""
        story, flags = self.story, self.case.most_serious(1)
        self.card(7.15, 1.35, 5.583, 5.7)
        if not flags:
            self.text(7.5, 1.6, 4.9, 0.4, "Findings", size=19, font=SERIF)
            self.text(7.5, 2.2, 4.88, 1.2, "No issue was confirmed. This does not mean that the borrower is safe.", size=17, line=1.12)
        for number, finding in flags:
            self.text(7.5, 1.6, 4.9, 0.4, f"Finding {number} of {story.total}", size=19, font=SERIF)
            self.tag(7.5, 2.12, TAGS[finding.type])
            words = shorten(story.flags(1)[0][2], 190)
            self.text(7.5, 2.55, 4.883, 0.8, words, size=fit_size(words, 4.88, 2, 17, 11), line=1.12)
            one = finding.citations[0] if finding.citations else None
            other = next((p.other for p in story.pairs if p.number == number), None)
            other = other or next((c for c in finding.citations[1:]), None)
            for y, cited, is_first in ((3.5, one, True), (4.54, other, False)):
                if cited is None:
                    continue
                self.round(7.5, y, 4.883, 0.92, 0.09, CREAM, LINE, 1)
                quote = shorten(cited.quote, 130)
                size = fit_size(f"“{quote}”", 4.5, 1, 17, 11)
                size = size if self.width_of(quote, size) < 4.4 else fit_size(f"“{quote}”", 4.5, 2, 11, 8)
                self.text(7.7, y + (0.14 if size > 11 else 0.1), 4.583, 0.35, quoted(quote, finding), size=size)
                name, color = self.role(cited, is_first, finding.type == "contradiction", long=True)
                self.text(7.7, y + 0.55, 4.583, 0.28, [(name, {"bold": True, "color": color}), place(cited, 46)], size=11, color=GREY)
        self.line(7.5, 5.75, 12.383, 5.75, LINE, 1)
        for n, (number, kind, words) in enumerate(story.tallies()):
            x = 7.5 + 1.32 * n
            color = {"high": ORANGE, "skipped": GREY}.get(kind, INK)
            self.text(x, 5.85, 1.3, 0.6, number, size=34 if len(number) < 4 else 24, font=SERIF, color=color, line=0.95)
            self.text(x, 6.48, 1.3, 0.3, "not checked" if kind == "skipped" else kind, color=GREY)

    def role(self, cited, is_first: bool, disagree: bool, long: bool = False) -> tuple[str, str]:
        """The words before the name of a file, and their colour."""
        if is_first or not disagree:
            return ("The borrower. " if self.story.speaker(cited) == "application" else "One document. " if disagree else ""), GREY
        first_is_borrower = any(self.story.speaker(p.one) == "application" for p in self.story.pairs if p.other is cited)
        return ("Disagrees with the borrower. " if long and first_is_borrower else "Disagrees. "), BAD

    def figures(self):
        story, top = self.story, self.story.bar_top()
        total = len(story.mismatches)
        rest = f" Showing 2 of {total}, the rest are in the table of key figures." if total > 2 else ""
        note = f"{story.unit + '. ' if story.unit else ''}Bars share one scale. Accounts: {short_name(story.mismatches[0].actual_at.source_id, 50)}.{rest}"
        self.page(story.headline(short=True), note, size=25)
        for n, m in enumerate(story.mismatches[:2]):
            x = 0.6 + 6.2165 * n
            self.card(x, 1.8, 5.9165, 3.35)
            self.text(x + 0.35, 2.0, 3.6, 0.4, m.label, size=19, font=SERIF)
            self.tag(x + 5.5665, 2.06, m.words, right=True)
            for y, which, value, cited, color in ((2.62, "claimed", m.claimed, m.claimed_at, ORANGE), (3.82, "actual", m.actual, m.actual_at, INK)):
                self.text(x + 0.35, y, 2.6, 0.65, value, size=fit_size(value, 2.5, 1, 38, 16, SERIF), font=SERIF, color=color, line=0.95)
                named = place(cited, 40)
                self.text(x + 2.9165, y + 0.32, 2.65, 0.3, named, size=fit_size(named, 2.2, 1, 10.5, 8), color=GREY, align="r")
                share = m.share(which, top)
                if share is not None:
                    self.rect(x + 0.35, y + 0.7, 5.2165, 0.2, RAISED)
                    self.rect(x + 0.35, y + 0.7, max(0.02, 5.2165 * share), 0.2, color)
        others = story.other_figures()
        if not others:
            return
        self.card(0.6, 5.4, 12.133, 1.45, CREAM)
        for n, figure in enumerate(others):
            x, change = 0.95 + 3.0 * n, year_change(figure)
            if n:
                self.line(x - 0.25, 5.6, x - 0.25, 6.65, LINE, 1)
            color = BAD if change is not None and change <= -0.5 else GREY
            moved = [(f"  {signed(change)}", {"size": 13, "color": color})] if change is not None else []
            self.text(x, 5.55, 2.7, 0.3, figure.label, color=GREY)
            size = fit_size(figure.current, 1.8, 1, 24, 12, SERIF)
            self.text(x, 5.83, 2.7, 0.5, [(figure.current, {"size": size, "font": SERIF}), *moved])
            self.text(x, 6.4, 2.7, 0.3, f"{figure.prior} the year before" if figure.prior else "the year before was not read", size=11, color=GREY)

    def evidence(self):
        shown = self.story.pairs[:4]
        self.page(self.story.contradictions_title(), self.evidence_note(shown=len(shown)))
        for n, pair in enumerate(shown):
            y = 1.72 + 1.3 * n
            title = shorten(pair.finding.title, 90)
            self.text(0.6, y + 0.05, 2.75, 1.1, [(f"{pair.number}  ", {"color": ORANGE}), title],
                      size=fit_size(f"{pair.number}  {title}", 2.7, 4, 15.5, 11, SERIF), font=SERIF, line=1.03)
            quotes = [shorten(c.quote, 170) for c in (pair.one, pair.other)]
            size = 16 if all(self.width_of(f"“{q}”", 16) < 4.1 for q in quotes) else min(fit_size(f"“{q}”", 4.05, 3, 12.5, 9.5) for q in quotes)
            for x, quote, cited, is_first in ((3.55, quotes[0], pair.one, True), (8.25, quotes[1], pair.other, False)):
                self.card(x, y, 4.5, 1.18)
                name, color = self.role(cited, is_first, True)
                self.text(x + 0.2, y + 0.11, 4.15, 0.95, quoted(quote, pair.finding),
                          [(name, {"bold": True, "size": 10.5, "color": color}), (place(cited, 46), {"size": 10.5, "color": GREY})],
                          size=size, line=1.05, after=3, anchor="ctr")

    def warnings(self):
        story, shown = self.story, self.story.shown_gauges()
        if not shown:
            return self.plain_warnings()
        total = len(story.calculated)
        some = f"Showing {len(shown)} of {total}. " if total > len(shown) else ""
        self.page(story.warnings_title(), f"{some}How far each ratio is past its limit. {self.limits_note}")
        self.card(0.6, 1.75, 12.133, 5.1)
        zero = 7.85
        self.text(zero - 1, 1.88, 2.0, 0.25, "Limit", size=11, bold=True, align="ctr")
        for n, g in enumerate(shown):
            y = 2.15 + 0.66 * n
            color = ORANGE if g.severity == "high" else INK
            self.text(0.95, y + 0.1, 4.2, 0.5, [(shorten(g.title, 44), {"size": 15, "font": SERIF})],
                      [(f"{g.result}, flagged {g.limit}", {"size": 10.5, "color": GREY})], line=1.0)
            wide = max(0.02, abs(g.past) * 2.3)
            start = zero - wide if g.past < 0 else zero
            self.rect(start, y + 0.18, wide, 0.3, color)
            x, align = (start - 1.1, "r") if g.past < 0 else (zero + wide + 0.1, "l")
            self.text(x, y + 0.18, 1.0, 0.3, signed(g.past), size=13, bold=True, color=color, align=align, anchor="ctr")
            if n < len(shown) - 1:
                self.line(0.95, y + 0.66, 12.383, y + 0.66, LINE)
        self.line(zero, 2.15, zero, 2.13 + 0.66 * len(shown), INK, 1.25)


class PageMemo(AnnualReport):
    text_style = {"font": "Arial", "size": 10, "color": INK}
    high, grey = ORANGE, GREY
    subheading_style = {"size": 12.5, "font": SERIF}
    table_lines = (INK, LINE)
    footer_line = LINE

    accent, body, light, middle = ORANGE, "3B382F", SERIF, "D79A2B"
    heading, group_style = {"track": -0.2}, {"size": 13}
    section_size, shade, rule = 22.0, CREAM, LINE
    chart, colors, track = "middle", (ORANGE, INK), RAISED
    result_look = {"fill": CREAM}

    def card(self, **more) -> dict:
        line = (LINE, 6)
        return {"top": line, "left": line, "bottom": line, "right": line, "fill": CREAM, **more}

    def tag(self, finding) -> tuple[str, dict]:
        return f" {TAGS[finding.type]} ", {"size": 8.5, "color": BAD, "mark": BAD_SOFT}

    def first_page(self):
        from docx.shared import Cm

        story, case, doc = self.story, self.case, self.doc
        looks = [{"valign": "center"}] * 3
        logo, name, date = self.row(self.grid(doc, [1.1, 8.3, 8.0]), *looks)
        self.text(logo, "").add_run().add_picture(logo_picture(), width=Cm(0.75))
        self.text(name, " Fine Print", size=13, font=SERIF)
        sample = (" SAMPLE ", {"color": BAD, "mark": BAD_SOFT}) if case.is_sample else ""
        self.text(date, f"Credit memo, {story.date}   ", sample, size=9, color=GREY, align="r")

        borrower = shorten(case.borrower, 130)
        self.text(doc, borrower, size=fit_size(borrower, 6.75, 3, 28, 16, SERIF, track=-0.3), font=SERIF, track=-0.3, before=17, after=6, line=0.98)
        asks = f" The borrower asks for “{story.loan_in_sentence()}” ({story.loan_places()})." if story.loan() else f" {NO_LOAN}"
        self.text(doc, *lead(story), asks, size=11.5, after=11, line=1.18)

        looks = [self.card(pad=(0.22, 0.35, 0.22, 0)) for _ in range(4)]
        for cell, (number, kind, words) in zip(self.row(self.grid(doc, [4.35] * 4), *looks), story.tallies()):
            self.text(cell, number, size=25, font=SERIF, color={"high": ORANGE, "skipped": GREY}.get(kind, INK), line=0.95)
            self.text(cell, words, size=8.5, color=GREY)
        self.gap(doc, 12)

        left, _, right = self.row(self.grid(doc, [10.4, 0.5, 6.5]), {}, {}, self.card(pad=(0.3, 0.35, 0.3, 0.35)), split=True)
        self.text(left, "Read these first", size=15, font=SERIF, after=5)
        for position, (n, finding, words) in enumerate(self.flags()):
            line = {"over": LINE, "before": 5} if position else {}
            self.text(left, (f"{n}  ", {"size": 12, "font": SERIF, "color": ORANGE, "bold": False}), shorten(finding.title, 120), size=10.5, bold=True, **line)
            self.text(left, self.tag(finding), f"  {words}", color=GREY, after=4, line=1.15)
        if more := self.more_flags():
            self.small(left, more, before=2)
        self.side(right)
        self.text(doc, f"Not covered: {' '.join(story.open_points())}", size=9, color=GREY, before=9)

    def side(self, into):
        story, top = self.story, self.story.bar_top()
        if story.mismatches:
            self.text(into, "Claimed and filed", size=13, font=SERIF, after=1)
            self.small(into, story.unit or "As printed", after=3)
            for m in story.mismatches:
                self.text(into, m.label, size=9, bold=True, before=5, after=2, keep=True)
                for which, value, color in (("claimed", m.claimed, ORANGE), ("actual", m.actual, INK)):
                    size = fit_size(value, 0.62, 1, 11, 4.5, SERIF)
                    self.value_bar(into, m.share(which, top), value, (4.1, 1.7), 4.0, 0.34, 0.5, color, RAISED, size=size, font=SERIF)
            self.small(into, ("■ ", {"color": ORANGE}), "Application  ", ("■ ", {"color": INK}), "Accounts", before=3, after=9)
        self.text(into, "Key figures", size=13, font=SERIF, after=3, keep=True)
        if self.case.key_figures:
            self.figures_table(into, 5.8, (2.15, 1.2, 1.25, 1.2), size=7.5)
        self.small(into, self.figures_note(unit=not story.mismatches), size=7, before=4)

    def finding(self, into, width, number, finding, quotes, notes, is_first):
        self.group(finding.severity, is_first)
        table = self.grid(into, [8.55, 0.3, 8.55])
        (cell,) = self.row(table, {"pad": (0.05, 0, 0.12, 0)}, span=3)
        self.text(cell, (f"{number}  ", {"color": ORANGE}), finding.title, size=13, font=SERIF, keep=True)
        self.text(cell, self.tag(finding), f"  {finding.explanation}", line=1.15, before=2, keep=bool(quotes))
        figures = [split_marked(c.quote, finding)[1] for c in quotes] if self.is_figure(finding, quotes) else []
        top = max((abs(to_number(v) or 0) for v in figures), default=0) or 1
        disagree = finding.type == "contradiction"
        for n, (one, other) in enumerate(self.in_twos(quotes)):
            if n:
                self.gap(self.row(table)[0], 4)
            look = self.card(pad=(0.18, 0.25, 0.18, 0.25))
            left, _, right = self.row(table, look, {}, look if other else {})
            for cell, cited, is_other in ((left, one, False), (right, other, True)):
                if cited is None:
                    continue
                if figures:
                    value, color = figures[int(is_other)], INK if is_other else ORANGE
                    self.text(cell, value, size=22, font=SERIF, color=color, line=0.95, after=3)
                    self.bar(cell, abs(to_number(value) or 0) / top, 7.9, 0.24, color, RAISED)
                    self.gap(cell, 4)
                self.text(cell, *quoted(cited.quote, finding), size=10, after=2, line=1.1)
                role = ("Disagrees. ", {"bold": True, "color": BAD}) if disagree and is_other and n == 0 else ("One document. ", {"bold": True}) if disagree and n == 0 else ""
                self.small(cell, role, place(cited), keep=bool(notes))
        if notes:
            (cell,) = self.row(table, {"pad": (0.12, 0, 0, 0)}, span=3)
            self.small(cell, notes)
        self.gap(into, 9)

    def head(self, header):
        """The logo and the name, as at the top of the website."""
        from docx.shared import Cm

        self.gap(header, 22)
        center = {"valign": "center", "pad": (0, 0, 0.18, 0), "bottom": (LINE, 6)}
        logo, words = self.row(self.grid(header, [0.8, self.width - 0.8]), center, center)
        self.text(logo, "").add_run().add_picture(logo_picture(), width=Cm(0.55))
        self.head_line(words, {"font": SERIF, "size": 10, "color": INK}, {"color": GREY}, self.width - 0.8, date=False)



def logo_picture():
    """The logo of the website (frontend/src/app/icon.svg) as a picture for Word."""
    from io import BytesIO

    from PIL import Image, ImageDraw

    size = 8  # pixels for each unit of the drawing, which is 32 units wide
    picture = Image.new("RGBA", (32 * size, 32 * size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(picture)
    draw.rounded_rectangle((0, 0, 32 * size - 1, 32 * size - 1), 6 * size, fill=f"#{LOGO}")
    for left, top, right, bottom, corner, color in (
        (6.75, 7.75, 25.25, 10.25, 1.25, "FFFFFF"), (6, 13, 26, 19, 1, INK), (6.75, 21.75, 19.25, 24.25, 1.25, "FFFFFF"),
    ):
        draw.rounded_rectangle([v * size for v in (left, top, right, bottom)], corner * size, fill=f"#{color}")
    file = BytesIO()
    picture.save(file, format="PNG")
    file.seek(0)
    return file
