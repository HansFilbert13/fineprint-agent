"""C. Redline: the borrower's own words, marked with a red pen and a highlighter. AREA 5."""
from __future__ import annotations

from fineprint.outputs.case import shorten, split_result
from fineprint.outputs.designs.common import AnnualReport
from fineprint.outputs.slide_kit import Deck
from fineprint.outputs.story import NO_FINDINGS, NO_LOAN, count, last_sentence, page, place, split_marked
from fineprint.outputs.widths import count_lines, fit_size

RED, INK, GREY, FADED = "D0102A", "1B1B1B", "63686F", "8B9097"
DESK, SHADOW, EDGE, LINE, YELLOW = "E7E9EC", "C9CDD2", "BFC4CA", "DDE0E4", "FFE74A"
SERIF = "Times New Roman"


def marked(quote: str, finding) -> list:
    """The quote as runs, with its telling words on yellow."""
    before, middle, after = split_marked(quote, finding)
    return [r for r in (before, (middle, {"mark": YELLOW}), after) if (r if isinstance(r, str) else r[0])]


def quoted(quote: str, finding) -> list:
    """The same, inside quotation marks."""
    before, middle, after = split_marked(quote, finding)
    return [f"“{before}", (middle, {"mark": YELLOW}), f"{after}”"] if middle else [f"“{before}{after}”"]


