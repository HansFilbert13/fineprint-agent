"""What the designs show from a case: the headline, the pairs of quotes, the words to mark. AREA 5.

Everything here is worked out by code from the finished findings, so all designs say the same.
No LLM is used.
"""
from __future__ import annotations

import re

from pydantic import BaseModel

from fineprint.contract import Citation, Finding
from fineprint.outputs.case import Case, KeyFigure, prints, split_result, to_number

COUNT_WORDS = (
    "none one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
    "seventeen eighteen nineteen twenty"
).split()
NO_FINDINGS = "No issue was confirmed. This does not mean that the borrower is safe."
NO_LOAN = "The agent could not read an amount and a term from an application."
LIMITS = "The limits are general warning levels, not rules for one industry."


class Mismatch(BaseModel):
    """A figure that the application and the accounts print differently."""

    label: str
    claimed: str
    actual: str
    claimed_at: Citation
    actual_at: Citation
    change: float | None = None  # 0.15: the application is 15% higher. None: they cannot be divided

    @property
    def words(self) -> str:
        if self.change is None:
            return "does not match"
        return f"{_percent(self.change)} {'higher' if self.change > 0 else 'lower'}"

    def share(self, which: str, top: float) -> float | None:
        """How long the bar is, from 0 to 1. None if the figure cannot be drawn."""
        value = to_number(self.claimed if which == "claimed" else self.actual)
        return None if self.change is None or value is None or not top else abs(value) / top


class Pair(BaseModel):
    """Two quotes that do not agree."""

    number: int
    finding: Finding
    one: Citation
    other: Citation


class Gauge(BaseModel):
    """A ratio, and how far it is past the level where it is flagged. -0.91 is 91% below."""

    number: int
    title: str
    result: str
    limit: str
    severity: str
    past: float


