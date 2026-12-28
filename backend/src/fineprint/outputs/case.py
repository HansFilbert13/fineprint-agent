"""Everything one review found, ready for the memo and the slides. AREA 5.

It is read from the run's log by code. No LLM is used, so building a file twice
gives the same facts, and a file can be made again later without a new run.
"""
from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from pydantic import BaseModel, Field, PrivateAttr

from fineprint import config
from fineprint.agent.checks import CHECKS
from fineprint.agent.ratios import Figures, figure_names, find_figures, find_unit, needed_figures
from fineprint.agent.researcher import ToolCall, run_tool
from fineprint.agent.state import Evidence, Source
from fineprint.contract import Citation, Finding, Rule, Table, ToolResult
from fineprint.tools.documents import get_table, list_documents, search_text
from fineprint.tools.finance import compare_numbers, find_currency, find_scale, load_rules
from fineprint.verify import normalize, quote_in_text

SEVERITY = ("high", "medium", "low")
TYPE_WORDS = {
    "contradiction": "Contradiction",
    "missing": "Not disclosed",
    "red_flag": "Red flag",
    "question": "Question",
}
STATUS_WORDS = {
    "verified": "Backed by independent sources",
    "single_source": "One source only",
    "contradicted": "Sources disagree",
    "unverifiable": "Could not be verified",
}
# Who looked at a finding, see handling in agent/review.py.
CHECKED_WORDS = {"ask": "Checked by the reviewer", "unsure": "Not fully confirmed", "kept": "Kept automatically"}
TIER_WORDS = {1: "official", 2: "news", 3: "database", 4: "the borrower's own site"}

# Rows of the accounts to show: (name in the memo, name in the agent, names that companies print).
KEY_ROWS = (
    ("Revenue", "revenue", ("revenue", "turnover", "total revenue", "收益", "收入", "營業額")),
    ("Gross profit", "gross_profit", ("gross profit", "毛利")),
    ("Operating profit", "ebit", ("operating profit", "profit from operations", "經營溢利")),
    ("Profit for the year", "net_profit", (
        "profit for the year", "loss for the year", "(loss)/profit for the year",
        "profit/(loss) for the year", "年內溢利", "年度溢利")),
    ("Total borrowings", "total_borrowings", ("total borrowings", "借款總額")),
    ("Total assets", "total_assets", ("total assets", "總資產", "資產總值")),
    ("Total liabilities", "total_liabilities", ("total liabilities", "總負債", "負債總額")),
    ("Total equity", "total_equity", ("total equity", "權益總額", "總權益")),
    ("Cash", "cash", ("cash and cash equivalents", "現金及現金等價物")),
)
MAX_TABLES = 5  # tables to read on one page
NO_WORDS = "See the quotes for this finding."  # what the Writer gives when it had to drop the model's text
REMOVED = "removed by the reviewer: "  # how the Writer marks a rejected result
FILE_NOTES = ("file ", "scan ", "hidden text ", "pages of ")  # notes about one uploaded file


class Claimed(BaseModel):
    """What the application says about a figure that is also in the accounts."""

    text: str
    citation: Citation
    differs: bool
    dismissed: bool = Field(default=False, description="The reviewer removed the claim that the two differ")


class KeyFigure(BaseModel):
    """One headline figure, as the accounts print it."""

    label: str
    current: str
    prior: str = ""
    current_year: str = "Latest year"
    prior_year: str = "Year before"
    unit: str = ""
    citation: Citation
    claimed: Claimed | None = None


class FileRead(BaseModel):
    """One uploaded file, and how much of it was read."""

    name: str
    pages: int = 0
    pages_read: int = 0
    note: str = ""


class Result(BaseModel):
    """The parts of a calculated result, such as interest cover 1.339 against 1.5."""

    title: str
    result: str
    limit: str
    figures: str = ""
    note: str = ""


