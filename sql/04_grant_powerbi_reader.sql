-- Read-only access for Power BI. The role is created by scripts/deploy_local.py so that no
-- password is ever written in SQL. Run as the database owner after each schema rebuild.
GRANT USAGE ON SCHEMA public TO finance_powerbi_reader;
GRANT SELECT ON dim_date, dim_cost_center, dim_account, dim_region, fact_actuals, fact_budget,
    vw_budget_vs_actual, vw_monthly_pnl TO finance_powerbi_reader;
-- The pipeline drops and recreates its tables; keep read access on future reloads by this owner.
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO finance_powerbi_reader;
