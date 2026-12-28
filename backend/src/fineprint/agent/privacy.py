"""Hides names and personal details before a prompt leaves this computer. AREA 1.

Only code decides what to hide. Names are found in two ways: by how they are written, such
as "Mr" or "Limited" beside them, and because a capitalised word is not ordinary English
or a word of finance. If code is not sure, it hides the word. Every name gets a code, such as [PERSON_1], and the codes
in the reply are changed back here, so the rest of the agent only sees the real words.
Money, dates and percentages stay, because the agent has to check them.

No list of rules finds every name. The user sees what was found and can add to it.
"""
from __future__ import annotations

import gzip
import re
import threading
from collections.abc import Callable, Iterable, Iterator
from functools import cache, wraps
from typing import NamedTuple
from urllib.parse import unquote

from fineprint import config
from fineprint.agent.llm import LLM, Reply

NOTE = """Names and personal details were replaced by codes, such as [PERSON_1] or [COMPANY_2].
The same number is the same person or company. A letter, as in [PERSON_1B], is another way the name is written.
Copy the codes exactly, also inside quotes. Never guess what is behind a code."""


_CODE = re.compile(r"[A-Z]+_\d+[A-Z]?")


class PrivacyError(RuntimeError):
    """The prompt still held something private, so it was not sent."""


class Private(NamedTuple):
    kind: str
    text: str


# What to look for -------------------------------------------------------------------

# Words that end a company's own name: "Chi Ho | Development Holdings Limited".
_BUSINESS = set(
    "development developments holdings holding group trading construction engineering property properties investment"
    " investments ventures venture enterprise enterprises international industries industrial supplies company co"
    " commercial bank finance financial capital services solutions technology technologies logistics limited ltd"
    " corporation corp inc plc llp cpa partners management consultants consulting design contractors trust".split()
)
_SUFFIX = r"(?:Company Limited|COMPANY LIMITED|Co\.?,? Ltd\b\.?|CO\.?,? LTD\b\.?|Limited|LIMITED|Ltd\b\.?|LTD\b\.?|LLP|PLC|Inc\b\.?|(?:Corporation|CORPORATION)(?: Limited| LIMITED)?)"
_WORD = r"(?:[A-Z][\w&'’-]*|[A-Z]\.|\d+[A-Z]\w*|&|\((?:[A-Z][\w.-]*\s?)+\))"
_COMPANY = re.compile(rf"{_WORD}(?: (?:{_WORD}|of|and)){{0,8}}? {_SUFFIX}(?!\w)")
_CHINESE_COMPANY = re.compile(r"[\u3400-\u9fff（）()]{2,24}?(?:股份有限公司|有限公司|銀行(?!(?:股份)?有限)|银行(?!(?:股份)?有限)|會計師事務所|会计师事务所|集團|集团|工廠|布廠|酒店|餐廳|超級市場)")
_BEFORE_CHINESE = re.compile(r"^.*[與与和及由向在為为是於于的對对即]")  # words that are not part of the name
_OPENING = re.compile(
    r"^(?:(?:To the (?:members|shareholders|directors|board of directors) of|The|And|As|By|For|From|In|If|Both|To|Of|With|Between|That|While)\s)+",
    re.I,
)
_KNOWN_AS = re.compile(rf"\b{_WORD}(?: {_WORD}){{0,3}} (?:Bank|Hotel|Restaurant|Trading|Partners|Group)\b")  # China Merchants Bank
_JOB = re.compile(r"^.*\b(?:Directors?|Chairman|Chairperson|Secretary|Officer|Members?)\b\)?\s+", re.I)  # from the column beside it
_WRAPPED = re.compile(rf"^(?:{_WORD} ){{0,4}}{_SUFFIX}(?!\w)")  # a name that goes on from the line before
_DEFINED = re.compile(r"\s*\((?:[^()“”\"]{0,40}\s)?[“\"]([^”\"]{2,40})[”\"]\)")  # Acasa Property Limited (“Acasa”)
_NOT_A_NAME = set(
    "company group bank borrower lender property listing shares share subsidiary subsidiaries board directors director"
    " exchange code policy loan facility guarantor vendor purchaser agreement parent issuer applicant".split()
)
# Everybody deals with these, so their name says nothing about the borrower.
_PUBLIC = re.compile(
    r"stock exchange|hong kong exchanges|institute of certified|monetary authority|securities and futures|"
    r"inland revenue|companies registry|證券交易所|联合交易所|聯合交易所|金融管理局|會計師公會",
    re.I,
)

