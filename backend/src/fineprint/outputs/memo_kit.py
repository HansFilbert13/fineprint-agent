"""Drawing helpers for the memo, and the sections that every design has. AREA 5.

A design in designs/ is a class that inherits from Memo. It draws its own first page, its own
headings and its own way to show a finding. All the content is here, so no design can leave
a finding, a quote or a limit out.

Built by code, never by the LLM. The memo never says whether to lend. That is the bank's call.
"""
from __future__ import annotations

import re
from os.path import commonprefix
from typing import Any

from fineprint.contract import Citation, Finding, Rule
from fineprint.outputs.additions import ABOUT, NOT_CHECKED, TITLE, points_for
from fineprint.outputs.case import (
    STATUS_WORDS,
    TIER_WORDS,
    TYPE_WORDS,
    Case,
    Result,
    check_name,
    clean,
    name_rules,
    shorten,
    split_result,
)
from fineprint.outputs.story import NO_FINDINGS, Story, capital, count, place, places
from fineprint.outputs.widths import fit_size
from fineprint.tools.finance import load_rules

CHINESE_FONT = "Microsoft JhengHei"
KEY_FLAGS = 6  # findings on page 1
READABLE = 6  # points. Figures that need smaller letters than this get a table of their own
LIMITS_NOTE = (
    "The limits are general warning levels, not rules for one industry. "
    "They suit banks, insurers and property developers less well."
)

Run = str | tuple[str, dict[str, Any]]  # words, or (words, how they look)