class HumanReview(BaseModel):
    shown: int = Field(default=0, description="Results that a person decided on")
    kept: int = 0
    seconds: float = 0
    automatic: int = Field(default=0, description="Kept without asking, because nothing raised a doubt")
    unsure: int = Field(default=0, description="Kept without asking, although there was a doubt. Never a high one")

    def words(self) -> str:
        """What the reviewer did, in one or two sentences."""
        def results(number: int) -> str:
            return f"{number} result" if number == 1 else f"{number} results"

        if not self.automatic and not self.unsure:
            return f"The reviewer saw {results(self.shown)} and kept {self.kept}."
        text = f"The reviewer decided on {results(self.shown)} and kept {self.kept}. "
        text += f"Another {self.automatic + self.unsure} were kept without asking"
        if not self.unsure:
            return f"{text}."
        return f"{text}, and {self.unsure} of them {'is' if self.unsure == 1 else 'are'} not fully confirmed."


class Case(BaseModel):
    run_id: str
    borrower: str = "Borrower name not found"
    request: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    model: str = "not recorded"
    is_sample: bool = Field(default=False, description="True for the prepared practice run")
    findings: list[Finding] = Field(default_factory=list)
    doubted: list[str] = Field(default_factory=list, description="Findings the Skeptic did not fully back")
    handling: dict[str, str] = Field(default_factory=dict, description="Who looked at each finding: a key of CHECKED_WORDS")
    loan: list[Citation] = Field(default_factory=list)
    key_figures: list[KeyFigure] = Field(default_factory=list)
    files: list[FileRead] = Field(default_factory=list)
    passed: dict[str, str] = Field(default_factory=dict)
    not_checked: dict[str, str] = Field(default_factory=dict)
    removed: list[str] = Field(default_factory=list, description="Results the reviewer rejected")
    measures: dict[str, str] = Field(default_factory=dict)
    review: HumanReview = Field(default_factory=HumanReview)
    _rules: dict[str, Rule] = PrivateAttr(default_factory=load_rules)  # read once, numbered() is asked for often

    @classmethod
    def from_log(cls, path: str | Path, borrower: str = "", folder: str | Path | None = None) -> Case:
        """Read a run's log in data/runs/. folder: where its uploaded files are, if they moved."""
        path = Path(path)
        events = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        done = _last(events, "finished")
        if not done:
            raise ValueError(f"{path.name} has no finished run in it")
        settings = _last(events, "settings")
        rules = load_rules()
        sources = _sources(events)
        accounts = _accountant(events, sources)
        findings = [_with_a_title(Finding.model_validate(f), rules) for f in done["findings"]]
        passed, in_doubt = _split_passed(done.get("passed") or {}, events)
        not_checked = dict(done.get("not_checked") or {}) | in_doubt

        with _upload_folder(folder or settings.get("folder")):
            figures, unsure = _key_figures(accounts, sources)
        not_checked |= unsure
        _mark_dismissed(figures, events, findings)
        files = _files_read(events, not_checked)
        loan = _loan_quotes(accounts, sources)
        return cls(
            run_id=path.stem,
            borrower=borrower or settings.get("borrower") or _borrower(events, sources, loan) or "Borrower name not found",
            request=_last(events, "start").get("request", ""),
            created_at=done["time"],
            model=settings.get("model", "not recorded"),
            is_sample=settings.get("sample", False),
            findings=sorted(findings, key=lambda f: (is_calculated(f, rules), SEVERITY.index(f.severity))),
            doubted=_doubted(events),
            handling=_handling(events),
            loan=loan,
            key_figures=figures,
            files=files,
            passed=passed,
            not_checked={k: v for k, v in not_checked.items() if not k.startswith(FILE_NOTES) and not v.startswith(REMOVED)},
            removed=[v.removeprefix(REMOVED) for v in not_checked.values() if v.startswith(REMOVED)],
            measures=done.get("measures") or {},
            review=_human_review(events),
        )

    def checked(self, finding: Finding) -> str:
        """'Checked by the reviewer'. Before there were questions, a person saw every result."""
        return CHECKED_WORDS[self.handling.get(finding.finding_id, "ask")]

    def counts(self) -> dict[str, int]:
        """How many findings of each severity."""
        found = Counter(f.severity for f in self.findings)
        return {s: found[s] for s in SEVERITY}

    def numbered(self, calculated: bool | None = None) -> list[tuple[int, Finding]]:
        """Findings with their number. The number is the same in every file we make."""
        every = list(enumerate(self.findings, 1))
        return [(n, f) for n, f in every if calculated is None or is_calculated(f, self._rules) == calculated]

    def most_serious(self, limit: int) -> list[tuple[int, Finding]]:
        """The findings for page 1. One problem found in two ways waits until the others are shown."""
        chosen: list[tuple[int, Finding]] = []
        again: list[tuple[int, Finding]] = []
        for number, finding in sorted(self.numbered(), key=lambda nf: SEVERITY.index(nf[1].severity)):
            is_repeat = {n for n, _ in chosen} & set(self.same_evidence(number))
            (again if is_repeat else chosen).append((number, finding))
        return sorted((chosen + again)[:limit], key=lambda nf: (SEVERITY.index(nf[1].severity), nf[0]))

    def same_evidence(self, number: int) -> list[int]:
        """Numbers of other findings that rest on the same words, such as a pledge found twice."""
        read = dict(self.numbered(calculated=False))
        if number not in read:
            return []
        return [n for n, f in read.items() if n != number and _share_a_quote(f, read[number])]

    def questions(self) -> list[tuple[list[int], str]]:
        """Each question for the borrower once, with the findings it is about.

        Findings share a question only if they are about the same check. A general question can be under unrelated ones.
        """
        found: dict[tuple[str, str], list[int]] = {}
        for number, finding in self.numbered():
            found.setdefault((finding.check_id or finding.finding_id, finding.follow_up.strip()), []).append(number)
        return [(numbers, question) for (_, question), numbers in found.items()]

    def unread_files(self) -> list[FileRead]:
        return [f for f in self.files if f.pages_read < f.pages or not f.pages]

    def web_sources(self) -> list[Citation]:
        """Every web page cited, once each."""
        return list({c.source_id: c for f in self.findings for c in f.citations if c.kind == "web"}.values())

    def pages_cited(self, name: str) -> list[int]:
        cited = [c for f in self.findings for c in f.citations] + [k.citation for k in self.key_figures] + self.loan
        return sorted({n for c in cited if c.source_id == name and (n := page_number(c.locator))})


