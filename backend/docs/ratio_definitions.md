# Ratio definitions

Which figures the red flag rules need, and where to find them in the accounts.
Thresholds and sources are in `data/rules/red_flags.yaml`.

## How to collect the figures

- Use the audited accounts, never the loan application.
- Use the consolidated (Group) figures, in one currency and scale.
- Last year's figure has the same name with `prior_` in front, for example `prior_cash`.
- Give `interest_expense` as a positive number. Keep a loss or a cash outflow negative.
- If a total is not printed, add up its parts and cite every part.
- If a figure cannot be found, leave it out. The rule is then "not checked", which is not the same as fine.

## Figures

| Name | What the accounts may call it | Statement |
|---|---|---|
| `revenue` | Revenue, turnover, sales | Income statement |
| `gross_profit` | Gross profit | Income statement |
| `ebit` | Operating profit, profit from operations | Income statement |
| `interest_expense` | Interest expense, finance costs | Income statement |
| `net_profit` | Profit for the year | Income statement |
| `cash` | Cash and cash equivalents, bank balances and cash | Balance sheet |
| `inventory` | Inventory, inventories | Balance sheet |
| `receivables` | Trade receivables only, not other receivables | Balance sheet |
| `current_assets` | Total current assets, or cash + inventory + receivables + other items due within a year | Balance sheet |
| `total_assets` | Total assets, or non-current assets + current assets | Balance sheet |
| `current_liabilities` | Total current liabilities, or payables + tax payable + borrowings due within a year + other items due within a year | Balance sheet |
| `total_borrowings` | Borrowings due within one year + borrowings due after one year | Balance sheet |
| `total_liabilities` | Total liabilities | Balance sheet |
| `total_equity` | Total equity | Balance sheet |
| `short_term_borrowings` | Borrowings due within one year, current portion of loans | Balance sheet |
| `depreciation_amortisation` | Depreciation + amortisation | Cash flow statement or notes |
| `interest_paid` | Interest paid | Cash flow statement |
| `tax_paid` | Income tax paid, profits tax paid | Cash flow statement |
| `largest_customer_percent` | Largest customer as a share of revenue, or its amount / revenue | Notes or directors' report |
| `borrowings_after_loan` | total_borrowings + the new loan. Worked out by code | Balance sheet and application |
| `debt_service` | Borrowings due within one year + interest expense + first year of the new loan. Worked out by code | Accounts and application |
| `operating_cash_flow` | Net cash from (or used in) operating activities | Cash flow statement |
| `related_party_exposure` | Amounts due from related parties + guarantees given for them | Balance sheet and notes |

## Ratios

| Rule | Formula | What it tells the bank |
|---|---|---|
| `current_ratio_low` | current_assets / current_liabilities | Can it pay the bills due within a year? |
| `gearing_high` | total_borrowings / (total_borrowings + total_equity) | How much does it rely on lenders? |
| `interest_cover_low` | ebit / interest_expense | Does profit cover the interest? |
| `cash_conversion_weak` | operating_cash_flow / net_profit | Is profit turning into cash? |
| `receivables_outpacing_revenue` | (receivables / revenue) / (prior_receivables / prior_revenue) | Are customers paying more slowly? |
| `inventory_outpacing_revenue` | growth in inventory - growth in revenue | Is stock building up unsold? |
| `related_party_exposure_high` | related_party_exposure / total_assets | How much is tied up with related parties? |
| `significant_change` | abs(current - prior) / abs(prior) | Did a headline figure move sharply? |
| `dscr_low` | (ebit + depreciation_amortisation) / debt_service | Can it repay the new loan and its other debts? |
| `gearing_after_loan_high` | borrowings_after_loan / (borrowings_after_loan + total_equity) | Is the new loan too big for its equity? |
| `interest_not_covered` | ebit / interest_expense | Can it pay its interest at all? |
| `debt_to_ebitda_high` | total_borrowings / (ebit + depreciation_amortisation) | How many years of earnings does it owe? |
| `ffo_to_debt_low` | (ebit + depreciation_amortisation - interest_paid - tax_paid) / total_borrowings | How much debt could a year's cash earnings repay? |
| `loss_latest_year` | net_profit | Did it lose money? |
| `gross_margin_falling` | gross_profit / revenue - prior_gross_profit / prior_revenue | Is each sale earning less? |
| `accounts_do_not_balance` | abs(total_assets - total_liabilities - total_equity) | Do the accounts add up? |
| `customer_concentration` | largest_customer_percent / 100 | Is one customer 10% or more of sales? |
| `customer_dependence` | largest_customer_percent / 100 | Is one customer half of sales or more? |

`significant_change` is checked for revenue, gross_profit, net_profit, cash, inventory, receivables, total_borrowings and total_equity.

## The new loan in `dscr_low`

- The amount, term and any fixed rate come from the loan application.
- We assume equal repayments. If no fixed rate is given, we use `ASSUMED_RATE` in `finance.py` and say so.
- The result also shows what happens if every borrowing due within a year is renewed.
- The loan is not used if its currency or scale does not clearly match the accounts.

## Numbers shown without a flag

`MEASURES` in `finance.py` holds ratios such as the quick ratio and days to collect. We found no limit for them from a source we trust, so the analyst sees them and the agent does not judge them.

## Example: the test company (HK$ thousands, 2025)

- `current_assets` = 41,000 + 47,000 + 16,000 + 1,000 = 105,000
- `current_liabilities` = 22,000 + 314 + 92,000 = 114,314
- `current_ratio_low` = 105,000 / 114,314 = 0.92, below 1.0, so it is flagged
- `debt_service` = 92,000 + 5,600 + 10,000 + 30,000 x 5.125% = 109,138
- `dscr_low` = (7,500 + 4,000) / 109,138 = 0.11, below 1.15, so it is flagged
- If all 92,000 is renewed: 11,500 / 17,138 = 0.67, still below 1.15
