"""Slides output (PowerPoint). AREA 5 owns this folder.

A short committee deck from the same case as the memo. Built by code, never by
the LLM. Slides hold less than the memo, so each one says when something is left out.
"""
from __future__ import annotations

from pathlib import Path

from fineprint import config
from fineprint.outputs.case import TYPE_WORDS, Case, check_name, clean, name_rules, shorten, split_result, to_number
from fineprint.outputs.chart import chart_figures, chart_series

# Change these to restyle the deck. One entry per template in the dropdown.
TEMPLATES = {
    "peeru": {
        "font": "Calibri",
        "dark": "1F3A5F",
        "light": "A9BCD3",
        "claimed": "D98C5F",
        "panel": "EEF3F8",
        "text": "222B36",
        "grey": "5F6B7A",
        "white": "FFFFFF",
        "high": "B3261E",
        "medium": "9A5B00",
        "low": "4A6741",
    },
}
ROWS = 6  # table rows that fit on one slide
LEFT, WIDTH = 0.7, 11.93  # inches, on a 13.33 x 7.5 slide


def build_slides(case: Case, template: str = "peeru", folder: str | Path | None = None) -> str:
    """Write the deck as a PowerPoint file and return its path."""
    if template not in TEMPLATES:
        raise ValueError(f"unknown template '{template}'. Choose from {sorted(TEMPLATES)}")
    deck = _Deck(TEMPLATES[template], case)
    deck.title()
    deck.findings()
    deck.figures()
    deck.evidence()
    deck.warning_signs()
    deck.questions()
    deck.limits()
    folder = Path(folder or config.RUN_DIR)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{case.run_id}-slides.pptx"
    deck.file.save(str(path))
    return str(path)