# ------------------------------ Words and numbers ------------------------------


def is_calculated(finding: Finding, rules: dict[str, Rule]) -> bool:
    """True if code worked it out from the accounts, false if somebody had to read it."""
    rule = rules.get(finding.check_id or "")
    return bool(rule and rule.formula and finding.finding_id.startswith("f-rule-"))


_RESULT = re.compile(
    r"(?P<title>.+?): (?P<result>.+?) \(flagged when (?P<limit>.+?)\)(?:, (?P<reason>.+?))?"
    r"\. Figures: (?P<figures>.*?)\.(?=\s|$)(?P<note>.*)", re.DOTALL,
)
_SIGNS = {"<=": "at most", ">=": "at least", "<": "below", ">": "above"}
_PLAIN = (("depreciation amortisation", "depreciation"), ("ebit", "operating profit"), ("percent", "share (%)"))


def split_result(text: str) -> Result | None:
    """Take apart the sentence that the ratio step writes. None if it is another sentence."""
    found = _RESULT.fullmatch(text.strip())
    if not found:
        return None
    result, limit = found["result"], found["limit"]
    if "%" in result and (number := re.search(r"\d+(?:\.\d+)?", limit)):
        limit = limit.replace(number[0], f"{float(number[0]):.0%}")
    if re.fullmatch(r"-?\d+\.\d+", result):
        result = f"{float(result):,.10g}"
    for sign, word in _SIGNS.items():
        if limit.startswith(sign):
            limit = f"{word} {limit.removeprefix(sign).strip()}"
            break
    figures = re.sub(r"\bprior ([a-z ]+?)(?= -?\d)", r"\1 last year", found["figures"])
    for name, plain in _PLAIN:
        figures = figures.replace(name, plain)
    if found["reason"]:
        result += f" ({found['reason']})"
    return Result(title=found["title"], result=result, limit=limit, figures=figures, note=found["note"].strip())


def check_name(key: str) -> str:
    """'significant_change (revenue)' becomes 'Significant year-on-year change: revenue'."""
    rules = load_rules()
    match = re.fullmatch(r"(\w+)(?: \((\w+)\))?", key)
    if match and match[1] in rules:
        return rules[match[1]].title + (f": {match[2].replace('_', ' ')}" if match[2] else "")
    text = key.replace("_", " ")
    return text[:1].upper() + text[1:]


def name_rules(text: str) -> str:
    """Write the title of a rule instead of its id."""
    rules = load_rules()
    return re.sub(r"\b[a-z]+(?:_[a-z]+)+\b", lambda m: f"“{rules[m[0]].title}”" if m[0] in rules else m[0].replace("_", " "), text)


