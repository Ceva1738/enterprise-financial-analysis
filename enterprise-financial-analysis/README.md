# Enterprise Financial Performance & Budget Analysis

A portfolio project that turns a synthetic enterprise financial dataset into an analytics-ready PostgreSQL warehouse, with reproducible Python ETL, SQL reporting views, and automated tests.

> **All data is synthetic.** Business units, cost centers, and amounts are fictional and do not represent any real organization.

## Business problem

Finance teams and department managers need to know whether the organization is meeting its targets, which departments are over budget, which business units are most profitable, and what drives operating expense. This project builds the data foundation those questions depend on.

## Architecture

```
Synthetic extracts (CSV) → Python ETL → PostgreSQL star schema → SQL views → Power BI semantic model (planned)
```

- **Python / pandas** extract, validate, standardize, and build the star schema.
- **PostgreSQL** stores dimensions, actual and budget facts, and reporting views.
- **Power BI** (planned) reads the views to report on performance.

## Pipeline

1. `pipeline/generate_data.py` writes seeded, reproducible synthetic extracts with a few injected quality issues.
2. `pipeline/validate.py` checks required columns, then applies row rules (valid date, known codes, non-missing and non-negative amounts, duplicate keys). Failing rows go to `data/processed/rejected_records.csv` with a reason.
3. `pipeline/transform.py` standardizes labels and dates, builds dimensions with surrogate keys, and aggregates facts to the fiscal-month grain.
4. `pipeline/load.py` rebuilds the schema from `sql/01_schema.sql` and `sql/02_views.sql`, then reloads everything in one transaction. Re-running replaces data rather than duplicating it.

## Database design

A star schema: two fact tables (`fact_actuals`, `fact_budget`) share the same four keys (date, cost center, region, account), so budget-versus-actual joins are exact. PostgreSQL was chosen for its strong constraint support, native SQL analytics (window functions, CTEs), and free local availability.

## SQL analysis

`sql/03_analysis_queries.sql` answers six questions: annual margins, departmental operating-expense variance, regional revenue growth (`LAG`), expense mix (window over aggregate), months over budget, and budget utilization by business unit.

## Testing

```bash
python -m pytest -v
```

- 27 unit tests cover generation, validation rules, standardization, dimension and fact building, and the variance and profit helpers.
- 7 integration tests run the full pipeline against PostgreSQL. They check rejection counts against the injected issues, reconcile database totals with the pipeline, confirm repeatable runs, verify the variance sign convention, and execute every analysis query.
- Integration tests are skipped when `DATABASE_URL` is not set.
- GitHub Actions (`.github/workflows/ci.yml`) runs the pipeline and tests against a PostgreSQL service container on every push and pull request.

## Installation

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

createdb finance_portfolio                       # or create it in your PostgreSQL tool
cp .env.example .env                             # then edit the password
export DATABASE_URL=postgresql+psycopg2://finance_user:change_me@localhost:5432/finance_portfolio

python -m pipeline.generate_data                 # optional: regenerate the synthetic extracts
python -m pipeline.run_pipeline                  # load the warehouse
python -m pytest -v                              # run the tests
```

## Project status

| Area | Status |
|---|---|
| Synthetic dataset generator | Complete and tested |
| Python ETL, validation, and rejects handling | Complete and tested |
| PostgreSQL schema, views, and analysis queries | Complete and tested against PostgreSQL 16 |
| Automated tests | 34 tests, all passing against PostgreSQL 16 |
| GitHub Actions workflow | Written; not yet run on GitHub |
| Power BI semantic model, DAX measures, report pages, theme | Not started |
| Portfolio materials and interview walkthrough | Not started |

## Limitations

- Data is synthetic and monthly. Real ledgers have far more transaction detail.
- Fiscal year equals calendar year.
- The fact tables are at monthly grain, which keeps the model small and the reconciliation simple.
- The warehouse is reloaded in full on each run. That is acceptable at this volume and is documented as a deliberate simplification.

## Future enhancements

Power BI report pages and DAX measures, a Power BI theme in the project palette, forecasting, and incremental loading.
