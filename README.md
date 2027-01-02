# Enterprise Financial Performance & Budget Analysis

A portfolio case study that turns a **synthetic** enterprise financial dataset into a validated PostgreSQL warehouse, with a reproducible Python ETL pipeline, SQL reporting views, automated reconciliation tests, and a Power BI semantic model with four report pages.

> **All data is synthetic.** Business units, cost centers, and amounts are fictional and do not describe any real organization. This is an independent portfolio project, not a client engagement or production system.


> **Deploy and verify locally:** `python scripts/deploy_local.py`. See [deployment](docs/deployment.md).

## 1. Project overview

Synthetic general-ledger actuals and an annual plan are generated with a fixed seed, validated, standardized, and loaded into a PostgreSQL star schema. SQL views combine actuals and budgets. A Power BI model reads the warehouse and reports financial performance across four pages.

```
Synthetic extracts (CSV) → Python ETL → PostgreSQL star schema → SQL views → Power BI semantic model → Report pages
```

## 2. Business problem

Finance teams and department managers need to know whether the organization is meeting its targets, which departments are over budget, which business units are most profitable, and what drives operating expense. Answering those questions reliably needs actuals and budgets joined exactly, one sign convention for variances, and one definition of each metric.

## 3. Project objectives

- Produce a validated, reproducible dataset that is safe to publish.
- Build an ETL pipeline that rejects bad rows with a reason and reloads without duplicating data.
- Model actuals and budgets so budget-versus-actual reporting is exact.
- Define each financial metric once (SQL views and DAX) and reconcile it against the raw data.
- Present the results in a report that answers management's questions.

## 4. Technology stack

| Area | Tools |
|---|---|
| Data processing | Python 3, pandas, SQLAlchemy, psycopg2 |
| Warehouse | PostgreSQL 16, SQL (CTEs, window functions, views) |
| Reporting | Power BI (Power Query, TMDL semantic model, PBIR report), DAX |
| Quality | pytest, independent reconciliation tests |
| Delivery | Git, GitHub, GitHub Actions |

## 5. Data architecture

| Layer | Location | Description |
|---|---|---|
| Source extracts | `data/raw/` | Ledger actuals (8,799 rows, including 15 injected duplicates) and annual plan (8,784 rows), synthetic |
| Rejected rows | `data/processed/rejected_records.csv` | 26 rows with a reason each |
| Warehouse | PostgreSQL `finance_portfolio` | 4 dimensions, 2 facts, 2 reporting views |
| Semantic model | `powerbi/FinancialPerformance.SemanticModel/` | 7 tables, 8 relationships, 20 measures |
| Report | `powerbi/FinancialPerformance.Report/` | 4 pages, shared theme |

Diagrams: [`docs/architecture.md`](docs/architecture.md).

## 6. ETL process

1. **Generate** (`pipeline/generate_data.py`): seeded synthetic data with known quality problems injected on purpose.
2. **Extract** (`pipeline/run_pipeline.py`): read every column as text, so bad values stay visible.
3. **Validate structure** (`pipeline/validate.py`): stop the run if required columns are missing.
4. **Standardize** (`pipeline/transform.py`): parse ISO and US dates, roll dates to month end, normalize labels and codes.
5. **Validate rows**: check dates, codes, regions, amounts, and duplicate keys. Failing rows go to the rejects file with every reason.
6. **Build the star**: dimensions with surrogate keys, facts at fiscal-month grain.
7. **Load** (`pipeline/load.py`): refresh project tables and views in one transaction. Re-runs replace data; the loader only permits the dedicated project database names and refuses cascading drops.

Injected issues and their handling are documented in [`docs/data_dictionary.md`](docs/data_dictionary.md).

## 7. Database design

A star schema with two fact tables (`fact_actuals`, `fact_budget`) sharing the same four keys: date, cost center, region, and account. Because the keys match exactly, budget and actual rows join one-to-one. Dimensions hold the descriptive attributes.

`vw_budget_vs_actual` joins both facts with a `FULL OUTER JOIN` and calculates the favorable variance. `vw_monthly_pnl` derives revenue, cost of goods sold, operating expenses, gross profit, and operating profit by business unit.

PostgreSQL was chosen for enforced constraints, native SQL analytics, and free local availability. SQL examples are in `sql/03_analysis_queries.sql`.

## 8. Power BI reports

The report has four pages. Each answers one set of questions. See [`docs/power_bi_report.md`](docs/power_bi_report.md) for visuals and the reason for each.

| Page | Answers |
|---|---|
| Executive Overview | Revenue, expenses, profit, margins, and growth. Which business units earn the most? |
| Budget & Variance | Budget versus actual by department, variance walk, cost center performance. |
| Revenue & Profitability | Revenue by business unit and region, profit trends, profitability by unit. |
| Expense & Cost Center | Largest cost categories, spending by department, spending against budget. |

The 20 DAX measures are documented with their logic and reconciled values in [`docs/dax_measures.md`](docs/dax_measures.md).

> **Status:** the Power BI project is generated and statically validated. It has **not** been opened in Power BI Desktop. The remaining manual steps are listed in [`docs/power_bi_build_notes.md`](docs/power_bi_build_notes.md).

### Key insights (synthetic data)

