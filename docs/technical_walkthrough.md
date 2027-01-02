# Technical Walkthrough and Interview Guide

## Desktop acceptance · 1 January 2027

After a PostgreSQL refresh in Power BI Desktop 2.161, the test copy was saved, closed and reopened in a new Desktop process. Queries against the reopened model returned the same counts and annual totals before another refresh. The checked-in PBIP intentionally excludes local caches and credentials. A new checkout needs the existing database-specific login and an initial refresh.

The reopened model contained 8,776 actuals, 8,781 budgets, 36 months, 11 cost centers, nine accounts and four regions. FY2025 revenue of $345,595,550.34 less $295,863,213.50 expenses produced $49,732,336.84 operating profit. Expenses were $3,392,032.17 over the $292,471,181.33 budget. Revenue grew 3.6%. Gross and operating margin were 45.8% and 14.4%.

The fiscal year defaults to 2025. Region, Department and Business Unit default to All. Selecting FY2023 synchronized across pages and the [revenue](evidence/FNA.png) and [expense](evidence/FNA2.png) growth cards both displayed N/A. The [Operations](evidence/Fops.png) filter narrowed budget and actuals. [Consumer Products](evidence/Funit.png) carried over from Revenue to Expenses. [North America](evidence/Freg.png) reduced FY2023 revenue to $132.4M. Variance amounts use thousands with parentheses for unfavorable results. The cost center tables show favorable and unfavorable colors.

One redundant refresh request left a progress dialog open in a test session. A clean session completed a single refresh, saved and reopened successfully. The earlier dimAccount cycle did not recur. Its historical trigger is unknown.

[Verification evidence](verification_report.md)

This guide explains how the project works, why each part exists, and how to reproduce it. It also includes interview questions with answers specific to this project. Read it before you present the work, and be able to explain each section in your own words.

All data is synthetic. Do not describe the figures as real company results.

---

## 1. Architecture in one paragraph

A seeded Python script generates two synthetic CSV extracts: general-ledger actuals and an annual plan. A validation layer checks required columns, then each row against business rules. Rejected rows go to a file with a reason. The clean rows are standardized (dates, labels, codes) and turned into a star schema: two fact tables at fiscal-month grain and four dimension tables. The schema loads into PostgreSQL inside one transaction. SQL views then combine actuals and budget into the report-ready shape. A Power BI semantic model reads those tables, and DAX measures calculate the financial metrics. Independent tests check the totals against the raw files.

See [`architecture.md`](architecture.md) for the diagram.

## 2. How data moves through the pipeline

| Step | Module | What happens |
|---|---|---|
| Generate | `pipeline/generate_data.py` | Creates realistic rows with a fixed seed. Injects known problems: about 4% of account labels with wrong case or spaces, about 3% of dates in US format, 5 missing amounts, 3 unknown cost centers, 15 duplicate rows, and 3 missing budget amounts. |
| Extract | `pipeline/run_pipeline.py: extract` | Reads each CSV as text. Typing happens later, so bad values stay visible. |
| Check structure | `validate.require_columns` | Stops the run if a required column is missing. |
| Standardize | `transform.standardize_*` | Parses ISO and US dates, rolls each date to its month end, trims and upper-cases codes, and maps label variants to canonical names. |
| Check rows | `validate.validate_*` | Applies rules: valid date, known cost center, known account, known region, non-missing and non-negative amount, and no duplicate key. Failing rows go to the rejects file with every reason that applies. |
| Build the star | `transform.build_*` | Creates dimensions with surrogate keys, then joins facts to those keys and sums to fiscal-month grain. |
| Load | `load.load_warehouse` | Runs the schema and view scripts, then loads all tables in one transaction. A failure rolls everything back. |
| Summarize | `run_pipeline.run_pipeline` | Returns row counts, rejection reasons, and control totals. Tests compare these totals with the database. |

The full load replaces project tables. Run write-based verification in a disposable project database.

## 3. Why PostgreSQL

- **Constraints are enforced by the database.** Primary keys, foreign keys, and `CHECK` rules catch errors that a spreadsheet would hide.
- **SQL is the common language of analytics.** Window functions, CTEs, and `FULL OUTER JOIN` are standard skills for analyst and engineering roles.
- **It is free and runs locally.** No cloud account is needed, and the same database runs in CI.
- **Power BI connects to it natively.** The report reads the same tables that the tests check.

The tradeoff: a warehouse this size could run on SQLite or DuckDB. PostgreSQL was chosen because the portfolio goal includes demonstrating a client-server database, which most employers use.

## 4. How the tables relate

```
dim_date ──┐          ┌── dim_cost_center
           ├── fact_actuals ─┤
dim_region ┤          └── dim_account
           │
           └── fact_budget (same four keys)
```

