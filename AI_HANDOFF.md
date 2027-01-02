# AI Handoff — Enterprise Financial Performance & Budget Analysis

## Desktop acceptance · 1 January 2027

After a PostgreSQL refresh in Power BI Desktop 2.161, the test copy was saved, closed and reopened in a new Desktop process. Queries against the reopened model returned the same counts and annual totals before another refresh. The checked-in PBIP intentionally excludes local caches and credentials. A new checkout needs the existing database-specific login and an initial refresh.

The reopened model contained 8,776 actuals, 8,781 budgets, 36 months, 11 cost centers, nine accounts and four regions. FY2025 revenue of $345,595,550.34 less $295,863,213.50 expenses produced $49,732,336.84 operating profit. Expenses were $3,392,032.17 over the $292,471,181.33 budget. Revenue grew 3.6%. Gross and operating margin were 45.8% and 14.4%.

The fiscal year defaults to 2025. Region, Department and Business Unit default to All. Selecting FY2023 synchronized across pages and the [revenue](evidence/FNA.png) and [expense](evidence/FNA2.png) growth cards both displayed N/A. The [Operations](evidence/Fops.png) filter narrowed budget and actuals. [Consumer Products](evidence/Funit.png) carried over from Revenue to Expenses. [North America](evidence/Freg.png) reduced FY2023 revenue to $132.4M. Variance amounts use thousands with parentheses for unfavorable results. The cost center tables show favorable and unfavorable colors.

One redundant refresh request left a progress dialog open in a test session. A clean session completed a single refresh, saved and reopened successfully. The earlier dimAccount cycle did not recur. Its historical trigger is unknown.

Local tests — 114 passed locally, 10 database integration checks skipped. The ten local skips are seven pipeline tests and three reconciliation tests. They need a writable disposable database. The local run left DATABASE_URL unset to protect deployed project tables. For an independent rerun use an isolated finance_portfolio_test database and run python -m pytest -q -rs. The GitHub Actions job uses its own PostgreSQL service.