class Story:
    def __init__(self, case: Case):
        self.case = case
        self.counts = case.counts()
        self.total = len(case.findings)
        self.date = f"{case.created_at.astimezone():%d %B %Y}".lstrip("0")
        self.unit = next((f.unit for f in case.key_figures if f.unit), "")
        self.calculated = case.numbered(calculated=True)
        self.pairs = _pairs(case)
        self.gauges = _gauges(self.calculated)
        # The table of key figures still shows a difference that the reviewer removed, but nothing points at it.
        differ = [f for f in case.key_figures if f.claimed and f.claimed.differs]
        self.mismatches = [_mismatch(f) for f in differ if not f.claimed.dismissed]
        gone = [_lower(f.label) for f in differ if f.claimed.dismissed]
        self.red_note = " A figure in colour does not match the accounts." if differ else ""
        if gone:
            self.red_note += f" The reviewer removed the finding about {' and '.join(gone)}."
        self.skipped = [
            k for k, v in case.not_checked.items() if k != "result" and not v.startswith("already covered by")
        ]

    # Words

    def headline(self, short: bool = False) -> str:
        """The most important thing in one sentence, without a full stop."""
        found = self.mismatches
        if len(found) > 2:
            return f"{len(found)} figures in the application do not match the accounts"
        if found and all(m.change is not None for m in found):
            where = "in the application" if short else "in the application than in the accounts"
            text = f"{_subject(found[0].label)} {found[0].words} {where}"
            if len(found) == 2:
                text += f", and {_lower(_subject(found[1].label))} {found[1].words}"
            return text
        if found:
            names = " and ".join(_lower(m.label) if n else m.label for n, m in enumerate(found))
            return f"{names} in the application {'do' if len(found) > 1 else 'does'} not match the accounts"
        if self.counts["high"]:
            return f"{self.counts['high']} of {self.total} findings {'is' if self.counts['high'] == 1 else 'are'} high severity"
        if self.total:
            return f"{count(self.total, 'finding')}, none of high severity"
        return NO_FINDINGS.split(".")[0]

    def score(self) -> tuple[str, str, str]:
        """The big number on the first page and the words under it: ("8", "of 27 findings", "are high severity")."""
        high = self.counts["high"]
        if not self.total:
            return "0", "findings", "were confirmed"
        return str(high), f"of {count(self.total, 'finding')}", "is high severity" if 1 in (high, self.total) else "are high severity"

    def tallies(self) -> list[tuple[str, str, str]]:
        """(number, severity, what it counts), with the checks that were not done."""
        rows = [(str(self.counts["high"]), "high", "high severity"), (str(self.counts["medium"]), "medium", "medium")]
        rows.append((str(self.counts["low"]), "low", "low"))
        return [*rows, (str(len(self.skipped)), "skipped", "check not done" if len(self.skipped) == 1 else "checks not done")]

    def loan(self) -> str:
        """The words of the application about the loan, without a full stop. "" if none were read."""
        return "; ".join(c.quote.strip().rstrip(".") for c in self.case.loan)

    def loan_in_sentence(self) -> str:
        """'A term loan of ...' becomes 'a term loan of ...', so it can follow other words."""
        loan = self.loan()
        return loan[:1].lower() + loan[1:] if re.match(r"(An?|The) ", loan) else loan

    def loan_places(self) -> str:
        return places(self.case.loan)

    def open_points(self) -> list[str]:
        """What page 1 must say about the limits of the review."""
        case, notes = self.case, []
        if "result" in case.not_checked:
            notes.append(capital(case.not_checked["result"]).rstrip(".") + ".")
        if unread := case.unread_files():
            notes.append(f"Not read in full: {', '.join(f.name for f in unread)}.")
        if len(self.skipped) == 1:
            notes.append(f"1 check was not done: {case.not_checked[self.skipped[0]].rstrip('.')}.")
        elif self.skipped:
            notes.append(f"{len(self.skipped)} checks were not done. See “What was checked”.")
        return notes or ["The agent did not report any check that it had to skip."]

    def contradictions_title(self) -> str:
        many = len(self.pairs)
        return f"The documents contradict each other {'once' if many == 1 else f'{many} times'}"

    def warnings_title(self) -> str:
        many, high = len(self.calculated), sum(f.severity == "high" for _, f in self.calculated)
        title = f"{count(many, 'warning sign')} in the accounts"
        if many == 1:
            return title + (", and it is high severity" if high else "")
        return title + (f", {high} of them high severity" if high else "")

    def trend_title(self) -> str:
        """Profit against borrowings, or plain words if one of them is missing."""
        changes = {f.label: year_change(f) for f in self.case.key_figures}
        result = next((to_number(f.current) for f in self.case.key_figures if f.label == "Profit for the year"), None)
        if result is not None and result < 0:
            debt = changes.get("Total borrowings")
            return "The latest year shows a loss" + (f", and borrowings {_moved(debt)}" if debt is not None else "")
        profit = next((n for n in ("Profit for the year", "Operating profit", "Revenue") if changes.get(n) is not None), None)
        debt = changes.get("Total borrowings")
        if profit is None or debt is None:
            return "Key figures from the accounts"
        name = {"Profit for the year": "Profit"}.get(profit, profit)
        joint = "while" if (changes[profit] > 0) != (debt > 0) else "and"
        return f"{name} {_moved(changes[profit])} {joint} borrowings {_moved(debt)}"

    # Figures

    def figure_places(self) -> str:
        """'annual_report.pdf, p.3 and p.4'."""
        return places([f.citation for f in self.case.key_figures])

    def mismatch_places(self) -> str:
        shown = self.mismatches
        return places([m.claimed_at for m in shown] + [m.actual_at for m in shown])

    def bar_top(self) -> float:
        """The largest of the figures that are compared, so that all bars share one scale."""
        values = [to_number(t) for m in self.mismatches for t in (m.claimed, m.actual) if m.change is not None]
        return max((abs(v) for v in values if v is not None), default=0)

    def other_figures(self, limit: int = 4) -> list[KeyFigure]:
        """Figures to show under the ones that do not match."""
        taken = {m.label for m in self.mismatches}
        order = ("Gross profit", "Operating profit", "Profit for the year", "Cash", "Total assets", "Total equity",
                 "Revenue", "Total borrowings", "Total liabilities")
        named = {f.label: f for f in self.case.key_figures}
        chosen = [n for n in order if n in named and n not in taken][:limit]
        return [f for f in self.case.key_figures if f.label in chosen]

    def years(self) -> tuple[str, str]:
        first = self.case.key_figures[0]
        return first.current_year, first.prior_year

    def yearly_changes(self) -> list[tuple[str, str]]:
        """('Net profit', 'fell 73.6%') for every change that was flagged."""
        rows = []
        for _, f in self.calculated:
            result = split_result(f.explanation)
            if f.check_id == "significant_change" and result:
                rows.append((capital(f.title.rpartition(" change in ")[2] or f.title), result.result))
        return rows

    def change_limit(self) -> str:
        """'above 15%', from the rule that flags a change."""
        return next((r.limit for _, f in self.calculated if f.check_id == "significant_change" and (r := split_result(f.explanation))), "")

    def shown_gauges(self, limit: int = 7) -> list[Gauge]:
        """The ratios to draw, from the furthest below its limit to the furthest above."""
        chosen = sorted(self.gauges, key=lambda g: (g.severity != "high", -abs(g.past)))[:limit]
        return sorted(chosen, key=lambda g: g.past)

    # Quotes

    def speaker(self, citation: Citation) -> str:
        """'application' if this is the borrower's application, else 'document'."""
        case = self.case
        forms = {c.source_id for c in case.loan} | {f.claimed.citation.source_id for f in case.key_figures if f.claimed}
        return "application" if citation.source_id in forms else "document"

    def flags(self, limit: int = 6) -> list[tuple[int, Finding, str]]:
        """The findings to read first: (number, finding, one or two sentences)."""
        rows = []
        for number, finding in self.case.most_serious(limit):
            result = split_result(finding.explanation)
            rows.append((number, finding, f"{result.result}, flagged {result.limit}." if result else finding.explanation))
        return rows


