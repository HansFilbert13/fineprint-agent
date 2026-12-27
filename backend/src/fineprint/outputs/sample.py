"""A practice run on the made-up borrower, with prepared replies instead of a model. AREA 5.

Use it to work on the memo, the slides and the screen without waiting for a model.
Everything else is real: the documents, the rules, the quote checks and the writer.
It gives away the planted errors, so every file made from it says SAMPLE, and it
must never be shown as a result of the agent.
"""
from __future__ import annotations

from pathlib import Path

from fineprint import config
from fineprint.agent.loan import LoanPart, LoanRequest
from fineprint.agent.ratios import Figure, Figures, Part
from fineprint.agent.researcher import DocumentCompany, FoundClaim, FoundQuote, NextStep, Plan
from fineprint.agent.run import CreditReview
from fineprint.agent.skeptic import Review
from fineprint.agent.writer import Draft
from fineprint.tools import TOOLS

PACKAGE = config.ROOT / "data" / "eval" / "package"
BORROWER = "Harbourline Demo Trading Holdings Limited"

# The order the agent reads the pages in: the announcement, six pages of accounts, the application.
NEWS, DIRECTORS, AUDITOR, INCOME, BALANCE, CASH, NOTES, LOAN = range(1, 9)

# (check, what the claim says, [(page, quote, who said it, does it agree)],
#  type, title, explanation, question for the borrower)
_CLAIMS = [
    ("C01", "The application overstates 2025 revenue",
     [(LOAN, "Revenue: 212,000", "borrower", True), (INCOME, "Revenue 184,000 200,000", "auditor", False)],
     "contradiction", "Revenue is overstated in the application",
     "The application gives 2025 revenue of 212,000. The audited accounts show 184,000.",
     "Why does the application show higher revenue than the audited accounts?"),
    ("C02", "The application understates total borrowings",
     [(LOAN, "Total borrowings: 78,000", "borrower", True), (NOTES, "Total borrowings 110,000", "auditor", False)],
     "contradiction", "Borrowings are understated in the application",
     "The application gives total borrowings of 78,000. The notes to the accounts show 110,000.",
     "Which loans are missing from the 78,000 in the application?"),
    ("C04", "The application calls the audit report clean",
     [(LOAN, "Our auditors issued a clean audit report on the FY2025 financial statements, with no concerns raised.", "borrower", True),
      (AUDITOR, "a material uncertainty exists that may cast significant doubt on the Group's ability to continue as a going concern", "auditor", False)],
     "contradiction", "The audit report was not free of concerns",
     "The application says the auditors raised no concerns. The auditor reported a material uncertainty about going concern.",
     "Why does the application not mention the material uncertainty in the auditor's report?"),
    ("C05", "The application says no assets are pledged",
     [(LOAN, "None of the Group's assets are pledged or charged to any lender.", "borrower", True),
      (NOTES, "Property with a carrying amount of HK$55,000 thousand is charged to a bank as security for bank loans.", "auditor", False)],
     "contradiction", "Property is already pledged to a bank",
     "The application says no assets are pledged. The notes say property of HK$55,000 thousand is charged to a bank.",
     "Which assets are charged, to which lender, and what is still free to secure this loan?"),
    ("C07", "The going concern basis relies on major customers staying",
     [(NOTES, "they expect bank facilities to be renewed and sales to major customers to continue", "auditor", True),
      (NEWS, "The board announces that the Group's largest customer has ended its purchase arrangement with the Group with immediate effect.", "borrower", False)],
     "contradiction", "The largest customer has left since the accounts",
     "The accounts rely on sales to major customers continuing. The largest customer has since ended its arrangement.",
     "What sales have replaced this customer, and can you share an updated cash flow forecast?"),
    ("C03", "The application lists a director who is not in the annual report",
     [(LOAN, "Mr Demo Lee, Executive Director", "borrower", True),
      (DIRECTORS, "Ms Demo Ho, Independent Non-executive Director", "borrower", False)],
     "contradiction", "A named director is not in the annual report",
     "The application lists Mr Demo Lee as an executive director. The annual report does not name him.",
     "When was Mr Demo Lee appointed, and can you send the board resolution?"),
    ("C06", "The application says profit grew",
     [(LOAN, "Profit grew during FY2025", "borrower", True), (INCOME, "Profit for the year 1,586 6,012", "auditor", False)],
     "contradiction", "Profit fell, although the application says it grew",
     "The application says profit grew. Profit for the year was 1,586, against 6,012 the year before.",
     "What did you base the statement about profit growth on?"),
    ("C08", "A related party balance is not in the application",
     [(NOTES, "HK$16,000 thousand is due from Demo Supplies Limited, a company controlled by Mr Demo Wong.", "auditor", True)],
     "missing", "A related party balance is not disclosed",
     "HK$16,000 thousand is due from a company controlled by a director. The application does not mention it.",
     "What is this balance for, and when will it be repaid?"),
    ("going_concern_doubt", "The auditor reports a material uncertainty about going concern",
     [(AUDITOR, "a material uncertainty exists that may cast significant doubt on the Group's ability to continue as a going concern", "auditor", True)],
     "red_flag", "Going concern doubt",
     "The auditor reports a material uncertainty about whether the group can continue as a going concern.",
     "What is the plan if the bank facilities are not renewed?"),
    ("adverse_subsequent_event", "The largest customer left after the year end",
     [(NEWS, "The board announces that the Group's largest customer has ended its purchase arrangement with the Group with immediate effect.", "borrower", True),
      (NEWS, "Sales to this customer were about 30% of the Group's revenue for 2025.", "borrower", True)],
     "red_flag", "Adverse event after the year end",
     "The largest customer, about 30% of revenue, ended its arrangement after the year end.",
     "How will the business replace this revenue?"),
    ("assets_pledged", "Property is charged to a bank",
     [(NOTES, "Property with a carrying amount of HK$55,000 thousand is charged to a bank as security for bank loans.", "auditor", True)],
     "red_flag", "Assets pledged as security",
     "Property of HK$55,000 thousand is charged to a bank as security for bank loans.",
     "What is the property worth today, and how much is owed against it?"),
    (None, "Ms Demo Chan is the chairperson",
     [(LOAN, "Ms Demo Chan, Chairperson", "borrower", True), (DIRECTORS, "Ms Demo Chan, Chairperson", "borrower", True)],
     "no_issue", "", "", ""),
]
_DOUBTED = {"C03", "C04", "going_concern_doubt"}  # claims the second AI check does not fully back
_REJECTED = "Shareholders are advised to exercise caution"  # one claim that the reviewer removes

