# Architecture

## Data flow

```mermaid
flowchart LR
    A[Synthetic generator<br/>pipeline/generate_data.py] -->|CSV extracts| B[(data/raw)]
    B --> C[Extract and structural checks<br/>run_pipeline.py, validate.py]
    C --> D[Standardize and row rules<br/>transform.py, validate.py]
    D -->|rejected rows| R[(data/processed<br/>rejected_records.csv)]
    D --> E[Star schema build<br/>transform.py]
    E --> F[(PostgreSQL<br/>finance_portfolio)]
    F --> G[SQL views<br/>vw_budget_vs_actual<br/>vw_monthly_pnl]
    G --> H[Power BI semantic model<br/>Power Query + TMDL + 20 DAX measures]
    F --> H
    H --> I[Four report pages<br/>PBIP / PBIR]
    F --> T[Pytest suite<br/>incl. independent reconciliation]
    B --> T
```

## Layers

| Layer | Technology | Responsibility |
|---|---|---|
| Source | Synthetic CSV extracts | Ledger actuals and annual plan. No real data. |
| Ingestion and quality | Python, pandas | Read as text, check structure, apply row rules, route rejects. |
| Warehouse | PostgreSQL 16 | Star schema with keys and constraints. Views for reporting. |
| Analysis | SQL | Six business questions, including CTEs and window functions. |
| Semantic model | Power BI, TMDL, DAX | Relationships, 20 measures, number formats. |
| Presentation | Power BI, PBIR | Four pages, one shared theme. |
| Quality | Pytest, GitHub Actions | Unit, integration, reconciliation, and project validation tests. |

## Warehouse schema

```mermaid
erDiagram
    dim_date ||--o{ fact_actuals : date_key
    dim_cost_center ||--o{ fact_actuals : cost_center_key
    dim_region ||--o{ fact_actuals : region_key
    dim_account ||--o{ fact_actuals : account_key
    dim_date ||--o{ fact_budget : date_key
    dim_cost_center ||--o{ fact_budget : cost_center_key
    dim_region ||--o{ fact_budget : region_key
    dim_account ||--o{ fact_budget : account_key
```

Both fact tables use the same four-key primary key, so actual and budget rows for the same fiscal month, cost center, region, and account join one-to-one.

## Decisions

- **Star schema over a single wide table.** Dimensions hold names once. Facts hold numbers. Reports filter by dimension without duplicating text.
- **Monthly grain.** The finest grain in the source. Daily detail would add rows, not information.
- **Full reload per run.** Simple and easy to verify. Incremental loading is in the backlog.
- **Views as the reporting contract.** Power BI and the analysis queries read the views, so profit and variance definitions live in one place.
- **Generated Power BI project.** Keeps DAX and model structure in reviewable text. See [`power_bi_build_notes.md`](power_bi_build_notes.md).