def page_number(locator: str) -> int | None:
    match = re.match(r"p\.(\d+)", locator)
    return int(match[1]) if match else None


def to_number(printed: str) -> float | None:
    """'(1,250)' becomes -1250. None if it is not a plain figure."""
    text = re.sub(r"^[A-Z]{0,3}[$£€¥]", "", re.sub(r"[,\s]", "", printed))
    match = re.fullmatch(r"(\()?[-−–]?(\d+(?:\.\d+)?)\)?", text)
    if not match:
        return None
    value = float(match[2])
    return -value if text[0] in "(-−–" else value


def clean(text: str) -> str:
    """Drop control characters that PDFs contain and Office files refuse."""
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f\ud800-\udfff\ufffe\uffff]", " ", text)


def shorten(text: str, limit: int) -> str:
    """Cut to fit, and show that something was cut. Never cuts a word or a figure in half.

    Chinese characters are twice as wide, so each one counts as two.
    """
    text = " ".join(clean(text).split())
    used = 0
    for end, letter in enumerate(text):
        used += 2 if unicodedata.east_asian_width(letter) in "WF" else 1
        if used > limit:
            break
    else:
        return text
    while end > 0 and all(ord(c) < 0x2E80 and not c.isspace() for c in text[end - 1 : end + 1]):
        end -= 1  # step back out of a word or a figure
    return text[:end].rstrip(" ,.;:，。；：") + " …"


def _share_a_quote(a: Finding, b: Finding) -> bool:
    for one in a.citations:
        for two in b.citations:
            if (one.source_id, page_number(one.locator)) != (two.source_id, page_number(two.locator)):
                continue
            words = [set(re.findall(r"\w+", normalize(c.quote))) for c in (one, two)]
            if len(words[0] & words[1]) >= 0.7 * max(1, min(map(len, words))):
                return True
    return False


# --------------------------------- The log ---------------------------------


def _last(events: list[dict], name: str) -> dict:
    return next((e for e in reversed(events) if e["event"] == name), {})


def _replies(events: list[dict], role: str) -> list[dict]:
    return [e["reply"] for e in events if e["event"] == "llm" and e.get("role") == role]


def _sources(events: list[dict]) -> list[Source]:
    """The texts the agent read, in the same order, so its source numbers still fit."""
    sources: list[Source] = []
    for event in events:
        if event["event"] != "tool":
            continue
        result = ToolResult.model_validate(event["result"])
        if event["tool"] == "get_table" and result.ok:
            result.data = Table.model_validate(result.data)
        if event["tool"] == "fetch_url" and result.ok:
            result.data = result.data["markdown"]
        call = ToolCall(tool=event["tool"], arguments=event["arguments"])
        run_tool(call, {event["tool"]: lambda **_: result}, sources)
    return sources


class _Replay:
    """Gives the accountant's logged replies again, so the same checks pick the same answer."""

    def __init__(self, replies: list[dict]):
        self.replies = [Figures.model_validate(r) for r in replies]

    def ask(self, role, prompt, reply_type):
        return self.replies.pop(0)


class _Accounts(BaseModel):
    """What the ratio step copied, after its own checks."""

    values: dict[str, float]
    evidence: dict[str, list[Evidence]]
    reply: Figures
    unit: str


def _accountant(events: list[dict], sources: list[Source]) -> _Accounts | None:
    replies = _replies(events, "accountant")
    uploads = [s for s in sources if s.citation.kind == "upload"]
    if not replies or not uploads:
        return None
    rules = load_rules()
    values, evidence, _, _, reply = find_figures(
        _Replay(replies), "", uploads, figure_names(rules), needed_figures(rules)
    )
    used = next((parts[0].citation.source_id for parts in evidence.values()), "")
    unit = find_unit([s for s in uploads if s.citation.source_id == used])
    return _Accounts(values=values, evidence=evidence, reply=reply, unit=unit)


def _doubted(events: list[dict]) -> list[str]:
    claims = [c for e in events if e["event"] == "waiting_for_human" for c in e["claims"]]
    return sorted({f"f-{c['claim_id']}" for c in claims if c.get("skeptic_verdict") not in (None, "supports")})