- Both fact tables have the same four keys: date, cost center, region, and account. The primary key is the combination of those four keys, so each fiscal month, cost center, region, and account can appear only once.
- Because the keys match exactly, a budget row and an actual row for the same combination join with no fan-out. That is the basis for accurate budget-versus-actual reporting.
- `vw_budget_vs_actual` joins them with a `FULL OUTER JOIN`. A row that exists only in the budget still appears, with zero actual, and the reverse also holds.

**Why this grain?** Fiscal month is the finest level the source data supports. Going to daily grain would add rows without adding information.

## 5. How the SQL supports the analysis

`sql/01_schema.sql` builds the star. `sql/02_views.sql` defines two views. `sql/03_analysis_queries.sql` answers six business questions:

| Query | Technique | Question |
|---|---|---|
| Q1 | CTE over a view, `NULLIF` | What are the annual gross and operating margins? |
| Q2 | `CASE` inside aggregates, `GROUP BY` | Which departments are over operating-expense budget in FY2025? |
| Q3 | `LAG` window function | How did each region's revenue grow year over year? |
| Q4 | Window over an aggregate, `SUM(SUM(...)) OVER ()` | What share of operating expense does each account represent? |
| Q5 | Filter on an aggregated CTE, `ORDER BY`, `LIMIT` | Which months had the largest operating-expense overrun? |
| Q6 | Conditional sums, `NULLIF` | How much of its budget did each business unit use? |

`NULLIF(x, 0)` turns a zero denominator into `NULL`, so a division returns `NULL` instead of failing. The same idea appears in the DAX `DIVIDE` function.

## 6. How the Power BI semantic model works

- **Tables.** Six tables import from PostgreSQL through Power Query. Each partition contains an M expression that calls `PostgreSQL.Database` and selects a table or view. A seventh table, `_Measures`, holds only the DAX measures.
- **Relationships.** Each fact table connects to each dimension on the surrogate key. All relationships are one-to-many and single-direction, filtering from dimension to fact.
- **Why not bidirectional?** Bidirectional filters can make a budget value count twice. Single-direction filters keep each number traceable to one path.
- **Hidden keys.** Surrogate keys are hidden, so report authors see names.
- **Date table.** `dim_date` is marked as a time table. It holds fiscal year and period as integers, and the measures filter on those integers instead of relying on daily date functions.

## 7. How the DAX measures calculate financial metrics

Full logic is in [`dax_measures.md`](dax_measures.md). Three core ideas:

1. **Filter by category, not by sign.** `Total Revenue` is `CALCULATE(SUM(amount), category = "Revenue")`. Amounts are always positive, so the category, not a minus sign, determines the meaning.
2. **Build upward from base measures.** `Gross Profit` refers to `Total Revenue` and `Cost of Goods Sold`. Changing a base measure updates every measure that depends on it.
3. **Handle zero with `DIVIDE`.** `DIVIDE(a, b)` returns blank when `b` is zero. A blank is clearer than an error, and a visual can skip it.

**Variance convention.** Favorable is positive everywhere. Expense variance is `Expense Budget − Total Expenses`, so spending less than budget gives a positive number.

## 8. Why each visualization was chosen

Each page guide ([`power_bi_report.md`](power_bi_report.md)) explains the choice for each visual. The principles behind them:

- **Cards** for single headline numbers.
- **Line charts** for change over time, with a fixed date axis.
- **Clustered bars or columns** to compare a few categories side by side.
- **Waterfall** to show how small pieces add up to a total variance.
- **Donut** only for a few categories that are shares of a whole.
- **Tables** when the reader needs exact values or several measures per row.

## 9. Business questions the reports answer

| Business question | Where to look |
|---|---|
| Is the organization meeting its financial targets? | Page 1 (overall), Page 3 (Revenue Attainment %) |
| Which departments are exceeding their budgets? | Page 2 (variance walk and department bars) |
| How does actual spending compare with planned spending? | Page 2 (budget vs actual, utilization) |
| Which business units generate the most revenue? | Page 1 and Page 3 |
| Which business units are the most profitable? | Page 3 (business unit profitability table) |
| What are the primary drivers of operating expenses? | Page 4 (operating expenses by account, by department) |
| How has financial performance changed over time? | Page 1 (YoY growth), Page 3 (monthly profit trends) |
| Where should management investigate unfavorable variances? | Page 2 (cost center table), Page 4 (cost center spending) |

## 10. Troubleshooting common errors

