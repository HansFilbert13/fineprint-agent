"""E. Front Page: newspaper boxes, heavy black type, all warning signs on one slide. AREA 5."""
from __future__ import annotations

from fineprint.outputs.case import shorten, split_result
from fineprint.outputs.designs.common import AnnualReport
from fineprint.outputs.slide_kit import Deck
from fineprint.outputs.story import NO_LOAN, count_word, place, signed, split_marked
from fineprint.outputs.widths import fit_size

BLACK, PAPER, RED, WHITE, GREY = "101010", "ECEAE3", "D9261C", "FFFFFF", "57554F"
PALE_GREY, BRIGHT_RED = "BDBAB0", "FF5A4A"
HEAVY, SERIF, TYPED = "Arial Black", "Georgia", "Courier New"
PLAIN = "Consolas"  # typed letters that stay dark at a small size on paper
LEFT, WIDE, HALF = 0.45, 12.433, 6.2165
EDGE = 2.75  # points
ROWS = 20  # warning signs that fit on one slide


class SlideDeck(Deck):
    background = PAPER
    text_style = {"font": SERIF, "size": 12, "color": BLACK}
    high, grey = RED, GREY
    left, right, table_top, table_bottom = 0.73, 12.6, 1.62, 6.5
    table_head = {"bold": True, "size": 11, "color": GREY, "font": TYPED}
    table_body = {"size": 14}
    table_lines = (BLACK, BLACK)

    def box(self, x: float, y: float, w: float, h: float, fill: str = ""):
        return self.rect(x, y, w, h, fill, BLACK, EDGE)

    def page(self, title, note="", kicker="", short=""):
        title = (short or title).upper()
        size = fit_size(title, 9.7, 1, 30, 16, HEAVY, True, -0.5)
        self.start(title, 0.73, 0.45, 9.9, 1.05, size=size, font=HEAVY, color=PAPER, track=-0.5, line=0.86, anchor="ctr")
        self.box(LEFT, 0.45, WIDE, 1.05, BLACK)
        self.place_title()
        number = f"page {len(self.file.slides)}"
        self.text(9.98, 0.45, 2.65, 1.05, *(["SAMPLE", "prepared answers"] if self.case.is_sample else []), number,
                  size=11, font=TYPED, color=PAPER, align="r", anchor="ctr", line=1.0)
        if kicker:  # one of the slides with a table
            self.box(LEFT, 1.5, WIDE, 5.13)
            self.note_strip(note)

    def note_strip(self, words: str, y: float = 6.63, h: float = 0.42):
        self.box(LEFT, y, WIDE, h)
        size = fit_size(words, 11.8, 1 if h < 0.6 else 2, 11, 7.5, TYPED)
        self.note_box = self.text(0.73, y, 11.8, h, words, size=size, font=TYPED, anchor="ctr")

    def cover(self):
        story, case = self.story, self.case
        self.start("CREDIT DUE DILIGENCE", 0.73, 0.45, 11.8, 1.5, size=50, font=HEAVY, color=PAPER, track=-1.5, anchor="ctr")
        self.box(LEFT, 0.45, WIDE, 1.5, BLACK)
        self.place_title()
        self.box(LEFT, 1.95, WIDE, 0.42)
        self.text(0.73, 1.95, 6.0, 0.42, story.date, bold=True, font=TYPED, anchor="ctr")
        self.text(6.58, 1.95, 6.05, 0.42, self.sample_mark() or f"Review {shorten(case.run_id, 40)}", bold=True, font=TYPED,
                  color=RED if case.is_sample else BLACK, align="r", anchor="ctr")
        self.box(LEFT, 2.37, 5.7, 4.68)
        name = shorten(case.borrower, 130)
        self.text(0.73, 2.62, 5.2, 2.6, name, size=fit_size(name, 5.1, 4, 33, 16, HEAVY, True, -0.8), font=HEAVY, track=-0.8, line=0.88)
        self.line(0.73, 5.39, 5.85, 5.39, BLACK, 1)
        wants = [("Wants ", {"bold": True}), f"{shorten(self.wants(), 150)}."] if story.loan() else NO_LOAN
        words = f"Wants {shorten(self.wants(), 150)}." if story.loan() else NO_LOAN
        self.text(0.73, 5.52, 5.1, 1.0, wants, size=fit_size(words, 5.0, 3, 17, 12, SERIF), line=1.03)
        self.text(0.73, 6.72, 5.3, 0.25, "AI-assisted. Does not recommend whether to lend.", size=8.5, font=TYPED, color=GREY)

        self.box(6.15, 2.37, 3.05, 4.68, RED)
        number, of, are = story.score()
        size = {1: 205, 2: 130}.get(len(number), 88)
        self.text(6.2, 2.39 + (205 - size) / 72 * 0.45, 3.0, 3.0, number, size=size, font=HEAVY, color=WHITE, align="ctr", line=0.8)
        self.text(6.4, 5.57, 2.7, 1.0, f"{of} {are}", size=20, font=HEAVY, color=WHITE, track=-0.3, line=0.92)

        self.box(9.2, 2.37, 3.683, 3.68)
        flags = case.most_serious(6)
        head = f"THE {count_word(len(flags)).upper()} TO READ FIRST" if len(flags) > 1 else "READ THIS FIRST"
        self.text(9.4, 2.53, 3.3, 0.3, head, size=11, bold=True, font=TYPED, color=RED)
        for row, (n, finding) in enumerate(flags):
            title = shorten(finding.title, 74)
            size = fit_size(title, 2.95, 1, 11.5, 10.5, SERIF)
            y = 2.87 + 0.44 * row
            self.text(9.4, y + 0.02, 0.4, 0.4, str(n), size=12 if n < 100 else 9, bold=True, font=TYPED)
            self.text(9.75, y, 3.03, 0.4, title, size=size, line=1.0 if self.width_of(title, size) < 2.95 else 0.9)
        if not flags:
            self.text(9.4, 2.87, 3.3, 1.0, "No issue was confirmed. This does not mean that the borrower is safe.", size=11.5)
        self.hatched(9.2, 6.05, 3.683, 1.0)

    def wants(self) -> str:
        """'a term loan of ...', or the printed words in quotation marks if they are not a phrase."""
        words = self.story.loan_in_sentence()
        return words if words != self.story.loan() else f"“{words}”"

    def hatched(self, x: float, y: float, w: float, h: float) -> None:
        """An empty box of the page, filled with a pattern."""
        from pptx.dml.color import RGBColor
        from pptx.enum.dml import MSO_PATTERN

        fill = self.box(x, y, w, h).fill
        fill.patterned()
        fill.pattern = MSO_PATTERN.PERCENT_25
        fill.fore_color.rgb, fill.back_color.rgb = RGBColor.from_string(BLACK), RGBColor.from_string(PAPER)

    def figures(self):
        shown = self.story.mismatches[:2]
        self.page("The figures do not match" if len(shown) > 1 else "This figure does not match")
        wide = WIDE / len(shown)
        for n, m in enumerate(shown):
            x = LEFT + wide * n
            self.box(x, 1.5, wide, 0.62)
            self.text(x + 0.28, 1.5, 4.0, 0.62, m.label, size=fit_size(m.label, 3.4, 1, 19, 12, HEAVY, True), font=HEAVY, anchor="ctr")
            self.text(x + wide - 2.6, 1.5, 2.35, 0.62, m.words, size=15, bold=True, font=TYPED, color=RED, align="r", anchor="ctr")
            for y, fill, words, faint, value, color in (
                (2.12, WHITE, "The application says", GREY, m.claimed, RED),
                (4.17, BLACK, "The audited accounts say", PALE_GREY, m.actual, PAPER),
            ):
                self.box(x, y, wide, 2.05, fill)
                self.text(x + 0.28, y + 0.14, 5.0, 0.3, words, size=13, italic=True, color=faint)
                size = fit_size(value, wide - 0.75, 1, 78, 24, HEAVY, True, -3)
                self.text(x + 0.24, y + 0.2 + (78 - size) / 72 * 0.6, wide - 0.32, 1.7, value, size=size, font=HEAVY, color=color, track=-3, line=1.0)
        self.note_strip(self.figures_note(), 6.22, 0.83)

    def evidence(self):
        shown, total = self.story.pairs[:4], len(self.story.pairs)
        self.page(f"{total} contradiction{'' if total == 1 else 's'}")
        for n, pair in enumerate(shown):
            x, y = LEFT + HALF * (n % 2), 1.5 + 2.563 * (n // 2)
            self.box(x, y, HALF, 2.563, WHITE if n in (0, 3) else "")
            self.box(x, y, 0.75, 0.62, RED if n == 0 else BLACK)
            self.text(x, y, 0.75, 0.62, str(pair.number), size=21 if pair.number < 100 else 14, font=HEAVY, color=WHITE, align="ctr", anchor="ctr")
            title = shorten(pair.finding.title, 90)
            size = fit_size(title, 5.0, 2, 15, 11, HEAVY, True, -0.3)
            self.text(x + 0.92, y + 0.02, 5.12, 0.6, title, size=size, font=HEAVY, track=-0.3, line=0.9, anchor="ctr")
            quotes = [f"“{shorten(c.quote, 165)}”" for c in (pair.one, pair.other)]
            size = 19 if all(fit_size(q, 2.7, 2, 19, 13, SERIF) == 19 for q in quotes) else min(fit_size(q, 2.7, 5, 13.5, 9.5, SERIF) for q in quotes)
            for left, quote, cited, color in ((x + 0.22, quotes[0], pair.one, RED), (x + 3.2283, quotes[1], pair.other, BLACK)):
                self.text(left, y + 0.8, 2.7883, 1.6, [(quote, {"size": size, "color": color})],
                          [(place(cited, 42), {"size": 9.5, "font": TYPED, "color": GREY})], line=1.02, after=4)
            self.line(x + 3.1083, y + 0.8, x + 3.1083, y + 2.3633, BLACK, 1)
        self.note_strip(self.evidence_note(shown=len(shown)))

    def warnings(self):
        found = self.story.calculated
        total = len(found)
        self.page(f"{total} warning sign{'' if total == 1 else 's'}")
        self.box(LEFT, 1.5, 8.6, 5.55)
        self.box(9.05, 1.5, 3.833, 5.55, BLACK)
        for x, head in ((1.2, "Ratio"), (5.95, "Result"), (7.45, "Flagged")):
            self.text(x, 1.62, 1.5, 0.25, head, size=11, bold=True, font=TYPED, color=GREY)
        shown = found[:ROWS]
        step = min(0.42, 4.99 / len(shown))
        for row, (n, finding) in enumerate(shown):
            y, result = 1.9 + step * row, split_result(finding.explanation)
            high = finding.severity == "high"
            self.line(0.65, y, 8.85, y, BLACK, 0.5)
            if high:
                self.rect(0.51, y + 0.02, 8.48, step - 0.03, RED)
            color = WHITE if high else BLACK
            title = finding.title.replace("Significant year-on-year change", "Yearly change")
            cells = [(0.67, 0.5, str(n), True), (1.2, 4.7, shorten(title, 44), high)]
            if result:
                cells += [(5.95, 1.48, result.result.partition(" (")[0], True), (7.45, 1.45, result.limit, False)]
            for x, wide, words, bold in cells:
                self.text(x, y, wide, step, words, size=fit_size(words, wide, 1, 12, 7, TYPED), bold=bold, font=TYPED, color=color, anchor="ctr")
        self.far_past(len(shown), total)

    def far_past(self, shown: int, total: int) -> None:
        """The black column: the two ratios that are furthest past their limits, shortfalls first."""
        furthest = sorted(self.story.gauges, key=lambda g: (g.past > 0, -abs(g.past)))[:2]
        if furthest:
            self.text(9.3, 1.7, 3.4, 0.6, "Past the limit by", size=13, italic=True, color=PALE_GREY)
        for n, g in enumerate(furthest):
            y = 2.12 + 2.15 * n
            self.text(9.27, y, 3.6, 1.1, signed(g.past), size=56, font=HEAVY, color=PAPER if n else BRIGHT_RED, track=-2, line=0.95)
            self.text(9.3, y + 1.05, 3.3, 0.7, shorten(g.title, 50), size=17, color=PAPER, line=0.98)
        words = f"Showing {shown} of {total}. {self.limits_note}" if total > shown else self.limits_note
        self.text(9.3, 6.35, 3.4, 0.6, words, size=9, font=TYPED, color=PALE_GREY)


class PageMemo(AnnualReport):
    text_style = {"font": SERIF, "size": 10, "color": BLACK}
    margins = (1.5, 1.5, 1.4, 1.5)
    width = 18.0
    high, grey = RED, "4A4842"
    small_style = {"size": 7.5, "font": PLAIN}
    subheading_style = {"size": 11, "font": HEAVY}
    table_style = {"size": 9, "font": PLAIN}
    table_lines, table_line_width = (BLACK, BLACK), 12
    names = {
        "What does not match, or was left out": "What does not match",
        "Appendix: figures behind the warning signs": "Behind the warning signs",
    }
    unit_first = False  # the boxes touch the title
    thick = (BLACK, 18)

    accent, body, light, middle = RED, "2E2D2A", HEAVY, BLACK
    group_style = {"size": 12, "font": HEAVY}
    shade, rule = PAPER, BLACK
    chart, colors, bar_height = "bars", (RED, BLACK), 0.26
    result_look = {"fill": PAPER}

    def edges(self, *sides: str) -> dict:
        return {side: self.thick for side in sides}

    def section(self, title, new_page=False):
        if new_page:
            self.new_page()
        else:
            self.gap(self.doc, 12)
        (cell,) = self.row(self.grid(self.doc, [18.0]), {**self.edges("top", "left", "bottom", "right"), "fill": BLACK, "pad": (0.15, 0.4, 0.2, 0.4)})
        words = self.names.get(title, title).replace(" in the accounts", "").upper()
        line = self.text(cell, words, size=fit_size(words, 6.7, 1, 22, 12, HEAVY, True), font=HEAVY, color=WHITE, track=-0.5, keep=True)
        line.style = self.doc.styles["Heading 1"]  # for the head of the page
        if title != "What does not match, or was left out":  # the boxes of the findings touch the title
            self.gap(self.doc, 7 if title in ("What was checked", "How this memo was made") else 1)
        return self.doc, self.width

    def first_page(self):
        story, case, doc = self.story, self.case, self.doc
        (cell,) = self.row(self.grid(doc, [18.0]), {**self.edges("top", "left", "bottom", "right"), "fill": BLACK, "pad": (0.25, 0.4, 0.35, 0.4)})
        self.text(cell, "CREDIT DUE DILIGENCE", size=31, font=HEAVY, color=WHITE, track=-1, line=0.95)
        left, right = self.row(
            self.grid(doc, [9.0, 9.0]), {**self.edges("left", "bottom"), "fill": PAPER, "pad": (0.1, 0.4, 0.1, 0)},
            {**self.edges("bottom", "right"), "fill": PAPER, "pad": (0.1, 0, 0.1, 0.4)},
        )
        self.text(left, story.date, size=9, bold=True, font=PLAIN)
        self.text(right, "SAMPLE" if case.is_sample else "Confidential", size=9, bold=True, font=PLAIN, color=RED, align="r")

        left, right = self.row(
            self.grid(doc, [12.4, 5.6]), {**self.edges("left", "bottom", "right"), "pad": (0.3, 0.4, 0.3, 0.4)},
            {**self.edges("bottom", "right"), "fill": RED, "pad": (0, 0.4, 0.3, 0.3), "valign": "bottom"}, height=5.6,
        )
        name = shorten(case.borrower, 130)
        self.text(left, name, size=fit_size(name, 4.5, 3, 23, 13, HEAVY, True, -0.6), font=HEAVY, track=-0.6, after=9, line=0.88)
        if story.loan():
            words = story.loan_in_sentence()
            words = f"{words}." if words != story.loan() else f"“{words}”."
            self.text(left, ("Wants ", {"bold": True}), words, size=12.5, line=1.05)
            self.small(left, story.loan_places(), before=3)
        else:
            self.text(left, NO_LOAN, size=11, line=1.05)
        number, of, are = story.score()
        self.text(right, number, size={1: 96, 2: 78}.get(len(number), 54), font=HEAVY, color=WHITE, line=0.8)
        self.text(right, f"{of} {are}", size=11, font=HEAVY, color=WHITE, line=0.92)

        if shown := story.mismatches[:3]:
            wide, looks = 9.0 / len(shown), []
            for _ in shown:
                look = {**self.edges("left", "bottom", "right"), "pad": (0.15, 0.35, 0.2, 0)}
                looks += [look, {**look, "fill": BLACK}]
            cells = self.row(self.grid(doc, [wide] * len(looks)), *looks)
            for n, m in enumerate(shown):
                for cell, label, name, faint, value, color in (
                    (cells[2 * n], m.label, "Application", GREY, m.claimed, RED), (cells[2 * n + 1], " ", "Accounts", PALE_GREY, m.actual, WHITE),
                ):
                    self.text(cell, label, size=9.5 if wide > 4 else 8, font=HEAVY)
                    self.text(cell, name, size=9, italic=True, color=faint)
                    size = fit_size(value, wide / 2.54 - 0.2, 1, 20, 8, HEAVY, True, -0.8)
                    self.text(cell, value, size=size, font=HEAVY, color=color, track=-0.8, line=0.95)

        left, right = self.row(
            self.grid(doc, [10.6, 7.4]), {**self.edges("left", "bottom", "right"), "pad": (0.3, 0.4, 0.3, 0.4)},
            {**self.edges("bottom", "right"), "fill": PAPER, "pad": (0.3, 0.35, 0.3, 0.35)}, split=True,
        )
        self.text(left, "READ THESE FIRST", size=13, font=HEAVY, after=5)
        for position, (n, finding, words) in enumerate(self.flags()):
            line = {"over": BLACK, "line_width": 4, "before": 5} if position else {}
            self.text(left, (f"{n}  ", {"font": HEAVY, "color": RED, "bold": False}), shorten(finding.title, 120), size=11, bold=True, **line)
            self.text(left, words, after=3, line=1.05)
        if more := self.more_flags():
            self.small(left, more, before=3)
        self.text(right, "THE FIGURES", size=13, font=HEAVY)
        self.small(right, story.unit or "As printed", size=8.5, after=4)
        if case.key_figures:
            self.figures_table(right, 6.7, (2.95, 1.2, 1.3, 1.25), size=7, rule="A9A69C")
        self.small(right, self.figures_note(), size=6.5, before=4)
        self.text(right, "NOT COVERED", size=13, font=HEAVY, before=12, after=2, keep=True)
        for note in story.open_points():
            self.text(right, note, line=1.05)

    def finding(self, into, width, number, finding, quotes, notes, is_first):
        if is_first:
            self.boxes = self.grid(into, [1.4, 8.3, 8.3])
        table, rows = self.boxes, self.in_twos(quotes)
        last = self.edges("bottom")
        left, title = self.span_right(
            {**self.edges("left"), "fill": RED if finding.severity == "high" else BLACK, "pad": (0.05, 0, 0.1, 0), **({} if rows or notes else last)},
            {**self.edges("right"), "pad": (0.1, 0.35, 0.1, 0.3), **({} if rows or notes else last)},
        )
        self.text(left, str(number), size=15 if number < 100 else 11, font=HEAVY, color=WHITE, align="ctr", keep=True)
        self.text(title, finding.title, size=12, font=HEAVY, track=-0.2, keep=True)
        self.text(title, finding.explanation, keep=bool(rows))
        disagree = finding.type == "contradiction"
        figures = [split_marked(c.quote, finding)[1] for c in quotes] if self.is_figure(finding, quotes) else []
        for n, pair in enumerate(rows):
            end = {} if notes or n < len(rows) - 1 else last
            middle = {"left": (BLACK, 6)} if pair[1] else {}
            black = {"fill": BLACK} if figures else {}
            cells = self.row(table, {**self.edges("left"), **end}, {**end, "pad": (0.12, 0.35, 0.25, 0.3)},
                             {**self.edges("right"), **middle, **end, **black, "pad": (0.12, 0.35, 0.25, 0.3)})
            for m, (cell, cited) in enumerate(zip(cells[1:], pair)):
                if cited:
                    first = RED if disagree and n == m == 0 else BLACK
                    if figures:
                        first = WHITE if m else RED
                        self.text(cell, figures[m], size=26, font=HEAVY, color=first, track=-1, line=0.9)
                    self.text(cell, f"“{cited.quote}”", color=first, after=2, line=1.05)
                    self.source(cell, cited, keep=bool(notes), **({"color": PALE_GREY} if figures and m else {}))
        if notes:
            _, cell = self.span_right({**self.edges("left"), **last}, {**self.edges("right"), **last, "pad": (0, 0.35, 0.2, 0.3)})
            self.small(cell, notes)

    def span_right(self, first: dict, rest: dict) -> list:
        """A row of the boxes table: a narrow cell, then one that covers the other two columns."""
        cells = self.row(self.boxes, first, rest, rest)
        for cell in cells[1:]:
            self.text(cell, "")
        whole = cells[1].merge(cells[2])
        for paragraph in list(whole.paragraphs):
            whole._tc.remove(paragraph._p)
        return [cells[0], whole]

    def signs_chart(self, into, width):
        """The two worst ratios as headlines, as on the slide, and then the bars."""
        shown = self.ranked()[:3]
        if len(shown) > 1:
            each = width / len(shown)
            looks = [{"fill": RED if g.severity == "high" else BLACK, "pad": (0.2, 0.35, 0.25, 0.3)} for g in shown]
            for cell, g in zip(self.row(self.grid(into, [each] * len(shown)), *looks), shown):
                self.text(cell, signed(g.past), size=30, font=HEAVY, color=WHITE, track=-1, line=0.9)
                self.text(cell, g.title, size=10.5, bold=True, color=WHITE)
            self.gap(into, 9)
        super().signs_chart(into, width)

    def head(self, header):
        """A strip of the front page: black, with typed words."""
        self.gap(header, 22)
        (cell,) = self.row(self.grid(header, [self.width]), {"bottom": (BLACK, 18), "pad": (0, 0, 0.1, 0)})
        self.head_line(cell, {"font": HEAVY, "size": 8.5, "color": RED}, {"font": PLAIN, "color": BLACK}, date=False)
