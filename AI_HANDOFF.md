# AI Handoff — Enterprise Financial Performance & Budget Analysis

Last updated: 2027-01-01.

## Current project status

- Python ETL (`pipeline/`), validation, metrics, PostgreSQL load, Power BI PBIP project (4 pages, 7 tables, 20 measures, 8 relationships) and CI already exist.
- Local test run after this session's change: 103 passed, 10 skipped (PostgreSQL-only tests run in CI).
- Power BI Desktop has not been opened by an agent.

## Completed tasks (this session)

1. Inspected repo state: clone was clean, no other agent's uncommitted work.
2. Diagnosed a failing test (`test_generator_reproduces_committed_project`). Cause: Windows `core.autocrlf=true` wrote CRLF to committed LF files, so byte comparisons failed.
3. Added `.gitattributes` (`* text=auto eol=lf`) and restored tracked files with LF endings. Tests now pass locally.

## Outstanding tasks (not started this session)

- Business-friendly display names across Power BI visuals, slicers and tooltips (same pattern as the Retail project: `DISPLAY` map, snake_case `sourceColumn`).
- Move the 20 DAX measures into a dedicated measures table (`_Measures`) with display folders, if they are not already in one. Check `powerbi/FinancialPerformance.SemanticModel` first.
- Formatting audit: currency, percentage, date and number formats; slicer sizing and alignment. Requires visual checks in Power BI Desktop.
- Validate PK/FK uniqueness, relationship cardinality and table grain against the source CSVs.

## Architecture decisions

- Source of truth for the report is the committed PBIR/TMDL, with a generator under `pipeline/` that is checked for reproducibility by a test.
- Line endings are normalized by `.gitattributes`, so byte-exact tests are portable across Windows and Linux.

## Files modified

- `.gitattributes` (new), `AI_HANDOFF.md` (new). No pipeline or report logic changed.

## Test results

- Local: 103 passed, 10 skipped (`python -m pytest -q`, Windows, Python 3.12).
- CI: to be confirmed after this push.

## Known limitations

- Visual formatting not verified in Power BI Desktop.
- Synthetic / public data only.

## Manual steps required

1. Open `powerbi/FinancialPerformance.Report` via the `.pbip` in Power BI Desktop and refresh after the PostgreSQL load.
2. Review any visual that shows raw column names and rename it in the field well.

## Recommended next actions

1. Apply the display-name and measures-table pattern from the Retail project, starting with the model review.
2. Add a test that fails when visible columns use snake_case without a display mapping.