class _Deck:
    def __init__(self, style: dict, case: Case):
        from pptx import Presentation
        from pptx.util import Inches

        self.style, self.case = style, case
        self.file = Presentation()
        self.file.slide_width, self.file.slide_height = Inches(13.333), Inches(7.5)
        self.file.core_properties.title = clean(f"Credit due diligence summary: {case.borrower}")[:250]
        self.file.core_properties.author = "Fine Print"

    # Helpers

    def color(self, name: str):
        from pptx.dml.color import RGBColor

        return RGBColor.from_string(self.style[name])

    def slide(self, title: str, size=30):
        """A slide with its title in the real title box, so outline view and readers find it."""
        from pptx.util import Inches

        slide = self.file.slides.add_slide(self.file.slide_layouts[5])  # title only
        box = slide.shapes.title
        box.left, box.top, box.width, box.height = (Inches(v) for v in (LEFT, 0.45, WIDTH, 0.9))
        box.text_frame.text = ""
        self.write(box.text_frame, title, size=size, bold=True, color="dark")
        if self.case.is_sample:
            self.box(slide, "SAMPLE, not a result of the agent", LEFT, 0.15, 6, 0.3, size=12, color="high", bold=True)
        number = len(self.file.slides)
        if number > 1:
            self.box(slide, str(number), 12.0, 6.85, 0.63, 0.4, size=12, color="grey", right=True)
        return slide

    def write(self, frame, text: str, size=18, bold=False, color="text", new=False, right=False):
        from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
        from pptx.util import Pt

        frame.word_wrap = True
        frame.vertical_anchor = MSO_ANCHOR.TOP
        paragraph = frame.add_paragraph() if new else frame.paragraphs[0]
        paragraph.alignment = PP_ALIGN.RIGHT if right else PP_ALIGN.LEFT
        paragraph.space_after = Pt(6)
        run = paragraph.add_run()
        run.text = clean(text)
        run.font.name, run.font.size, run.font.bold = self.style["font"], Pt(size), bold
        run.font.color.rgb = self.color(color)
        return paragraph

    def box(self, slide, text: str, x, y, w, h, **look):
        from pptx.util import Inches

        shape = slide.shapes.add_textbox(*(Inches(v) for v in (x, y, w, h)))
        self.write(shape.text_frame, text, **look)
        return shape

    def note(self, slide, text: str) -> None:
        self.box(slide, text, LEFT, 6.85, WIDTH - 0.8, 0.4, size=12, color="grey")

    def table(self, slide, widths: list[float], rows: list[list[str]], top=1.5, size=15, height=0.7, colors=None, right=()):
        """rows[0] is the header. colors: {(row, column): style name}. right: columns with figures."""
        from pptx.enum.text import MSO_ANCHOR
        from pptx.util import Inches

        whole = 0.4 + height * (len(rows) - 1)
        frame = slide.shapes.add_table(len(rows), len(widths), *(Inches(v) for v in (LEFT, top, sum(widths), whole)))
        table = frame.table
        table.horz_banding = False
        for column, width in zip(table.columns, widths):
            column.width = Inches(width)
        for r, values in enumerate(rows):
            table.rows[r].height = Inches(0.4 if r == 0 else height)
            for c, value in enumerate(values):
                cell = table.cell(r, c)
                cell.fill.solid()
                cell.fill.fore_color.rgb = self.color("dark" if r == 0 else "panel" if r % 2 == 0 else "white")
                name = (colors or {}).get((r, c))
                self.write(
                    cell.text_frame, value, size=size, bold=r == 0 or bool(name),
                    color="white" if r == 0 else name or "text", right=c in right,
                )
                cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                cell.text_frame.paragraphs[0].space_after = 0
        return table

    def left_out(self, slide, total: int, extra: str = "", order=", most serious first", shown=ROWS) -> None:
        if total > shown:
            extra = f"Showing {shown} of {total}{order}. The rest are in the memo. {extra}"
        if extra:
            self.note(slide, extra)

    # Slides

    def title(self) -> None:
        case, counts, total = self.case, self.case.counts(), len(self.case.findings)
        name = shorten(case.borrower, 130)
        slide = self.slide(name, size=30 if name == shorten(name, 50) else 21)
        self.box(slide, "Credit due diligence summary", LEFT, 1.4, WIDTH, 0.5, size=20, color="grey")
        if case.loan:
            self.box(slide, f"Loan requested: “{shorten(case.loan[0].quote, 150)}”", LEFT, 1.95, WIDTH, 0.7, size=16)
        by = "" if case.is_sample else " kept by the reviewer"
        self.box(slide, f"{total} finding{'' if total == 1 else 's'}{by}", LEFT, 2.8, WIDTH, 0.6, size=24, bold=True)
        for n, (severity, count) in enumerate(counts.items()):
            self.box(slide, str(count), LEFT + n * 2.6, 3.5, 2.4, 1.0, size=54, bold=True, color=severity)
            self.box(slide, f"{severity} severity", LEFT + n * 2.6, 4.5, 2.4, 0.5, size=18, color="grey")
        self.box(slide, f"{case.created_at.astimezone():%d %B %Y}. Review {case.run_id}.", LEFT, 5.6, WIDTH, 0.5, size=16, color="grey")
        self.note(slide, "AI-assisted. This deck does not recommend whether to lend.")

    def findings(self) -> None:
        case, found = self.case, self.case.most_serious(ROWS)
        high = case.counts()["high"]
        slide = self.slide(f"{high} of {len(case.findings)} findings are high severity" if high else "Findings")
        if not found:
            self.box(slide, "No issue was confirmed. The last slide says what was not checked.", LEFT, 1.6, WIDTH, 1)
            return
        rows = [["No.", "Finding", "Type", "Severity"]]
        rows += [[str(n), shorten(f.title, 90), TYPE_WORDS[f.type], f.severity] for n, f in found]
        colors = {(r, 3): f.severity for r, (_, f) in enumerate(found, 1)}
        self.table(slide, [0.8, 7.33, 2.0, 1.8], rows, size=17, colors=colors)
        self.left_out(slide, len(case.findings), "The numbers are the same as in the memo.", shown=len(found))

    def figures(self) -> None:
        from pptx.chart.data import CategoryChartData
        from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
        from pptx.util import Inches, Pt

        figures = self.case.key_figures
        if not figures:
            return
        first, is_claimed = figures[0], any(f.claimed for f in figures)
        wrong = sum(bool(f.claimed and f.claimed.differs) for f in figures)
        title = "Key figures"
        if wrong:
            title = f"{wrong} figure{'' if wrong == 1 else 's'} in the application do{'es' if wrong == 1 else ''} not match the accounts"
        slide = self.slide(title)
        rows = [[first.unit or "As printed", *(["Application"] if is_claimed else []), first.current_year, first.prior_year]]
        for f in figures:
            rows.append([f.label, *([f.claimed.text if f.claimed else ""] if is_claimed else []), f.current, f.prior or "not read"])
        colors = {(r, 1): "high" for r, f in enumerate(figures, 1) if f.claimed and f.claimed.differs}
        columns = len(rows[0]) - 1
        self.table(slide, [2.0, *[1.15] * columns], rows, size=14, height=0.48, colors=colors, right=range(1, columns + 1))
        drawn = chart_figures(figures)
        if len(drawn) > 1:
            data = CategoryChartData(number_format="#,##0;(#,##0)")
            data.categories = [f.label for f in drawn]
            series = chart_series(drawn)
            for name, _, texts in series:
                data.add_series(name, [to_number(t) for t in texts])
            x = LEFT + 2.0 + 1.15 * columns + 0.2
            place = (Inches(v) for v in (x, 1.5, LEFT + WIDTH - x, 4.9))
            chart = slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, *place, data).chart
            chart.has_legend, chart.legend.position, chart.legend.include_in_layout = True, XL_LEGEND_POSITION.TOP, False
            chart.font.size, chart.font.name = Pt(11), self.style["font"]
            chart.value_axis.visible = chart.value_axis.has_major_gridlines = False
            plot = chart.plots[0]
            plot.gap_width, plot.overlap, plot.has_data_labels = 40, 0, True
            plot.data_labels.font.size = Pt(8)
            for drawn_series, (_, color, _) in zip(plot.series, series):
                drawn_series.format.fill.solid()
                drawn_series.format.fill.fore_color.rgb = self.color(color)
                drawn_series.invert_if_negative = False
        self.note(slide, f"Accounts: {shorten(first.citation.source_id, 50)}. Code checked every figure against its page.")

    def evidence(self) -> None:
        """What the documents say, side by side, for findings with two quotes."""
        found = [(n, f) for n, f in self.case.numbered(calculated=False) if f.type == "contradiction" and len(f.citations) > 1]
        if not found:
            return
        slide = self.slide("Where the documents disagree")
        rows = [["No.", "One document says", "Another says"]]
        for n, f in found[:4]:
            one = f.citations[0]
            other = next((c for c in f.citations if c.source_id != one.source_id), f.citations[1])
            rows.append([str(n), *(f"“{shorten(c.quote, 105)}” ({shorten(c.source_id, 40)}, {c.locator})" for c in (one, other))])
        self.table(slide, [0.8, 5.56, 5.57], rows, height=1.15)
        self.left_out(slide, len(found), shown=4)

    def warning_signs(self) -> None:
        found = self.case.numbered(calculated=True)
        if not found:
            return
        slide = self.slide("Financial warning signs")
        rows = [["No.", "Warning sign", "Result", "Flagged when", "Severity"]]
        for n, f in found[:ROWS]:
            result = split_result(f.explanation)
            rows.append([str(n), shorten(f.title, 60), shorten(result.result, 40) if result else "", result.limit if result else "", f.severity])
        colors = {(r, 4): f.severity for r, (_, f) in enumerate(found[:ROWS], 1)}
        self.table(slide, [0.8, 5.13, 2.6, 1.9, 1.5], rows, size=16, colors=colors)
        self.left_out(slide, len(found), "The limits are general warning levels, not rules for one industry.")

    def questions(self) -> None:
        asked = self.case.questions()
        if not asked:
            return
        titles = {n: f.title for n, f in self.case.numbered()}
        first = [n for n, _ in self.case.most_serious(ROWS)]
        chosen = [(numbers, q) for numbers, q in asked if set(numbers) & set(first)][:ROWS]
        slide = self.slide("First questions for the borrower")
        rows = [["No.", "About", "Question"]]
        rows += [[str(numbers[0]), shorten(titles[numbers[0]], 60), shorten(q, 130)] for numbers, q in chosen]
        self.table(slide, [0.8, 4.3, 6.83], rows, height=0.8)
        self.left_out(slide, len(asked), shown=len(chosen))

    def limits(self) -> None:
        case = self.case
        rows = [["Check", "Why it was not done"]]
        rows += [[shorten(f.name, 60), f"Read {f.pages_read} of {f.pages} pages" if f.pages else "The file could not be read"] for f in case.unread_files()]
        rows += [
            [shorten(check_name(k), 60), shorten(name_rules(v[:1].upper() + v[1:]), 130)]
            for k, v in case.not_checked.items() if not v.startswith("already covered by")
        ]
        slide = self.slide("What was not checked")
        if len(rows) > 1:
            self.table(slide, [4.6, 7.33], rows[: ROWS + 1], height=0.7)
        else:
            self.box(slide, "The agent did not report any check that it had to skip.", LEFT, 1.6, WIDTH, 0.6)
        extra = "Code checked the quotes. Agreement between sources is not proof."
        if case.review.shown and not case.is_sample:
            extra = f"The reviewer saw {case.review.shown} results and kept {case.review.kept}. {extra}"
        self.left_out(slide, len(rows) - 1, extra, order="")