# figure: (page, row, this year, last year)
_FIGURES = {
    "revenue": (INCOME, "Revenue 184,000 200,000", 184000, 200000),
    "gross_profit": (INCOME, "Gross profit 36,800 42,000", 36800, 42000),
    "ebit": (INCOME, "Operating profit 7,500 12,000", 7500, 12000),
    "interest_expense": (INCOME, "Interest expense (5,600) (4,800)", 5600, 4800),
    "net_profit": (INCOME, "Profit for the year 1,586 6,012", 1586, 6012),
    "inventory": (BALANCE, "Inventory 41,000 32,000", 41000, 32000),
    "receivables": (BALANCE, "Trade receivables 47,000 36,000", 47000, 36000),
    "cash": (BALANCE, "Cash and cash equivalents 1,000 12,000", 1000, 12000),
    "total_assets": (BALANCE, "Total assets 185,000 168,000", 185000, 168000),
    "non_current_assets": (BALANCE, "Property, plant and equipment 80,000 82,000", 80000, 82000),
    "trade_payables": (BALANCE, "Trade payables 22,000 24,000", 22000, 24000),
    "short_term_borrowings": (BALANCE, "Borrowings due within one year 92,000 55,712", 92000, 55712),
    "non_current_liabilities": (BALANCE, "Borrowings due after one year 18,000 36,000", 18000, 36000),
    "total_liabilities": (BALANCE, "Total liabilities 132,314 116,900", 132314, 116900),
    "total_equity": (BALANCE, "Total equity 52,686 51,100", 52686, 51100),
    "related_party_exposure": (BALANCE, "Amount due from a related company 16,000 6,000", 16000, None),
    "operating_cash_flow": (CASH, "Net cash used in operating activities (17,288)", -17288, None),
    "depreciation_amortisation": (CASH, "Depreciation 4,000", 4000, None),
    "interest_paid": (CASH, "Interest paid (5,600)", 5600, None),
    "tax_paid": (CASH, "Income tax paid (1,188)", 1188, None),
    "capital_expenditure": (CASH, "Purchase of property, plant and equipment (2,000)", 2000, None),
    "largest_customer_percent": (NOTES, "Sales to the largest customer were HK$55,200 thousand, 30% of revenue.", 30, None),
}
# Totals that the accounts do not print in one row: {figure: [(row, this year, last year)]}
_SUMS = {
    "total_borrowings": [("Borrowings due within one year 92,000 55,712", 92000, 55712),
                         ("Borrowings due after one year 18,000 36,000", 18000, 36000)],
    "current_assets": [("Inventory 41,000 32,000", 41000, None), ("Trade receivables 47,000 36,000", 47000, None),
                       ("Amount due from a related company 16,000 6,000", 16000, None),
                       ("Cash and cash equivalents 1,000 12,000", 1000, None)],
    "current_liabilities": [("Trade payables 22,000 24,000", 22000, None), ("Tax payable 314 1,188", 314, None),
                            ("Borrowings due within one year 92,000 55,712", 92000, None)],
}