| Symptom | Likely cause | Fix |
|---|---|---|
| `DATABASE_URL is not set` | The variable was not exported in this shell. | `set -a; source .env; set +a`, then run again. |
| `password authentication failed` | The password in `.env` does not match the database role. | Check the role's password, or reset it with `ALTER USER`. |
| `connection refused` on port 5432 | PostgreSQL is not running. | Start the server. On Linux: `sudo service postgresql start`. |
| `database "finance_portfolio" does not exist` | The database was not created. | `createdb finance_portfolio`. |
| `FileNotFoundError: ... not found` | The raw extracts are missing. | `python -m pipeline.generate_data`. |
| `MissingColumnsError` | A source file's header changed. | Compare the header with `docs/data_dictionary.md`. |
| Test counts differ from the README | Integration tests were skipped. | Set `DATABASE_URL`. Without it, only the pure pandas tests run. |
| Power BI reports a TMDL or PBIR syntax error on open | A hand edit broke indentation or JSON structure, or the file format differs from the Desktop version. | Regenerate with `python powerbi/build_pbip.py` to restore the generated files, then make the change in the generator. Note the error text in `power_bi_build_notes.md`. |
| Power BI measures show blank | No single fiscal year in context, or no revenue in the selected filter. | Select one year for the Time Intelligence measures. Ratios are blank when the denominator is zero, which is intended. |
| YoY growth shows blank on the first year | There is no prior year in the data (FY2023 is the first year). | Expected. |

## 11. How to reproduce the project

```bash
# 1. Get the code
git clone https://github.com/Ceva1738/enterprise-financial-analysis
cd enterprise-financial-analysis

# 2. Create an environment and install dependencies
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 3. Start PostgreSQL and create a database and user (your password, not the example one)
createdb finance_portfolio
cp .env.example .env                   # then edit DATABASE_URL in .env
set -a; source .env; set +a

# 4. Optional: regenerate the synthetic data (the committed files already exist)
python -m pipeline.generate_data

# 5. Load the warehouse and run the tests
python -m pipeline.run_pipeline
python -m pytest -v

# 6. Regenerate the Power BI project (optional)
python powerbi/build_pbip.py
```

Then open `powerbi/FinancialPerformance.pbip` in Power BI Desktop, following [`power_bi_build_notes.md`](power_bi_build_notes.md).

## 12. Concepts to understand before an interview

**Python and pandas**
- Reading CSVs as strings, then converting types deliberately.
- `pd.to_datetime` with explicit formats, and why `errors="coerce"` matters.
- `merge` on keys, `groupby` with `sum`, and `drop_duplicates` on a key.
- Why the pipeline uses `dtype=str` at extract: it keeps bad values visible.

**SQL**
- `JOIN` types, especially `FULL OUTER JOIN` and `COALESCE` on the keys.
- `GROUP BY` and aggregates with `CASE`.
- CTEs (`WITH`) for readable multi-step logic.
- Window functions: `LAG` and `SUM(...) OVER ()`.
- Primary keys, foreign keys, and `CHECK` constraints.

**Data modeling**
- Star schema: facts hold measures and keys, dimensions hold descriptions.
- Grain: what one row represents. Here, one fiscal month, cost center, region, and account.
- Surrogate keys versus natural keys.

**Power BI and DAX**
- Star-schema relationships and single-direction filtering.
- `CALCULATE` changes filter context. `REMOVEFILTERS` clears a filter.
- Measures versus calculated columns: measures recalculate per visual.
- `DIVIDE` and blank handling.
- Why time intelligence needs a complete date table, and how this project avoids that requirement.

**Financial analytics**
- Revenue, COGS, gross profit, operating profit, and margins.
- Budget versus actual, variance, favorable and unfavorable interpretation.
- Budget utilization and revenue attainment.
- Year-over-year growth and contribution share.

---

## 13. Interview questions and answers

**1. Walk me through the project in two minutes.**
It's a financial analytics portfolio project built on synthetic data. A Python pipeline generates and validates ledger actuals and a budget plan, then loads them into a PostgreSQL star schema. SQL views combine actuals and budget, and a Power BI model with 20 DAX measures reports on profitability, budget variance, growth, and cost. I reconciled the warehouse totals against an independent recomputation from the raw files.

**2. Why did you use a star schema?**
Budget-versus-actual reporting is a join of facts to shared dimensions. Two facts with the same four keys let me join budget and actual exactly, without fan-out. Dimensions keep the names and attributes in one place, so reports filter by department or region easily.

**3. What is the grain of your fact tables, and why?**
One row per fiscal month, cost center, region, and account. Monthly is the finest grain the source supports. A finer grain would add rows without adding information.

**4. How does your pipeline avoid duplicating data when it runs twice?**
The load runs in one transaction, locks concurrent refreshes, and replaces only the named tables and views in the dedicated finance_portfolio or finance_portfolio_test database; no cascading drops. A test runs the pipeline twice and checks the row counts are identical. I chose full reload over incremental loading because the volume is small and the logic is easy to verify. Incremental loading is in the backlog.