def _split_passed(passed: dict[str, str], events: list[dict]) -> tuple[dict[str, str], dict[str, str]]:
    """(what passed, what did not). A statement that the second AI check did not back has not passed."""
    doubted = _doubted(events)
    in_doubt = {k: v for k, v in passed.items() if f"f-{k}" in doubted}
    notes = {
        f"doubted statement {number}": f"the second AI check did not fully back this statement: {text}"
        for number, text in enumerate(in_doubt.values(), 1)
    }
    return {k: v for k, v in passed.items() if k not in in_doubt}, notes


def _with_a_title(finding: Finding, rules: dict[str, Rule]) -> Finding:
    """If the Writer had no words of its own, the title is a whole sentence. Name the check and explain with the sentence."""
    rule = rules.get(finding.check_id or "")
    name = rule.title if rule else CHECKS.get(finding.check_id or "", "")
    if finding.explanation != NO_WORDS or not name or finding.title == name:
        return finding
    return finding.model_copy(update={"title": name, "explanation": finding.title})


def _handling(events: list[dict]) -> dict[str, str]:
    claims = [c for e in events if e["event"] == "waiting_for_human" for c in e["claims"]]
    return {f"f-{c['claim_id']}": c.get("handling") or "ask" for c in claims}


def _mark_dismissed(figures: list[KeyFigure], events: list[dict], findings: list[Finding]) -> None:
    """Note the differences that the reviewer removed, so that no headline brings them back.

    A claim is about a difference if it quotes both figures, each from its own document. Accounts print some figures on two pages.
    """
    claims = {c["claim_id"]: c for e in events if e["event"] == "waiting_for_human" for c in e["claims"]}
    decisions = {k: v for e in events if e["event"] == "decisions" for k, v in e["decisions"].items()}
    removed = [
        [Citation.model_validate(e["citation"]) for e in claims[k].get("evidence", [])]
        for k, v in decisions.items() if v == "rejected" and k in claims
    ]
    kept = [f.citations for f in findings]
    for figure in figures:
        if claimed := figure.claimed:
            both = ((claimed.text, claimed.citation), (figure.current, figure.citation))
            about = [[all(prints(quotes, *one) for one in both) for quotes in group] for group in (removed, kept)]
            claimed.dismissed = any(about[0]) and not any(about[1])


def prints(quotes: list[Citation], figure: str, at: Citation) -> bool:
    whole = re.compile(rf"(?<![\d.,]){re.escape(figure)}(?![\d]|[.,]\d)")
    return any(c.source_id == at.source_id and whole.search(c.quote) for c in quotes)


def _human_review(events: list[dict]) -> HumanReview:
    """How many results the reviewer decided on and kept, how long that took, and what was kept without asking."""
    handling = _handling(events)
    decisions: dict[str, str] = {}
    seconds, asked = 0.0, None
    for event in events:
        if event["event"] == "waiting_for_human":
            asked = datetime.fromisoformat(event["time"])
        elif event["event"] == "decisions" and asked:
            decisions |= event["decisions"]
            seconds += (datetime.fromisoformat(event["time"]) - asked).total_seconds()
            asked = None
    # A claim that needed no answer and was kept is automatic. If the reviewer removed it, a person decided.
    alone = [how for i, d in decisions.items() if d == "confirmed" and (how := handling.get(f"f-{i}", "ask")) != "ask"]
    kept = sum(d == "confirmed" for d in decisions.values()) - len(alone)
    return HumanReview(
        shown=len(decisions) - len(alone), kept=kept, seconds=seconds,
        automatic=alone.count("kept"), unsure=alone.count("unsure"),
    )


def _files_read(events: list[dict], not_checked: dict[str, str]) -> list[FileRead]:
    listed = next((e["result"]["data"] for e in events if e["event"] == "tool" and e["tool"] == "list_documents"), None)
    read: dict[str, set[int]] = {}
    for event in events:
        if event["event"] == "tool" and event["tool"] == "get_page" and event["result"]["ok"]:
            citation = event["result"]["citations"][0]
            read.setdefault(citation["source_id"], set()).add(page_number(citation["locator"]) or 0)
    files = {
        d["doc_id"]: FileRead(name=d["doc_id"], pages=d["pages"], pages_read=len(read.get(d["doc_id"], ())))
        for d in listed or []
    }
    for key, reason in not_checked.items():
        prefix = next((p for p in FILE_NOTES if key.startswith(p)), None)
        if prefix:
            file = files.setdefault(key.removeprefix(prefix), FileRead(name=key.removeprefix(prefix)))
            file.note = ". ".join(filter(None, [file.note, reason[:1].upper() + reason[1:]]))
    return list(files.values())


