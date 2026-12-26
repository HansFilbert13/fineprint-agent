"""Memo output (Word and PDF). AREA 5 owns this folder.

Built by code, never by the LLM: the agent returns structured findings and this
module lays them out. The memo never says whether to lend. That is the bank's call.
"""
from __future__ import annotations

import shutil
import subprocess
from os.path import commonprefix
from pathlib import Path

from fineprint import config
from fineprint.contract import Finding, Rule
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
from fineprint.outputs.chart import draw_chart
from fineprint.tools.finance import load_rules

# Change these to restyle the memo. One entry per template in the dropdown.
TEMPLATES = {
    "bren": {
        "font": "Calibri",
        "chinese_font": "Microsoft JhengHei",
        "dark": "1F3A5F",
        "light": "A9BCD3",
        "claimed": "D98C5F",
        "panel": "EEF3F8",
        "grey": "5F6B7A",
        "line": "C9D1DA",
        "high": "B3261E",
        "medium": "9A5B00",
        "low": "4A6741",
    },
}
KEY_FLAGS = 6  # findings in the box on page 1
LIMITS_NOTE = (
    "The limits are general warning levels, not rules for one industry. "
    "They suit banks, insurers and property developers less well."
)


def build_memo(case: Case, template: str = "bren", folder: str | Path | None = None) -> str:
    """Write the memo as a Word file and return its path."""
    if template not in TEMPLATES:
        raise ValueError(f"unknown template '{template}'. Choose from {sorted(TEMPLATES)}")
    memo = _Memo(TEMPLATES[template], case)
    memo.first_page()
    memo.findings()
    memo.warning_signs()
    memo.questions()
    memo.coverage()
    memo.how_it_was_made()
    memo.appendix()
    folder = Path(folder or config.RUN_DIR)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{case.run_id}-memo.docx"
    memo.doc.save(str(path))
    return str(path)


def to_pdf(path: str | Path) -> str | None:
    """Make a PDF copy next to a Word or PowerPoint file. None if LibreOffice cannot do it."""
    mac = "/Applications/LibreOffice.app/Contents/MacOS/soffice"
    program = shutil.which("soffice") or (mac if Path(mac).exists() else None)
    if program is None:
        return None
    path = Path(path)
    try:
        subprocess.run(
            [program, "--headless", "--convert-to", "pdf", "--outdir", str(path.parent), str(path)],
            check=True, capture_output=True, timeout=180,
        )
    except subprocess.SubprocessError:
        return None
    pdf = path.with_suffix(".pdf")
    return str(pdf) if pdf.exists() else None


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]


def _count(number: int, word: str) -> str:
    return f"{number} {word}" if number == 1 else f"{number} {word}s"


def _joined(numbers: list[int]) -> str:
    """[18, 19, 20, 25] becomes "18 to 20, 25"."""
    runs: list[list[int]] = []
    for n in numbers:
        if runs and n == runs[-1][-1] + 1:
            runs[-1].append(n)
        else:
            runs.append([n])
    return ", ".join(f"{r[0]} to {r[-1]}" if len(r) > 2 else ", ".join(map(str, r)) for r in runs)