**5. How do you handle bad data?**
Three layers. Structural checks stop the run if required columns are missing. Row rules send bad rows to a rejects file with every reason that applies, instead of dropping them silently. Duplicates are detected on the business key. The tests assert the exact rejection counts, which match the issues injected into the data.

**6. Why did you extract all columns as text?**
So typing errors stay visible. If pandas converted types at read time, a bad amount would become NaN with no record of what was wrong. Reading as text lets the validation step explain each rejection.

**7. How do you define favorable variance?**
Favorable is positive. For revenue, actual minus budget. For expenses, budget minus actual. The sign comes from the account category, not from the sign of the amount, because every amount is stored as positive. A test checks the convention in the database view.

**8. Why does `Total Expenses` include cost of goods sold?**
Both are actual spending that the budget covers. The budget also includes cost of goods sold for operations cost centers. Comparing operating expenses alone would understate spending against an expense budget that includes it.

**9. How does `Revenue YoY Growth %` work, given that your data is monthly?**
Time intelligence functions expect a daily date table, and mine has month-ends only. So the measure filters on fiscal year and period as integers. It returns blank unless exactly one fiscal year is selected, so it never compares the wrong periods.

**10. What happens if a DAX measure divides by zero?**
`DIVIDE` returns blank. Gross margin for a business unit with no revenue, such as Corporate Shared, shows blank instead of an error or a misleading zero.

**11. Why are there no bidirectional relationships in the model?**
Bidirectional filters can send one filter through two paths, which can double-count a budget value. Single-direction filters from dimension to fact keep every number on one path.

**12. How did you verify the financial calculations?**
Three ways. First, `tests/test_reconciliation.py` recomputes revenue, cost of goods sold, operating expenses, operating profit, budget totals, and favorable variance from the raw CSVs with separate cleaning logic, then compares them with the database views. Second, the DAX formulas were checked against SQL for FY2023 to FY2025. Third, the profit identity is tested in the database.

**13. What is the hardest part of Power BI for a junior developer?**
Filter context. A measure is calculated for each visual's filter context, so `CALCULATE` is needed to change that context. Once you can predict what filters apply to a visual, most DAX makes sense. This project uses only `CALCULATE`, `REMOVEFILTERS`, `DIVIDE`, `HASONEVALUE`, and `IF`.

**14. Why did you generate the Power BI project from a Python script?**
A PBIP project is plain text, so it can be reviewed in Git. Generating it from one script keeps the measures in a single diff-friendly place and lets a test check that every visual field exists. The tradeoff is that the generator must be updated when the model changes. The README and build notes say so.

**15. What did you not verify?**
The Desktop checks passed. Ten local integration tests were skipped because they require a disposable database. The static PDF shows only visible table rows.

**16. What are the main limitations?**
The data is synthetic and monthly. The full reload does not scale to large volumes. Fiscal year equals calendar year. Business-unit margins exclude corporate shared costs, which are reported separately. Variance colors were checked in Desktop; button navigation is not yet in the report.

**17. What would you change for production?**
Incremental loading with a change-detection key, a staging area for rejects with a review workflow, schema migrations instead of drop-and-recreate, secrets from a secret store instead of `.env`, and row-level security in the semantic model for department access.

**18. How would you explain the Retail Partnerships result to a manager?**
At the business-unit level it lost 2.5% of revenue in FY2025, while Enterprise Services earned 39.5%. The gap comes from cost structure: Retail Fulfillment's cost of goods sold ran over budget, and the business has a higher share of direct cost. This is a synthetic-data finding, so the recommendation is to investigate, not to act. The report shows where to look: Page 3 for margin, and Page 4 for the cost center breakdown.

**19. How does the CI workflow work?**
On every push and pull request, GitHub Actions starts a PostgreSQL 16 service container, installs the requirements, runs the full test suite against it, and runs the pipeline end to end. The database credentials are throwaway values used only inside CI.

**20. Why use DIVIDE rather than a plain division operator?**
Plain division by zero returns an error that propagates through every measure that depends on it. `DIVIDE` returns blank for that one cell, so the rest of the visual still works.

---

## 14. Learning path if you have time

1. Run the pipeline and open each table in psql. Confirm the row counts match the pipeline summary.
2. Run each query in `sql/03_analysis_queries.sql` and explain the result in plain language.
3. Change one value in `build_pbip.py` (for example, a measure's format), regenerate, and read the diff.
4. Add a deliberate bug to `metrics.favorable_variance` and watch the tests fail. Then revert it.
5. Open `FinancialPerformance.pbip` in Power BI Desktop once you have it, and follow the build notes.
