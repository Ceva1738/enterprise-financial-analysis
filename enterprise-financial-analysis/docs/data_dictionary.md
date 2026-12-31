# Data Dictionary

All data in this project is **synthetic**. Cost centers, business units, and amounts are fictional and do not describe any real organization. Fiscal year equals calendar year. Amounts are in US dollars and stored as positive numbers; the account category determines the direction of profit and variance.

## Source extracts (`data/raw/`)

### `monthly_ledger_actuals.csv`: general-ledger style export

| Column | Type | Description |
|---|---|---|
| transaction_date | text | Posting date. Usually ISO `YYYY-MM-DD`; about 3% are `MM/DD/YYYY` to exercise standardization. |
| cost_center_code | text | Cost center code, for example `CC1001`. |
| region | text | Sales or operating region. |
| account_name | text | Account name. About 4% have inconsistent case or stray whitespace. |
| amount | number | Actual amount in USD. |

### `annual_plan_budget.csv`: plan file

| Column | Type | Description |
|---|---|---|
| fiscal_year | integer | Fiscal year, 2023 to 2025. |
| fiscal_period | integer | Fiscal month, 1 to 12. |
| cost_center_code | text | Cost center code. |
| region | text | Region. |
| account_name | text | Account name. |
| budget_amount | number | Budgeted amount in USD. |

### Injected data quality issues

These are deliberate, so the validation layer has real cases to handle. The generator is seeded, so the counts are exact and repeatable.

| Issue | Count | Handling |
|---|---|---|
| Inconsistent account label case or whitespace | ~4% of actual rows | Standardized, loaded |
| Dates in `MM/DD/YYYY` format | ~3% of actual rows | Standardized, loaded |
| Missing actual amount | 5 | Rejected |
| Unknown cost center `CC9999` | 3 | Rejected |
| Exact duplicate actual row | 15 | Second copy rejected |
| Missing budget amount | 3 | Rejected |

Rejected rows are written to `data/processed/rejected_records.csv` with a `rejection_reason` column.

## Reference data

**Cost centers** (`dim_cost_center`)

| Code | Name | Department | Business unit |
|---|---|---|---|
| CC1001 | Enterprise Sales | Sales | Enterprise Services |
| CC1002 | Consumer Sales | Sales | Consumer Products |
| CC1003 | Retail Account Management | Sales | Retail Partnerships |
| CC2001 | Brand Marketing | Marketing | Consumer Products |
| CC2002 | Retail Marketing | Marketing | Retail Partnerships |
| CC3001 | Consumer Supply Chain | Operations | Consumer Products |
| CC3002 | Enterprise Service Delivery | Operations | Enterprise Services |
| CC3003 | Retail Fulfillment | Operations | Retail Partnerships |
| CC4001 | Finance and Accounting | Finance | Corporate Shared |
| CC5001 | Information Technology | IT | Corporate Shared |
| CC6001 | Human Resources | HR | Corporate Shared |

**Accounts** (`dim_account`)

| Account | Category |
|---|---|
| Product Sales, Service Revenue | Revenue |
| Materials, Direct Labor | Cost of Goods Sold |
| Salaries and Benefits, Marketing Programs, Software and Subscriptions, Facilities, Travel and Entertainment | Operating Expense |

**Regions**: North America, Europe, Asia Pacific, Latin America.

## Warehouse tables (PostgreSQL)

| Table | Grain / purpose | Key |
|---|---|---|
| `dim_date` | One row per fiscal month-end date | `date_key` (YYYYMMDD) |
| `dim_cost_center` | Cost center attributes | `cost_center_key` |
| `dim_account` | Account name and category | `account_key` |
| `dim_region` | Region | `region_key` |
| `fact_actuals` | Actual amount per month, cost center, region, account | composite of the four keys |
| `fact_budget` | Budget amount per month, cost center, region, account | composite of the four keys |

Views: `vw_budget_vs_actual` (full outer join of actuals and budget, with `favorable_variance`) and `vw_monthly_pnl` (revenue, cost of goods sold, operating expenses, gross profit, and operating profit by month and business unit).

## Sign and variance convention

- Amounts are positive. Category decides the meaning.
- `favorable_variance` is positive when favorable. Revenue: actual minus budget. Costs: budget minus actual.
- Gross profit = Revenue − Cost of Goods Sold. Operating profit = Gross profit − Operating Expense.
