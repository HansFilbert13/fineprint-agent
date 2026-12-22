# Contradiction checks

Each check compares what the borrower says with what the documents show.

## How to apply every check

- Compare figures only when the financial year, currency and unit match.
- Difference = |claimed - documented| / |documented|.
- If the documented figure is zero, any non-zero claim is a mismatch.
- Every finding cites both sides: the claim and the evidence against it.
- If one side is missing, do not call it a contradiction. Turn it into a question for the borrower.

## C01 Revenue
- Compare: revenue in the loan application vs audited accounts.
- Flag when: difference is above 1%.
- Basis: HKMA SPM CR-G-2 (lenders keep audited accounts and record how borrower information was verified).
- Tolerance: team assumption, loosely supported by the audit rule of thumb of 1% of revenue for materiality.
- Memo: "The application states revenue of {A} for {year}, but the audited accounts show {B}, a difference of {pct}%."

## C02 Borrowings
- Compare: borrowings in the application vs balance sheet vs notes.
- Flag when: any two differ by more than 1%.
- Basis: HKMA SPM CR-G-2 section 2.3 (consider debt owed to other lenders).
- Tolerance: team assumption.
- Memo: "Total borrowings are {A} in {source_a} but {B} in {source_b}, a difference of {pct}%."

## C03 Directors
- Compare: directors named in the application vs the annual report and announcements.
- Flag when: a name is missing or extra.
- Basis: HKMA SPM CR-G-2 section 2.4 (know your customer); HKEX Main Board Rule 13.51(2) (director changes are announced).
- Memo: "{name} appears in {source_a} but not in {source_b}."

## C04 Audit opinion vs management's description
- Compare: management's description of the audit vs the auditor's report.
- Flag when: management says it is clean but the opinion is modified or raises going concern doubt.
- Basis: ISA 720 (other information should be consistent with the financial statements).
- Memo: "Management describes the audit as {claim}, but the auditor's report states {opinion}."

## C05 Pledged assets
- Compare: any "no pledged assets" claim vs notes on charges and collateral.
- Flag when: any charge or pledge is disclosed.
- Basis: HKMA SPM CR-G-2 section 4.2.4 (verify collateral); HKFRS 7 paragraph 14.
- Memo: "The borrower states that no assets are pledged, but note {note} discloses {charge}."

## C06 Profit trend
- Compare: how the narrative describes profit vs the figures for the same years.
- Flag when: the direction differs.
- Basis: ISA 720.
- Memo: "The narrative says profit {claimed_direction}, but it went from {prior} to {current}."

## C07 Events after year end
- Compare: the going concern statement vs events after the reporting date.
- Flag when: a serious adverse event is not reflected. The Skeptic reviews this one.
- Basis: IAS 10 (material non-adjusting events must be disclosed).
- Memo: "{event} occurred on {date}, and the going concern statement does not reflect it."

## C08 Related party balances
- Compare: related party balances in the notes vs the narrative.
- Flag when: a balance is left out or differs by more than 1%.
- Basis: IAS 24 (disclose transactions and outstanding balances).
- Tolerance: team assumption.
- Memo: "The notes show {B} due from {party}, but the narrative {states}."

## Sources still to open directly
ISA 720, HKFRS 7 and HKEX Rule 13.51(2) have only been seen in search results.