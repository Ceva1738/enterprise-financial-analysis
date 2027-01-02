# Power BI Build Notes

The [verification report](verification_report.md) records native refresh, save and reopen checks.

## What is in the repository

| Path | Contents |
|---|---|
| `powerbi/FinancialPerformance.pbip` | Project entry point. Open this file in Power BI Desktop. |
| `powerbi/FinancialPerformance.SemanticModel/` | TMDL semantic model: 7 tables (6 imports plus the `_Measures` table), 8 relationships, 20 numeric measures and two hidden card labels, and Power Query (M) partitions that read the PostgreSQL warehouse. |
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

After a PostgreSQL refresh in Power BI Desktop 2.161, the test copy was saved, closed and reopened in a new Desktop process. Queries against the reopened model returned the same counts and annual totals before another refresh. The checked-in PBIP intentionally excludes local caches and credentials. A new checkout needs the existing database-specific login and an initial refresh.
