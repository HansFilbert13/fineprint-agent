"""Checks on the uploaded files: which pages to read, whose files they are, what was missed."""
from __future__ import annotations

import re
from itertools import zip_longest

from fineprint.agent.state import Claim, Evidence, RunState, Source
from fineprint.contract import DocumentInfo
from fineprint.verify import normalize, quote_in_text

KEY_PAGES_NOTE = (
    "The documents are too long to show in full. These are the pages most likely to matter. "
    "Use search_text and get_page to read more."
)
# Where a long annual report says what a lender needs. The first ones matter most.
STATEMENTS = (
    "statement of financial position", "statement of profit or loss", "statement of cash flows",
    "statement of comprehensive income", "income statement", "balance sheet", "cash flow statement",
    "綜合財務狀況表", "綜合損益", "綜合現金流量表",
)
TOPICS = (
    "independent auditor", "going concern", "contingent liabilities", "pledge of assets", "pledged",
    "bank borrowings", "largest customer", "major customers", "related party", "events after",
    "capital commitments", "depreciation", "covenant", "change of auditor",
    "獨立核數師報告", "持續經營", "或然負債", "資產抵押", "銀行借款", "主要客戶", "關連方", "報告期後事項",
)
SHORT = 10  # a document of this length, such as an application, is read whole
HITS = 6  # pages looked at for each phrase

# Words that do not tell two companies apart.
CHINESE_COMMON = re.compile(r"股份有限公司|有限公司|控股|集團|集团|公司")
COMMON = {"limited", "ltd", "holdings", "holding", "group", "company", "co", "corporation", "the", "inc", "and"}
ENOUGH = 0.6  # share of a statement's words that a quote must hold to count as checked


def pick_pages(tools: dict, documents: list[DocumentInfo], limit: int) -> dict[str, list[int]]:
    """Choose the pages to read when there are too many. {} if we cannot search."""
    if "search_text" not in tools:
        return {}
    short = [d for d in documents if 0 < d.pages <= SHORT]
    chosen = [(d.doc_id, n) for d in short for n in range(1, d.pages + 1)][:limit]
    long = [d for d in documents if d.pages > SHORT]

    def pages_with(phrase: str, d: DocumentInfo, extra: int) -> list[tuple[str, int]]:
        result = tools["search_text"](query=phrase, doc_id=d.doc_id, max_hits=HITS)
        pages = [hit.page for hit in result.data] if result.ok else []
        # A statement often runs on to the next page.
        return [(d.doc_id, n) for page in pages for n in range(page, min(page + extra, d.pages) + 1)]

    found = [pages_with(p, d, 1) for p in STATEMENTS for d in long]
    found += [pages_with(p, d, 0) for p in TOPICS for d in long]
    # One page for each phrase in turn, so one common phrase cannot use up the limit.
    chosen += [page for row in zip_longest(*found) for page in row if page]
    result: dict[str, list[int]] = {}
    for doc_id, page in list(dict.fromkeys(chosen))[:limit]:
        result.setdefault(doc_id, []).append(page)
    return {doc_id: sorted(pages) for doc_id, pages in result.items()}


def _name_words(company: str) -> frozenset[str]:
    return frozenset(re.findall(r"\w+", CHINESE_COMMON.sub(" ", company.lower()))) - COMMON


def _is_chinese(company: str) -> bool:
    return bool(re.search(r"[\u3400-\u9fff]", company))


def names_to_check(named: list, sources: list[Source]) -> str:
    """A Chinese and an English name cannot be compared by code. "" if there is nothing to say."""
    chinese = {n.company for n in named if _is_chinese(n.company)}
    english = {n.company for n in named if not _is_chinese(n.company)}
    if not chinese or not english:
        return ""
    # Most Hong Kong reports print both names on the cover, which settles it.
    for source in sources:
        if any(quote_in_text(c, source.text) and quote_in_text(e, source.text) for c in chinese for e in english):
            return ""
    return (
        f"check that these are the same company: {', '.join(sorted(english))} and {', '.join(sorted(chinese))}"
    )


def names_borrower(text: str, named: list) -> bool:
    """True if a web page prints the name of the borrower, or we do not know the name."""
    names = [_name_words(n.company) for n in named]
    words = set(re.findall(r"\w+", CHINESE_COMMON.sub(" ", text.lower())))
    return not any(names) or any(name and name <= words for name in names)


def compare_companies(named: list, sources: list[Source]) -> list[Claim]:
    """One claim if the uploaded documents are about companies with different names."""
    found: dict[frozenset[str], tuple[str, Evidence]] = {}
    for entry in named:
        words = _name_words(entry.company)
        if _is_chinese(entry.company) and any(not _is_chinese(n.company) for n in named):
            continue  # see names_to_check
        for source in sources:
            citation = source.citation
            if citation.source_id == entry.doc_id and words and quote_in_text(entry.company, source.text):
                quote = citation.model_copy(update={"quote": entry.company[:400], "tier": 1})
                evidence = Evidence(citation=quote, origin="other", supports=True)
                # "ABC Trading" and "ABC Trading (Hong Kong)" are taken as the same.
                if not any(words <= other or other <= words for other in found):
                    found[words] = (f"{entry.company} ({entry.doc_id})", evidence)
                break
    if len(found) < 2:
        return []
    return [
        Claim(
            claim_id="different-companies",
            rule_id="different_companies",
            text="Documents name different companies: " + "; ".join(name for name, _ in found.values()),
            evidence=[evidence for _, evidence in found.values()],
            status="single_source",
        )
    ]


def flag_missing_report(state: RunState) -> RunState:
    """Add a red flag if there is no audited annual report. After the Skeptic, because there is no quote to judge."""
    rule = "accounts_old_or_unaudited"
    if not state.missing_report or any(rule in (c.check_id, c.rule_id) for c in state.claims):
        return state
    claim = Claim(
        claim_id="missing-report",
        rule_id=rule,
        text="No audited annual report: the files hold no auditor's report with financial statements, "
        "so the borrower's figures could not be checked against audited accounts.",
    )
    return state.model_copy(update={"claims": [*state.claims, claim]})


def missed_statements(statements: list[str], claims: list[Claim], sources: list[Source]) -> list[str]:
    """The borrower's statements that no claim quotes."""
    quotes = [set(re.findall(r"\w+", normalize(e.citation.quote))) for c in claims for e in c.evidence]
    missed = []
    for statement in dict.fromkeys(statements):
        words = set(re.findall(r"\w+", normalize(statement)))
        real = any(quote_in_text(statement, s.text) for s in sources if s.citation.kind == "upload")
        checked = any(
            len(words & quote) >= ENOUGH * len(words) or (len(quote) > 2 and quote <= words) for quote in quotes
        )
        if words and real and not checked:
            missed.append(statement)
    return missed
