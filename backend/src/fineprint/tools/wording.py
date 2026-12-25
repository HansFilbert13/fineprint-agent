"""Other ways a document may say the same thing. search_text tries them when it finds nothing."""
from __future__ import annotations

import re

# Words in one group mean about the same in a set of accounts.
GROUPS = (
    ("borrowings", "loans", "debts", "借款", "貸款"),
    ("bank borrowings", "bank loans", "銀行借款", "銀行貸款"),
    ("revenue", "turnover", "sales", "收益", "收入", "營業額"),
    ("net profit", "profit for the year", "年內溢利", "年度溢利"),
    ("operating profit", "profit from operations", "經營溢利"),
    ("inventory", "inventories", "stock", "存貨"),
    ("trade receivables", "trade debtors", "accounts receivable", "應收賬款", "貿易應收款項"),
    ("trade payables", "trade creditors", "accounts payable", "應付賬款", "貿易應付款項"),
    ("pledged", "charged", "mortgaged", "secured by", "抵押", "質押"),
    ("related party", "related parties", "connected person", "related company", "關連方", "關聯方"),
    ("events after the reporting period", "subsequent events", "events after the reporting date", "報告期後事項"),
    ("contingent liabilities", "litigation", "legal proceedings", "lawsuit", "或然負債", "訴訟"),
    ("going concern", "持續經營"),
    ("largest customer", "major customer", "major customers", "主要客戶", "最大客戶"),
    ("directors", "board of directors", "董事"),
    ("auditor", "auditors", "核數師"),
    ("covenant", "covenants", "undertakings", "契諾"),
    ("finance costs", "interest expense", "interest expenses", "融資成本", "利息開支"),
    ("depreciation", "折舊"),
    ("goodwill", "商譽"),
    ("impairment", "write-down", "減值"),
)
AMOUNT = re.compile(r"(?:HK\$|US\$|RMB|HKD|USD|\$)?\s*(\d[\d,]*(?:\.\d+)?)\s*(billion|million|thousand|bn|mn?|k)?\b", re.I)
SCALE = {"billion": 1e9, "bn": 1e9, "million": 1e6, "mn": 1e6, "m": 1e6, "thousand": 1e3, "k": 1e3}


def _plain(value: float) -> str:
    return f"{value:,.3f}".rstrip("0").rstrip(".")


def _other_amounts(query: str) -> list[str]:
    """"HK$184 million" may be printed as 184,000 (in thousands) or 184,000,000."""
    match = AMOUNT.fullmatch(query.strip())
    if not match:
        return []
    number = float(match.group(1).replace(",", ""))
    scale = SCALE.get((match.group(2) or "").lower(), 1)
    if scale == 1:
        return [match.group(1)]  # only the currency sign goes
    dollars = number * scale
    return [_plain(dollars / unit) for unit in (1e3, 1, 1e6) if dollars / unit >= 1]


def other_wordings(query: str) -> list[str]:
    """Other searches worth trying, best first. Never the query itself."""
    text = " ".join(query.lower().split())
    found = _other_amounts(query)
    for group in GROUPS:
        for word in sorted(group, key=len, reverse=True):
            edge = r"\b" if word.isascii() else ""
            if re.search(f"{edge}{re.escape(word)}{edge}", text):
                others = [w for w in group if w != word and w not in text]
                found += [re.sub(f"{edge}{re.escape(word)}{edge}", w, text, count=1) for w in others]
                break
    return [w for w in dict.fromkeys(found) if w and w != text]
