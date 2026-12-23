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
| `total_equity` | Total equity | Balance sheet |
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

`significant_change` is checked for revenue, gross_profit, net_profit, cash, inventory, receivables, total_borrowings and total_equity.

## Example: the test company (HK$ thousands, 2025)

- `current_assets` = 41,000 + 47,000 + 16,000 + 1,000 = 105,000
- `current_liabilities` = 22,000 + 314 + 92,000 = 114,314
- `current_ratio_low` = 105,000 / 114,314 = 0.92, below 1.0, so it is flagged
