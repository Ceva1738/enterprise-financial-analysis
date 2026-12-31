# Limitations and Future Backlog

## Known limitations

### Data

- **Synthetic and monthly.** The data does not describe any real organization. It has monthly totals, not transaction-level detail.
- **Three fiscal years.** FY2023 to FY2025, so year-over-year measures are blank for FY2023.
- **One currency**, US dollars, with no exchange-rate handling.
- **Fiscal year equals calendar year.**
- **Planted patterns.** The synthetic generator deliberately includes overspends, revenue shortfalls, and a Retail loss-maker. The findings show how the analysis works. They are not evidence about any real business.

### Pipeline

- **Full reload on every run.** Simple, and fast at this volume, but it will not scale to large ledgers.
- **Rejected rows are written to a CSV file.** There is no review workflow or correction loop.
- **Credentials come from an environment variable.** There is no secret manager.
- **The pipeline is not scheduled.** It runs on demand.

### Power BI

- **Not opened in Power BI Desktop in the build environment.** Files are generated and validated statically. See [`power_bi_build_notes.md`](power_bi_build_notes.md) for the remaining checks.
- **Variance conditional formatting is authored.** Native rendering must still be verified.
- **No button navigation, drill-through, tooltips, or bookmarks.**
- **Year-over-year and YTD measures require a single fiscal year** in the filter context. They are blank otherwise by design.
- **Business-unit margins exclude corporate shared costs.** Corporate Shared has no revenue, so its costs appear only in company-level operating profit.

### Scope

- **No forecasting, scenario modeling, or machine learning.** Deliberately out of scope for a junior portfolio release.
- **No row-level security.** The report is not designed for multi-user access control.

## Future backlog

Ordered roughly by value to a portfolio reader. Nothing here is required for the current release.

1. Open the report in Power BI Desktop, refresh it, and fix any issues found. Then export PDF screenshots.
2. Verify the authored variance colors in Desktop; consider button navigation between pages.
3. Add an "Expense Contribution %" measure and a "Revenue Budget Variance" measure (both were cut to stay within 20).
4. Incremental loading using a source change key, with a test that re-running a changed extract updates only changed rows.
5. A reject-review workflow: a table of rejected rows with a status and a reason, loaded from the rejects file.
6. Budget forecasting with a simple, explainable method (for example, trailing-average or linear trend), clearly labeled as a forecast.
7. Scheduled pipeline runs with GitHub Actions and a cron trigger, using a throwaway database.
8. Row-level security in the semantic model, by department.
