# Portfolio Materials

Materials for the portfolio at https://ceva1738.github.io, the GitHub profile at https://github.com/Ceva1738, and the LinkedIn profile at https://www.linkedin.com/in/cameronmiller1738.

This is an **independent portfolio case study** built on **synthetic data**. It is not a client engagement, a deployed production system, or work done for an employer. Describe it that way everywhere.

---

## Project title

**Enterprise Financial Performance & Budget Analysis**

## Short description (one sentence)

A synthetic-data case study that loads ledger actuals and budget plans into a PostgreSQL star schema with a validated Python ETL pipeline, then reports budget variance, profitability, and cost drivers in a four-page Power BI model.

## Short description (two sentences)

The project builds a reproducible financial analytics pipeline: seeded synthetic data, validation with a rejects file, a PostgreSQL warehouse, and SQL views for budget-versus-actual analysis. A Power BI semantic model with 20 DAX measures reports performance across executive, budget, revenue, and expense views.

## Business problem

Finance leaders need to know whether the organization is meeting its targets, which departments are over budget, which business units are profitable, and what drives operating expense. Those questions require actuals and budgets joined correctly, consistent sign conventions for variances, and a single definition of each metric. This project shows how to build that foundation and report on it.

## Project objectives

1. Produce a validated, reproducible dataset suitable for public portfolio use.
2. Build an ETL pipeline that rejects bad rows with a reason and reloads without duplicating data.
3. Model actuals and budgets in a star schema that supports exact budget-versus-actual reporting.
4. Define every financial metric once, in SQL views and DAX, and reconcile them against the raw data.
5. Present findings in a report that a finance manager can read in a minute.

## Technology stack

Python (pandas, SQLAlchemy), PostgreSQL 16, SQL (CTEs, window functions), Power BI (Power Query, TMDL, PBIR, DAX), pytest, GitHub Actions.

## Technical architecture overview

Synthetic CSV extracts → Python ETL (validate, standardize, build star) → PostgreSQL star schema and reporting views → Power BI semantic model (20 DAX measures) → four report pages.

Full diagram: [`architecture.md`](architecture.md).

## Detailed case study

**Data.** The generator creates monthly ledger actuals and a plan for three fiscal years across 11 cost centers, 9 accounts, and 4 regions. It includes seasonal revenue, departmental spending differences, and a few deliberate overspends, so the analysis has real variances to investigate. It also injects realistic data-quality problems: inconsistent labels, mixed date formats, missing amounts, unknown codes, duplicate rows, and missing budget values.

**Pipeline.** Each extract is read as text, checked for required columns, and then checked row by row. Failing rows go to a rejects file with every reason that applies. The clean rows are standardized and built into dimension and fact tables, then loaded in one transaction. Re-running replaces the data.

**Verification.** The test suite has 100+ checks, including an independent reconciliation. The reconciliation recomputes revenue, cost, profit, budget totals, and favorable variance from the raw files with separate cleaning logic, and matches them to the database views within $0.05. The DAX formulas were also checked against SQL for every fiscal year.

**Reporting.** The Power BI model has 20 measures: profitability, budget, variance, time intelligence, and contribution. Measures use a single sign convention (favorable is positive) and return blank rather than an error when a denominator is zero. The four report pages answer: how performance compares with plan (Executive Overview), where spending exceeds budget (Budget & Variance), which business units and regions make money (Revenue & Profitability), and what drives cost (Expense & Cost Center).

**Limitations.** The data is synthetic and monthly. The Power BI files were generated and validated statically but not yet opened in Power BI Desktop. Variance table conditional formatting is authored but native rendering is unverified; button navigation is deferred. See [`limitations_and_backlog.md`](limitations_and_backlog.md).

## Insights from the synthetic dataset

All five findings come from the synthetic dataset and show how the analysis works. They are not actual business results.

1. FY2025 revenue reached 99.8% of plan ($345.6M against $346.3M). Latin America (86.4% attainment) and Europe (92.4%) fell short, offset by North America and Asia Pacific.
2. Expenses exceeded budget in each of FY2023 to FY2025, with budget utilization between 101.2% and 101.9%. A consistent small overrun points to a planning gap.
3. Consumer Supply Chain produced the largest FY2025 variance: its cost of goods sold ran $3.2M over budget, six times the Brand Marketing overspend.
4. Enterprise Services earned a 39.5% operating margin in FY2025, while Retail Partnerships lost 2.5% at the business-unit level.
5. Year-over-year revenue growth slowed from 6.5% in FY2024 to 3.6% in FY2025, and operating margin fell from 15.1% to 14.4%.

## Resume bullets

Use these as written, or trim them. They describe a portfolio project, not employment.

- Built a reproducible Python ETL pipeline (pandas, SQLAlchemy) that validates synthetic ledger and budget data, routes rejected rows with reasons, and loads a PostgreSQL star schema without duplicating records on re-runs.
- Wrote SQL reporting views and six analysis queries using CTEs, window functions, and conditional aggregation to answer budget-versus-actual and margin questions.
- Reconciled warehouse totals against an independent recomputation from the raw files; revenue, cost, profit, budget, and variance figures match within $0.05 across three fiscal years.
- Designed a Power BI semantic model with 20 DAX measures and four report pages, generated as a text-based project for version control; report validation in Power BI Desktop is listed as pending.
- Configured a GitHub Actions workflow to run the test suite against a PostgreSQL 16 service container on every push and pull request.

## GitHub repository

**Description** (under 350 characters):

> Synthetic financial performance and budget analysis: Python ETL with validation and rejects handling, PostgreSQL star schema, SQL reporting views, Power BI model with 20 DAX measures, and independent reconciliation tests.

**Suggested topics:** `python`, `pandas`, `postgresql`, `sql`, `etl`, `data-engineering`, `data-analysis`, `business-intelligence`, `power-bi`, `dax`, `financial-analysis`, `budget-variance`, `star-schema`, `pytest`, `github-actions`, `portfolio-project`

## Dashboard previews

Power BI screenshots and a PDF export require Power BI Desktop, which has not been run for this project. Add them after the manual steps in [`power_bi_build_notes.md`](power_bi_build_notes.md). Label them "Synthetic data" and do not add them to the portfolio before they have been checked.

## Portfolio integration

This project was **not** added to the portfolio site from this build. The site repository was not attached, and writing to it is a separate step. A suggested card for the site:

```markdown
### Enterprise Financial Performance & Budget Analysis
Synthetic-data case study: Python ETL → PostgreSQL star schema → SQL views → Power BI model with 20 DAX measures.
Python · pandas · PostgreSQL · SQL · Power BI · DAX · pytest · GitHub Actions
[Repository](https://github.com/Ceva1738/enterprise-financial-analysis)
```

## Interview readiness

See [`technical_walkthrough.md`](technical_walkthrough.md), section 13, for 20 project-specific questions with answers.