_TITLE = r"(?:Mr|Mrs|Ms|Miss|Dr|Prof|Madam|Sir|Mdm)\b\.?"
_NAME_WORD = r"(?:[A-Z]['’])?[A-Z][a-z]+(?:[A-Z][a-z]+)?(?:-[A-Za-z][a-z]+)?"
_ROLES = set(
    "chairman chairperson chairwoman chief executive independent managing director directors company secretary"
    " authorised president vice manager partner auditor certified public non-executive member committee senior head"
    " financial officer the and or who is was has units unit road street hong kong limited".split()
)
_TITLED = re.compile(rf"{_TITLE} ({_NAME_WORD}(?: {_NAME_WORD}){{0,3}}(?:, {_NAME_WORD})?)")
_TITLED_CAPITALS = re.compile(rf"(?:MR|MRS|MS|MISS|DR)\b\.? ([A-Z]{{2,}}(?: [A-Z]{{2,}}){{1,3}}(?:, [A-Z]{{2,}})?)")
_LABEL = (
    r"(?i:Directors?|Chairman|Chairperson|Guarantors?|Shareholders?|Signed by|Signatory|Contact(?: person)?|Applicant|"
    r"Full name|Name of (?:director|applicant|guarantor|shareholder)|Prepared by|Witness|Beneficial owner|Spouse)"
)
_LABELLED = re.compile(rf"\b{_LABEL}\s*[:|]\s*(?:{_TITLE}\s*)?({_NAME_WORD}(?: {_NAME_WORD}){{1,3}}(?:, {_NAME_WORD})?)")
_SURNAMES = (
    "Au Chan Chang Chau Chen Cheng Cheung Chiu Choi Chow Choy Chu Chui Chun Chung Fan Fok Fong Fu Fung Hau Ho Hui Hung "
    "Ip Kam Ko Kong Koo Kwan Kwok Kwong Lai Lam Lau Law Lee Leung Li Liang Lin Ling Liu Lo Lok Lui Luk Ma Mak Man Mok "
    "Moy Ng Ngai Pang Poon Pun Shek Shum Siu So Szeto Tam Tan Tang Tong Tsang Tse Tsoi Tsui Wan Wang Wong Woo Wu Yam "
    "Yan Yau Yeung Yim Yip Yiu Yu Yue Yuen Yung Zhang Zhao Zheng Zhou Zhu Huang Xu Sun Guo Lin Luo"
).split()
_BUILDING = r"(?:Centre|Center|Tower|Building|Plaza|Mansion|Garden|Gardens|Estate|Park)"
_ROMANISED = re.compile(  # Ho Chi Kwan, Chan Tai-man
    rf"\b(?:{'|'.join(_SURNAMES)}) [A-Z][a-z]{{1,5}}(?: [A-Z][a-z]{{1,5}}|-[A-Za-z][a-z]{{1,5}})(?:, {_NAME_WORD})?(?!\w| {_BUILDING})"
)
_ENGLISH_FIRST = re.compile(rf"(?<!, )\b[A-Z][a-z]{{2,}} (?:{_NAME_WORD} )?(?:{'|'.join(_SURNAMES)}) [A-Z][a-z]{{1,5}} [A-Z][a-z]{{1,5}}\b")
_CHINESE_SURNAMES = (
    "陳陈李張张黃黄何梁林吳吴王劉刘楊杨鄭郑周許许葉叶羅罗蔡謝谢鄧邓馮冯曾蕭萧潘袁于董余蘇苏朱馬马胡郭高徐孫孙趙赵呂吕丁任姚盧卢"
    "傅鍾钟姜崔譚谭廖范汪陸陆金石戴賈贾韋韦夏邱方侯鄒邹熊孟秦白江閻阎薛尹段雷黎史龍龙賀贺陶顧顾毛郝龔龚邵萬万錢钱嚴严覃武莫孔向湯汤"
)
_CHINESE_PERSON = re.compile(
    rf"([{_CHINESE_SURNAMES}][\u4e00-\u9fff]{{1,2}})(?=先生|女士|小姐|博士|太太|教授)"
    rf"|(?:董事|主席|擔保人|担保人|申請人|申请人|股東|股东|聯絡人|联络人|姓名|簽署|签署)\s*[:：|]\s*([{_CHINESE_SURNAMES}][\u4e00-\u9fff]{{1,2}})(?![\u4e00-\u9fff])"
)

