"""Compares the directors in the loan application with the other files. Check C03.

The model can write that the lists match and overlook one name. Code looks for every name instead.
It knows names with a title, such as "Mr Demo Lee". Others are left to the Researcher.
"""
from __future__ import annotations

import re

from fineprint.agent.state import Claim, Evidence, Source
from fineprint.contract import Citation
from fineprint.tools.reports import _is_application
from fineprint.verify import label_claim, who_said_it

CHECK = "C03"
TITLED = re.compile(r"\b(?:Mrs?|Ms|Miss|Dr|Prof(?:essor)?|Sir|Madam)\b\.?((?:[ \t]+[A-Z][\w'’.-]*){2,6})")
ROLE_WORDS = {"executive", "independent", "non", "non-executive", "managing", "director", "chief", "chairman", "chairperson", "chairwoman", "chair", "finance"}
IS_DIRECTOR = re.compile(r"\bdirectors?\b|\bchair(?:man|person|woman)?\b", re.I)
HEADING = re.compile(r"^\W*(?:the )?(?:board of )?directors\W*$", re.I)
LEFT = re.compile(r"\b(?:former|resigned|retired|until)\b", re.I)
LONGEST = 400  # letters in a quote

Pages = dict[str, dict[int, str]]  # every page of every file: {doc_id: {page: text}}


def _words(name: str) -> frozenset[str]:
    return frozenset(w for w in re.findall(r"[^\W_]+", name.lower()) if len(w) > 1)


def _name(line: str) -> str:
    """'Mr Demo Lee' from 'Mr Demo Lee, Executive Director'. "" if the line names nobody with a title."""
    found = TITLED.search(line)
    if not found:
        return ""
    kept = []
    for word in found[1].split():
        if word.lower().strip(".") in ROLE_WORDS:
            break
        kept.append(word)
    return " ".join([found[0].split()[0], *kept]) if len(_words(" ".join(kept))) > 1 else ""


def _directors(text: str) -> dict[str, str]:
    """{name: line} of the directors on one page of the application."""
    found, in_list = {}, False
    for line in (raw.strip() for raw in text.splitlines()):
        if HEADING.match(line):
            in_list = True
            continue
        name = _name(line)
        # Below the heading, each line starts with a name. A space after the heading is allowed.
        in_list = in_list and (bool(TITLED.match(line.lstrip("-•*0123456789.() "))) or not (line or found))
        if name and (in_list or IS_DIRECTOR.search(line)) and not LEFT.search(line):
            found.setdefault(name, line)
    return found


def _is_named(name: str, text: str) -> bool:
    """True if the words of the name stand together, in any order. One of four or more may be missing."""
    wanted = _words(name.split(" ", 1)[1])
    words = re.findall(r"[^\W_]+", text.lower())
    size, enough = len(wanted) + 2, len(wanted) - (len(wanted) > 3)
    return any(len(wanted & set(words[n : n + size])) >= enough for n, word in enumerate(words) if word in wanted)


def _list_of(names: list[str], pages: dict[int, str]) -> tuple[int, str, list[str]] | None:
    """(page, quote, names) where a file names the most of these directors. None if it names no directors."""
    best: tuple[int, str, list[str]] | None = None
    for number, text in pages.items():
        here = [n for n in names if _is_named(n, text)]
        if not here or not IS_DIRECTOR.search(text) or (best and len(here) <= len(best[2])):
            continue
        lines = text.splitlines()
        at = [i for i, line in enumerate(lines) if any(_is_named(n, line) for n in here)]
        if not at:
            continue
        end = at[0]
        while end + 1 in at:  # only lines that follow each other, so the quote is a list
            end += 1
        quote = "\n".join(lines[at[0] : end + 1]).strip()
        if len(quote) > LONGEST:
            quote = lines[at[0]].strip()[:LONGEST].rstrip()
        best = number, quote, here
    return best


def compare_directors(pages: Pages, sources: list[Source]) -> Claim | None:
    """A claim if the application names a director that no other file names. None if all are there, or nobody can tell."""
    forms = [i for i, texts in pages.items() if _is_application(list(texts.values()))]
    others = {i: texts for i, texts in pages.items() if i not in forms}
    listed: dict[str, Citation] = {}
    for doc_id in forms:
        for number, text in pages[doc_id].items():
            for name, line in _directors(text).items():
                if len(line) <= LONGEST:
                    listed.setdefault(name, _cite(doc_id, number, line, sources))
    missing = [n for n in listed if not any(_is_named(n, t) for texts in others.values() for t in texts.values())]
    lists = [(i, found) for i, texts in others.items() if (found := _list_of(list(listed), texts))]
    if not missing or not lists:
        return None
    # A company announcement can name one director. The list with the most names is the board.
    doc_id, (number, quote, named) = max(lists, key=lambda entry: len(entry[1][2]))
    against = _cite(doc_id, number, quote, sources)
    source = Source(citation=against, text=pages[doc_id][number])
    evidence = [Evidence(citation=listed[n], origin="borrower", supports=True) for n in missing]
    evidence.append(Evidence(citation=against, origin=who_said_it(source, "borrower", sources), supports=False))
    return Claim(
        claim_id="compare-directors",
        check_id=CHECK,
        text=f"The application names {_joined(missing)} as {'a director' if len(missing) == 1 else 'directors'}, but no other file does. "
        f"{doc_id} names {_joined(named)}.",
        evidence=evidence,
        status=label_claim(evidence),
    )


def use_comparison(claims: list[Claim], compared: Claim | None) -> list[Claim]:
    """Add the claim of the code, and drop a claim of the model that says the directors match."""
    if compared is None:
        return claims
    others = [c for c in claims if c.check_id != CHECK or c.status == "contradicted"]
    missing = [_name(e.citation.quote) for e in compared.evidence if e.supports]
    for claim in others:
        said = " ".join([claim.text, *(e.citation.quote for e in claim.evidence)])
        if claim.check_id == CHECK and all(_is_named(name, said) for name in missing):
            return others  # the model found it too
    return [*others, compared]


def _cite(doc_id: str, page: int, quote: str, sources: list[Source]) -> Citation:
    """The place as the page itself says it, which can be 'p.3 (scan)'."""
    for source in sources:
        at = source.citation
        if source.is_page and at.source_id == doc_id and re.match(rf"p\.{page}(?!\d)", at.locator):
            return at.model_copy(update={"quote": quote, "tier": 1})
    return Citation(source_id=doc_id, kind="upload", locator=f"p.{page}", quote=quote, tier=1)


def _joined(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"