class _Memo:
    """Small helpers around python-docx, then one method for each section."""

    def __init__(self, style: dict, case: Case):
        import docx
        from docx.oxml.ns import qn
        from docx.shared import Cm, Pt

        self.style, self.case = style, case
        self.doc = docx.Document()
        self.doc.core_properties.title = clean(f"Credit due diligence memo: {case.borrower}")[:250]
        self.doc.core_properties.author = "Fine Print"
        section = self.doc.sections[0]
        section.page_width, section.page_height = Cm(21), Cm(29.7)
        section.left_margin = section.right_margin = Cm(2)
        section.top_margin = section.bottom_margin = Cm(1.8)
        self.width = 17.0  # cm between the margins
        normal = self.doc.styles["Normal"]
        normal.font.name, normal.font.size = style["font"], Pt(11)
        normal.element.rPr.rFonts.set(qn("w:eastAsia"), style["chinese_font"])
        normal.paragraph_format.space_after = Pt(6)
        for level, size in ((1, 15), (2, 12)):
            heading = self.doc.styles[f"Heading {level}"]
            heading.font.name, heading.font.size, heading.font.bold = style["font"], Pt(size), True
            heading.font.color.rgb = self.color("dark")
            fonts = heading.element.rPr.rFonts
            for key in [k for k in fonts.attrib if k.endswith("Theme")]:
                del fonts.attrib[key]  # theme fonts would win over ours
            fonts.set(qn("w:eastAsia"), style["chinese_font"])
            heading.paragraph_format.space_before = Pt(18 if level == 1 else 12)
            heading.paragraph_format.space_after = Pt(4)
            heading.paragraph_format.keep_with_next = True
        self.footer(section)

    # Helpers

    def color(self, name: str):
        from docx.shared import RGBColor

        return RGBColor.from_string(self.style[name])

    def text(self, text: str, into=None, bold=False, color=None, size=None, italic=False, after=None):
        """Add text to a paragraph, or start a new paragraph."""
        from docx.shared import Pt

        paragraph = self.doc.add_paragraph() if into is None else into
        run = paragraph.add_run(clean(text))
        run.bold, run.italic = bold, italic
        if color:
            run.font.color.rgb = self.color(color)
        if size:
            run.font.size = Pt(size)
        if after is not None:
            paragraph.paragraph_format.space_after = Pt(after)
        return paragraph

    def field(self, paragraph, code: str) -> None:
        """A number that Word fills in, such as the page number."""
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        from docx.shared import Pt

        for kind in ("begin", None, "end"):
            run = paragraph.add_run()
            run.font.size, run.font.color.rgb = Pt(9), self.color("grey")
            part = OxmlElement("w:fldChar" if kind else "w:instrText")
            if kind:
                part.set(qn("w:fldCharType"), kind)
            else:
                part.text = code
            run._r.append(part)

    def footer(self, section) -> None:
        from docx.enum.text import WD_TAB_ALIGNMENT

        line = section.footer.paragraphs[0]
        line.paragraph_format.tab_stops.clear_all()
        line.paragraph_format.tab_stops.add_tab_stop(self.cm(self.width), WD_TAB_ALIGNMENT.RIGHT)
        label = "SAMPLE, not a result of the agent" if self.case.is_sample else "Confidential. AI-assisted, checked by a person"
        self.text(f"{shorten(self.case.borrower, 60)}  |  {label}\tPage ", line, color="grey", size=9)
        self.field(line, "PAGE")
        self.text(" of ", line, color="grey", size=9)
        self.field(line, "NUMPAGES")

    def table(self, widths: list[float], header: list[str] | None = None, right=()):
        from docx.enum.table import WD_TABLE_ALIGNMENT
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn

        table = self.doc.add_table(rows=0, cols=len(widths))
        table.alignment, table.autofit = WD_TABLE_ALIGNMENT.CENTER, False
        for column, width in zip(table.columns, widths):
            column.width = self.cm(width)
        borders = OxmlElement("w:tblBorders")
        for edge in ("top", "bottom", "insideH"):
            line = OxmlElement(f"w:{edge}")
            for key, value in (("val", "single"), ("sz", "4"), ("space", "0"), ("color", self.style["line"])):
                line.set(qn(f"w:{key}"), value)
            borders.append(line)
        table._tbl.tblPr.append(borders)
        table.widths, table.right = widths, right
        if header:
            cells = self.row(table, header, bold=True, color="dark", fill="panel")
            cells[0]._tc.getparent().get_or_add_trPr().append(OxmlElement("w:tblHeader"))
        return table

    @staticmethod
    def cm(value: float):
        from docx.shared import Cm

        return Cm(value)

    def row(self, table, values: list[str], bold=False, color=None, fill=None, size=10):
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        from docx.shared import Pt

        added = table.add_row()
        added._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        for n, (cell, value) in enumerate(zip(added.cells, values)):
            cell.width = self.cm(table.widths[n])
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.space_before = paragraph.paragraph_format.space_after = Pt(2)
            if n in table.right:
                paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            self.text(value, paragraph, bold=bold, color=color, size=size)
            if fill:
                shade = OxmlElement("w:shd")
                shade.set(qn("w:val"), "clear")
                shade.set(qn("w:fill"), self.style[fill])
                cell._tc.get_or_add_tcPr().append(shade)
        return added.cells

    @staticmethod
    def keep_together(table) -> None:
        """Do not split a short table over two pages."""
        for row in table.rows[:-1]:
            for paragraph in (p for cell in row.cells for p in cell.paragraphs):
                paragraph.paragraph_format.keep_with_next = True

    def paint(self, cell, color: str) -> None:
        """Make the words of a cell stand out."""
        for run in cell.paragraphs[0].runs:
            run.bold, run.font.color.rgb = True, self.color(color)

    def under(self, cell, text: str) -> None:
        """A second, smaller line in a cell."""
        from docx.shared import Pt

        line = cell.add_paragraph()
        line.paragraph_format.space_after = Pt(2)
        self.text(text, line, color="grey", size=9)

    def link(self, cell, url: str, size=10) -> None:
        """Put a link in a cell. The address is shown, so it also works on paper."""
        from docx.opc.constants import RELATIONSHIP_TYPE
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn

        paragraph = cell.paragraphs[0]
        run = self.text(url, paragraph, color="dark", size=size).runs[-1]
        run.underline = True
        if not url.startswith(("https://", "http://")):
            return
        link = OxmlElement("w:hyperlink")
        link.set(qn("r:id"), paragraph.part.relate_to(clean(url), RELATIONSHIP_TYPE.HYPERLINK, is_external=True))
        paragraph._p.replace(run._r, link)
        link.append(run._r)

    # Page 1

    def first_page(self) -> None:
        case = self.case
        if case.is_sample:
            self.text(
                "SAMPLE. Made with prepared answers instead of an AI model. Do not show it as a result of the agent.",
                bold=True, color="high", after=4,
            )
        self.text("Credit due diligence memo", color="grey", after=0)
        self.text(case.borrower, bold=True, color="dark", size=20, after=2)
        self.text(f"{case.created_at.astimezone():%d %B %Y}  |  Review {case.run_id}", color="grey", size=10)
        line = self.text("Loan requested: ", bold=True, after=8)
        if case.loan:
            quotes = "; ".join(f"“{c.quote}” ({c.source_id}, {c.locator})" for c in case.loan)
            self.text(quotes, line)
        else:
            self.text("the agent could not read an amount and a term from an application.", line)
        self.flags_box()
        self.key_figures()

    def flags_box(self) -> None:
        from docx.shared import Pt

        case, counts = self.case, self.case.counts()
        box = self.table([self.width])
        summary = ", ".join(f"{n} {severity}" for severity, n in counts.items() if n)
        title = _count(len(case.findings), "finding") + (f": {summary}" if summary else "")
        cell = self.row(box, [title], bold=True, color="dark", fill="panel", size=12)[0]
        shown = case.most_serious(KEY_FLAGS)
        for number, finding in shown:
            line = cell.add_paragraph()
            line.paragraph_format.space_after = Pt(2)
            self.text(f"{number}. ", line, bold=True)
            self.text(shorten(finding.title, 90), line)
            result = split_result(finding.explanation)
            if result:
                self.text(f": {result.result}, flagged {result.limit}", line)
            self.text(f"  {finding.severity}", line, bold=True, color=finding.severity, size=10)
        more = counts["high"] - sum(f.severity == "high" for _, f in shown)
        if more:
            self.text(f"{more} more with high severity on the next pages.", cell.add_paragraph(), size=10, after=2)
        if not case.findings:
            self.text("No issue was confirmed. This does not mean that the borrower is safe.", cell.add_paragraph())
        for note in self.open_points():
            line = cell.add_paragraph()
            line.paragraph_format.space_after = Pt(2)
            self.text(note, line, color="grey", size=10)

    def open_points(self) -> list[str]:
        """What page 1 must say about the limits of the review."""
        case, notes = self.case, []
        if "result" in case.not_checked:
            notes.append(_capital(case.not_checked["result"]) + ".")
        unread = case.unread_files()
        if unread:
            notes.append(f"Not read in full: {', '.join(f.name for f in unread)}.")
        checks = [k for k, v in case.not_checked.items() if k != "result" and not v.startswith("already covered by")]
        if checks:
            notes.append(f"{_count(len(checks), 'check')} not done. See “What was checked”.")
        return notes

    def key_figures(self) -> None:
        figures = self.case.key_figures
        self.doc.add_heading("Key figures", 2)
        if not figures:
            self.text("No headline figures could be read safely from the accounts.")
            return
        first, is_claimed = figures[0], any(f.claimed for f in figures)
        unit = first.unit or "As printed"
        prior = any(f.prior for f in figures)
        header = [unit, *(["Application"] if is_claimed else []), f"Accounts {first.current_year}"]
        header += [f"Accounts {first.prior_year}"] if prior else []
        last = len(header)
        middle = (self.width - 5.0 - 3.2) / (last - 1)
        table = self.table([5.0, *[middle] * (last - 1), 3.2], [*header, "Page"], right=range(1, last))
        for figure in figures:
            values = [figure.label]
            if is_claimed:
                values.append(figure.claimed.text if figure.claimed else "")
            values.append(figure.current)
            if prior:
                values.append(figure.prior or "not read")
            cells = self.row(table, [*values, figure.citation.locator.replace(" table 1", "")])
            if figure.claimed and figure.claimed.differs:
                self.paint(cells[1], "high")
        note = f"From {first.citation.source_id}. Code checked every figure against its page."
        if any(f.claimed and f.claimed.differs for f in figures):
            note += " Red means the application does not match the accounts."
        self.text(note, color="grey", size=9)
        if picture := draw_chart(figures, self.style):
            from docx.oxml.ns import qn

            shape = self.doc.add_picture(picture, width=self.cm(self.width))
            words = "; ".join(
                f"{f.label} {f.current}" + (f", application {f.claimed.text}" if f.claimed else "") for f in figures
            )
            shape._inline.find(qn("wp:docPr")).set("descr", clean(f"Bar chart of the key figures. {words}"))

    # Findings

    def findings(self) -> None:
        self.doc.add_page_break()
        self.doc.add_heading("What does not match, or was left out", 1)
        found = self.case.numbered(calculated=False)
        if not found:
            self.text("Nothing was confirmed.")
            return
        unit = next((f.unit for f in self.case.key_figures if f.unit), "")
        if unit:
            self.text(f"The accounts are in {unit}. A figure without a unit is written as the document prints it.", color="grey", size=10)
        for number, finding in found:
            self.finding(number, finding)

    def finding(self, number: int, finding: Finding) -> None:
        case = self.case
        self.doc.add_heading(clean(f"{number}. {finding.title}"), 2)
        line = self.text(f"{finding.severity.capitalize()} severity", bold=True, color=finding.severity, size=10, after=3)
        self.text(f"  |  {TYPE_WORDS[finding.type]}  |  {STATUS_WORDS[finding.status]}", line, color="grey", size=10)
        line.paragraph_format.keep_with_next = True
        self.text(finding.explanation, after=4).paragraph_format.keep_with_next = bool(finding.citations)
        same = case.same_evidence(number)
        earlier = [n for n in same if n < number]
        shown = {(c.source_id, c.locator, c.quote) for n in earlier for c in case.findings[n - 1].citations}
        new = [c for c in finding.citations if (c.source_id, c.locator, c.quote) not in shown]
        if new:
            table = self.table([5.0, 12.0])
            for c in new:
                self.row(table, [f"{c.source_id}, {c.locator}", f"“{c.quote}”"])
            if len(new) < 5:
                self.keep_together(table)
        notes = []
        if finding.type == "missing" or not finding.citations:
            notes.append(f"Documents searched: {', '.join(finding.documents_searched) or 'none recorded'}.")
            if case.unread_files():
                notes.append("Some pages could not be read, so it may still be disclosed there.")
        if finding.finding_id in case.doubted:
            notes.append("The second AI check did not fully back this one. The reviewer kept it, so read the quotes closely.")
        if len(new) < len(finding.citations):
            notes.append(f"Same evidence as finding {_joined(earlier)}, so the quote is not repeated here.")
        elif same:
            notes.append(f"See also finding {_joined(same)}.")
        self.text(" ".join(notes), color="grey", size=10 if notes else 4, after=2)

    def warning_signs(self) -> None:
        found = self.case.numbered(calculated=True)
        if not found:
            return
        self.doc.add_heading("Financial warning signs", 1)
        self.text(f"Code worked these out from the accounts. {LIMITS_NOTE} The appendix has the figures and the quotes.").paragraph_format.keep_with_next = True
        table = self.table([1.0, 8.4, 3.2, 2.6, 1.8], ["No.", "Warning sign", "Result", "Flagged when", "Severity"])
        rules, unit = load_rules(), next((f.unit for f in self.case.key_figures if f.unit), "")
        for number, finding in found:
            result = split_result(finding.explanation)
            if result is None:  # a new kind of sentence is shown whole, never dropped
                cells = self.row(table, [str(number), finding.explanation, "", "", finding.severity])
            else:
                cells = self.row(table, [str(number), result.title, result.result, result.limit, finding.severity])
                rule = rules.get(finding.check_id or "")
                if rule and rule.rule_id != "significant_change":
                    assumed = " The appendix says what was assumed." if _assumptions(result, rule, unit) else ""
                    self.under(cells[1], rule.description + assumed)
            self.paint(cells[4], finding.severity)

    def questions(self) -> None:
        self.doc.add_heading("Questions for the borrower", 1)
        asked = self.case.questions()
        if not asked:
            self.text("None.")
            return
        titles = {n: f.title for n, f in self.case.numbered()}
        table = self.table([1.0, 13.5, 2.5], ["", "Question", "Finding"])
        for count, (numbers, question) in enumerate(asked, 1):
            cells = self.row(table, [str(count), question, _joined(numbers)])
            if len(numbers) > 1:  # "What caused this change" needs to say which one
                shared = commonprefix([titles[n] for n in numbers]).rpartition(" ")[0]
                self.under(cells[1], "About: " + "; ".join(titles[n].removeprefix(shared).strip() for n in numbers))

    # What was checked

    def coverage(self) -> None:
        case = self.case
        self.doc.add_heading("What was checked", 1)
        self.doc.add_heading("Sources", 2)
        if case.files:
            table = self.table([6.0, 3.0, 4.0, 4.0], ["Uploaded file", "Pages read", "Pages cited", "Problem"])
            for file in case.files:
                read = f"{file.pages_read} of {file.pages}" if file.pages else "not read"
                cells = self.row(table, [file.name, read, _joined(case.pages_cited(file.name)) or "none", file.note or "None"])
                if file in case.unread_files():
                    self.paint(cells[1], "high")
            if len(case.files) < 8:
                self.keep_together(table)
        if web := case.web_sources():
            self.text("", after=0, size=6)
            table = self.table([10.0, 4.0, 3.0], ["Web page", "Type", "Read on"])
            for c in web:
                kind = TIER_WORDS.get(c.tier or 0, "unknown")
                cells = self.row(table, ["", kind, f"{c.retrieved_at.astimezone():%d %b %Y}"])
                self.link(cells[0], c.source_id)

        covered = {k: v for k, v in case.not_checked.items() if v.startswith("already covered by")}
        open_checks = {k: v for k, v in case.not_checked.items() if k not in covered}
        self.doc.add_heading("Not checked", 2)
        if open_checks:
            self.text("Nobody has cleared these. Check them by hand.", after=4).paragraph_format.keep_with_next = True
            table = self.table([6.0, 11.0], ["Check", "Why it was not done"])
            for name, reason in open_checks.items():
                self.row(table, [check_name(name), _capital(name_rules(reason))])
        else:
            self.text("The agent did not report any check that it had to skip.")

        self.doc.add_heading("Checked, nothing flagged", 2)
        results = {k: split_result(v) for k, v in case.passed.items()}
        if any(results.values()) or covered:
            table = self.table([8.0, 4.0, 5.0], ["Looked for", "Result", "Would be flagged when"])
            for result in filter(None, results.values()):
                self.row(table, [result.title, result.result, result.limit])
            for name, reason in covered.items():
                self.row(table, [check_name(name), _capital(name_rules(reason)), ""])
        self.text("", after=0, size=6)
        for name, text in case.passed.items():
            if results[name]:
                continue
            line = self.doc.add_paragraph(style="List Bullet")
            if name == "read for, none reported":
                self.text("The agent looked for these while reading and reported none: ", line)
            elif not _is_claim_id(name):
                self.text(f"{check_name(name)}: ", line)
            self.text(text, line)
        if not case.passed:
            self.text("None.")

        if case.measures:
            self.doc.add_heading("Other ratios, not judged", 2)
            self.text("There is no credible limit for these, so the agent only shows them.", after=4)
            table = self.table([10.0, 3.5, 3.5], ["Ratio", "Latest year", "Year before"], right=(1, 2))
            for name, text in case.measures.items():
                now, _, before = text.partition(", last year ")
                self.row(table, [name, now, before])
            self.keep_together(table)

    def how_it_was_made(self) -> None:
        case, review = self.case, self.case.review
        self.doc.add_heading("How this memo was made", 1)
        self.text(
            f"An AI model ({case.model}) read the documents and suggested the results. Code checked that each quote is on "
            "the page it cites, did all the calculations and built this file. The memo does not recommend whether to lend."
        )
        if case.names_hidden:
            self.text(
                "Names and personal details were replaced by codes before the text went to the AI model. Figures were not "
                "hidden. Code cannot find every name, so some may have been sent."
            )
        elif case.names_hidden is False:
            self.text("Names and personal details were not hidden from the AI model. The user turned the privacy filter off.")
        self.text("“Backed by independent sources” means that the sources agree. It does not prove that they are right.")
        if any("(scan)" in c.locator for f in case.findings for c in f.citations):
            self.text("A page marked (scan) was read from a picture by a program. Check its figures against the original.")
        self.doc.add_heading("Human review", 2)
        if case.is_sample:
            self.text("No person reviewed this sample.")
        else:
            words = f"The reviewer saw {_count(review.shown, 'result')} and kept {review.kept}."
            if review.shown and review.seconds >= 1:
                minutes, each = review.seconds / 60, review.seconds / review.shown
                spent = f"{minutes:.0f} minutes" if minutes >= 2 else f"{review.seconds:.0f} seconds"
                words += f" That took {spent}, or about {max(1, round(each))} seconds for each result."
            self.text(words)
        if case.removed:
            self.text("Removed by the reviewer:", after=2)
            for text in case.removed:
                self.text(text, self.doc.add_paragraph(style="List Bullet"))
        self.doc.add_heading("Sign-off", 2)
        table = self.table([4.0, 13.0])
        for label in ("Name", "Position", "Date", "Signature"):
            self.row(table, [label, ""], size=11)
        self.keep_together(table)

    def appendix(self) -> None:
        """The evidence for the calculated findings, so page 3 can stay short."""
        found = self.case.numbered(calculated=True)
        if not found:
            return
        self.doc.add_page_break()
        self.doc.add_heading("Appendix: figures behind the warning signs", 1)
        rules, unit = load_rules(), next((f.unit for f in self.case.key_figures if f.unit), "")
        table = self.table([1.0, 5.8, 10.2], ["No.", "Figures used", "Where they are printed"])
        for number, finding in found:
            result = split_result(finding.explanation)
            quotes: dict[str, list[str]] = {}
            for c in finding.citations:
                quotes.setdefault(f"{c.source_id}, {c.locator}", []).append(f"“{c.quote}”")
            cells = self.row(table, [str(number), _capital(result.figures) if result else finding.title, ""], size=9)
            if result and (assumed := _assumptions(result, rules.get(finding.check_id or ""), unit)):
                self.under(cells[1], assumed)
            for n, (place, words) in enumerate(quotes.items()):
                paragraph = cells[2].paragraphs[0] if n == 0 else cells[2].add_paragraph()
                self.text(f"{place}: ", paragraph, bold=True, size=9, after=2)
                self.text("; ".join(words), paragraph, size=9)
        self.doc.add_heading("Where the limits come from", 2)
        for rule_id in dict.fromkeys(f.check_id for _, f in found):
            line = self.doc.add_paragraph(style="List Bullet")
            self.text(f"{rules[rule_id].title}: ", line, bold=True, size=9, after=2)
            self.text(rules[rule_id].source, line, size=9)


def _assumptions(result: Result, rule: Rule | None, unit: str) -> str:
    """What the ratio step added to the rule's own words, such as an assumed interest rate."""
    note = result.note.replace(rule.description if rule else "", "")
    return note.replace(f"Amounts in {unit}.", "").strip() if unit else note.strip()


def _is_claim_id(name: str) -> bool:
    return name[:1] == "c" and name[1:].isdigit()