# --------------------------------- Words to mark ---------------------------------

# The words that carry a finding, for the highlighter. The first one that is in a quote is marked.
_TELLING = [re.compile(p, re.IGNORECASE) for p in (
    r"(?:clean|unqualified|unmodified) (?:audit |auditors?['’]s? )?(?:report|opinion)",
    r"material uncertainty|(?:qualified|adverse) opinion|disclaimer of opinion|emphasis of matter",
    r"(?:none|no part) of [\w'’ ]{0,40}?(?:pledged|charged|mortgaged)|no (?:assets?|propert(?:y|ies)) [\w ]{0,20}?(?:pledged|charged|mortgaged)",
    r"(?:pledged|charged|mortgaged) (?:to|in favou?r of) (?:an? |the |its )?\w+",
    r"sales to [\w'’ ]{0,40}?customers?(?: to continue)?",
    r"(?:ended|terminated|cancelled|suspended) (?:its|the|their|all) (?:\w+ ){0,3}?(?:arrangements?|agreements?|contracts?|orders|facilit(?:y|ies))",
    r"(?:breach(?:ed)?|broken?|not (?:met|complied with)) [\w ]{0,20}?covenants?|(?:met|complied with) all [\w ]{0,20}?covenants?",
    r"(?:in default|overdue|past due|winding[- ]up petition|statutory demand)",
    r"no (?:contingent liabilit(?:y|ies)|litigation|legal proceedings?|going concern [\w]+)",
    r"(?:profit|revenue|sales|turnover) (?:grew|rose|increased|improved|fell|decreased|declined)",
)]
_FIGURE = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?%?")
_SMALL = set("a an and as at by for from has have in is it its no not of on or that the their this to was were with".split())


def split_marked(quote: str, finding: Finding) -> tuple[str, str, str]:
    """Cut a quote in three, so a design can mark the middle. The middle is "" if nothing stands out.

    A telling phrase comes first, then a figure that the finding names, then the longest run of
    words that the finding repeats. It changes how a quote looks, never what it says.
    """
    start, end = _telling(quote) or _named_figure(quote, finding) or _repeated(quote, finding) or (0, 0)
    return quote[:start], quote[start:end], quote[end:]


def _telling(quote: str) -> tuple[int, int] | None:
    return next((m.span() for p in _TELLING if (m := p.search(quote))), None)


def _named_figure(quote: str, finding: Finding) -> tuple[int, int] | None:
    named = {f for f in _FIGURE.findall(finding.explanation) if not _is_year(f)}
    return next((m.span() for m in _FIGURE.finditer(quote) if m[0] in named), None)


def _is_year(figure: str) -> bool:
    return bool(re.fullmatch(r"(?:19|20)\d\d", figure))


def _repeated(quote: str, finding: Finding) -> tuple[int, int] | None:
    words = list(re.finditer(r"[^\W_]+(?:['’]\w+)?", quote))
    said = " " + " ".join(re.findall(r"[^\W_]+(?:['’]\w+)?", f"{finding.title} . {finding.explanation}".lower())) + " "
    best: tuple[int, int, int] | None = None
    for first in range(len(words)):
        for last in range(first + 2, min(first + 9, len(words) + 1)):
            run = [w[0].lower() for w in words[first:last]]
            if f" {' '.join(run)} " not in said:
                break
            if run[0] in _SMALL or run[-1] in _SMALL:
                continue
            weight = sum(w not in _SMALL for w in run)
            start, end = words[first].start(), words[last - 1].end()
            if "-" in (quote[start - 1 : start], quote[end : end + 1]):
                continue  # half of a word such as non-executive
            if weight > 1 and (best is None or weight > best[0]):
                best = weight, start, end
    return best[1:] if best else None


def last_sentence(text: str) -> str:
    """The part of an explanation that says what the other document shows."""
    parts = re.split(r"(?<=[^\W\d_]{3}[.!?])\s+(?=[A-Z“])|(?<=\d[.])\s+(?=[A-Z“])|(?<=。)", text.strip())
    return next((p for p in reversed(parts) if p.strip()), text).strip()


# ------------------------------------ Helpers ------------------------------------


def capital(text: str) -> str:
    return text[:1].upper() + text[1:]


