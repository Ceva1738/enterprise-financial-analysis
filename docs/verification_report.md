# Verification report

## Desktop acceptance · 1 January 2027

[Download the native PDF](evidence/FinancialPerformance.pdf) · [PostgreSQL reconciliation and dependencies](query_refresh.md)

[Executive overview](evidence/page-1.png) · [Budget and variance](evidence/page-2.png) · [Revenue and profitability](evidence/page-3.png) · [Expenses and cost centers](evidence/page-4.png)

After a PostgreSQL refresh in Power BI Desktop 2.161, the test copy was saved, closed and reopened in a new Desktop process. Queries against the reopened model returned the same counts and annual totals before another refresh. The checked-in PBIP intentionally excludes local caches and credentials. A new checkout needs the existing database-specific login and an initial refresh.

The reopened model contained 8,776 actuals, 8,781 budgets, 36 months, 11 cost centers, nine accounts and four regions. FY2025 revenue of $345,595,550.34 less $295,863,213.50 expenses produced $49,732,336.84 operating profit. Expenses were $3,392,032.17 over the $292,471,181.33 budget. Revenue grew 3.6%. Gross and operating margin were 45.8% and 14.4%.

The fiscal year defaults to 2025. Region, Department and Business Unit default to All. Selecting FY2023 synchronized across pages and the [revenue](evidence/FNA.png) and [expense](evidence/FNA2.png) growth cards both displayed N/A. The [Operations](evidence/Fops.png) filter narrowed budget and actuals. [Consumer Products](evidence/Funit.png) carried over from Revenue to Expenses. [North America](evidence/Freg.png) reduced FY2023 revenue to $132.4M. Variance amounts use thousands with parentheses for unfavorable results. The cost center tables show favorable and unfavorable colors.

One redundant refresh request left a progress dialog open in a test session. A clean session completed a single refresh, saved and reopened successfully. The earlier dimAccount cycle did not recur. Its historical trigger is unknown.

## Measure behavior

The 20 analytical measures retain their numeric definitions. Hidden card labels format valid growth to one decimal place and show N/A when the numeric result is blank. Prior-period chart gaps remain empty. This avoids presenting a missing comparison as zero growth.

## Checks and limitations

[GitHub Actions for c5086b1](https://github.com/Ceva1738/enterprise-financial-analysis/actions/runs/53254792868) passed 124 tests with no skips and 23 of 23 deployment checks on an isolated PostgreSQL service. This includes the ten database tests skipped on the local machine.

- 114 passed locally, 10 database integration checks skipped.
- The ten local skips are seven pipeline tests and three reconciliation tests. They need a writable disposable database. The local run left DATABASE_URL unset to protect deployed project tables. For an independent rerun use an isolated finance_portfolio_test database and run python -m pytest -q -rs. The GitHub Actions job uses its own PostgreSQL service.
- Reviewed all 4 page layouts and the native PDF at the default filters. Table scrollbars restrict static exports to visible rows. Interactive testing covered the documented selections, not every possible combination.
- Strict UTF-8, JSON, visual bindings and query dependency checks ran locally. See [the workflow](https://github.com/Ceva1738/enterprise-financial-analysis/actions) for the result tied to a particular commit.