class SlideDeck(Deck):
    background = DESK
    text_style = {"font": "Arial", "size": 12, "color": INK}
    high, grey = RED, GREY
    left, right, table_top, table_bottom = 1.1, 12.23, 1.5, 6.65
    table_head = {"bold": False, "size": 11, "color": GREY, "font": "Arial"}
    table_body = {"size": 16, "font": SERIF}
    table_lines = (LINE, LINE)

    def paper(self, x: float, y: float, w: float, h: float) -> None:
        """A sheet of paper with a hard shadow."""
        self.rect(x + 0.07, y + 0.08, w, h, SHADOW)
        self.rect(x, y, w, h, "FFFFFF", EDGE, 0.5)

    def frame(self, title: str) -> None:
        size = fit_size(title, 11.8, 2, 27, 18, bold=True, track=-0.3)
        self.start(title, 0.7, 0.5, 11.9, 0.9, size=size, bold=True, track=-0.3, line=0.98)
        self.place_title()

    def bottom(self, note: str = "") -> None:
        name = shorten(self.case.borrower, 60)
        self.note_box = self.small(0.7, 7.02, 8.8, f"{name}   {note}" if note else name, 10)
        mark = f"{self.sample_mark()}   " if self.case.is_sample else ""
        self.text(9.63, 7.02, 3.0, 0.25, [(mark, {"color": RED}), (str(len(self.file.slides)), {"bold": True})], size=10, align="r")

    def page(self, title, note="", kicker="", short=""):
        self.frame(title)
        self.bottom(note)
        self.paper(0.7, 1.35, 11.93, 5.45)

    def sentence(self, words):
        self.text(1.1, 1.75, 11.1, 0.6, words, size=20, font=SERIF)

    def cover(self):
        story, name = self.story, shorten(self.case.borrower, 130)
        self.start(name, 0.7, 1.75, 4.7, 3.0, size=fit_size(name, 4.65, 5, 36, 18, bold=True, track=-0.7), bold=True, track=-0.7, line=0.98)
        self.text(0.7, 0.7, 4.6, 0.3, [("Credit due diligence", {"bold": True})], [(story.date, {"color": GREY})], size=13, line=1.15)
        self.place_title()
        high = story.counts["high"]
        big = f"{high} of {story.total}" if story.total else "0 findings"
        under = ("finding is high severity" if story.total == 1 else "findings, is high severity" if high == 1 else "findings are high severity") if story.total else "were confirmed"
        self.text(0.7, 5.35, 4.4, 1.2, [(big, {"bold": True, "size": 34, "color": RED})], [(under, {"size": 16})], line=1.02)
        self.small(0.7, 7.15, 4.7, self.no_decision(), 9)
        if self.case.is_sample:
            self.text(0.7, 6.95, 4.0, 0.25, self.sample_mark(), size=10, color=RED)
        self.rect(5.77, 0.78, 9.0, 8.0, SHADOW)
        self.rect(5.7, 0.7, 9.0, 8.0, "FFFFFF", EDGE, 0.5)
        self.extracts()

    def extracts(self):
        """The sheet on the first slide: figures that were corrected, then sentences with a comment."""
        story, found = self.story, self.story.mismatches[:2]
        pairs = self.sentences()
        cited = [m.claimed_at for m in found] + [p.one for p in pairs]
        sources = list(dict.fromkeys(c.source_id for c in cited))
        if not cited:
            self.text(6.3, 1.15, 6.4, 0.3, "Loan requested", size=11, color=GREY)
            self.text(6.3, 1.7, 6.55, 2.0, shorten(story.loan(), 300) or "No extract to show.", size=21, font=SERIF, line=1.05)
            return
        same = len(sources) == 1 and len({page(c) for c in cited}) == 1
        head = place(cited[0]) if same else sources[0] if len(sources) == 1 else "the documents"
        self.text(6.3, 1.15, 6.4, 0.3, f"Extracts from {shorten(head, 70)}", size=11, color=GREY)
        y = 1.7
        for m in found:
            label = f"{m.label}: "
            size = 30.0
            while size > 16 and self.width_of(label + m.claimed, size, font=SERIF) + self.width_of(m.actual, size + 1, True) > 6.1:
                size -= 1
            self.text(6.3, y, 6.6, 0.6, [label, m.claimed], size=size, font=SERIF)
            start, wide = 6.3 + self.width_of(label, size, font=SERIF), self.width_of(m.claimed, size, font=SERIF)
            middle = y + 0.255 * size / 30
            self.line(start - 0.06, middle + 0.035, start + wide + 0.08, middle - 0.035, RED, 1.875)
            self.text(start + wide + 0.3, y - 0.05, 2.6, 0.6, m.actual, size=size + 1, bold=True, italic=True, color=RED)
            y += 0.82
        y += 0.12
        for pair in pairs:
            quote = shorten(pair.one.quote, 170)
            size = fit_size(quote, 6.4, 3, 21, 15, SERIF)
            lines = count_lines(quote, 6.4, size, SERIF)
            comment = f"{shorten(last_sentence(pair.finding.explanation), 130)} {page(pair.other)}"
            tall = lines * size * 1.05 * 1.15 / 72 + 0.137
            small = fit_size(comment, 6.75, 1, 13.5, 11, bold=True)
            rows = count_lines(comment, 6.75, small, bold=True)
            if y + tall + 0.34 * rows > 7.1:
                break
            self.text(6.3, y, 6.55, 1.1, marked(quote, pair.finding), size=size, font=SERIF, line=1.05)
            y += 0.84 if lines == 2 and size == 21 else tall
            self.line(6.3, y, 6.3, y + 0.34 * rows, RED, 2.25)
            self.text(6.44, y, 6.8, 0.34 * rows, comment, size=small, bold=True, italic=True, color=RED, anchor="ctr")
            y += 0.34 * rows + 0.32

    def sentences(self):
        """The most serious pairs that are not about a figure already on the sheet, from the same paper first."""
        shown = {m.claimed for m in self.story.mismatches[:2]}
        pairs = [p for p in self.story.pairs if not any(figure in p.one.quote for figure in shown)]
        return sorted(pairs, key=lambda p: self.story.speaker(p.one) != "application")[:2]

    def figures(self):
        story = self.story
        self.frame(story.headline())
        total = len(story.mismatches)
        self.bottom(f"Showing 2 of {total}. The rest are in the table of key figures." if total > 2 else "")
        for number, m in enumerate(story.mismatches[:2]):
            y = 1.75 + 2.6 * number
            self.paper(0.7, y, 11.93, 2.35)
            self.text(1.1, y + 0.25, 3.0, 0.8, m.label, [(m.words, {"size": 17, "italic": True, "color": RED})], size=19, bold=True, line=1.1)
            self.text(1.1, y + 1.75, 3.0, 0.3, story.unit or "As printed", size=11, color=GREY)
            size = 80.0
            while size > 24 and self.width_of(m.claimed, size, font=SERIF) > 3.75:
                size -= 2
            self.text(4.3, y + 0.3 + (80 - size) / 72 * 0.6, 4.2, 1.4, m.claimed, size=size, font=SERIF, color=FADED, line=0.95)
            wide = self.width_of(m.claimed, size, font=SERIF)
            self.line(4.24, y + 1.12, 4.24 + wide + 0.14, y + 0.94, RED, 5)
            self.text(4.35, y + 1.75, 4.0, 0.3, f"Application, {place(m.claimed_at, 44)}", size=11, color=GREY)
            size = 72.0
            while size > 24 and self.width_of(m.actual, size, bold=True) > 3.85:
                size -= 2
            wide, high = self.width_of(m.actual, size, bold=True), size / 72
            top = y + 0.42 + (72 - size) / 72 * 0.7
            self.rect(8.35, top + 0.2 * high, wide + 0.2, 0.82 * high, YELLOW)
            self.text(8.45, top, 4.4, 1.2, m.actual, size=size, bold=True, line=0.95)
            self.text(8.45, y + 1.75, 4.0, 0.3, f"Accounts, {place(m.actual_at, 44)}", size=11, color=GREY)

    def evidence(self):
        shown, total = self.story.pairs[:4], len(self.story.pairs)
        self.frame(self.story.contradictions_title())
        self.bottom(f"Showing {len(shown)} of {total}, most serious first." if total > len(shown) else "")
        self.paper(0.7, 1.35, 6.9, 5.45)
        self.text(1.05, 1.5, 4.0, 0.25, "What one document says", size=11, color=GREY)
        for number, pair in enumerate(shown):
            y = 1.88 + 1.22 * number
            self.text(1.05, y, 0.45, 0.4, str(pair.number), size=16 if pair.number < 100 else 12, bold=True, color=RED)
            quote = shorten(pair.one.quote, 140)
            size = fit_size(f"“{quote}”", 5.65, 2, 18, 12, SERIF)
            lines = count_lines(f"“{quote}”", 5.65, size, SERIF)
            self.text(1.5, y - 0.02, 5.8, 0.8, quoted(quote, pair.finding), size=size, font=SERIF, line=1.02)
            under = y + 0.04 + 0.29 * lines if size == 18 else y + lines * size * 1.19 / 72 + 0.02
            self.text(1.5, under, 5.5, 0.22, place(pair.one, 70), size=10, color=GREY)
            self.line(7.45, y + 0.16, 8.15, y + 0.16, RED, 1.5)
            self.shape("oval", 7.385, y + 0.1, 0.12, 0.12, RED)
            quote = f"“{shorten(pair.other.quote, 190)}”"
            size = 13.5 if count_lines(quote, 4.3, 13.5, bold=True) < 2 else fit_size(quote, 4.3, 3, 12.5, 9, bold=True)
            self.text(8.3, y - 0.02, 4.35, 1.1, [(quote, {"bold": True, "size": size, "color": RED})],
                      [(place(pair.other, 60), {"size": 10, "color": GREY})], line=1.04, after=2)
            if number < len(shown) - 1:
                self.line(1.05, y + 0.98, 7.25, y + 0.98, LINE)

    def warnings(self):
        story, shown = self.story, self.story.shown_gauges()
        if not shown:
            return self.plain_warnings()
        total = len(story.calculated)
        note = f"Showing {len(shown)} of {total}. {self.limits_note}" if total > len(shown) else self.limits_note
        self.page(story.warnings_title(), note)
        for x, head in ((1.1, "Ratio"), (5.7, "Result"), (7.6, "Flagged when"), (9.9, "Past the limit by")):
            self.text(x, 1.52, 3.0, 0.25, head, size=11, color=GREY)
        for number, g in enumerate(shown):
            y = 1.85 + 0.68 * number
            far = abs(g.past) >= 0.25  # far enough past its limit for the red pen
            self.line(1.1, y, 12.23, y, LINE)
            self.text(1.1, y + 0.17, 4.4, 0.4, shorten(g.title, 44), size=18, bold=g.severity == "high", font=SERIF)
            self.text(5.7, y + 0.17, 1.6, 0.4, g.result, size=18, font=SERIF)
            self.text(7.6, y + 0.17, 2.2, 0.4, g.limit, size=18, font=SERIF, color=GREY)
            if far:
                wide = self.width_of(g.result, 18, font=SERIF)
                ring = self.shape("oval", 5.7 + wide / 2 - 0.4513, y + 0.1, max(0.9025, wide + 0.35), 0.47, "", RED, 2.25)
                ring.rotation = -3
            words = f"{int(abs(g.past) * 100 + 0.5 + 1e-9)}% {'below' if g.past < 0 else 'above'}"
            look = {"bold": True, "italic": True, "color": RED} if far else {}
            self.text(9.9, y + 0.15, 2.2, 0.4, words, size=17, **look)


