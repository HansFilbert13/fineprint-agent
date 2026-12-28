"""Drawing helpers for the slides, and the slides that every design has. AREA 5.

A design in designs/ is a class that inherits from Deck. It draws its own title, figures,
evidence and warning sign slides, and its own page frame. The tables for the other slides are
here, so no design can leave content out.
"""
from __future__ import annotations

import re
from typing import Any

from fineprint.outputs.additions import ABOUT, NOT_CHECKED, TITLE, Addition, points_for
from fineprint.outputs.case import TYPE_WORDS, Case, check_name, clean, name_rules, shorten, split_result
from fineprint.outputs.story import LIMITS, Story, capital, count, place, places, short_name
from fineprint.outputs.widths import count_lines, fit_size, text_width

CHINESE_FONT = "Microsoft JhengHei"
SAMPLE = "SAMPLE, prepared answers"
WIDE = 13.333  # inches, the slide is 13.333 x 7.5
FIRST = 6  # findings that are important enough for a slide

Run = str | tuple[str, dict[str, Any]]  # words, or (words, how they look)
Paragraph = str | list[Run]


class Deck:
    # A design sets these.
    background = "FFFFFF"
    text_style: dict[str, Any] = {"font": "Arial", "size": 12, "color": "111111"}
    high = "B3261E"  # high severity, and what the application says
    grey = "6E6E6E"
    left, right = 0.6, 12.733  # where tables start and end
    table_top, table_bottom = 1.95, 6.8
    table_head: dict[str, Any] = {"bold": True, "size": 11}
    table_body: dict[str, Any] = {"size": 13}
    table_lines = ("111111", "D9D9D9")  # under the heading, under the other rows

    def __init__(self, case: Case):
        from pptx import Presentation
        from pptx.util import Inches

        self.case, self.story = case, Story(case)
        self.file = Presentation()
        self.file.slide_width, self.file.slide_height = Inches(WIDE), Inches(7.5)
        self.file.core_properties.title = clean(f"Credit due diligence summary: {case.borrower}")[:250]
        self.file.core_properties.author = "Fine Print"
        self.slide: Any = None

    def build(self) -> None:
        self.cover()
        if self.has_figures():
            self.figures()
        if self.story.pairs:
            self.evidence()
        if self.story.calculated:
            self.warnings()
        self.first_findings()
        self.all_figures()
        self.questions()
        self.discussion()
        self.limits()

    def has_figures(self) -> bool:
        return bool(self.story.mismatches)

    # Every design draws these five

    def cover(self) -> None:
        raise NotImplementedError

    def figures(self) -> None:
        raise NotImplementedError

    def evidence(self) -> None:
        raise NotImplementedError

    def warnings(self) -> None:
        raise NotImplementedError

    def page(self, title: str, note: str = "", kicker: str = "", short: str = "") -> None:
        """Start a slide with the frame of this design. short: a title for designs with large type."""
        raise NotImplementedError

    # Slides that are the same in every design, apart from how the page and the table look

    def first_findings(self) -> None:
        case, found = self.case, self.case.most_serious(FIRST)
        high = self.story.counts["high"]
        title = f"{high} of {count(len(case.findings), 'finding')} {'is' if high == 1 else 'are'} high severity" if high else "Findings"
        note = "The numbers are the same as in the memo."
        if len(case.findings) > len(found):
            note = f"Showing {len(found)} of {len(case.findings)}, most serious first. The rest are in the memo. {note}"
        self.page(title, note if found else "", "Findings")
        if not found:
            return self.sentence("No issue was confirmed. The last slide says what was not checked.")
        rows: list[list[Run]] = []
        for n, f in found:
            result = split_result(f.explanation)
            title = shorten(f.title, 90) + (f": {result.result}, flagged {result.limit}" if result else "")
            rows.append([str(n), title, TYPE_WORDS[f.type], self.severity(f.severity), case.checked(f).replace("Checked by", "By")])
        self.table([0.07, 0.48, 0.15, 0.11, 0.19], ["No.", "Finding", "Type", "Severity", "Checked"], rows)

    def all_figures(self) -> None:
        figures = self.case.key_figures
        if not figures:
            return
        first, is_claimed = figures[0], any(f.claimed for f in figures)
        heads = [first.unit or "As printed", *(["Application"] if is_claimed else []), first.current_year, first.prior_year, "Page"]
        rows: list[list[Run]] = []
        for f in figures:
            claimed: list[Run] = []
            if is_claimed:
                claimed = [(f.claimed.text, {"color": self.high, "bold": True}) if f.claimed and f.claimed.differs else f.claimed.text if f.claimed else ""]
            rows.append([f.label, *claimed, f.current, f.prior or "not read", places([f.citation]).rpartition(", ")[2]])
        note = f"Accounts: {short_name(first.citation.source_id, 60)}. Code checked every figure against its page."
        if any(f.claimed and f.claimed.dismissed for f in figures):
            note = f"Accounts: {short_name(first.citation.source_id, 40)}.{self.story.red_note}"
        wrong = len(self.story.mismatches)
        title = "Key figures"
        if wrong:
            title = f"{count(wrong, 'figure')} in the application {'does' if wrong == 1 else 'do'} not match the accounts"
        self.page(title, note, "Key figures", short="Key figures")
        wide = 0.6 / (len(heads) - 2)
        self.table([0.3, *[wide] * (len(heads) - 2), 0.1], heads, rows, right=range(1, len(heads)))

    def plain_warnings(self) -> None:
        """The warning signs in a table, for a case where no ratio can be drawn."""
        found = self.story.calculated
        self.page(self.story.warnings_title(), LIMITS, "Warning signs", short=count(len(found), "warning sign"))
        rows: list[list[Run]] = []
        for n, f in found:
            result = split_result(f.explanation)
            words = [shorten(result.result, 40), result.limit] if result else ["", ""]
            rows.append([str(n), shorten(f.title, 60), *words, self.severity(f.severity)])
        shown = self.table([0.07, 0.42, 0.21, 0.17, 0.13], ["No.", "Warning sign", "Result", "Flagged when", "Severity"], rows)
        if shown < len(rows):
            self.page_note(f"Showing {shown} of {len(rows)}, most serious first. The rest are in the memo. {LIMITS}")

    def questions(self) -> None:
        asked = self.case.questions()
        if not asked:
            return
        titles = {n: f.title for n, f in self.case.numbered()}
        first = {n for n, _ in self.case.most_serious(FIRST)}
        chosen = [(numbers, q) for numbers, q in asked if set(numbers) & first][:FIRST]
        note = f"Showing {len(chosen)} of {len(asked)}, most serious first. The rest are in the memo." if len(asked) > len(chosen) else ""
        self.page("First questions for the borrower", note, "Questions", short="Ask the borrower")
        rows: list[list[Run]] = [[str(numbers[0]), shorten(titles[numbers[0]], 60), shorten(q, 170)] for numbers, q in chosen]
        self.table([0.07, 0.36, 0.57], ["No.", "About", "Question"], rows)

    def discussion(self) -> None:
        """What the user saved from the chat, on as many slides as it needs. Nothing at all if there is nothing."""
        points = points_for("slides", self.case.additions)
        if not points:
            return
        shares = [0.07, 0.58, 0.35]
        rows = [self._point(p, shares) for p in points]
        cut = [p for p, row in zip(points, rows) if row[1] != " ".join(clean(p.text).split())]
        note = ABOUT
        if cut:
            note += " A long point is cut here." if any(p.where == "slides" for p in cut) else " The memo has the full text of a long point."
        slides: list[list[list[Run]]] = [[]]
        for row in rows:
            if slides[-1] and sum(self._share(r, shares) for r in [*slides[-1], row]) > 1:
                slides.append([])
            slides[-1].append(row)
        for number, chosen in enumerate(slides):
            self.page(f"{TITLE}, continued" if number else TITLE, note, "Discussion")
            self.table(shares, ["", "Point", "Source"], chosen)

    def _share(self, row: list[Run], shares: list[float]) -> float:
        """How much of a slide a point fills. Some fonts are taller than the table expects, and a full slide shows it."""
        widths = [(self.right - self.left) * share for share in shares]
        return 1.2 * self._row_height(row, widths) / (self.table_bottom - self.table_top - 0.36)

    def _point(self, point: Addition, shares: list[float]) -> list[Run]:
        """The row of one point. Only a point that is longer than a whole slide is cut."""
        source: Run = "; ".join(dict.fromkeys(place(c, 44) for c in point.citations)) or (NOT_CHECKED, {"color": self.grey})
        words, limit = " ".join(clean(point.text).split()), 2000
        row: list[Run] = [(point.label, {"bold": True}), words, source]
        while self._share(row, shares) > 1 and limit > 100:
            row[1] = shorten(words, limit)
            limit -= 100
        return row

    def limits(self) -> None:
        case = self.case
        rows: list[list[Run]] = [
            [short_name(f.name, 36), f"Read {f.pages_read} of {f.pages} pages" if f.pages else "The file could not be read"]
            for f in case.unread_files()
        ]
        rows += [
            [shorten(check_name(k), 60), shorten(name_rules(capital(v)), 150)]
            for k, v in case.not_checked.items() if not v.startswith("already covered by")
        ]
        note = "Code checked the quotes. Agreement between sources is not proof."
        if case.review.shown and not case.is_sample:
            note = f"{case.review.words()} {note}"
        self.page("What was not checked", note, "Limits", short="Not checked")
        if not rows:
            return self.sentence("The agent did not report any check that it had to skip.")
        shown = self.table([0.36, 0.64], ["Check", "Why it was not done"], rows)
        if shown < len(rows):
            self.page_note(f"Showing {shown} of {len(rows)}. The rest are in the memo. {note}")

    def sentence(self, words: str) -> None:
        """One line instead of a table."""
        self.text(self.left, self.table_top, self.right - self.left, 0.6, words, size=18)

    def page_note(self, words: str) -> None:
        """Change the note at the bottom of this slide."""
        self.note_box.text_frame.paragraphs[0].runs[0].text = clean(words)

    def severity(self, word: str) -> Run:
        return (word, {"color": self.high, "bold": True}) if word == "high" else word

    # Shapes. All places and sizes are in inches

    def start(self, title: str, x: float, y: float, w: float, h: float, **style: Any) -> None:
        """A new slide. The title is a real title, so outline view and screen readers find it.

        It is drawn when place_title() is called, on top of what is already there.
        """
        from pptx.dml.color import RGBColor

        self.slide = self.file.slides.add_slide(self.file.slide_layouts[5])  # title only
        self.slide.background.fill.solid()
        self.slide.background.fill.fore_color.rgb = RGBColor.from_string(self.background)
        self._title = title, (x, y, w, h), style

    def place_title(self) -> None:
        from pptx.util import Inches

        title, (x, y, w, h), style = self._title
        shape = self.slide.shapes.title
        shape.left, shape.top, shape.width, shape.height = Inches(x), Inches(y), Inches(w), Inches(h)
        self.slide.shapes._spTree.append(shape._element)  # to the front
        self._fill_text(shape, (title,), style.pop("anchor", "t"), style)

    def text(self, x: float, y: float, w: float, h: float, *paragraphs: Paragraph, anchor: str = "t", **style: Any):
        """Text without a box. anchor: t for top, ctr for middle, b for bottom."""
        from pptx.util import Inches

        shape = self.slide.shapes.add_textbox(*(Inches(v) for v in (x, y, w, h)))
        self._fill_text(shape, paragraphs, anchor, style)
        return shape

    def _fill_text(self, shape, paragraphs, anchor: str, style: dict[str, Any]) -> None:
        frame = shape.text_frame
        body = frame._txBody.bodyPr
        for name, value in (("wrap", "square"), ("lIns", "0"), ("rIns", "0"), ("tIns", "0"), ("bIns", "0"), ("anchor", anchor)):
            body.set(name, value)
        for number, paragraph in enumerate(paragraphs):
            target = frame.paragraphs[0] if number == 0 else frame.add_paragraph()
            self.write(target, paragraph, **style)

    def write(self, target, paragraph: Paragraph, **style: Any) -> None:
        """Fill a paragraph. align: l, ctr or r. line: line height, 1.0 is single. after: points below."""
        from pptx.enum.text import PP_ALIGN
        from pptx.util import Pt

        look = {**self.text_style, **style}
        target.alignment = {"l": PP_ALIGN.LEFT, "ctr": PP_ALIGN.CENTER, "r": PP_ALIGN.RIGHT}[look.get("align", "l")]
        if "line" in look:
            target.line_spacing = look["line"]
        target.space_before, target.space_after = Pt(0), Pt(look.get("after", 0))
        for run in [paragraph] if isinstance(paragraph, str) else paragraph:
            words, own = (run, {}) if isinstance(run, str) else run
            self._run(target.add_run(), words, {**look, **own})

    @staticmethod
    def _run(run, words: str, look: dict[str, Any]) -> None:
        """bold, italic, track (points between letters) and mark (the colour of a highlighter)."""
        from pptx.dml.color import RGBColor
        from pptx.oxml.ns import qn
        from pptx.util import Pt

        run.text = clean(words)
        run.font.size = Pt(look["size"])
        run.font.bold, run.font.italic = look.get("bold", False), look.get("italic", False)
        run.font.color.rgb = RGBColor.from_string(look["color"])
        properties = run._r.get_or_add_rPr()
        if look.get("track"):
            properties.set("spc", str(round(look["track"] * 100)))
        if look.get("mark"):  # PowerPoint wants it between the colour and the font
            mark = properties.makeelement(qn("a:highlight"), {})
            mark.append(mark.makeelement(qn("a:srgbClr"), {"val": look["mark"]}))
            properties.append(mark)
        run.font.name = look["font"]
        if re.search(r"[\u2e80-\u9fff\uff00-\uffef]", words):
            font = properties.makeelement(qn("a:ea"), {"typeface": CHINESE_FONT})
            properties.find(qn("a:latin")).addnext(font)

    def shape(self, kind: str, x: float, y: float, w: float, h: float, fill: str = "", line: str = "", width: float = 1.0):
        """kind: rect, round, oval or page (a corner cut off). width: of the line, in points."""
        from pptx.dml.color import RGBColor
        from pptx.enum.shapes import MSO_SHAPE
        from pptx.util import Inches, Pt

        kinds = {"rect": MSO_SHAPE.RECTANGLE, "round": MSO_SHAPE.ROUNDED_RECTANGLE, "oval": MSO_SHAPE.OVAL,
                 "page": MSO_SHAPE.SNIP_1_RECTANGLE}
        shape = self.slide.shapes.add_shape(kinds[kind], *(Inches(v) for v in (x, y, w, h)))
        style = shape._element.find(".//{http://schemas.openxmlformats.org/presentationml/2006/main}style")
        shape._element.remove(style)  # the theme would add a blue line and a shadow
        if fill:
            shape.fill.solid()
            shape.fill.fore_color.rgb = RGBColor.from_string(fill)
        else:
            shape.fill.background()
        if line:
            shape.line.color.rgb, shape.line.width = RGBColor.from_string(line), Pt(width)
        else:
            shape.line.fill.background()
        return shape

    def photo(self, picture: bytes, x: float = 0, y: float = 0, w: float = WIDE, h: float = 7.5):
        """A picture from photos.py. It is decoration, so screen readers skip it."""
        from io import BytesIO

        from pptx.util import Inches

        shape = self.slide.shapes.add_picture(BytesIO(picture), *(Inches(v) for v in (x, y, w, h)))
        shape._element.nvPicPr.cNvPr.set("descr", "")
        return shape

    @staticmethod
    def see_through(shape, alpha: float):
        """How solid a filled shape is, from 0 to 1."""
        from pptx.oxml.ns import qn

        color = shape._element.spPr.find(qn("a:solidFill")).find(qn("a:srgbClr"))
        color.append(color.makeelement(qn("a:alpha"), {"val": str(round(alpha * 100000))}))
        return shape

    def poly(self, points: list[tuple[float, float]], fill: str = "", line: str = "", width: float = 1.0):
        """Any shape with straight edges. Without a fill it is an open line through the points."""
        from pptx.dml.color import RGBColor
        from pptx.util import Inches, Pt

        (x, y), *rest = [(Inches(a), Inches(b)) for a, b in points]
        builder = self.slide.shapes.build_freeform(x, y)
        builder.add_line_segments(rest, close=bool(fill))
        shape = builder.convert_to_shape()
        style = shape._element.find(".//{http://schemas.openxmlformats.org/presentationml/2006/main}style")
        shape._element.remove(style)
        if fill:
            shape.fill.solid()
            shape.fill.fore_color.rgb = RGBColor.from_string(fill)
        else:
            shape.fill.background()
        if line:
            shape.line.color.rgb, shape.line.width = RGBColor.from_string(line), Pt(width)
        else:
            shape.line.fill.background()
        return shape

    def rect(self, x: float, y: float, w: float, h: float, fill: str = "", line: str = "", width: float = 1.0):
        return self.shape("rect", x, y, w, h, fill, line, width)

    def round(self, x: float, y: float, w: float, h: float, corner: float, fill: str = "", line: str = "", width: float = 1.0):
        """corner: the radius in inches."""
        shape = self.shape("round", x, y, w, h, fill, line, width)
        shape.adjustments[0] = corner / min(w, h)
        return shape

    def line(self, x1: float, y1: float, x2: float, y2: float, color: str, width: float = 0.75):
        from pptx.dml.color import RGBColor
        from pptx.enum.shapes import MSO_CONNECTOR
        from pptx.util import Inches, Pt

        line = self.slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, *(Inches(v) for v in (x1, y1, x2, y2)))
        style = line._element.find(".//{http://schemas.openxmlformats.org/presentationml/2006/main}style")
        line._element.remove(style)
        line.line.color.rgb, line.line.width = RGBColor.from_string(color), Pt(width)
        return line

    # Tables

    def table(self, shares: list[float], heads: list[str], rows: list[list[Run]], right=()) -> int:
        """A real table, so it can be edited. Shows the rows that fit, and returns how many that was.

        shares: how much of the width each column gets. right: columns with figures.
        """
        from pptx.util import Inches

        whole, room = self.right - self.left, self.table_bottom - self.table_top
        widths = [whole * share / sum(shares) for share in shares]
        head = 0.36
        heights: list[float] = []
        for row in rows:
            height = self._row_height(row, widths)
            if heights and head + sum(heights) + height > room:
                break
            heights.append(height)
        spare = room - head - sum(heights)
        if spare > 0:  # a little air, but a short table does not have to fill the slide
            heights = [h + min(0.16, spare / len(heights)) for h in heights]

        place = (self.left, self.table_top, whole, head + sum(heights))
        frame = self.slide.shapes.add_table(len(heights) + 1, len(widths), *(Inches(v) for v in place))
        table = frame.table
        self._plain(table)
        for column, width in zip(table.columns, widths):
            column.width = Inches(width)
        for r, values in enumerate([heads, *rows[: len(heights)]]):
            table.rows[r].height = Inches(head if r == 0 else heights[r - 1])
            for c, value in enumerate(values):
                look = {**self.table_body, **(self.table_head if r == 0 else {})}
                if r and c == 0 and heads[0] == "No.":
                    look = {**look, "bold": True}
                self._cell(table.cell(r, c), value, look, self.table_lines[0 if r == 0 else 1], "r" if c in right else "l")
        return len(heights)

    def _row_height(self, row: list[Run], widths: list[float]) -> float:
        look = {**self.text_style, **self.table_body}
        lines = 1
        for value, width in zip(row, widths):
            words = value if isinstance(value, str) else value[0]
            lines = max(lines, count_lines(words, width - 0.16, look["size"], look["font"], look.get("bold", False)))
        return lines * look["size"] * 1.22 / 72 + 0.16

    @staticmethod
    def _plain(table) -> None:
        """No style of its own, so the slide shows through."""
        properties = table._tbl.tblPr
        for name in list(properties.attrib):
            del properties.attrib[name]
        properties.set("firstRow", "1")
        for style in list(properties):
            style.text = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"  # "No style, no grid"

    def _cell(self, cell, value: Run, look: dict[str, Any], line: str, align: str) -> None:
        from pptx.enum.text import MSO_ANCHOR
        from pptx.oxml.ns import qn
        from pptx.util import Inches, Pt

        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.margin_left, cell.margin_right = (Inches(0.16), Inches(0)) if align == "r" else (Inches(0), Inches(0.16))
        cell.margin_top = cell.margin_bottom = Inches(0.04)
        self.write(cell.text_frame.paragraphs[0], [value], **look, align=align)
        properties = cell._tc.get_or_add_tcPr()
        for number, side in enumerate(("lnL", "lnR", "lnT", "lnB")):
            edge = properties.makeelement(qn(f"a:{side}"), {"w": str(Pt(1 if side == "lnB" else 0))})
            fill = edge.makeelement(qn("a:solidFill" if side == "lnB" else "a:noFill"), {})
            if side == "lnB":
                fill.append(fill.makeelement(qn("a:srgbClr"), {"val": line}))
            edge.append(fill)
            properties.insert(number, edge)

    # Small things that several designs need

    def small(self, x: float, y: float, w: float, words: str, size: float):
        """A note at the bottom, on one line if it can be."""
        font = self.text_style["font"]
        return self.text(x, y, w, 0.25, words, size=fit_size(words, w, 1, size, 8, font), color=self.grey)

    def sample_mark(self) -> str:
        return SAMPLE if self.case.is_sample else ""

    def no_decision(self) -> str:
        return f"Review {self.case.run_id}. AI-assisted. This deck does not recommend whether to lend."

    def width_of(self, words: str, size: float, bold: bool = False, font: str = "") -> float:
        return text_width(words, size, font or self.text_style["font"], bold)

    def evidence_note(self, extra: str = "Code found every quote on the page it cites.", shown: int = 4) -> str:
        total = len(self.story.pairs)
        return f"Showing {shown} of {total}. {extra}" if total > shown else extra

    def figures_note(self, extra: str = "") -> str:
        total = len(self.story.mismatches)
        parts = [self.story.unit, self.story.mismatch_places(), extra.rstrip(".")]
        if total > 2:
            parts.append(f"Showing 2 of {total}, the rest are in the table of key figures")
        return ". ".join(filter(None, parts)) + "."

    limits_note = LIMITS
