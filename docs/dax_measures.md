# DAX Measure Reference

All measures live in the `_Measures` table of the Power BI semantic model. They are generated from `powerbi/build_pbip.py`, so this page and the model cannot drift apart without a visible code change.

All figures are **synthetic**. The reconciled values in the last section come from the warehouse and were checked against an independent pandas calculation from the raw CSV files.

## Conventions

| Topic | Rule |
|---|---|
| Amounts | Stored as positive numbers. The account category decides whether a value is revenue or a cost. |
| Favorable variance | Positive means favorable. Revenue: actual minus budget. Expenses: budget minus actual. |
| Division by zero | Ratios use `DIVIDE`, which returns blank instead of an error. |
| Currency format | `$#,0,,.0"M"` (millions, negatives in parentheses). Expense Budget Variance uses thousands (`$#,0,.0"K"`) so small cost-center variances do not display as `$0.0M`. |
| Percent format | `0.0%;(0.0%);0.0%`. |
| Time intelligence | Prior-year and YTD measures need a single fiscal year in context. Otherwise they return blank. |
| Relationships | Every relationship is one-to-many and single-direction, filtering from dimension to fact. No bidirectional filters, so budget values cannot leak through a second path. |

## Measures

### Profitability

| Measure | Logic | Business purpose |
|---|---|---|
| Total Revenue | `CALCULATE(SUM('factActuals'[amount]), KEEPFILTERS('dimAccount'[Account Category] = "Revenue"))` | Headline revenue for the current filters. |
| Cost of Goods Sold | Same pattern, category = "Cost of Goods Sold" | Direct cost of delivering products and services. |
| Operating Expenses | Same pattern, category = "Operating Expense" | Overhead: salaries, marketing, software, facilities, travel. |
| Total Expenses | `[Cost of Goods Sold] + [Operating Expenses]` | All actual spending. This is the actual side of every budget comparison. |
| Gross Profit | `[Total Revenue] - [Cost of Goods Sold]` | Profit after direct costs. |
| Operating Profit | `[Gross Profit] - [Operating Expenses]` | Profit after all costs. Corporate cost centers have no revenue, so they reduce the company total. |
| Gross Margin % | `DIVIDE([Gross Profit], [Total Revenue])` | Share of each revenue dollar kept after direct costs. |
| Operating Margin % | `DIVIDE([Operating Profit], [Total Revenue])` | Share of each revenue dollar kept after all costs. |

### Budget

| Measure | Logic | Business purpose |
|---|---|---|
| Revenue Budget | `CALCULATE(SUM('factBudget'[budget_amount]), KEEPFILTERS('dimAccount'[Account Category] = "Revenue"))` | Revenue target. |
| Expense Budget | `CALCULATE(SUM('factBudget'[budget_amount]), KEEPFILTERS('dimAccount'[Account Category] <> "Revenue"))` | Cost budget: cost of goods sold plus operating expenses. |
| Expense Budget Variance | `[Expense Budget] - [Total Expenses]` | Dollars under (positive) or over (negative) budget. |
| Expense Budget Variance % | `DIVIDE([Expense Budget Variance], [Expense Budget])` | Variance scaled by budget size, so departments of different sizes compare fairly. |
| Budget Utilization % | `DIVIDE([Total Expenses], [Expense Budget])` | Spend as a share of budget. Above 100% means overspent. |
| Revenue Attainment % | `DIVIDE([Total Revenue], [Revenue Budget])` | Whether the revenue target was met. Above 100% means it was exceeded. |

### Time intelligence

The data has one row per fiscal month-end, not one row per day. Built-in functions such as `SAMEPERIODLASTYEAR` and `DATESYTD` expect a contiguous daily date table, so these measures filter on the integer `Fiscal Year` and `fiscal_period` columns instead.

| Measure | Logic | Business purpose |
|---|---|---|
| Revenue YTD | Removes date filters, reapplies the selected year and all months through the latest period. | Year-to-date progress against the year's target. |
| Prior Year Revenue | Removes the current date filters, reapplies the prior year and the selected fiscal-period set. | Comparison base for growth. |
| Revenue YoY Growth % | `DIVIDE([Total Revenue] - [Prior Year Revenue], [Prior Year Revenue])` | Growth rate against the prior year. |
| Prior Year Expenses | Same as Prior Year Revenue, applied to `[Total Expenses]`. | Comparison base for expense growth. |
| Expense YoY Growth % | `DIVIDE([Total Expenses] - [Prior Year Expenses], [Prior Year Expenses])` | Whether spending is growing faster or slower than the prior year. |

### Contribution

| Measure | Logic | Business purpose |
|---|---|---|
| Revenue Contribution % | `DIVIDE([Total Revenue], CALCULATE([Total Revenue], REMOVEFILTERS('dimCostCenter')))` | Each business unit's share of company revenue. The denominator removes the business-unit filter but keeps the other filters. |

Twenty measures are implemented. The original brief listed an "Expense Contribution %" and a "Revenue Budget Variance". They are left out to stay within the 15 to 20 target. The expense share can be added in one line in `build_pbip.py`.

## Reconciled values (FY2025)

Each value was computed two ways: SQL against the `vw_budget_vs_actual` and `vw_monthly_pnl` views (the warehouse), and pandas from the raw CSV files with separate cleaning logic. Both methods agree to the precision shown, so the table lists one value per cell.

| Measure | FY2023 | FY2024 | FY2025 |
|---|---|---|---|
| Gross Margin % | 45.47% | 46.01% | 45.78% |
| Operating Margin % | 14.06% | 15.06% | 14.39% |
| Expense Budget Variance (USD) | −4,659,139 | −5,391,462 | −3,392,032 |
| Expense Budget Variance % | −1.76% | −1.94% | −1.16% |
| Budget Utilization % | 101.76% | 101.94% | 101.16% |
| Revenue Attainment % | 100.32% | 100.64% | 99.79% |
| Revenue YoY Growth % | n/a | 6.48% | 3.64% |

Reconciliation tests live in `tests/test_reconciliation.py`. They cover annual revenue, cost of goods sold, operating expenses, operating profit, budget totals, and favorable variance, each checked against the raw recompute within $0.05.

## Model hygiene

- Keys on the fact and dimension tables are hidden, so report authors see names, not surrogate IDs.
- `Month` is sorted by the hidden `fiscal_period` column, so months display January to December rather than alphabetically.
- Tables and visible columns use business names (`dimAccount`, `Account Category`); `sourceColumn` keeps the PostgreSQL snake_case name.
- Fact amount columns are hidden and implicit measures are discouraged, so reports use the defined measures.
- Every measure has a `///` description in the TMDL, which Power BI shows as a tooltip.

Review note: category measures use KEEPFILTERS to respect existing category context. Prior-year measures preserve the fiscal periods selected, including month-end or quarter contexts. Native DAX evaluation remains a Desktop QA requirement.


## Card labels

Revenue YoY Card and Expense YoY Card are hidden text helpers. They format the existing numeric YoY measures or return N/A for missing comparisons.