class PageMemo(AnnualReport):
    text_style = {"font": "Arial", "size": 10, "color": INK}
    margins = (2.0, 1.6, 1.8, 1.7)
    high, grey = RED, GREY
    subheading_style = {"bold": True, "size": 11}
    table_style = {"size": 10, "font": SERIF}
    table_lines = (INK, LINE)
    names = {"What does not match, or was left out": "Findings, with the words that prove them"}
    columns = (11.4, 6.0)  # cm: the papers, and the red comments beside them

    accent, body, light, middle = RED, "3A3D42", "Arial", "C98A1B"
    heading = {"bold": True, "track": -0.3, "under": INK, "line_width": 8}
    group_style = {"size": 12, "bold": True, "italic": True}
    section_size, shade, rule = 18.0, "FFF9CC", LINE
    chart, colors = "none", (RED, INK)
    result_look = {"fill": "FFF9CC"}

    def first_page(self):
        story, case, doc = self.story, self.case, self.doc
        self.text(doc, ("Credit due diligence memo", {"bold": True}), (f"\t{story.date}", {"color": GREY}), size=9, after=10, tab=self.width)
        name = shorten(case.borrower, 130)
        self.text(doc, name, size=fit_size(name, 6.8, 2, 23, 14, bold=True, track=-0.4), bold=True, track=-0.4, after=3)
        number, of, are = story.score()
        words = f"{number} {of} {are}. " if story.total else f"{NO_FINDINGS} "
        sample = ("SAMPLE", {"bold": True, "italic": False}) if case.is_sample else ""
        self.text(doc, words, sample, size=11.5, bold=True, italic=True, color=RED, after=9, under=INK, line_width=8)
        self.papers()
        self.text(doc, "Key figures from the accounts", size=12, bold=True, before=13, after=4, keep=True)
        if case.key_figures:
            self.figures_table(doc, self.width, (6.9, 3.5, 3.5, 3.5), size=9.5)
        self.small(doc, self.figures_note(unit=True), before=4)
        self.text(doc, f"Not covered: {' '.join(story.open_points())}", size=9, color=GREY, before=8)

    def paper(self, table, bottom: float = 0.22):
        """A new row: a piece of paper on the left, a red line and room for a comment on the right."""
        return self.row(table, {"bottom": (LINE, 4), "pad": (0.22, 0, bottom, 0.5)}, {"left": (RED, 12), "pad": (0.26, 0.35, bottom, 0)})

    def comment(self, into, *words: str, size: float = 9.5, after: float = 1):
        self.text(into, *words, size=size, bold=True, italic=True, color=RED, after=after)

    def papers(self):
        """The borrower's words with corrections. Every finding of page 1 has its place here."""
        story, table = self.story, self.grid(self.doc, list(self.columns))
        left, right = self.row(table, {"pad": (0.1, 0, 0.1, 0)}, {"pad": (0.1, 0.35, 0.1, 0)})
        self.text(left, "What the borrower's papers say", size=8.5, color=GREY)
        self.text(right, "What we found", size=8.5, color=GREY)

        left, right = self.paper(table)
        self.text(left, f"{story.loan()}." if story.loan() else NO_LOAN, size=14, font=SERIF)
        if story.loan():
            self.small(left, story.loan_places(), before=2)
        flags, claimed = self.flags(), [m.claimed for m in story.mismatches]
        for _, finding, words in flags:
            if split_result(finding.explanation):
                self.comment(right, f"{finding.title}: {words}")
        for m in story.mismatches:
            left, right = self.paper(table)
            size = 20 if len(m.label + m.claimed + m.actual) < 34 else 15
            self.text(left, f"{m.label}: ", (m.claimed, {"strike": True, "color": FADED}), "  ",
                      (m.actual, {"font": "Arial", "bold": True, "italic": True, "color": RED, "size": size - 1}), size=size, font=SERIF)
            words = "The application does not match the accounts." if m.change is None else f"The application is {m.words} than the accounts."
            self.comment(right, words)
            self.source(right, m.actual_at)
        room, left_out = self.room_for_quotes(), 0
        for _, finding, words in flags:
            quotes = finding.citations
            if split_result(finding.explanation) or (quotes and any(figure in quotes[0].quote for figure in claimed)):
                continue  # already shown above
            room -= self.quote_height(finding)
            if left_out or room < 0:
                left_out += 1
                continue
            left, right = self.paper(table)
            if quotes:
                self.text(left, *quoted(quotes[0].quote, finding), size=13, font=SERIF, after=2, line=1.05)
                self.source(left, quotes[0])
            else:
                self.text(left, finding.title, size=13, font=SERIF)
            self.comment(right, last_sentence(finding.explanation))
            pair = next((p for p in story.pairs if p.finding is finding), None)
            if pair:
                self.source(right, pair.other)
        more = f"{count(left_out, 'finding')} more to read first on the next pages. " if left_out else ""
        if more := more + self.more_flags():
            self.small(self.doc, more, before=4)

    def room_for_quotes(self) -> float:
        """Points that are left on page 1 for quotes, so that no line of it ends up alone on page 2."""
        story, case = self.story, self.case
        inches, papers, comments = self.width / 2.54, 10.7 / 2.54, 5.2 / 2.54
        used = 90 + 28 * (count_lines(shorten(case.borrower, 130), 6.8, 23, bold=True) - 1)  # down to the table
        loan = 17 * count_lines(story.loan() or NO_LOAN, papers, 14, SERIF) + 12
        ratios = [f"{f.title}: {words}" for _, f, words in self.flags() if split_result(f.explanation)]
        used += max(loan, sum(1 + 11.5 * count_lines(r, comments, 9.5, bold=True) for r in ratios)) + 13
        used += 48 * len(story.mismatches)
        used += 36 + 15.6 * (len(case.key_figures) + 1)
        used += 4 + 9.5 * count_lines(self.figures_note(unit=True), inches, 8)
        used += 8 + 10.6 * count_lines(f"Not covered: {' '.join(story.open_points())}", inches, 9)
        return 748 - 20 - used  # an A4 page without its margins, and two lines to spare

    def quote_height(self, finding) -> float:
        papers, comments = 10.7 / 2.54, 5.2 / 2.54
        cited = finding.citations
        left = 15.8 * count_lines(f"“{cited[0].quote}”" if cited else finding.title, papers, 13, SERIF) + 12
        right = 11.5 * count_lines(last_sentence(finding.explanation), comments, 9.5, bold=True) + 11
        return max(left, right) + 13

    def finding(self, into, width, number, finding, quotes, notes, is_first):
        if self.group(finding.severity, is_first):
            self.rows = self.grid(into, list(self.columns))
        left, right = self.paper(self.rows, 0.26)
        self.text(left, (f"{number}  ", {"color": RED}), finding.title, size=11, bold=True, after=2)
        self.text(left, finding.explanation, size=10, after=5, line=1.05)
        if self.is_figure(finding, quotes):  # the wrong figure is struck out and the right one is next to it
            wrong, right_one = (split_marked(c.quote, finding)[1] for c in quotes)
            self.text(left, (wrong, {"strike": True, "color": FADED}), "  ", (right_one, {"font": "Arial", "bold": True, "italic": True, "color": RED}), size=24, font=SERIF, after=2)
        disagree = finding.type == "contradiction"
        for n, cited in enumerate(quotes):
            if disagree and n % 2:
                self.comment(right, f"“{cited.quote}”", size=9)
                self.source(right, cited, after=4)
            else:
                self.text(left, *quoted(cited.quote, finding), size=12.5, font=SERIF, after=2, line=1.05)
                self.source(left, cited, after=4 if n < len(quotes) - 1 else 0)
        if notes:
            self.small(right, notes, before=2)

    def head(self, header):
        """The name of the section in red pen."""
        self.gap(header, 26)
        self.head_line(header, {"bold": True, "italic": True, "color": RED}, {"color": GREY}, under=LINE, line_width=6)