[Verification report](docs/verification_report.md) · [CI history](https://github.com/Ceva1738/enterprise-financial-analysis/actions)

[GitHub Actions for c5086b1](https://github.com/Ceva1738/enterprise-financial-analysis/actions/runs/53254792868) passed 124 tests with no skips and 23 of 23 deployment checks on an isolated PostgreSQL service. This includes the ten database tests skipped on the local machine.

Next steps

1. For subsequent changes, check the run associated with the new commit before updating the evidence.
2. After any model change, refresh once, wait for completion, save, reopen and compare the counts above before refreshing again.
3. Repeat the first-year and 2025 slicer checks and replace the PDF and screenshots if report output changes.

## Historical context

Earlier entries below describe previous builds. The Desktop results above supersede all pending refresh and export notes.

Last updated: 2027-01-01.


## Naming: semantic model tables

Tables are camelCase with a role prefix (`dimDate`, `factSales` or `factActuals`), as the user asked; `_Measures` is unchanged. Columns keep business display names and PostgreSQL stays snake_case. Checked in Desktop 2.161 with a CSV-backed copy: the model loads, refreshes and returns the expected 2025 totals (queried through the local engine; pages not visually re-checked).

## Update: deployment and Desktop verification (latest; supersedes older notes below)

- Added `scripts/deploy_local.py`, `pg_admin.py`, `offline_preview.py`, `sql/04_grant_powerbi_reader.sql`, `docs/deployment.md` and a CI deploy step.
- Throwaway cluster: 24/24 checks passed, 117 tests, none skipped; re-run safe.
- **Missing pages root cause:** `definition.pbir` declared version 1.0, so Desktop ignored `definition/pages` and showed one blank page. Now 4.0, with a regression test.
- **Currency formats were wrong:** `$#,0.0,,"M"` printed `,,` and did not scale; the `K` format showed values 1,000x too large. Fixed, with a regression test.
- Also fixed: title boxes showing scrollbars, a clipped budget table, double scaling on chart axes.
- Power BI Desktop 2.161, data loaded from CSV exports: all 4 pages render and KPIs match FY2025 SQL values.

**Real server:** deployed 2027-01-01 by the user with `scripts/deploy_local.py`: 24/24 checks, 118 tests passed, none skipped; existing databases preserved.

**Still manual:** refresh the committed `.pbip` in Desktop with the `finance_powerbi_reader` login (the Power BI to PostgreSQL connection is unverified). Slicer interaction and PDF export are also unchecked.

Verification method: a throwaway PostgreSQL 19 cluster (separate port, test passwords) for the deploy script, and `scripts/offline_preview.py` (CSV-backed copy of the project) for Desktop rendering. See `docs/deployment.md`.

## Current project status

- Python ETL (`pipeline/`), validation, PostgreSQL load, Power BI PBIP project (4 pages, 45 visuals, 20 measures, 8 relationships) and CI.
- Power BI presentation audit applied to the generated source. Power BI Desktop has **not** been opened by an agent, so nothing visual is verified.

## Completed tasks (2027-01-01)

1. Fixed a Windows-only test failure (CRLF) with `.gitattributes`.
2. Renamed report-facing tables and columns to business names; PostgreSQL names are unchanged (`sourceColumn`, Power Query `Item`).
3. Hid fact amount columns and `fiscal_period`, set `summarizeBy: none`, added `discourageImplicitMeasures`, disabled auto date tables. `_Measures` already existed with display folders; declared its hidden placeholder column.
4. Slicers: one size (208x68, previously 56 high), aligned, synced by field; year defaults to 2025 so YoY/YTD cards are not blank on open.
5. Cards: removed the duplicate category label and disabled extra display-unit scaling.
6. Formats: month axis `MMM yyyy`; Expense Budget Variance in thousands (variances as small as $1 showed as `$0.0M`).
7. Added tests for business names, DAX references in the generated model, layout overlap and slicer size.
8. Data checks against the CSVs: no duplicate fact grain, no orphan keys, dimension keys unique, control totals match validated source (23 actuals and 3 budget rows rejected). This was a one-off script; `tests/` also covers reconciliation.

## Outstanding tasks

- Open in Power BI Desktop and complete `docs/power_bi_build_notes.md` manual steps.
- Re-run the Microsoft JSON schema and TMDL parser checks (they need downloads).

## Architecture decisions

- Kimball star with two facts (`factActuals`, `factBudget`) at month x cost center x region x account grain, sharing conformed dimensions. No bridge table is needed.
- `powerbi/build_pbip.py` is the source of truth. Internal specs stay snake_case and are translated on output (`TABLE_NAMES`, `COLUMN_NAMES`, `model_dax`), so names live in one place. Renaming by hand in Desktop would be lost on regeneration.
- `dimDate` is a month-end calendar, not a daily one, so time measures filter on year and period rather than using built-in time intelligence.

## Files modified

- `powerbi/build_pbip.py`, generated model and report files, `tests/test_powerbi_project.py`, `docs/` (DAX, report, build notes), `.gitattributes`, this file.

## Test results

- Local: 106 passed, 10 skipped (PostgreSQL-only; run in CI).
- CI: check the latest run in the Actions tab.

## Known limitations

- Clipping, padding, typography and rendering are unverified. Synthetic data only.

## Learning notes

- **Conformed dimensions** let actuals and budget be compared without relating the facts to each other.
- **Implicit vs explicit measures:** hiding amount columns forces one definition of each number.
- **Format strings:** each comma after the digits in `$#,0,,"M"` divides by 1,000; pick the unit from the smallest value users must read.
- **Interview questions:** Why two fact tables instead of one? What breaks if budget and actuals have different grain? Why is YoY blank with two years selected?
- **Exercise:** add a `Fiscal Quarter` slicer and predict what `Revenue YTD` shows when Q2 is selected.

## Recommended next actions

1. Desktop verification of both projects.