def _loan_quotes(accounts: _Accounts | None, sources: list[Source]) -> list[Citation]:
    """The words of the application that say how much, for how long and at what rate."""
    loan = accounts.reply.loan if accounts else None
    uploads = [s for s in sources if s.citation.kind == "upload"]
    quotes: dict[str, Citation] = {}
    for part in (loan.amount, loan.term, loan.rate) if loan else ():
        if part and 1 <= part.source <= len(uploads) and len(part.quote) <= 400:
            source = uploads[part.source - 1]
            if quote_in_text(part.quote, source.text):
                quotes.setdefault(part.quote, source.citation.model_copy(update={"quote": part.quote}))
    return list(quotes.values())


def _borrower(events: list[dict], sources: list[Source], loan: list[Citation]) -> str:
    """The company in the application, if its name is really printed there."""
    named = [n for reply in _replies(events, "researcher") for n in reply.get("companies") or []]
    first = {c.source_id for c in loan}
    for entry in sorted(named, key=lambda n: n["doc_id"] not in first):
        texts = [s.text for s in sources if s.citation.source_id == entry["doc_id"]]
        if entry["company"].strip() and any(quote_in_text(entry["company"], t) for t in texts):
            return " ".join(entry["company"].split())
    return ""


# -------------------------------- Key figures --------------------------------


@contextmanager
def _upload_folder(folder: str | Path | None):
    before = config.UPLOAD_DIR
    config.UPLOAD_DIR = Path(folder) if folder else before
    try:
        yield
    finally:
        config.UPLOAD_DIR = before


def _key_figures(accounts: _Accounts | None, sources: list[Source]) -> tuple[list[KeyFigure], dict[str, str]]:
    """Headline figures, and the ones left out because two readings do not agree.

    Code reads the tables, and the model copied the same rows for the ratios. If both
    have a figure, they must agree. A missing figure is safer than a wrong one.
    """
    tables = {f.label: f for f in find_key_figures()}
    if accounts is None:
        return list(tables.values()), {}
    main = next((parts[0].citation.source_id for parts in accounts.evidence.values()), "")
    if any(f.citation.source_id != main for f in tables.values()):
        tables = {}  # another document, so the two cannot be compared
    any_table = next(iter(tables.values()), None)
    years = {
        "current_year": any_table.current_year if any_table else str(accounts.reply.accounts_year or "Latest year"),
        "prior_year": any_table.prior_year if any_table else "Year before",
    }
    figures, unsure = [], {}
    for label, name, _ in KEY_ROWS:
        figure = tables.get(label)
        value, prior = accounts.values.get(name), accounts.values.get(f"prior_{name}")
        if figure and value is not None:
            pairs = [(to_number(figure.current), value), (to_number(figure.prior), prior)]
            if any(b is not None and a != b for a, b in pairs):
                unsure[f"{label} on page 1"] = "code and the model read different figures, so neither is shown"
                continue
        if figure is None and value is not None:
            figure = KeyFigure(
                label=label, current=_show(value), prior="" if prior is None else _show(prior),
                unit=accounts.unit, citation=accounts.evidence[name][0].citation, **years,
            )
        if figure:
            figure.claimed = _claimed(name, value, accounts, sources)
            figures.append(figure)
    return figures, unsure


def _show(value: float) -> str:
    return f"({abs(value):,.10g})" if value < 0 else f"{value:,.10g}"