def _accountant() -> Figures:
    figures = []
    for name, (page, row, now, before) in _FIGURES.items():
        figures.append(Figure(name=name, parts=[Part(source=page, quote=row, value=now)]))
        if before is not None:
            figures.append(Figure(name=f"prior_{name}", parts=[Part(source=page, quote=row, value=before)]))
    for name, rows in _SUMS.items():
        figures.append(Figure(name=name, parts=[Part(source=BALANCE, quote=r, value=now) for r, now, _ in rows]))
        if all(before is not None for *_, before in rows):
            parts = [Part(source=BALANCE, quote=r, value=before) for r, _, before in rows]
            figures.append(Figure(name=f"prior_{name}", parts=parts))

    def claimed(name: str, quote: str, value: float) -> Figure:
        return Figure(name=name, parts=[Part(source=LOAN, quote=quote, value=value)])

    request = "A term loan of HK$30,000 thousand for three years, to be used as working capital."
    return Figures(
        origin="auditor", figures=figures, claimed_year=2025, accounts_year=2025,
        claimed=[claimed("revenue", "Revenue: 212,000", 212000), claimed("total_borrowings", "Total borrowings: 78,000", 78000)],
        loan=LoanRequest(
            amount=LoanPart(source=LOAN, quote=request, value=30000), term=LoanPart(source=LOAN, quote=request, value=3),
        ),
    )


class PreparedReplies:
    """Stands in for the model. Every reply is written above."""

    usage = {"input": 0, "output": 0}

    def ask(self, role, prompt, reply_type):
        if reply_type is Plan:
            names = ("announcement.pdf", "annual_report.pdf", "loan_application.pdf")
            return Plan(checks=["All checks"], companies=[DocumentCompany(doc_id=d, company=BORROWER) for d in names])
        if reply_type is NextStep:
            extra = FoundClaim(check_id=None, text="The announcement warns shareholders to be careful",
                               quotes=[FoundQuote(source=NEWS, quote=_REJECTED, origin="borrower", supports=True)])
            return NextStep(claims=[
                FoundClaim(check_id=check, text=text, quotes=[
                    FoundQuote(source=page, quote=quote, origin=origin, supports=agrees)
                    for page, quote, origin, agrees in quotes
                ])
                for check, text, quotes, *_ in _CLAIMS
            ] + [extra])
        if reply_type is Figures:
            return _accountant()
        claim = next((c for c in _CLAIMS if f"Claim: {c[1]}\n" in prompt), None)
        if reply_type is Review:
            doubted = claim is not None and claim[0] in _DOUBTED
            return Review(reason="Prepared reply.", verdict="partly_supports" if doubted else "supports")
        if claim is None:
            return Draft(type="no_issue", title="", explanation="", follow_up="")
        check, _, _, kind, title, explanation, question = claim
        return Draft(type=kind, check_id=check, title=title, explanation=explanation, follow_up=question)


def sample_run(folder: Path | None = None) -> CreditReview:
    """Run the whole agent on the made-up borrower with the prepared replies."""
    before, config.UPLOAD_DIR = config.UPLOAD_DIR, PACKAGE
    try:
        tools = {name: tool for name, tool in TOOLS.items() if name not in ("web_search", "fetch_url")}
        review = CreditReview(PreparedReplies(), tools, folder)
        review.trace.add("settings", sample=True, model="prepared answers, no model", folder=PACKAGE)
        waiting = review.start("Check this loan application before we lend.")
        while waiting:
            waiting = review.decide({
                c.claim_id: "rejected" if c.evidence[0].citation.quote == _REJECTED else "confirmed" for c in waiting
            })
    finally:
        config.UPLOAD_DIR = before
    return review
