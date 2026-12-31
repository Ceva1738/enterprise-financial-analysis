-- 01_schema.sql
-- Star schema for the financial reporting warehouse (synthetic data).
-- Dedicated finance_portfolio database only. Drops only named project tables/views.
-- No CASCADE: unexpected dependent objects abort the transaction.
-- Grain of both fact tables: one row per fiscal month, cost center, region, and account.

DROP VIEW IF EXISTS vw_budget_vs_actual;
DROP VIEW IF EXISTS vw_monthly_pnl;
DROP TABLE IF EXISTS fact_actuals, fact_budget, dim_date, dim_cost_center, dim_account, dim_region;

CREATE TABLE dim_date (
    date_key       INTEGER      PRIMARY KEY,              -- YYYYMMDD of the fiscal month-end date
    full_date      DATE         NOT NULL UNIQUE,
    fiscal_year    INTEGER      NOT NULL,
    fiscal_period  INTEGER      NOT NULL CHECK (fiscal_period BETWEEN 1 AND 12),
    month_name     VARCHAR(20)  NOT NULL,
    fiscal_quarter INTEGER      NOT NULL CHECK (fiscal_quarter BETWEEN 1 AND 4)
);

CREATE TABLE dim_cost_center (
    cost_center_key  INTEGER      PRIMARY KEY,
    cost_center_code VARCHAR(10)  NOT NULL UNIQUE,
    cost_center_name VARCHAR(100) NOT NULL,
    department       VARCHAR(50)  NOT NULL,
    business_unit    VARCHAR(50)  NOT NULL
);

CREATE TABLE dim_account (
    account_key      INTEGER      PRIMARY KEY,
    account_name     VARCHAR(100) NOT NULL UNIQUE,
    account_category VARCHAR(50)  NOT NULL
        CHECK (account_category IN ('Revenue', 'Cost of Goods Sold', 'Operating Expense'))
);

CREATE TABLE dim_region (
    region_key  INTEGER     PRIMARY KEY,
    region_name VARCHAR(50) NOT NULL UNIQUE
);

CREATE TABLE fact_actuals (
    date_key        INTEGER       NOT NULL REFERENCES dim_date (date_key),
    cost_center_key INTEGER       NOT NULL REFERENCES dim_cost_center (cost_center_key),
    region_key      INTEGER       NOT NULL REFERENCES dim_region (region_key),
    account_key     INTEGER       NOT NULL REFERENCES dim_account (account_key),
    amount          NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (date_key, cost_center_key, region_key, account_key)
);

CREATE TABLE fact_budget (
    date_key        INTEGER       NOT NULL REFERENCES dim_date (date_key),
    cost_center_key INTEGER       NOT NULL REFERENCES dim_cost_center (cost_center_key),
    region_key      INTEGER       NOT NULL REFERENCES dim_region (region_key),
    account_key     INTEGER       NOT NULL REFERENCES dim_account (account_key),
    budget_amount   NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (date_key, cost_center_key, region_key, account_key)
);

CREATE INDEX ix_fact_actuals_account ON fact_actuals (account_key);
CREATE INDEX ix_fact_budget_account ON fact_budget (account_key);