class Memo:
    # A design sets these.
    text_style: dict[str, Any] = {"font": "Arial", "size": 10, "color": "111111"}
    margins = (1.8, 1.8, 1.8, 1.7)  # left, right, top, bottom, in cm
    width = 17.4  # cm between the margins
    high = "B3261E"
    grey = "6E6E6E"
    small_style: dict[str, Any] = {"size": 8}  # sources and notes, always grey
    subheading_style: dict[str, Any] = {"bold": True, "size": 11}
    table_style: dict[str, Any] = {"size": 9}
    table_lines = ("111111", "D9D9D9")  # above and below the heading, under the other rows
    table_line_width = 6  # of the heading, in eighths of a point
    footer_line = ""  # colour of a line above the footer
    unit_first = True  # the unit of the figures is above the findings, not after them
    names: dict[str, str] = {}  # sections that this design calls something else

    def __init__(self, case: Case):
        import docx
        from docx.oxml.ns import qn
        from docx.shared import Cm, Pt

        self.case, self.story = case, Story(case)
        self.figures_later = False  # True if the key figures are too long for page 1
        self.doc = docx.Document()
        self.doc.core_properties.title = clean(f"Credit due diligence memo: {case.borrower}")[:250]
        self.doc.core_properties.author = "Fine Print"
        section = self.doc.sections[0]
        section.page_width, section.page_height = Cm(21), Cm(29.7)
        section.left_margin, section.right_margin, section.top_margin, section.bottom_margin = (Cm(m) for m in self.margins)
        section.header_distance = section.footer_distance = Cm(0.9)
        normal = self.doc.styles["Normal"]
        normal.font.name, normal.font.size = self.text_style["font"], Pt(self.text_style["size"])
        normal.element.rPr.rFonts.set(qn("w:eastAsia"), CHINESE_FONT)
        normal.paragraph_format.space_before = normal.paragraph_format.space_after = Pt(0)
        normal.paragraph_format.line_spacing = 1.0
        for level in (1, 2):  # real headings, so Word can list them. text() sets how they look
            heading = self.doc.styles[f"Heading {level}"]
            fonts = heading.element.rPr.rFonts
            for key in [k for k in fonts.attrib if k.endswith("Theme")]:
                del fonts.attrib[key]  # theme fonts would win over ours
            fonts.set(qn("w:eastAsia"), CHINESE_FONT)
        for setting in self.doc.settings.element.iter(qn("w:compatSetting")):
            if setting.get(qn("w:name")) == "compatibilityMode":
                setting.set(qn("w:val"), "15")  # an older mode moves a table to the left by the space inside its first cell
        self.setup()
        self.footer(section.footer)

    def setup(self) -> None:
        """For a design that needs another kind of page."""

    def build(self) -> None:
        self.first_page()
        self.findings()
        self.warning_signs()
        self.questions()
        self.discussion()
        self.coverage()
        self.how_it_was_made()
        self.appendix()

    # Every design draws these

    def first_page(self) -> None:
        raise NotImplementedError

    def section(self, title: str, new_page: bool = False) -> tuple[Any, float]:
        """Start a section. Returns where its content goes, and how wide that is in cm."""
        raise NotImplementedError

    def finding(self, into, width: float, number: int, finding: Finding, quotes: list[Citation], notes: str, is_first: bool) -> None:
        """One finding with its quotes. quotes[0] is what one document says, quotes[1] is the other."""
        raise NotImplementedError

    # Text

    def text(self, into, *runs: Run, heading: int = 0, **style: Any):
        """A new paragraph. before, after: points. line: line height, 1.0 is single. align: r or ctr.

        track is extra space between letters in points, mark is the colour of a highlighter,
        strike draws a line through the words, over and under are the colour of a line.
        """
        paragraph = into.add_paragraph()
        if heading and into is self.doc:
            paragraph.style = self.doc.styles[f"Heading {heading}"]
        self.write(paragraph, *runs, **style)
        return paragraph

    def write(self, paragraph, *runs: Run, **style: Any) -> None:
        from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
        from docx.shared import Cm, Pt

        look = {**self.text_style, **style}
        layout = paragraph.paragraph_format
        layout.space_before, layout.space_after = Pt(look.get("before", 0)), Pt(look.get("after", 0))
        layout.line_spacing = look.get("line", 1.0)
        layout.keep_with_next = look.get("keep", False)
        if "align" in look:
            paragraph.alignment = {"r": WD_ALIGN_PARAGRAPH.RIGHT, "ctr": WD_ALIGN_PARAGRAPH.CENTER}[look["align"]]
        if "tab" in look:
            layout.tab_stops.add_tab_stop(Cm(look["tab"]), WD_TAB_ALIGNMENT.RIGHT)
        for side, width in (("over", "top"), ("under", "bottom")):
            if side in look:
                self._paragraph_line(paragraph, width, look[side], look.get("line_width", 6), look.get("line_space", 4))
        for run in runs:
            words, own = (run, {}) if isinstance(run, str) else run
            if words:
                self._run(paragraph.add_run(clean(words)), {**look, **own})

    @staticmethod
    def _run(run, look: dict[str, Any]) -> None:
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        from docx.shared import Pt, RGBColor

        font = run.font
        font.name, font.size = look["font"], Pt(look["size"])
        run._r.rPr.rFonts.set(qn("w:eastAsia"), CHINESE_FONT)
        font.bold, font.italic = look.get("bold", False), look.get("italic", False)
        font.color.rgb = RGBColor.from_string(look["color"])
        if look.get("strike"):
            font.strike = True
        if look.get("track"):
            space = OxmlElement("w:spacing")
            space.set(qn("w:val"), str(round(look["track"] * 20)))
            run._r.rPr.find(qn("w:color")).addnext(space)
        if look.get("mark"):
            shade = OxmlElement("w:shd")
            for name, value in (("val", "clear"), ("color", "auto"), ("fill", look["mark"])):
                shade.set(qn(f"w:{name}"), value)
            run._r.rPr.append(shade)

    @staticmethod
    def _paragraph_line(paragraph, side: str, color: str, width: int, space: int) -> None:
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn

        borders, line = OxmlElement("w:pBdr"), OxmlElement(f"w:{side}")
        for name, value in (("val", "single"), ("sz", str(width)), ("space", str(space)), ("color", color)):
            line.set(qn(f"w:{name}"), value)
        borders.append(line)
        properties = paragraph._p.get_or_add_pPr()
        after = [qn(f"w:{n}") for n in ("shd", "tabs", "spacing", "ind", "jc", "rPr")]
        next_one = next((e for e in properties if e.tag in after), None)
        properties.append(borders) if next_one is None else next_one.addprevious(borders)

    def gap(self, into, points: float = 1) -> None:
        """An empty line of an exact height. Word also needs one after a table in a cell."""
        from docx.enum.text import WD_LINE_SPACING
        from docx.shared import Pt

        layout = into.add_paragraph().paragraph_format
        layout.line_spacing_rule, layout.line_spacing = WD_LINE_SPACING.EXACTLY, Pt(points)

    def new_page(self) -> None:
        from docx.enum.text import WD_BREAK

        self.gap(self.doc, 1)
        self.doc.paragraphs[-1].add_run().add_break(WD_BREAK.PAGE)

    def backdrop(self, paragraph, picture: bytes, x: float, y: float, width: float, height: float) -> None:
        """A picture behind the text, in cm from this paragraph. Every reader measures that the same way."""
        from io import BytesIO

        from docx.oxml import parse_xml
        from docx.oxml.ns import nsdecls, qn
        from docx.shared import Cm

        inline = paragraph.add_run().add_picture(BytesIO(picture), Cm(width), Cm(height))._inline
        inline.docPr.set("descr", "")  # decoration
        place = "".join(
            f'<wp:position{axis} relativeFrom="{start}"><wp:posOffset>{Cm(at)}</wp:posOffset></wp:position{axis}>'
            for axis, start, at in (("H", "column", x), ("V", "paragraph", y))
        )
        anchor = parse_xml(
            f'<wp:anchor {nsdecls("wp", "a", "r")} distT="0" distB="0" distL="0" distR="0" simplePos="0" relativeHeight="0" '
            f'behindDoc="1" locked="0" layoutInCell="1" allowOverlap="1"><wp:simplePos x="0" y="0"/>{place}'
            f'<wp:extent cx="{Cm(width)}" cy="{Cm(height)}"/><wp:effectExtent l="0" t="0" r="0" b="0"/><wp:wrapNone/></wp:anchor>'
        )
        for name in ("wp:docPr", "wp:cNvGraphicFramePr", "a:graphic"):
            anchor.append(inline.find(qn(name)))
        inline.getparent().replace(inline, anchor)

    # Boxes. All sizes are in cm

    def grid(self, into, widths: list[float], indent: float = 0):
        """An empty table without lines. Add rows with row()."""
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        from docx.shared import Cm

        size = {"width": Cm(sum(widths))} if hasattr(into, "is_linked_to_previous") else {}  # a header needs it
        table = into.add_table(rows=0, cols=len(widths), **size)
        if (after := table._tbl.getnext()) is not None and after.tag == qn("w:p"):
            after.getparent().remove(after)  # python-docx adds an empty line in a cell. finish() adds a thin one
        table.autofit = False
        for column, width in zip(table.columns, widths):
            column.width = Cm(width)
        properties = table._tbl.tblPr
        start = OxmlElement("w:tblInd")
        start.set(qn("w:w"), str(_twips(indent)))
        start.set(qn("w:type"), "dxa")
        properties.find(qn("w:tblLayout")).addprevious(start)
        margins = OxmlElement("w:tblCellMar")
        for side in ("left", "right"):
            edge = OxmlElement(f"w:{side}")
            edge.set(qn("w:w"), "0")
            edge.set(qn("w:type"), "dxa")
            margins.append(edge)
        properties.find(qn("w:tblLayout")).addnext(margins)
        table.widths = widths
        return table

    def row(self, table, *looks: dict[str, Any], height: float = 0, exact: bool = False, split: bool = False, span: int = 0) -> list:
        """A new row. Each look is one cell: fill, pad (top, left, bottom, right in cm), valign,
        and top, left, bottom, right for lines, as (colour, width in eighths of a point).

        split: the row may continue on the next page. span: the first cell covers this many columns.
        """
        from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_ROW_HEIGHT_RULE
        from docx.oxml import OxmlElement
        from docx.shared import Cm

        added = table.add_row()
        if not split:
            added._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        if height:
            added.height = Cm(height)
            added.height_rule = WD_ROW_HEIGHT_RULE.EXACTLY if exact else WD_ROW_HEIGHT_RULE.AT_LEAST
        widths = list(table.widths)
        cells = list(added.cells)
        if span:
            cells = [cells[0].merge(cells[span - 1]), *cells[span:]]
            widths = [sum(widths[:span]), *widths[span:]]
        for cell, width, look in zip(cells, widths, [*looks, *[{}] * len(cells)]):
            cell.width = Cm(width)
            self._cell(cell, look)
            cell.vertical_alignment = {
                "top": WD_CELL_VERTICAL_ALIGNMENT.TOP, "center": WD_CELL_VERTICAL_ALIGNMENT.CENTER,
                "bottom": WD_CELL_VERTICAL_ALIGNMENT.BOTTOM,
            }[look.get("valign", "top")]
            for paragraph in list(cell.paragraphs):  # text() adds its own, see finish()
                cell._tc.remove(paragraph._p)
        return cells

    @staticmethod
    def _cell(cell, look: dict[str, Any]) -> None:
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn

        properties = cell._tc.get_or_add_tcPr()
        borders = OxmlElement("w:tcBorders")
        for side in ("top", "left", "bottom", "right"):
            if side in look:
                color, width = look[side]
                line = OxmlElement(f"w:{side}")
                for name, value in (("val", "single"), ("sz", str(width)), ("space", "0"), ("color", color)):
                    line.set(qn(f"w:{name}"), value)
                borders.append(line)
        if len(borders):
            properties.append(borders)
        if "fill" in look:
            shade = OxmlElement("w:shd")
            for name, value in (("val", "clear"), ("color", "auto"), ("fill", look["fill"])):
                shade.set(qn(f"w:{name}"), value)
            properties.append(shade)
        margins = OxmlElement("w:tcMar")
        for side, size in zip(("top", "left", "bottom", "right"), look.get("pad", (0, 0, 0, 0))):
            edge = OxmlElement(f"w:{side}")
            edge.set(qn("w:w"), str(_twips(size)))
            edge.set(qn("w:type"), "dxa")
            margins.append(edge)
        properties.append(margins)

    def finish(self) -> None:
        """Word cannot open a table without rows, or a cell that is empty or ends with a table."""
        from docx.table import _Cell

        parts = [self.doc.element.body]
        for section in self.doc.sections:
            used = [section.header, section.footer]
            if section.different_first_page_header_footer:
                used += [section.first_page_header, section.first_page_footer]
            parts += [part._element for part in used if not part.is_linked_to_previous]  # asking an unused one would make it
        word = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        for part in parts:
            for table in list(part.iter(f"{word}tbl")):
                if table.find(f"{word}tr") is None:
                    table.getparent().remove(table)
            for cell in part.iter(f"{word}tc"):
                if cell[-1].tag != f"{word}p":
                    self.gap(_Cell(cell, self.doc._body), 1)

    def bar(self, into, share: float, width: float, height: float, color: str, rest: str = "") -> None:
        """A bar that is this share of the width. rest: the colour of the part that is not filled."""
        full = max(0.02, min(1, share)) * width
        widths = [full] if width - full < 0.02 else [full, width - full]
        looks = [{"fill": color}, {"fill": rest} if rest else {}]
        self.row(self.grid(into, widths), *looks, height=height, exact=True)

    def value_bar(self, into, share: float | None, value: str, widths: tuple[float, float], bar: float, height: float,
                  tall: float, color: str, rest: str = "", **style: Any) -> None:
        """A bar with its figure behind it."""
        left, right = self.row(self.grid(into, list(widths)), {"valign": "center"}, {"valign": "center", "pad": (0, 0.1, 0, 0)}, height=tall)
        if share is None:
            self.text(left, "not drawn", **self.small_style, color=self.grey)
        else:
            self.bar(left, share, bar, height, color, rest)
        self.text(right, value, color=color, **style)
        self.gap(into, 2)

    # Tables with a heading

    def table(self, into, width: float, shares: list[float], heads: list[str] | None = None, right=(), **style: Any):
        """shares: how much of the width each column gets. right: columns with figures."""
        from docx.oxml import OxmlElement

        table = self.grid(into, [width * s / sum(shares) for s in shares])
        table.line = style.pop("rule", self.table_lines[1]), 4  # under every row
        table.right, table.look = right, {**self.table_style, **style}
        table.pad = (0.08, 0.05, 0.08, 0.05 if right else 0.12)
        if heads:
            line = (self.table_lines[0], self.table_line_width)
            cells = self.row(table, *[{"top": line, "bottom": line, "pad": table.pad}] * len(shares))
            for n, (cell, head) in enumerate(zip(cells, heads)):
                align = {"align": "r"} if n in right else {}
                self.text(cell, head, keep=True, **{**table.look, "bold": True, "color": self.grey}, **align)
            cells[0]._tc.getparent().get_or_add_trPr().append(OxmlElement("w:tblHeader"))
        return table

    def add(self, table, *values: Run) -> list:
        """A row of a table() with one text in each column."""
        cells = self.row(table, *[{"bottom": table.line, "pad": table.pad}] * len(values))
        for n, (cell, value) in enumerate(zip(cells, values)):
            align = {"align": "r"} if n in table.right else {}
            self.text(cell, value, **table.look, **align)
        return cells

    @staticmethod
    def keep_together(table) -> None:
        """Do not split a short table over two pages."""
        for row in table.rows[:-1]:
            for paragraph in (p for cell in row.cells for p in cell.paragraphs):
                paragraph.paragraph_format.keep_with_next = True

    def red(self, words: str) -> Run:
        return words, {"bold": True, "color": self.high}

    def severity(self, word: str) -> Run:
        return self.red(word) if word == "high" else word

    def small(self, into, *runs: Run, **style: Any):
        return self.text(into, *runs, **{**self.small_style, "color": self.grey, **style})

    def source(self, into, citation: Citation, **style: Any):
        """Where a quote is printed."""
        return self.small(into, place(citation), **style)

    def link(self, into, url: str) -> None:
        """A web address as a link. The address is shown, so it also works on paper."""
        from docx.opc.constants import RELATIONSHIP_TYPE
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn

        paragraph = self.text(into, url, **self.table_style)
        run = paragraph.runs[-1]
        run.underline = True
        if not url.startswith(("https://", "http://")):
            return
        link = OxmlElement("w:hyperlink")
        link.set(qn("r:id"), self.doc.part.relate_to(clean(url), RELATIONSHIP_TYPE.HYPERLINK, is_external=True))
        paragraph._p.replace(run._r, link)
        link.append(run._r)

    def bullet(self, into, *runs: Run, **style: Any) -> None:
        from docx.shared import Cm

        paragraph = self.text(into, "•  ", *runs, **{"after": 3, "line": 1.1, **style})
        paragraph.paragraph_format.left_indent, paragraph.paragraph_format.first_line_indent = Cm(0.4), Cm(-0.4)

    # Footer

    def footer(self, footer, color: str = "") -> None:
        label = "SAMPLE, prepared answers. Not a result of the agent."
        if not self.case.is_sample:
            label = f"{shorten(self.case.borrower, 45)}  |  Confidential. AI-assisted, with human review"
        paragraph = footer.paragraphs[0]
        paragraph.style = self.doc.styles["Normal"]
        look = {**self.small_style, "color": color or self.grey}
        line = {"over": self.footer_line, "line_width": 4, "line_space": 6} if self.footer_line else {}
        self.write(paragraph, f"{label}\t", tab=self.width, **look, **line)
        self._field(paragraph, "PAGE", look)
        self.write_more(paragraph, " of ", look)
        self._field(paragraph, "NUMPAGES", look)

    def write_more(self, paragraph, words: str, look: dict[str, Any]) -> None:
        self._run(paragraph.add_run(words), {**self.text_style, **look})

    def _field(self, paragraph, code: str, look: dict[str, Any]) -> None:
        """A number that Word fills in, such as the page number."""
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn

        for kind in ("begin", None, "end"):
            run = paragraph.add_run()
            self._run(run, {**self.text_style, **look})
            part = OxmlElement("w:fldChar" if kind else "w:instrText")
            if kind:
                part.set(qn("w:fldCharType"), kind)
            else:
                part.text = code
            run._r.append(part)

    # Parts of page 1 that several designs use

    def flags(self) -> list[tuple[int, Finding, str]]:
        """The findings to read first, with one or two sentences each."""
        return [
            (n, f, shorten(words, 200) + ("" if f.severity == "high" else f" ({f.severity} severity)"))
            for n, f, words in self.story.flags(KEY_FLAGS)
        ]

    def more_flags(self) -> str:
        """What to say if page 1 does not show every serious finding."""
        shown = self.case.most_serious(KEY_FLAGS)
        if not shown:
            return NO_FINDINGS
        more = self.story.counts["high"] - sum(f.severity == "high" for _, f in shown)
        return f"{more} more with high severity on the next pages." if more else ""

    def figures_table(self, into, width: float, shares: tuple[float, float, float, float], **style: Any) -> None:
        """The headline figures. A figure that does not match is red.

        If they would be too small to read here, they get a page-wide table before the findings.
        """
        figures = self.case.key_figures
        now, before = self.story.years()
        columns = [("", [f.label for f in figures], shares[0])]
        if any(f.claimed for f in figures):
            columns.append(("Applied", [f.claimed.text if f.claimed else "" for f in figures], shares[1]))
        columns.append((now, [f.current for f in figures], shares[2]))
        if any(f.prior for f in figures):
            columns.append((before, [f.prior or "not read" for f in figures], shares[3]))

        look = {**self.text_style, **self.table_style, **style}
        for _, printed, share in columns[1:]:  # long figures get smaller letters, never a second line
            room = (width * share / sum(c[2] for c in columns) - 0.1) / 2.54  # inches
            look["size"] = min(fit_size(p, room, 1, look["size"], 5, look["font"], True) for p in printed)
        if look["size"] < READABLE and width < 10:
            self.figures_later = True
            self.text(into, "On the next page, because the figures are long.", **self.small_style, color=self.grey)
            return
        heads = [c[0] for c in columns]
        table = self.table(into, width, [c[2] for c in columns], heads, right=range(1, len(heads)), **{**style, "size": look["size"]})
        for n, figure in enumerate(figures):
            values: list[Run] = [printed[n] for _, printed, _ in columns]
            if "Applied" in heads and figure.claimed and figure.claimed.differs:
                values[1] = self.red(figure.claimed.text)
            if len(heads) > 1 and heads[-1] == before:
                values[-1] = (columns[-1][1][n], {"color": self.grey})
            self.add(table, *values)
        self.keep_together(table)

    def figures_note(self, unit: bool = False) -> str:
        """Where the figures are printed, and what red means."""
        if not self.case.key_figures:
            return "No headline figures could be read safely from the accounts."
        parts: dict[str, list[str]] = {}
        for f in self.case.key_figures:
            parts.setdefault(places([f.citation]), []).append(f.label)
        printed = "; ".join(f"{where}: {', '.join(labels)}" for where, labels in parts.items())
        note = f"{printed}. Code checked every figure against its page."
        if any(f.claimed for f in self.case.key_figures):
            note += " Applied: the figure in the application."
        note += self.story.red_note
        return f"{self.story.unit}. {note}" if unit and self.story.unit else note

    # Findings

    def findings(self) -> None:
        if self.figures_later:
            self.figures_page()
        into, width = self.section("What does not match, or was left out", new_page=not self.figures_later)
        found = self.case.numbered(calculated=False)
        if not found:
            self.text(into, "Nothing was confirmed.")
            return
        if self.story.unit and self.unit_first:
            self.unit_note(into, after=6, keep=True)
        for position, (number, finding) in enumerate(found):
            quotes, notes = self._quotes_and_notes(number, finding)
            self.finding(into, width, number, finding, quotes, notes, position == 0)
        if self.story.unit and not self.unit_first:
            self.unit_note(into, before=6)

    def unit_note(self, into, **style: Any) -> None:
        self.small(into, f"The accounts are in {self.story.unit}. A figure without a unit is written as the document prints it.", **style)

    def figures_page(self) -> None:
        """The key figures, if they are not on page 1."""
        into, width = self.section("Key figures", new_page=True)
        self.figures_table(into, width, (6, 3.8, 3.8, 3.8))
        self.small(into, self.story.unit, before=4)

    def _quotes_and_notes(self, number: int, finding: Finding) -> tuple[list[Citation], str]:
        case = self.case
        same = case.same_evidence(number)
        earlier = [n for n in same if n < number]
        shown = {(c.source_id, c.locator, c.quote) for n in earlier for c in case.findings[n - 1].citations}
        quotes = [c for c in finding.citations if (c.source_id, c.locator, c.quote) not in shown]
        if finding.type == "contradiction" and len(quotes) > 2:  # the document that disagrees comes second
            other = next((c for c in quotes[1:] if c.source_id != quotes[0].source_id), quotes[1])
            quotes = [quotes[0], other, *[c for c in quotes[1:] if c is not other]]
        notes = []
        if finding.type == "missing" or not finding.citations:
            notes.append(f"Documents searched: {', '.join(finding.documents_searched) or 'none recorded'}.")
            if case.unread_files():
                notes.append("Some pages could not be read, so it may still be disclosed there.")
        if finding.finding_id in case.doubted:
            is_unsure = case.handling.get(finding.finding_id) == "unsure"
            who = "It was kept without asking the reviewer" if is_unsure else "The reviewer kept it"
            notes.append(f"The second AI check did not fully back this one. {who}, so read the quotes closely.")
        if len(quotes) < len(finding.citations):
            notes.append(f"Same evidence as finding {joined(earlier)}, so the quote is not repeated here.")
        elif same:
            notes.append(f"See also finding {joined(same)}.")
        return quotes, " ".join(notes)

    def facts(self, finding: Finding) -> str:
        """'High severity  |  Contradiction  |  Sources disagree  |  Checked by the reviewer'."""
        parts = [f"{finding.severity.capitalize()} severity", TYPE_WORDS[finding.type], STATUS_WORDS[finding.status]]
        return "  |  ".join([*parts, self.case.checked(finding)])

    @staticmethod
    def in_twos(quotes: list[Citation]) -> list[tuple[Citation, Citation | None]]:
        return [(quotes[n], quotes[n + 1] if n + 1 < len(quotes) else None) for n in range(0, len(quotes), 2)]

    # Sections that are the same in every design, apart from how text and tables look

    def warning_signs(self) -> None:
        found = self.story.calculated
        if not found:
            return
        into, width = self.section("Warning signs in the accounts")
        table = self.table(into, width, [1.0, 8.0, 2.9, 3.2, 2.3], ["No.", "Warning sign", "Result", "Flagged when", "Severity"])
        rules, unit = load_rules(), self.story.unit
        for number, finding in found:
            result, no = split_result(finding.explanation), (str(number), {"bold": True})
            severity = self.severity(finding.severity)
            if result is None:  # a new kind of sentence is shown whole, never dropped
                self.add(table, no, finding.explanation, "", "", severity)
                continue
            words = self.red(result.result) if finding.severity == "high" else result.result
            cells = self.add(table, no, result.title, words, result.limit, severity)
            rule = rules.get(finding.check_id or "")
            if rule and rule.rule_id != "significant_change":
                assumed = " The appendix says what was assumed." if assumptions(result, rule, unit) else ""
                self.small(cells[1], rule.description + assumed)
        words = f"Code worked these out from the accounts. {LIMITS_NOTE} The appendix has the figures and the quotes."
        self.small(into, words, before=4)

    def questions(self) -> None:
        into, width = self.section("Questions for the borrower")
        asked = self.case.questions()
        if not asked:
            self.text(into, "None.")
            return
        titles = {n: f.title for n, f in self.case.numbered()}
        table = self.table(into, width, [1.0, 13.7, 2.7], ["", "Question", "Finding"])
        for position, (numbers, question) in enumerate(asked, 1):
            cells = self.add(table, (str(position), {"bold": True}), question, joined(numbers))
            if len(numbers) > 1:  # "What caused this change" needs to say which one
                shared = commonprefix([titles[n] for n in numbers]).rpartition(" ")[0]
                self.small(cells[1], "About: " + "; ".join(titles[n].removeprefix(shared).strip() for n in numbers))

    def discussion(self) -> None:
        """What the user saved from the chat. Nothing at all if there is nothing."""
        points = points_for("memo", self.case.additions)
        if not points:
            return
        into, width = self.section(TITLE)
        self.small(into, ABOUT, before=3, after=4, keep=True)
        table = self.table(into, width, [1.4, 16.0], ["", "Point"])
        for point in points:
            long = len(point.text) + sum(len(c.quote) for c in point.citations) > 900  # longer than a page can hold
            number, cell = self.row(table, *[{"bottom": table.line, "pad": table.pad}] * 2, split=long)
            self.text(number, (point.label, {"bold": True}), **table.look)
            self.text(cell, point.text, **table.look)
            for cited in point.citations:
                self.text(cell, f"“{cited.quote}”", **{**table.look, "color": self.grey, "before": 3, "keep": True})
                self.source(cell, cited)
            if not point.citations:
                self.small(cell, NOT_CHECKED, before=2)

    def subheading(self, into, words: str) -> None:
        self.text(into, words, heading=2, keep=True, **{"before": 10, "after": 4, **self.subheading_style})

    def coverage(self) -> None:
        case = self.case
        into, width = self.section("What was checked")
        self.subheading(into, "Sources")
        if case.files:
            table = self.table(into, width, [6.0, 3.0, 4.0, 4.0], ["Uploaded file", "Pages read", "Pages cited", "Problem"])
            for file in case.files:
                read: Run = f"{file.pages_read} of {file.pages}" if file.pages else "not read"
                if file in case.unread_files():
                    read = self.red(read)
                self.add(table, file.name, read, joined(case.pages_cited(file.name)) or "none", file.note or "None")
            if len(case.files) < 8:
                self.keep_together(table)
        if web := case.web_sources():
            self.gap(into, 8)
            table = self.table(into, width, [10.0, 4.0, 3.0], ["Web page", "Type", "Read on"])
            for c in web:
                cells = self.row(table, *[{"bottom": table.line, "pad": table.pad}] * 3)
                self.link(cells[0], c.source_id)
                self.text(cells[1], TIER_WORDS.get(c.tier or 0, "unknown"), **table.look)
                self.text(cells[2], f"{c.retrieved_at.astimezone():%d %b %Y}", **table.look)

        covered = {k: v for k, v in case.not_checked.items() if v.startswith("already covered by")}
        open_checks = {k: v for k, v in case.not_checked.items() if k not in covered}
        self.subheading(into, "Not checked")
        if open_checks:
            self.text(into, "Nobody has cleared these. Check them by hand.", after=4, keep=True)
            table = self.table(into, width, [6.0, 11.0], ["Check", "Why it was not done"])
            for name, reason in open_checks.items():
                self.add(table, check_name(name), capital(name_rules(reason)))
        else:
            self.text(into, "The agent did not report any check that it had to skip.")

        self.subheading(into, "Checked, nothing flagged")
        results = {k: split_result(v) for k, v in case.passed.items()}
        if any(results.values()) or covered:
            table = self.table(into, width, [8.0, 4.0, 5.0], ["Looked for", "Result", "Would be flagged when"])
            for result in filter(None, results.values()):
                self.add(table, result.title, result.result, result.limit)
            for name, reason in covered.items():
                self.add(table, check_name(name), capital(name_rules(reason)), "")
            self.gap(into, 6)
        for name, text in case.passed.items():
            if results[name]:
                continue
            start = "" if _is_claim_id(name) else f"{check_name(name)}: "
            if name == "read for, none reported":
                start = "The agent looked for these while reading and reported none: "
            self.bullet(into, start + text)
        if not case.passed:
            self.text(into, "None.")

        if case.measures:
            self.subheading(into, "Other ratios, not judged")
            self.text(into, "There is no credible limit for these, so the agent only shows them.", after=4, keep=True)
            table = self.table(into, width, [10.0, 3.5, 3.5], ["Ratio", "Latest year", "Year before"], right=(1, 2))
            for name, text in case.measures.items():
                now, _, before = text.partition(", last year ")
                self.add(table, name, now, before)
            self.keep_together(table)

    def how_it_was_made(self) -> None:
        case, review = self.case, self.case.review
        into, width = self.section("How this memo was made")
        body: dict[str, Any] = {"after": 5, "line": 1.1}
        self.text(
            into, f"Review {case.run_id}, {self.story.date}. An AI model ({case.model}) read the documents and suggested the results. "
            "Code checked that each quote is on the page it cites, did all the calculations and built this file. "
            "The memo does not recommend whether to lend.", **body,
        )
        self.text(into, "“Backed by independent sources” means that the sources agree. It does not prove that they are right.", **body)
        if any("(scan)" in c.locator for f in case.findings for c in f.citations):
            self.text(into, "A page marked (scan) was read from a picture by a program. Check its figures against the original.", **body)
        self.subheading(into, "Human review")
        if case.is_sample:
            self.text(into, "This is a practice run with prepared answers, so it is not a real review. " + review.words(), **body)
        else:
            words = review.words()
            if review.shown and review.seconds >= 1:
                minutes, each = review.seconds / 60, review.seconds / review.shown
                spent = f"{minutes:.0f} minutes" if minutes >= 2 else f"{review.seconds:.0f} seconds"
                words += f" That took {spent}"
                # With results kept without asking, the time was also spent on reading those.
                words += "." if review.automatic or review.unsure else f", or about {max(1, round(each))} seconds for each result."
            self.text(into, words, **body)
        if review.automatic or review.unsure:
            self.text(
                into, "“Kept automatically” means that no check raised a doubt. “Not fully confirmed” means that a check did, but "
                "the result is not of high severity. The reviewer was shown all of them before this memo was written.", **body,
            )
        if case.removed:
            self.text(into, "Removed by the reviewer:", after=2, keep=True)
            for text in case.removed:
                self.bullet(into, text)
        self.subheading(into, "Sign-off")
        table = self.table(into, width, [4.0, 13.0], size=11)
        for label in ("Name", "Position", "Date", "Signature"):
            self.add(table, label, "")
        self.keep_together(table)

    def appendix(self) -> None:
        """The evidence for the calculated findings, so the list of warning signs can stay short."""
        found = self.story.calculated
        if not found:
            return
        into, width = self.section("Appendix: figures behind the warning signs", new_page=True)
        rules, unit = load_rules(), self.story.unit
        size = self.table_style["size"] - 0.5
        table = self.table(into, width, [1.0, 5.8, 10.2], ["No.", "Figures used", "Where they are printed"], size=size)
        for number, finding in found:
            result = split_result(finding.explanation)
            quotes: dict[str, list[str]] = {}
            for c in finding.citations:
                quotes.setdefault(f"{c.source_id}, {c.locator}", []).append(f"“{c.quote}”")
            cells = self.row(table, *[{"bottom": table.line, "pad": table.pad}] * 3)
            self.text(cells[0], (str(number), {"bold": True}), **table.look)
            self.text(cells[1], capital(result.figures) if result else finding.title, **table.look)
            if result and (assumed := assumptions(result, rules.get(finding.check_id or ""), unit)):
                self.small(cells[1], assumed)
            for where, words in quotes.items():
                self.text(cells[2], (f"{where}: ", {"bold": True}), "; ".join(words), after=2, **table.look)
        self.subheading(into, "Where the limits come from")
        for rule_id in dict.fromkeys(f.check_id for _, f in found):
            if rule := rules.get(rule_id or ""):
                self.bullet(into, (f"{rule.title}: ", {"bold": True}), rule.source, size=size)


def joined(numbers: list[int]) -> str:
    """[18, 19, 20, 25] becomes "18 to 20, 25"."""
    runs: list[list[int]] = []
    for n in numbers:
        if runs and n == runs[-1][-1] + 1:
            runs[-1].append(n)
        else:
            runs.append([n])
    return ", ".join(f"{r[0]} to {r[-1]}" if len(r) > 2 else ", ".join(map(str, r)) for r in runs)


def _twips(cm: float) -> int:
    return round(cm * 1440 / 2.54)


def assumptions(result: Result, rule: Rule | None, unit: str) -> str:
    """What the ratio step added to the rule's own words, such as an assumed interest rate."""
    note = result.note.replace(rule.description if rule else "", "")
    return note.replace(f"Amounts in {unit}.", "").strip() if unit else note.strip()


def _is_claim_id(name: str) -> bool:
    return re.fullmatch(r"c\d+", name) is not None
