# AI Handoff — Enterprise Financial Performance & Budget Analysis

Last updated: 2027-01-01.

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

- Kimball star with two facts (`Fact Actuals`, `Fact Budget`) at month x cost center x region x account grain, sharing conformed dimensions. No bridge table is needed.
- `powerbi/build_pbip.py` is the source of truth. Internal specs stay snake_case and are translated on output (`TABLE_NAMES`, `COLUMN_NAMES`, `model_dax`), so names live in one place. Renaming by hand in Desktop would be lost on regeneration.
- `Dim Date` is a month-end calendar, not a daily one, so time measures filter on year and period rather than using built-in time intelligence.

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