_STREET = r"(?:Road|Street|Avenue|Lane|Drive|Terrace|Path|Highway|Crescent)"
# (kind, pattern). If a pattern has a group, only that part is hidden.
_DETAILS = [
    ("EMAIL", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("WEBSITE", re.compile(r"https?://[^\s<>\"'()\[\]|，。）]+")),
    ("WEBSITE", re.compile(r"(?:https?://)?(?:www\.)[\w-]+(?:\.[\w-]+)+(?:/[\w./?=&%-]*)?|\b[\w-]+\.(?:com|org|net)\.hk\b", re.I)),
    ("ID", re.compile(r"(?<![A-Za-z0-9])[A-Z]{1,2}\d{6}\s?\(?[0-9A]\)?(?![A-Za-z0-9])")),
    ("ID", re.compile(r"(?:passport|identity card|HKID|身份證|身份证|護照|护照)[^\n\d]{0,25}?([A-Z]{0,2}\d{6,9}(?:\s?\([0-9A]\))?)", re.I)),
    ("ID", re.compile(r"(?:business registration|company (?:registration )?(?:no|number)|BR no|CR no|商業登記|商业登记)[^\n\d]{0,25}?(\d{6,11}(?:-\d{3}[-\d]*)?)", re.I)),
    ("ID", re.compile(r"(?<![A-Za-z0-9])(?=[0-9A-Z]*\d[0-9A-Z]*[A-Z])(?=[0-9A-Z]*\d{4})[0-9A-Z]{10,22}(?![A-Za-z0-9])")),
    ("STOCK_CODE", re.compile(r"(?:stock code|股份代號|股份代号)\s*[:：|]?\s*(\d{4,5})\b", re.I)),
    ("ACCOUNT", re.compile(r"(?:account|a/c|acct|戶口|户口|賬戶|账户|帳戶)(?: (?:no|number))?[^\n\d]{0,20}?(\d(?:[ -]?\d){8,17})(?![\d,.])", re.I)),
    ("PHONE", re.compile(r"\+\d{1,3}[ -]?\d{3,4}[ -]?\d{4}(?!\d)")),
    ("PHONE", re.compile(r"(?:tel|phone|telephone|mobile|fax|whatsapp|電話|电话|手機|手机|傳真)[^\n\d+]{0,20}((?:\(?\+?852\)?[ -]?)?\d{4}[ -]?\d{4})(?!\d)", re.I)),
    ("PHONE", re.compile(r"\b(?:call|reach|contact|text|message|ring)\b[^\n\d]{0,30}?(\d{4}[ -]\d{4})(?!\d)", re.I)),
    ("ADDRESS", re.compile(rf"(?:\b\d+[A-Z]?(?:\s?[-–]\s?\d+[A-Z]?)?,? )?\b(?:[A-Z][\w'’]+ ){{1,4}}{_STREET}\b")),
    ("ADDRESS", re.compile(r"\b(?:Units?|Flat|Room|Rm\.?|Suite|Shop)\s(?:No\.? ?)?[A-Z]?\d{1,4}[A-Z]?(?:(?:, | and |, and | & )\d{1,4}[A-Z]?)*(?!/)")),
    ("ADDRESS", re.compile(r"\b\d{1,3}/F\b")),
    ("ADDRESS", re.compile(r"\bP\.?O\.? Box \d+", re.I)),
    ("ADDRESS", re.compile(rf"\b(?:[A-Z][a-z]+ ){{1,3}}{_BUILDING}\b(?: \d{{1,2}}\b)?")),
    ("ADDRESS", re.compile(r"(?:香港|九龍|九龙|新界)[\u4e00-\u9fff]{1,12}(?:道|街|路)[\u4e00-\u9fff\d]{0,16}(?:號|号|樓|楼|室)")),
]


def _companies(text: str) -> Iterator[Private]:
    people = [item.text for item in _people(text)]
    for match in _COMPANY.finditer(text):
        name = _JOB.sub("", match[0])
        for person in people:  # a name in the column beside it
            if name.startswith(f"{person} "):
                name = name[len(person) + 1 :]
        name = _OPENING.sub("", name)
        words = re.findall(r"[A-Za-z0-9&'’.-]+", name)
        if _PUBLIC.search(name) or all(len(w.strip(".")) == 1 or w.lower().strip(".") in _BUSINESS for w in words):
            continue
        kind = "BANK" if re.search(r"\bbank", name, re.I) else "COMPANY"
        yield Private(kind, name)
        if defined := _DEFINED.match(text, match.end()):
            if not set(re.findall(r"[a-z]+", defined[1].lower())) & _NOT_A_NAME:
                yield Private(kind, defined[1])
    for match in _KNOWN_AS.finditer(text):
        name = _OPENING.sub("", match[0])
        words = {w.lower() for w in re.findall(r"[A-Za-z]+", name)}
        # "Total Bank" or "Loans from the Group" is no name. "China Bank" may be one.
        if " " in name and not words - {"hong", "kong", "china", "s"} <= _FINANCE | _BUSINESS | _ROLES:
            yield Private("BANK" if name.endswith("Bank") else "COMPANY", name)
    lines = text.splitlines()
    for line, following in zip(lines, lines[1:]):
        if not _WRAPPED.match(following.strip()):
            continue
        # In a table the name starts the line. In a sentence it ends the line.
        first = re.match(rf"(?:{_WORD} ?){{1,5}}", re.split(r" (?:Hong Kong|The|PRC|China|BVI|[A-Z]+\$|\d)", line.strip())[0])
        last = re.search(rf"(?:{_WORD} ){{0,4}}{_WORD}$", line.strip())
        if first and re.match(r" ?[a-z]", line.strip()[first.end() :]):
            first = None  # an ordinary sentence
        if last and " " not in last[0] and not re.search(r"\b[a-z]+ $", line.strip()[: last.start()]):
            last = None  # one word in another column
        for part in (first, last):
            name = _OPENING.sub("", part[0]).strip() if part else ""
            words = {w.lower() for w in name.split()}
            if len(name) >= 4 and not words <= _BUSINESS | _ROLES | _NOT_A_NAME and not _PUBLIC.search(name):
                yield Private("COMPANY", name)
    for match in _CHINESE_COMPANY.finditer(text):
        name = _BEFORE_CHINESE.sub("", match[0])
        if len(name) >= 4 and not _PUBLIC.search(name) and name[0] not in "本該该":
            yield Private("BANK" if "銀行" in name or "银行" in name else "COMPANY", name)


def _people(text: str) -> Iterator[Private]:
    for pattern in (_TITLED, _TITLED_CAPITALS, _LABELLED, _ROMANISED, _ENGLISH_FIRST):
        for match in pattern.finditer(text):
            words = []
            for word in match[match.lastindex or 0].split():
                if word.strip(",.").lower() in _ROLES:
                    break
                words.append(word)
            # Ho Chi Kwan has one surname and two more words. What follows is the next column.
            if words and words[0] in _SURNAMES and len(words) > 3 and not words[2].endswith(",") and words[0] != "Au":
                words = words[:3]
            name = " ".join(words).rstrip(",")
            after = text[match.end() :]
            if len(words) == 1 and pattern is _TITLED and (rest := re.match(rf"\n({_NAME_WORD}(?: {_NAME_WORD})?)", after)):
                rest_words = [w for w in rest[1].split() if w.lower() not in _ROLES]
                yield from (Private("PERSON", f"{name} {rest_words[0]}") for _ in rest_words[:1])
            elif " " in name:
                yield Private("PERSON", name)
            elif name and pattern is _TITLED:  # Mr. Leung: the name alone is too short to look for
                yield Private("PERSON", match[0][: match.start(1) - match.start() + len(name)])
    for match in _CHINESE_PERSON.finditer(text):
        yield Private("PERSON", match[1] or match[2])


def find_private(text: str, one_page: bool = True) -> list[Private]:
    """Every name and personal detail that is written like one, each once."""
    found = [*_companies(text), *_people(text)]
    for kind, pattern in _DETAILS:
        found += [Private(kind, match[pattern.groups]) for match in pattern.finditer(text)]
    if one_page and re.search(r"\b(?:mobile|phone|telephone|tel)\b|電話|手機", text, re.I):  # a column of phone numbers
        pairs = re.findall(r"(?<![\d,.])([235-9]\d{3})([ -])(\d{4})(?![\d,.])", text)
        found += [Private("PHONE", "".join(p)) for p in pairs if not (p[0].startswith("20") and p[2].startswith("20"))]
    return list(dict.fromkeys(found))


# Words that need no hiding ------------------------------------------------------------

# Written with a capital in contracts and accounts, although they are not names.
_FINANCE = set(
    """a an the and or of in on at to for by from with as is are was be been this that these those it its we our i my you your
    january february march april may june july august september october november december jan feb mar apr jun jul aug sep sept oct nov dec
    monday tuesday wednesday thursday friday saturday sunday fy year years month months quarter
    hong kong hongkong kowloon macau macao china mainland prc taiwan singapore cayman islands british virgin bermuda england uk usa us eu
    no non ltd certified public accountant accountants institute standards standard auditing ethics professional practising
    chinese english region sar
    company companies group borrower lender bank banks board director directors chairman chairperson chairwoman chief executive officer
    managing independent non-executive secretary auditor auditors management committee member members shareholder shareholders owner owners
    guarantor applicant subsidiary subsidiaries associate associates joint venture ventures parent customer customers supplier suppliers
    mr mrs ms miss dr prof madam sir messrs dear yours faithfully sincerely regards
    annual report reports accounts account statement statements consolidated financial position profit loss income comprehensive cash flow flows
    equity changes notes note independent audit opinion basis material uncertainty related going concern key matters matter
    revenue sales cost costs gross net operating finance interest expense expenses tax taxation depreciation amortisation ebitda ebit
    asset assets liability liabilities current non-current borrowings borrowing loan loans term facility facilities overdraft
    receivable receivables payable payables inventory inventories property plant equipment goodwill intangible right-of-use lease leases
    share shares capital reserve reserves retained earnings dividend dividends listing listed listings securities stock code exchange main gem
    pledge pledged charge charged security guarantee guarantees contingent commitments commitment covenant covenants
    party parties transactions transaction balances balance disclosure disclosures annex appendix section schedule table page
    article articles rule rules ordinance ordinances companies code act law regulation governance corporate policy policies
    fair value level level1 hibor prime rate rates best lending sofr libor hkd usd rmb hk cny eur gbp
    hkfrs hkfrss hkas hkasa hksas hksa hkicpa ifrs ias hkas hkex hkexnews hkma sfc mpf ecl fvtpl fvtoci fvoci cgu esg rpt agm egm ceo cfo coo
    coso kpi roe roa dscr ltv gdp vat hkpr blr hkid br cr id it ai pdf nil na tbc tba bvi
    voluntary announcement application business requested purpose source repayment declaration signature date signed place
    limited liability incorporated registered office principal head address telephone tel fax email website contact person name title
    total subtotal within one two three four five more than not exceeding less amount amounts thousand million billion
    increase decrease from used generated investing financing activities year ended ending beginning end period at as
    construction contract contracts project projects customer works work renovation maintenance property development investment holding""".split()
)
_TOKEN = re.compile(r"[A-Z][\w'’]*(?:[-.&/][A-Za-z][\w'’]*)*")
_JOINED = re.compile(r" (?:& )?")  # what may stand between two words of one name


@cache
def _english() -> frozenset[str]:
    """Ordinary English words, from Webster's 1934 dictionary, which is in the public domain."""
    return frozenset(gzip.decompress((config.ROOT / "data" / "english_words.txt.gz").read_bytes()).decode().split())


def _is_ordinary(word: str) -> bool:
    word = re.sub(r"['’][sS]?$", "", word).lower()
    if word in _FINANCE or word in _ROLES or word in _BUSINESS or len(word) == 1:
        return True
    if any(mark in word for mark in "-./&"):
        return all(_is_ordinary(part) for part in re.split(r"[-./&]", word) if part)
    if any(letter.isdigit() for letter in word) or "'" in word or "’" in word:
        return False
    stems = {word, re.sub(r"(?:s|es|d|ed|ing|ly|r|er|est|st)$", "", word), re.sub(r"ies$|ied$", "y", word), re.sub(r"ing$|ed$", "e", word)}
    stems |= {re.sub(r"(.)\1(?:ing|ed)$", r"\1", word), re.sub(r"is(e|ed|es|ing|ation|ations)$", r"iz\1", word)}
    stems |= {re.sub(r"(?:s|d)$", "", stem) for stem in list(stems)}
    return any(len(stem) > 2 and stem in _english() for stem in stems)


def find_unknown(text: str, ordinary: set[str]) -> list[Private]:
    """Capitalised words that are neither ordinary English nor finance, and so may be a name.

    ordinary: words that this borrower's own files also write without a capital.
    """
    found = []
    for line in text.splitlines():
        runs: list[list[re.Match]] = []
        for token in _TOKEN.finditer(line):
            if runs and _JOINED.fullmatch(line[runs[-1][-1].end() : token.start()]):
                runs[-1].append(token)
            else:
                runs.append([token])
        for run in runs:
            in_sentence = re.search(r"[a-z,] $", line[: run[0].start()]) is not None
            if len(run) > 1 and re.match(r" [a-z]", line[run[-1].end() :]):
                in_sentence = True  # "Standard Chartered holds": the second word needs no capital

            def is_term(word: str) -> bool:
                """Fine with a capital, wherever it stands."""
                word = re.sub(r"['’][sS]?$", "", word).lower()
                parts = [part for part in re.split(r"[-./&]", word) if part and not re.fullmatch(r"(?:fy|q|h|note)?\d+", part)]
                return all(p in _FINANCE | _ROLES | _BUSINESS | ordinary or len(p) == 1 for p in parts)

            # In a sentence only a name or a term has a capital. A heading or a first word can be anything.
            strange = [not is_term(t[0]) and (in_sentence or not _is_ordinary(t[0])) for t in run]
            if not any(strange):
                continue
            first, last = strange.index(True), len(run) - 1
            while not strange[last]:
                last -= 1
            # "Jonathan Lee": the word beside a name is often part of it, unless it is a term.
            while first and not is_term(run[first - 1][0]):
                first -= 1
            while last + 1 < len(run) and not is_term(run[last + 1][0]):
                last += 1
            name = re.sub(r"['’][sS]?$", "", line[run[first].start() : run[last].end()])
            before = re.search(r"([A-Z][a-z]+), $", line[: run[0].start()])
            if first == 0 and before and before[1] in _SURNAMES:  # Lam, Peter
                name = f"{before[1]}, {name}"
            if len(name) > 1:
                found.append(Private("NAME", name))
    return list(dict.fromkeys(found))


# Changing names into codes and back ---------------------------------------------------


def _key(text: str) -> str:
    return re.sub(r"[\W_]+", " ", text).strip().lower()


def _other_ways(item: Private) -> list[str]:
    """How the same name may be written elsewhere, without what everybody shares."""
    if re.search(r"[\u4e00-\u9fff]", item.text):
        short = re.sub(r"(?:股份)?有限公司$|集團|集团|控股", "", item.text)
        return [short] if item.kind == "COMPANY" and len(short) >= 3 else []
    if item.kind == "PERSON":
        words, _, english = item.text.partition(", ")
        parts = words.split()
        if not english:  # Jane Smith Tel: the last word may belong to something else
            return [" ".join(parts[:2])] if len(parts) > 2 and parts[0] not in _SURNAMES else []
        if len(parts) < 2:
            return []
        surname, given = parts[0], " ".join(parts[1:])
        return [words, f"{english} {surname}", f"{english} {words}", f"{words} {english}", f"{english} {given} {surname}"]
    if item.kind in ("COMPANY", "BANK"):
        words = item.text.replace("(", " ").replace(")", " ").split()
        own = next((n for n, w in enumerate(words) if w.lower().strip(".,") in _BUSINESS), len(words))
        ways = [" ".join(words[:n]) for n in range(len(words) - 1, max(own, 1) - 1, -1)]
        return [way for way in ways if " " in way or (len(way) >= 5 and own == 1)]
    return []


class Mask:
    """Knows the private words of one research. Codes stay the same as long as it lives."""

    def __init__(self, also: Iterable[str] = ()):
        self._lock = threading.RLock()  # several claims are checked at the same time
        self._codes: dict[str, str] = {}  # how a name is compared -> code
        self._words: dict[str, str] = {}  # code -> the name as it was printed first
        self._count: dict[str, int] = {}
        self._pattern: re.Pattern | None = None
        self._ordinary: set[str] = set()
        for text in also:
            self._add(Private("NAME", " ".join(text.split())))

    def read(self, documents: Iterable[str]) -> None:
        """Learn from the borrower's files and web pages. Here an unknown word is hidden too.

        Never for a prompt: our own instructions would be changed too.
        """
        documents = list(documents)
        with self._lock:
            for text in documents:
                self._ordinary |= {word for word in re.findall(r"(?<![\w.@/-])[a-z]{3,}(?![\w@]|\.\w)", text)}
                # Long names first, so "Chi Ho" becomes another way to write the full name.
                for item in sorted(find_private(text), key=lambda found: -len(found.text)):
                    self._add(item)
            for text in documents:
                # Without the names that are known already, so only the rest is looked at.
                for item in sorted(find_unknown(self.hide(text), self._ordinary), key=lambda found: -len(found.text)):
                    if not _CODE.search(item.text) and item.text.strip("[]") not in self._kinds():
                        self._add(item)

    def read_web(self, text: str) -> None:
        """Learn the addresses of a public page, because they can hold the name of the borrower.

        Its other names are public and not hidden, unless the borrower's files have them too.
        """
        with self._lock:
            for item in find_private(text):
                if item.kind == "WEBSITE":
                    self._add(item)

    def _kinds(self) -> set[str]:
        return {code[1:-1] for code in self._words}

    def _add(self, item: Private) -> None:
        item = item._replace(text=item.text.strip(" .,;:"))
        if len(_key(item.text)) < 2 or _key(item.text) in self._codes:
            return
        self._count[item.kind] = number = self._count.get(item.kind, 0) + 1
        for letter, way in zip(" BCDEFGHIJKLMNO", dict.fromkeys([item.text, *_other_ways(item)])):
            if _key(way) not in self._codes:
                code = f"[{item.kind}_{number}{letter.strip()}]"
                self._codes[_key(way)], self._words[code] = code, way
        self._pattern = None

    @property
    def found(self) -> list[Private]:
        """What is hidden, without the other ways to write a name."""
        with self._lock:
            return [Private(code[1:].rsplit("_", 1)[0], w) for code, w in self._words.items() if code[-2].isdigit()]

    def hide(self, text: str) -> str:
        """The text with codes, for the names that read() has found."""
        with self._lock:
            if self._pattern is None and self._codes:
                ways = sorted(self._codes, key=len, reverse=True)
                self._pattern = re.compile("|".join(self._how_to_find(way) for way in ways))
            return self._pattern.sub(self._code_for, text) if self._pattern else text

    def _how_to_find(self, key: str) -> str:
        """A name of one word must have its capital, because "apple" may be a fruit."""
        printed = self._words[self._codes[key]]
        if " " in key or not key.isascii() or not key.isalpha():
            end = re.escape(printed[-1]) + "?" if printed[-1] in ")）" else ""
            return f"(?i:{re.escape(printed)}(?![A-Za-z0-9])|{_loose(key)}{end})"
        ways = {re.escape(w) for w in (printed, key.capitalize(), key.upper())}
        return rf"(?<![A-Za-z0-9])(?:{'|'.join(sorted(ways))})(?![A-Za-z0-9])"

    def _code_for(self, match: re.Match) -> str:
        printed = " ".join(match[0].split())
        code = self._codes.get(_key(printed))
        if code is None:  # written without the usual spaces
            squeezed = _key(printed).replace(" ", "")
            code = next(c for key, c in self._codes.items() if key.replace(" ", "") == squeezed)
        kind, number = re.fullmatch(r"\[(\w+)_(\d+)[B-Z]?\]", code).groups()  # type: ignore[union-attr]
        if printed.lower() == self._words[code].lower():
            if self._words[code].isupper():
                self._words[code] = printed  # Chi Ho reads better than CHI HO
            return code
        # The same name with other signs, such as a missing comma. It must come back as it was printed.
        for letter in " BCDEFGHIJKLMNOPQRSTUVWXYZ":
            other = f"[{kind}_{number}{letter.strip()}]"
            if self._words.setdefault(other, printed).lower() == printed.lower():
                return other
        return code

    def show(self, text: str) -> str:
        """The text with the real names. It forgives small changes to a code, such as [Person 1]."""

        def word(match: re.Match) -> str:
            code = f"[{match[1].upper().replace(' ', '_')}_{match[2]}{match[3].upper()}]"
            return self._words.get(code, match[0])

        kinds = "|".join({code[1:].rsplit("_", 1)[0].replace("_", "[_ ]") for code in self._words})
        return re.sub(rf"\[?\b({kinds})[_ ]?(\d+)([B-Z]?)\b\]?", word, text, flags=re.I) if kinds else text

    def leaks(self, text: str) -> list[str]:
        """Private words that are still in a text that is about to be sent."""
        # A name can also be written in code, such as %20 for a space or \\u4fca for a Chinese letter.
        plain = re.sub(r"\\u([0-9a-fA-F]{4})", lambda letter: chr(int(letter[1], 16)), unquote(unquote(text)))
        squeezed = re.sub(r"[\W_]+", "", f"{text} | {plain}").lower()
        known = [w for w in self._words.values() if len(k := _key(w).replace(" ", "")) >= 8 and k in squeezed]
        # One word can also be an ordinary word, so it only counts if it is written like the name.
        known = [w for w in known if " " in w or not w.isascii() or _is_written(w, text)]
        details = [i.text for i in find_private(text, one_page=False) if i.kind in ("EMAIL", "ID", "PHONE", "ACCOUNT")]
        return list(dict.fromkeys(known + details))


def _is_written(name: str, text: str) -> bool:
    """True if the name is there, also joined to other letters. Not if it is only the start of a word, as in Impairment."""
    around = re.finditer(rf"[A-Za-z0-9]*{re.escape(name)}[A-Za-z0-9]*", text)
    return any(found[0] == name or not _is_ordinary(found[0]) for found in around)


def _loose(key: str) -> str:
    """Finds a name with other spaces, line breaks or signs between its words."""
    words = [re.escape(word) for word in key.split()]
    if re.search(r"[\u4e00-\u9fff]", key):  # a cover can print a space between all letters
        words = [re.sub(r"(?<=[\u4e00-\u9fff])(?=[\u4e00-\u9fff])", r"\\s{0,3}", word) for word in words]
    body = r"[^A-Za-z0-9|:;]{0,3}".join(words)  # "|" stands between two cells of a table
    if re.search(r"[\u4e00-\u9fff]", key):
        return body
    return rf"(?<![A-Za-z0-9]){body}(?![A-Za-z0-9])"


def learn_from(tool: Callable, learn: Callable[[str], None]) -> Callable:
    """Wrap a tool, so the mask knows the names in what it reads before the LLM gets it."""

    @wraps(tool)
    def learning(*args, **kwargs):
        result = tool(*args, **kwargs)
        if text := _all_text(getattr(result, "data", None)):
            learn(text)
        return result

    return learning


def _all_text(value) -> str:
    if isinstance(value, str):
        return value
    if hasattr(value, "model_dump"):
        value = value.model_dump()
    if isinstance(value, dict):
        value = list(value.values())
    return "\n".join(filter(None, map(_all_text, value))) if isinstance(value, (list, tuple)) else ""


class PrivateLLM:
    """Wraps an online LLM. It never sees the private words, and we never see the codes."""

    def __init__(self, llm: LLM, mask: Mask):
        self.llm = llm
        self.mask = mask
        self.parallel = getattr(llm, "parallel", 1)

    @property
    def usage(self) -> dict[str, int] | None:
        return getattr(self.llm, "usage", None)

    def sent(self, prompt: str) -> str:
        """What really leaves this computer."""
        hidden = self.mask.hide(prompt)
        return f"{NOTE}\n\n{hidden}" if hidden != prompt else hidden

    def ask(self, role: str, prompt: str, reply_type: type[Reply]) -> Reply:
        sent = self.sent(prompt)
        if left := self.mask.leaks(sent):
            raise PrivacyError(f"Nothing was sent to the model, because these could not be hidden: {', '.join(left)}.")
        reply = self.llm.ask(role, sent, reply_type)
        return reply_type.model_validate(_show_all(reply.model_dump(), self.mask))


def _show_all(value, mask: Mask):
    if isinstance(value, str):
        return mask.show(value)
    if isinstance(value, list):
        return [_show_all(item, mask) for item in value]
    if isinstance(value, dict):
        return {key: _show_all(item, mask) for key, item in value.items()}
    return value