def _claimed(name: str, value: float | None, accounts: _Accounts, sources: list[Source]) -> Claimed | None:
    """The same figure in the application. None if the year or the unit does not match."""
    reply = accounts.reply
    figure = next((f for f in reply.claimed if f.name == name and len(f.parts) == 1), None)
    uploads = [s for s in sources if s.citation.kind == "upload"]
    if figure is None or value is None or not 1 <= figure.parts[0].source <= len(uploads):
        return None
    if reply.claimed_year and reply.accounts_year and reply.claimed_year != reply.accounts_year:
        return None
    part = figure.parts[0]
    source = uploads[part.source - 1]
    printed = next((n for n in re.findall(r"\(?\d[\d,]*(?:\.\d+)?\)?", part.quote) if abs(to_number(n) or 0) == abs(part.value)), None)
    if printed is None or len(part.quote) > 400 or not quote_in_text(part.quote, source.text):
        return None
    if source.citation.source_id == accounts.evidence[name][0].citation.source_id:
        return None
    unit = part.quote if find_scale(part.quote) else find_unit([source])
    compared = compare_numbers(part.value, value, unit or "unknown", accounts.unit or "not shown")
    if not compared.ok:
        return None
    same_unit = (find_currency(unit), find_scale(unit)) == (find_currency(accounts.unit), find_scale(accounts.unit))
    text = printed if same_unit else re.sub(r"^.*?(?=\S*" + re.escape(printed) + ")", "", part.quote)
    citation = source.citation.model_copy(update={"quote": part.quote})
    return Claimed(text=shorten(text, 24), citation=citation, differs=compared.data["mismatch"])


def find_key_figures() -> list[KeyFigure]:
    """Read headline figures from the tables in the uploaded accounts. [] if none are found.

    Only uses a table whose headings name exactly two years.
    """
    documents = list_documents()
    best: list[KeyFigure] = []
    for document in documents.data or []:
        found: dict[str, KeyFigure] = {}
        for page in _likely_pages(document.doc_id):
            for index in range(MAX_TABLES):
                table = get_table(document.doc_id, page, index)
                if not table.ok:
                    break
                for figure in _read_table(table.data.rows, table.citations):
                    found.setdefault(figure.label, figure)
        # One unit and the same two years for the whole table, never a mix.
        kinds = Counter((f.unit, f.current_year, f.prior_year) for f in found.values())
        kind = kinds.most_common(1)[0][0] if kinds else None
        same = [found[label] for label, *_ in KEY_ROWS if label in found]
        same = [f for f in same if (f.unit, f.current_year, f.prior_year) == kind]
        if len(same) > len(best):
            best = same
    return best


def _likely_pages(doc_id: str) -> list[int]:
    """Pages that name at least two of the rows we want, best first."""
    hits: Counter[int] = Counter()
    for _, _, names in KEY_ROWS:
        pages = set()
        for name in names:
            result = search_text(name, doc_id=doc_id, max_hits=50)
            pages |= {hit.page for hit in result.data or []}
        hits.update(pages)
    return [page for page, count in hits.most_common(6) if count > 1]


def _row_names(cell: str) -> set[str]:
    """The label of a row. Hong Kong accounts often print it in English and Chinese."""
    text = " ".join(cell.split()).casefold()
    chinese = "".join(re.findall(r"[\u4e00-\u9fff]+", text))
    return {text, chinese, " ".join(re.sub(r"[\u4e00-\u9fff]+", " ", text).split())} - {""}


def _read_table(rows: list[list[str]], citations: list[Citation]) -> list[KeyFigure]:
    """Pick out the key rows of one table, if it compares exactly two years."""
    years: dict[int, str] = {}
    for row in rows[:4]:
        for column, cell in enumerate(row[1:], 1):
            year = re.search(r"(?<!\d)20\d\d(?!\d)", cell)
            if year and to_number(cell) in (None, float(year[0])):
                years.setdefault(column, year[0])
    if len(years) != 2 or len(set(years.values())) != 2:
        return []
    current, prior = sorted(years, key=years.__getitem__, reverse=True)
    heading = " ".join(cell for row in rows[:4] for cell in row)
    unit = re.search(r"(?:(?:HK|US)\$|RMB)\s*(?:['’]?000|thousands?|millions?|m\b)?|千港元|百萬港元|人民幣千元", heading)

    figures = []
    for row in rows:
        names = _row_names(row[0])
        label = next((label for label, _, printed in KEY_ROWS if names & set(printed)), None)
        if label is None or to_number(row[current]) is None or to_number(row[prior]) is None:
            continue
        citation = next((c for c in citations if row[current] in c.quote and row[0] in c.quote), None)
        if citation:
            figures.append(KeyFigure(
                label=label, current=row[current], prior=row[prior], current_year=years[current],
                prior_year=years[prior], unit=unit[0] if unit else "", citation=citation,
            ))
    return figures
