# Power BI Build Notes

This page records what was built, how it was checked, and what still needs Power BI Desktop. Keeping this separate from the README stops "generated" from being mistaken for "tested in Power BI."

## What is in the repository

| Path | Contents |
|---|---|
| `powerbi/FinancialPerformance.pbip` | Project entry point. Open this file in Power BI Desktop. |
| `powerbi/FinancialPerformance.SemanticModel/` | TMDL semantic model: 7 tables (6 imports plus the `_Measures` table), 8 relationships, 20 DAX measures, and Power Query (M) partitions that read the PostgreSQL warehouse. |
| `powerbi/FinancialPerformance.Report/` | PBIR report: 4 pages, 45 visuals (including text boxes and slicers), and a theme. |
| `powerbi/FinancialPerformance.Report/StaticResources/RegisteredResources/FinancialPerformanceTheme.json` | Theme built from the brand palette, with semantic good and bad colors. |
| `powerbi/build_pbip.py` | Generator script. It is the single source for every file above. |

## How the files are produced

```bash
python powerbi/build_pbip.py
```

Edit `build_pbip.py`, not the generated JSON or TMDL, because the generator overwrites them. This matters for review: a change to a measure is a short diff in one Python file, not a hunt through nested JSON.

## Connection setup

The Power Query partitions call `PostgreSQL.Database(ServerName, DatabaseName)`. The two parameters default to `localhost` and `finance_portfolio`. To point the report elsewhere:

1. Open the project in Power BI Desktop.
2. Home > Transform data > Manage parameters. Edit `ServerName` and `DatabaseName`.
3. When prompted, sign in to PostgreSQL. Use database authentication. **Do not save a password in the file.**
4. Refresh.

## Verification status

| Check | Status | How |
|---|---|---|
| All JSON and PBIP files parse | **Verified** | `tests/test_powerbi_project.py` |
| Every visual field refers to a real column or measure | **Verified** | Same test file |
| Every DAX reference resolves | **Verified** | Same test file |
| Measure count within 15–20 | **Verified** | 20 measures |
| Page count within 3–4 | **Verified** | 4 pages |
| Text and semantic colors meet WCAG AA contrast on the ivory background | **Verified** | Computed in the test. Brand Slate (#64748B, 4.44:1) is used for fills only. Text uses a darker slate (#4B5A6A, 6.59:1). |
| Regenerating the project gives identical files | **Verified** | `test_generator_reproduces_committed_project` |
| DAX measure logic matches the warehouse and an independent recompute | **Verified** | Documented in [`dax_measures.md`](dax_measures.md). Values match to the displayed precision. |
| Report and project JSON conforms to Microsoft's published schemas | **Not re-run** since the naming and slicer changes | Earlier one-off check: 57 files validated against `github.com/microsoft/json-schemas`. This found and led to a fix of an invalid theme reference in `report.json`. Not part of the test suite because it needs network access. |
| The TMDL semantic model parses | **Not re-run** since the naming changes | Earlier one-off check: loaded with `TmdlSerializer` from the `Microsoft.AnalysisServices` 19.120.4 package: 0 `Model.Validate` errors. This does not check DAX syntax. |
| The project opens in Power BI Desktop without errors | **Not verified** | Power BI Desktop is not available in the build environment. |
| Data loads and refreshes from PostgreSQL in Desktop | **Not verified** | Requires a local PostgreSQL login. |
| Visuals render correctly and bind to the intended fields | **Not verified** | Requires opening the report. |
| Measures return the expected values in visuals | **Not verified** | Requires a refresh in Desktop. The SQL and pandas reconciliation shows the expected values. |
| Slicers filter all visuals as intended | **Not verified** | Requires interaction testing in Desktop. |

Earlier versions of the files passed Microsoft's schemas and the TMDL parser. The current output has not been rechecked with either, and Power BI Desktop has not loaded them, so expect a first-open review. If Desktop reports a schema error, the fix belongs in `build_pbip.py`, and the regenerated files should then pass the same tests.

## Manual steps that remain

These are the only steps that need a person with Power BI Desktop and a local PostgreSQL login. Each takes a few minutes.

1. **Open and refresh.** Open `powerbi/FinancialPerformance.pbip`, sign in to PostgreSQL, and refresh. Confirm that row counts match the `loaded_row_counts` output of `python -m pipeline.run_pipeline`.
2. **Check the visuals.** Look at all four pages. Confirm that each visual shows data and that slicers filter the page. Year should open on 2025; the FY2025 column in `dax_measures.md` is the expected value. Check that slicer dropdowns, card values and the donut and line chart labels are not clipped.
3. **Verify conditional formatting.** The cost-center tables already include generated green (positive) and brick-red (negative) font rules for expense variance and variance percentage. Check they render correctly in Desktop.
4. **Save the report.** Desktop may add layout details the generator does not write. Commit the saved files so the report opens exactly as reviewed.
5. **Export a PDF** for the portfolio. Use File > Export > PDF. Save screenshots as PNG at 2× scale.

## Known differences from a hand-built report

- Page navigation uses the built-in page tabs, not buttons.
- Tooltips, bookmarks, and drill-through pages are not included.
- Variance conditional formatting is authored at source and schema-validated; verify actual rendering (manual step 3).
- Visual sizes and positions are set in code. Desktop may adjust them slightly when the file is saved.

Review update (2027-01-01): tables and columns were renamed, slicers resized and synced, and card labels simplified. Static tests pass; schema, TMDL parser and Desktop checks are outstanding.