1. FY2025 revenue was 99.8% of plan ($345.6M against $346.3M). Latin America (86.4%) and Europe (92.4%) fell short.
2. Expenses exceeded budget in every year from FY2023 to FY2025 (utilization 101.2% to 101.9%).
3. Consumer Supply Chain's cost of goods sold ran $3.2M over budget in FY2025, the largest single driver.
4. Enterprise Services earned a 39.5% operating margin in FY2025; Retail Partnerships lost 2.5%.
5. Revenue growth slowed from 6.5% (FY2024) to 3.6% (FY2025).

These findings come from generated data and show how the analysis works. They are not results from a real business.

## 9. Testing and validation

```bash
python -m pytest -v
```

| Suite | Tests | Needs PostgreSQL | What it covers |
|---|---|---|---|
| Unit | 31 | No | Data generation, validation rules, standardization, dimension and fact building, variance and profit helpers |
| Pipeline integration | 7 | Yes | Rejection counts match injected issues, dimension counts, database totals reconcile, repeatable runs, variance sign convention, every analysis query runs |
| Reconciliation | 7 | Partly (3) | Independent recomputation from raw CSVs for annual P&L, budget totals, and favorable variance, within $0.05 |
| Power BI project | 68 | No | Every JSON file parses, every visual field and DAX reference resolves, theme contrast meets WCAG AA, generator output is reproducible |

With `DATABASE_URL` set, all 113 tests run. Without it, 103 run and 10 database tests are skipped. The prior verified release passed 107 tests; see [current CI](https://github.com/Ceva1738/enterprise-financial-analysis/actions) for the added review checks.

**CI.** `.github/workflows/ci.yml` runs the test suite and the pipeline against a PostgreSQL 16 service container on every push and pull request. The workflow passed on its first GitHub runs.

## 10. Installation

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

createdb finance_portfolio          # NEW dedicated database; never use a shared/production DB
cp .env.example .env               # then set your own password in .env
set -a; source .env; set +a        # load DATABASE_URL into the shell

python -m pipeline.run_pipeline    # load the warehouse
python -m pytest -v                # run the tests
```

**Safety:** Full refresh replaces the project tables and views inside the dedicated database. Only finance_portfolio or finance_portfolio_test is allowed; unexpected dependent objects cause a rollback rather than cascading deletion.

Optional: `python -m pipeline.generate_data` regenerates the synthetic extracts, and `python powerbi/build_pbip.py` regenerates the Power BI project.

Step-by-step instructions, troubleshooting, and reproduction notes: [`docs/technical_walkthrough.md`](docs/technical_walkthrough.md).

## 11. Project limitations

- Data is synthetic, monthly, and covers three fiscal years in one currency.
- The warehouse is reloaded in full on each run. This is deliberate at this volume.
- Business-unit margins exclude corporate shared costs, which are reported at company level.
- The Power BI project has not been opened in Power BI Desktop. Variance table color rules are authored but require native rendering verification; button navigation remains deferred.

Full list: [`docs/limitations_and_backlog.md`](docs/limitations_and_backlog.md).

## 12. Future enhancements

Incremental loading, a reject-review workflow, a clearly labeled simple forecast, scheduled runs, row-level security, and the remaining Power BI polish. Prioritized in [`docs/limitations_and_backlog.md`](docs/limitations_and_backlog.md).

## 13. Documentation

| Document | Purpose |
|---|---|
| [`docs/data_dictionary.md`](docs/data_dictionary.md) | Fields, reference data, injected data-quality issues, sign convention |
| [`docs/architecture.md`](docs/architecture.md) | Data flow, warehouse schema diagram, design decisions |
| [`docs/dax_measures.md`](docs/dax_measures.md) | Each DAX measure, its logic and purpose, reconciled values |
| [`docs/power_bi_report.md`](docs/power_bi_report.md) | Report pages, visual choices, insights |
| [`docs/power_bi_build_notes.md`](docs/power_bi_build_notes.md) | What is generated, what is verified, manual steps |
| [`docs/technical_walkthrough.md`](docs/technical_walkthrough.md) | Walkthrough, troubleshooting, reproduction, interview questions |
| [`docs/portfolio_materials.md`](docs/portfolio_materials.md) | Portfolio text, resume bullets, repository description and topics |
| [`docs/limitations_and_backlog.md`](docs/limitations_and_backlog.md) | Limitations and future work |

## Project status

| Area | Status |
|---|---|
| Synthetic dataset and generator | Complete, reproducible, documented as synthetic |
| Python ETL, validation, and rejects handling | Complete and tested |
| PostgreSQL schema, views, and analysis queries | Complete and tested against PostgreSQL 16 |
| Independent reconciliation | Complete. Matches the raw recomputation within $0.05. |
| Automated tests | 113 checks in the reviewed suite; [current CI](https://github.com/Ceva1738/enterprise-financial-analysis/actions). |
| GitHub Actions workflow | Passing on GitHub. |
| Power BI semantic model, DAX measures, theme | Generated and statically validated. Not opened in Power BI Desktop. |
| Power BI report pages | Generated (4 pages). Not opened or visually checked in Power BI Desktop. |
| Documentation and portfolio materials | Complete; [portfolio project listing](https://ceva1738.github.io/#work) published. |