def count(number: int, word: str) -> str:
    return f"{number} {word}" if number == 1 else f"{number} {word}s"


def count_word(number: int) -> str:
    return COUNT_WORDS[number] if 0 < number < len(COUNT_WORDS) else str(number)


def page(citation: Citation) -> str:
    """'p.3', without the number of the table."""
    return re.sub(r" table \d+$", "", citation.locator)


def short_name(name: str, limit: int) -> str:
    """Cut a file name in the middle, so its start and its ending can still be read."""
    if len(name) <= limit:
        return name
    end = limit // 4 + 1
    return f"{name[: limit - end - 1]}…{name[-end:]}"


def place(citation: Citation, limit: int = 0) -> str:
    """'annual_report.pdf, p.3'. limit: letters, for a small box. The page is never cut."""
    where = page(citation)
    name = short_name(citation.source_id, max(12, limit - len(where) - 2)) if limit else citation.source_id
    return f"{name}, {where}"


def places(citations: list[Citation]) -> str:
    """'loan_application.pdf, p.1; annual_report.pdf, p.3 and p.4'."""
    found: dict[str, list[str]] = {}
    for c in citations:
        pages = found.setdefault(c.source_id, [])
        if page(c) not in pages:
            pages.append(page(c))
    return "; ".join(f"{name}, {_listed(pages)}" for name, pages in found.items())


def signed(change: float | None) -> str:
    """'+35%' or '−12%', with a real minus sign."""
    if change is None:
        return ""
    return f"{'−' if change < 0 else '+'}{_percent(change)}"


def year_change(figure: KeyFigure) -> float | None:
    """The change since last year. None if a share would mean nothing, such as after a loss."""
    now, before = to_number(figure.current), to_number(figure.prior)
    return None if now is None or before is None or before <= 0 or now < 0 else now / before - 1


def _listed(parts: list[str]) -> str:
    return parts[0] if len(parts) == 1 else f"{', '.join(parts[:-1])} and {parts[-1]}"


def _percent(change: float) -> str:
    """Whole percent, and half is rounded up: 0.075 is 8%."""
    size = int(abs(change) * 100 + 0.5 + 1e-9)
    return f"{size:,}%" if size or not change else "under 1%"


def _moved(change: float) -> str:
    if abs(change) < 0.005:
        return "did not change"
    return f"{'rose' if change > 0 else 'fell'} {_percent(change)}"


def _lower(text: str) -> str:
    return text[:1].lower() + text[1:]


def _subject(label: str) -> str:
    """'Total borrowings' becomes 'Borrowings are'."""
    name = {"Total borrowings": "Borrowings", "Profit for the year": "Profit"}.get(label, label)
    return f"{name} {'are' if name.endswith(('ings', 'ets', 'ies')) else 'is'}"


def _mismatch(figure: KeyFigure) -> Mismatch:
    claimed, actual = to_number(figure.claimed.text), to_number(figure.current)
    can_divide = claimed is not None and actual is not None and claimed >= 0 and actual > 0 and claimed != actual
    return Mismatch(
        label=figure.label, claimed=figure.claimed.text, actual=figure.current,
        claimed_at=figure.claimed.citation, actual_at=figure.citation, change=claimed / actual - 1 if can_divide else None,
    )


def _pairs(case: Case) -> list[Pair]:
    pairs = []
    for number, finding in case.numbered(calculated=False):
        if finding.type == "contradiction" and len(finding.citations) > 1:
            one = finding.citations[0]
            others = [c for c in finding.citations if c.source_id != one.source_id] or finding.citations[1:]
            other = _same_figure(case, one, others) or others[0]
            pairs.append(Pair(number=number, finding=finding, one=one, other=other))
    return pairs


def _same_figure(case: Case, one: Citation, others: list[Citation]) -> Citation | None:
    """The quote with the figure that the application's figure is compared with, such as the total and not a part of it."""
    for figure in case.key_figures:
        if figure.claimed and prints([one], figure.claimed.text, figure.claimed.citation):
            return next((c for c in others if prints([c], figure.current, figure.citation)), None)
    return None


def _gauges(calculated: list[tuple[int, Finding]]) -> list[Gauge]:
    """Only ratios that fit on one scale. A share, a limit of zero or 10 times the limit would not."""
    gauges = []
    for number, finding in calculated:
        result = split_result(finding.explanation)
        limit = re.fullmatch(r"(?:below|above|at least|at most) (\d+(?:\.\d+)?)", result.limit) if result else None
        value = to_number(result.result) if result else None
        if limit is None or value is None or not float(limit[1]):
            continue
        past = value / float(limit[1]) - 1
        if abs(past) <= 1:
            gauges.append(Gauge(
                number=number, title=result.title, result=result.result, limit=result.limit, severity=finding.severity, past=past,
            ))
    return gauges
